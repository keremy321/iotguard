"""Step 1 — count rows of every per-pcap CSV, then draw a seeded uniform Bernoulli row sample.

* Pass 1 counts data rows per file (cached). This also yields the full-dataset class counts,
  compared against the paper's Table 3 as a provenance check.
* Pass 2 streams every file and keeps each row independently with probability
  p = target_rows / total_rows (one rate for all files and labels, no per-label quotas).
  The RNG of each file is seeded from (seed, CRC32 of its relative path), so the sample does not
  depend on file processing order or on the CSV block size.

Usage:
    python -m iotguard.offline.prepare --profile smoke|final [--config configs/offline.toml]
"""

from __future__ import annotations

import argparse
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv

from iotguard.config import load_config, project_path
from iotguard.offline.common import (
    PAPER_CATEGORY_COUNTS,
    category_of,
    label_from_folder,
    peak_memory_mb,
    processed_dir,
    results_dir,
    to_binary,
    write_json,
)


def list_csv_files(raw_dir: Path, prefix: str) -> list[Path]:
    files = sorted((raw_dir / prefix).glob("*/*.pcap.csv"))
    if not files:
        raise SystemExit(f"no per-pcap CSV files under {raw_dir / prefix}; run iotguard.offline.acquire first")
    return files


def count_data_rows(path: Path) -> int:
    """Number of lines minus the header (a missing final newline is handled)."""
    n = 0
    last = b"\n"
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 24), b""):
            n += chunk.count(b"\n")
            last = chunk[-1:]
    if last != b"\n":
        n += 1
    return max(n - 1, 0)


def file_row_counts(cfg: dict, files: list[Path], raw_root: Path) -> pd.DataFrame:
    cache = project_path(cfg["data"]["processed_dir"]) / "file_rows.csv"
    d = cfg["data"]
    rel = [f.relative_to(raw_root).as_posix() for f in files]
    sizes = [f.stat().st_size for f in files]
    if cache.exists():
        cached = pd.read_csv(cache)
        if cached["path"].tolist() == rel and cached["bytes"].tolist() == sizes:
            return cached
    rows = []
    for f, r, s in zip(files, rel, sizes):
        label = label_from_folder(f.parent.name, d["benign_folder"], d["benign_label"])
        rows.append({"path": r, "bytes": s, "label": label, "category": category_of(label),
                     "rows": count_data_rows(f)})
    out = pd.DataFrame(rows)
    cache.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(cache, index=False)
    return out


def read_header(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.readline().rstrip("\r\n").split(",")


def sample_file(path: Path, features: list[str], p: float, seed: int, rel: str
                ) -> tuple[pd.DataFrame, int, list[dict]]:
    """Returns (sampled rows, number of parsed rows, malformed rows that were skipped)."""
    header = read_header(path)
    if header != features:
        raise SystemExit(f"unexpected columns in {rel}: {header}")
    ss = np.random.SeedSequence([seed, zlib.crc32(rel.encode())])
    rng = np.random.default_rng(ss)
    malformed: list[dict] = []

    def skip_invalid(row) -> str:  # rows with the wrong number of fields (e.g. truncated lines)
        malformed.append({"path": rel, "line": row.number, "expected_columns": row.expected_columns,
                          "actual_columns": row.actual_columns, "text": (row.text or "")[:120]})
        return "skip"

    reader = pacsv.open_csv(
        path,
        read_options=pacsv.ReadOptions(block_size=1 << 26),
        parse_options=pacsv.ParseOptions(invalid_row_handler=skip_invalid),
        convert_options=pacsv.ConvertOptions(column_types={f: pa.float64() for f in features}),
    )
    parts, offset, parsed = [], 0, 0
    for batch in reader:
        n = batch.num_rows
        keep = np.nonzero(rng.random(n) < p)[0]
        if keep.size:
            df = batch.take(pa.array(keep)).to_pandas()
            df["file_row"] = keep + offset
            parts.append(df)
        offset += n
        parsed += n
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=features + ["file_row"])
    return out, parsed, malformed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    d = cfg["data"]
    features: list[str] = d["features"]
    target = int(cfg["sample"]["profiles"][args.profile])
    raw_root = project_path(d["raw_dir"])
    files = list_csv_files(raw_root, d["remote_prefix"])

    counts = file_row_counts(cfg, files, raw_root)
    total = int(counts["rows"].sum())
    p = target / total
    print(f"[prepare] {len(files)} files, {total:,} rows; sampling rate p={p:.6f} (target {target:,})", flush=True)

    parts, parse_mismatch, malformed_all = [], [], []
    for i, (f, row) in enumerate(zip(files, counts.itertuples(index=False)), 1):
        df, parsed, malformed = sample_file(f, features, p, cfg["seed"], row.path)
        malformed_all += malformed
        if parsed + len(malformed) != row.rows:
            parse_mismatch.append({"path": row.path, "counted": int(row.rows), "parsed": int(parsed),
                                   "malformed_skipped": len(malformed)})
        df["label"] = row.label
        df["source_file"] = row.path
        parts.append(df)
        if i % 25 == 0 or i == len(files):
            print(f"[prepare] {i}/{len(files)} files sampled", flush=True)
    if parse_mismatch:
        raise SystemExit(f"row count mismatch between line count and CSV parser: {parse_mismatch[:5]}")

    sample = pd.concat(parts, ignore_index=True)
    sample["category"] = sample["label"].map(category_of)
    sample["y"] = to_binary(sample["label"], d["benign_label"])
    sample["source_file"] = sample["source_file"].astype("category")
    out_dir = processed_dir(cfg, args.profile)
    sample.to_parquet(out_dir / "sample.parquet", index=False)

    # Full-dataset class counts vs. paper Table 3 (provenance / distribution reference).
    full_cat = counts.groupby("category")["rows"].sum()
    cmp = pd.DataFrame({
        "mirror_rows": full_cat,
        "paper_table3_rows": pd.Series(PAPER_CATEGORY_COUNTS),
    }).fillna(0).astype(int)
    cmp["mirror_share"] = cmp["mirror_rows"] / cmp["mirror_rows"].sum()
    cmp["paper_share"] = cmp["paper_table3_rows"] / cmp["paper_table3_rows"].sum()
    res = results_dir(cfg, args.profile)
    cmp.to_csv(res / "full_dataset_vs_paper.csv", index_label="category")
    counts.groupby("label")["rows"].agg(["sum", "count"]).rename(
        columns={"sum": "rows", "count": "files"}).to_csv(res / "full_dataset_label_counts.csv")

    report = {
        "profile": args.profile,
        "n_files": len(files),
        "total_rows_full_dataset": total,
        "target_rows": target,
        "sampling_rate": p,
        "sampled_rows": len(sample),
        "malformed_rows_skipped_full_dataset": len(malformed_all),
        "malformed_rows": malformed_all[:50],
        "sampled_binary_counts": sample["y"].value_counts().sort_index().to_dict(),
        "sampled_category_counts": sample["category"].value_counts().to_dict(),
        "peak_memory_mb": peak_memory_mb(),
    }
    write_json(res / "prepare_report.json", report)
    print(f"[prepare] sampled {len(sample):,} rows -> {out_dir / 'sample.parquet'} "
          f"(peak mem {report['peak_memory_mb']} MB)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
