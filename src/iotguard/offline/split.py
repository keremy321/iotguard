"""Step 3 — create the saved train/val/test assignments used by every model.

* S1_random : stratified (34-class label) 70/15/15. Labels with <10 sampled rows share one
              "_rare_" stratum (stratification needs >=2 members per stratum and split).
* S2_capture: capture-aware. For each label with >= `capture_min_files` source files, files are
              shuffled (seeded) and assigned so val and test each get max(1, round(0.15 * n_files))
              files (file-disjoint). Labels with fewer files are split into contiguous row blocks of
              each capture file (70/15/15 in capture order; block-disjoint). Per-label method and
              coverage: capture_coverage.csv.

Also asserts zero identical-vector overlap between splits, reports a near-duplicate diagnostic
and the actual class distribution of every split.

Usage:
    python -m iotguard.offline.split --profile smoke|final
"""

from __future__ import annotations

import argparse
import sys
import zlib

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from iotguard.config import load_config, project_path
from iotguard.offline.common import (
    PAPER_CATEGORY_COUNTS,
    peak_memory_mb,
    processed_dir,
    results_dir,
    round_sig,
    row_hash,
    write_json,
)

SPLITS = ("train", "val", "test")


def split_random(labels: pd.Series, fr: dict, seed: int) -> np.ndarray:
    counts = labels.value_counts()
    strata = labels.where(labels.map(counts) >= 10, "_rare_").to_numpy()
    idx = np.arange(len(labels))
    trval, test = train_test_split(idx, test_size=fr["test"], random_state=seed, stratify=strata)
    val_frac = fr["val"] / (fr["train"] + fr["val"])
    train, val = train_test_split(trval, test_size=val_frac, random_state=seed, stratify=strata[trval])
    out = np.empty(len(labels), dtype=object)
    out[train], out[val], out[test] = "train", "val", "test"
    return out


def split_capture(labels: pd.Series, files: pd.Series, file_row: pd.Series, file_total_rows: dict[str, int],
                  fr: dict, seed: int, min_files: int) -> tuple[np.ndarray, dict]:
    """Capture-aware split.

    * labels with >= min_files source files: whole files go to one split (file-disjoint);
    * labels with fewer files: each file is cut into contiguous row blocks in capture order
      (first `train` share -> train, next `val` share -> val, rest -> test). Files keep capture
      order (see verify_source), so blocks are temporally disjoint segments of one capture.
    """
    files = files.astype(str)
    out = np.empty(len(labels), dtype=object)
    file_assign: dict[str, str] = {}
    methods: dict[str, str] = {}
    lab = labels.to_numpy()
    for label in sorted(labels.unique()):
        m = lab == label
        lf = sorted(files[m].unique())
        if len(lf) >= min_files:
            methods[label] = "file"
            rng = np.random.default_rng([seed, zlib.crc32(label.encode())])
            order = list(rng.permutation(lf))
            n_test = max(1, round(fr["test"] * len(lf)))
            n_val = max(1, round(fr["val"] * len(lf)))
            for f in order[:n_test]:
                file_assign[f] = "test"
            for f in order[n_test:n_test + n_val]:
                file_assign[f] = "val"
            for f in order[n_test + n_val:]:
                file_assign[f] = "train"
            out[m] = files[m].map(file_assign).to_numpy(dtype=object)
        else:
            methods[label] = "block"
            total = files[m].map(file_total_rows).to_numpy(dtype=float)
            pos = file_row[m].to_numpy(dtype=float) / total
            out[m] = np.where(pos < fr["train"], "train", np.where(pos < fr["train"] + fr["val"], "val", "test"))
    return out, {"method_by_label": methods,
                 "block_split_labels": sorted(k for k, v in methods.items() if v == "block"),
                 "file_assignment": dict(sorted(file_assign.items()))}


def distribution(df: pd.DataFrame, scheme: str) -> pd.DataFrame:
    rows = []
    for level in ("y", "category", "label"):
        for split in SPLITS:
            sub = df.loc[df[scheme] == split, level]
            vc = sub.value_counts()
            for cls, n in vc.items():
                rows.append({"scheme": scheme, "split": split, "level": level, "class": str(cls),
                             "rows": int(n), "share": n / len(sub) if len(sub) else 0.0})
    return pd.DataFrame(rows)


