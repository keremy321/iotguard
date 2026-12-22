"""Download the CICIoT2023 per-pcap CSV files from a pinned Hugging Face mirror commit.

Every file is verified against the hash recorded in the mirror's git tree (LFS SHA-256, or the
git blob SHA-1 for small non-LFS files) and listed in a manifest for provenance.

Usage:
    python -m iotguard.offline.acquire --config configs/offline.toml [--workers 4] [--limit N]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from iotguard.config import load_config, project_path

USER_AGENT = "iotguard-acquire/0.1"
API = "https://huggingface.co/api/datasets/{repo}/tree/{rev}/{path}?recursive=true"
RESOLVE = "https://huggingface.co/datasets/{repo}/resolve/{rev}/{path}"


def _get(url: str, timeout: float = 120.0):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def list_remote(repo: str, rev: str, path: str) -> list[dict]:
    """List files under `path` at the pinned revision (follows API pagination)."""
    url = API.format(repo=repo, rev=rev, path=urllib.parse.quote(path))
    entries: list[dict] = []
    while url:
        with _get(url) as resp:
            entries.extend(json.load(resp))
            link = resp.headers.get("Link", "")
        url = ""
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part[part.find("<") + 1 : part.find(">")]
    return [e for e in entries if e.get("type") == "file"]


def expected_hash(entry: dict) -> tuple[str, str]:
    """Return (algorithm, hex digest) that the downloaded bytes must match."""
    if entry.get("lfs"):
        return "sha256", entry["lfs"]["oid"]
    return "gitsha1", entry["oid"]


def _hasher(algo: str, size: int):
    if algo == "sha256":
        return hashlib.sha256()
    h = hashlib.sha1()
    h.update(f"blob {size}\0".encode())
    return h


def download_one(repo: str, rev: str, entry: dict, dest: Path, retries: int = 3) -> dict:
    algo, want = expected_hash(entry)
    size = int(entry["size"])
    sha256 = hashlib.sha256()
    if dest.exists() and dest.stat().st_size == size:
        h = _hasher(algo, size)
        with dest.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
                sha256.update(chunk)
        if h.hexdigest() == want:
            return {"path": entry["path"], "size": size, "sha256": sha256.hexdigest(), "status": "cached"}
    url = RESOLVE.format(repo=repo, rev=rev, path=urllib.parse.quote(entry["path"]))
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            h = _hasher(algo, size)
            sha256 = hashlib.sha256()
            with _get(url, timeout=300) as resp, tmp.open("wb") as out:
                for chunk in iter(lambda: resp.read(1 << 20), b""):
                    out.write(chunk)
                    h.update(chunk)
                    sha256.update(chunk)
            if tmp.stat().st_size != size or h.hexdigest() != want:
                raise ValueError(f"hash/size mismatch for {entry['path']}")
            tmp.replace(dest)
            return {"path": entry["path"], "size": size, "sha256": sha256.hexdigest(), "status": "downloaded"}
        except Exception as exc:  # noqa: BLE001 - retry on any network/IO error
            last_err = exc
            time.sleep(2 * attempt)
    raise RuntimeError(f"failed after {retries} attempts: {entry['path']}: {last_err}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="download only the first N csv files (testing)")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    d = cfg["data"]
    repo, rev, prefix = d["hf_repo"], d["hf_revision"], d["remote_prefix"]
    raw_dir = project_path(d["raw_dir"])
    raw_dir.mkdir(parents=True, exist_ok=True)

    remote = list_remote(repo, rev, prefix)
    csvs = sorted((e for e in remote if e["path"].endswith(".pcap.csv")), key=lambda e: e["path"])
    wanted = set(d["extra_files"])
    root_url = f"https://huggingface.co/api/datasets/{repo}/tree/{rev}"
    with _get(root_url) as resp:
        root_files = [e for e in json.load(resp) if e.get("type") == "file"]
    extras = [e for e in remote + root_files if e["path"] in wanted]
    missing = wanted - {e["path"] for e in extras}
    if missing:
        raise SystemExit(f"extra files not found in mirror: {sorted(missing)}")
    if args.limit:
        csvs = csvs[: args.limit]
    todo = csvs + extras
    total_gb = sum(int(e["size"]) for e in todo) / 1e9
    print(f"[acquire] {len(csvs)} csv files + {len(extras)} docs, {total_gb:.2f} GB, revision {rev[:10]}", flush=True)

    rows: list[dict] = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(download_one, repo, rev, e, raw_dir / e["path"]): e for e in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            rows.append(r)
            if i % 10 == 0 or i == len(todo):
                done_gb = sum(x["size"] for x in rows) / 1e9
                print(f"[acquire] {i}/{len(todo)} files, {done_gb:.2f} GB, {time.time() - t0:.0f}s", flush=True)

    manifest = raw_dir / "manifest.csv"
    with manifest.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["path", "size", "sha256", "status"])
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["path"]))
    (raw_dir / "source.json").write_text(
        json.dumps({"hf_repo": repo, "hf_revision": rev, "remote_prefix": prefix,
                    "n_csv": len(csvs), "bytes": sum(r["size"] for r in rows),
                    "retrieved_unix": int(time.time())}, indent=2)
    )
    print(f"[acquire] done -> {manifest}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