def capture_coverage(df: pd.DataFrame, methods: dict[str, str], scheme: str = "S2_capture") -> pd.DataFrame:
    """Per class: split method, source files and sampled rows in each split of the capture-aware scheme."""
    rows = []
    for label, g in df.groupby("label", sort=True):
        r = {"label": label, "category": g["category"].iloc[0], "method": methods.get(label, ""),
             "files_total": g["source_file"].nunique()}
        for split in SPLITS:
            sub = g[g[scheme] == split]
            r[f"files_{split}"] = int(sub["source_file"].nunique())
            r[f"rows_{split}"] = int(len(sub))
        present = [sp for sp in SPLITS if r[f"rows_{sp}"] > 0]
        r["coverage"] = "/".join(present) if present else "none"
        rows.append(r)
    return pd.DataFrame(rows)


def overlap_checks(df: pd.DataFrame, features: list[str], scheme: str, sig_digits: int) -> dict:
    h = pd.Series(row_hash(df[features]), index=df.index)
    hr = pd.Series(pd.util.hash_pandas_object(
        pd.DataFrame(round_sig(df[features].to_numpy(), sig_digits)), index=False).to_numpy(), index=df.index)
    s = df[scheme]
    exact = {}
    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        exact[f"{a}-{b}"] = int(len(set(h[s == a]) & set(h[s == b])))
    assert all(v == 0 for v in exact.values()), f"identical vectors across splits in {scheme}: {exact}"
    train_r = set(hr[s == "train"])
    near = {}
    for split in ("val", "test"):
        m = s == split
        hit = hr[m].isin(train_r)
        near[split] = {"rows": int(m.sum()), "rows_with_rounded_match_in_train": int(hit.sum()),
                       "share": float(hit.mean()) if m.any() else 0.0,
                       "share_benign": float(hit[df.loc[m, "y"] == 0].mean()) if (df.loc[m, "y"] == 0).any() else None}
    return {"exact_overlap": exact, "near_duplicate": near, "sig_digits": sig_digits}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    features = cfg["data"]["features"]
    fr, seed = cfg["split"], cfg["seed"]
    pdir = processed_dir(cfg, args.profile)
    res = results_dir(cfg, args.profile)

    df = pd.read_parquet(pdir / "clean.parquet")
    df["S1_random"] = split_random(df["label"], fr, seed)
    file_rows = pd.read_csv(project_path(cfg["data"]["processed_dir"]) / "file_rows.csv")
    file_total = dict(zip(file_rows["path"], file_rows["rows"]))
    df["S2_capture"], capture_info = split_capture(df["label"], df["source_file"], df["file_row"], file_total,
                                                   fr, seed, fr["capture_min_files"])

    report = {"capture_split": capture_info, "checks": {}, "summary": {}}
    dists = []
    paper_share = pd.Series(PAPER_CATEGORY_COUNTS) / sum(PAPER_CATEGORY_COUNTS.values())
    for scheme in fr["schemes"]:
        report["checks"][scheme] = overlap_checks(df, features, scheme, fr["near_dup_sig_digits"])
        dist = distribution(df, scheme)
        dists.append(dist)
        summ = {}
        for split in SPLITS:
            m = df[scheme] == split
            cat_share = df.loc[m, "category"].value_counts(normalize=True)
            dev = (cat_share.reindex(paper_share.index, fill_value=0) - paper_share).abs()
            summ[split] = {
                "rows": int(m.sum()),
                "benign_rows": int((df.loc[m, "y"] == 0).sum()),
                "benign_share": float((df.loc[m, "y"] == 0).mean()),
                "labels_present": int(df.loc[m, "label"].nunique()),
                "max_abs_category_share_deviation_vs_paper": float(dev.max()),
            }
        report["summary"][scheme] = summ

    pd.concat(dists).to_csv(res / "split_distribution.csv", index=False)
    capture_coverage(df, capture_info["method_by_label"]).to_csv(res / "capture_coverage.csv", index=False)
    df[["row_id", *fr["schemes"]]].to_parquet(pdir / "splits.parquet", index=False)
    report["peak_memory_mb"] = peak_memory_mb()
    write_json(res / "split_report.json", report)
    for scheme in fr["schemes"]:
        s = report["summary"][scheme]
        print(f"[split] {scheme}: " + ", ".join(
            f"{k}={v['rows']:,} (benign {v['benign_share']:.2%}, {v['labels_present']} labels)" for k, v in s.items()),
            flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
