"""Step 2 — clean (NaN/inf) and deduplicate feature vectors independently of the label.

* ±inf -> NaN; rows with NaN are dropped (aborts if more than `max_nan_drop_fraction`).
* Features are cast to float32 (the precision the tree models use internally), so "identical"
  means identical as seen by the models.
* Duplicate groups = rows with identical 39-feature vectors, regardless of label.
  - groups with >1 distinct 34-class label (conflicting labels): ALL rows removed;
  - consistent groups: the first occurrence (file order, row order) is kept.
  Afterwards every feature vector is unique, so identical vectors cannot cross splits.

Usage:
    python -m iotguard.offline.dedup --profile smoke|final
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from iotguard.config import load_config
from iotguard.offline.common import peak_memory_mb, processed_dir, results_dir, row_hash, write_json


def clean(df: pd.DataFrame, features: list[str]) -> tuple[pd.DataFrame, dict]:
    X = df[features].to_numpy(dtype=np.float64)
    n_inf = np.isinf(X).sum(axis=0)
    n_nan = np.isnan(X).sum(axis=0)
    bad = ~np.isfinite(X).all(axis=1)
    info = {
        "rows_in": int(len(df)),
        "inf_per_feature": {f: int(v) for f, v in zip(features, n_inf) if v},
        "nan_per_feature": {f: int(v) for f, v in zip(features, n_nan) if v},
        "rows_with_nan_or_inf": int(bad.sum()),
        "fraction_dropped": float(bad.mean()) if len(df) else 0.0,
    }
    out = df.loc[~bad].copy()
    out[features] = out[features].astype(np.float32)
    info["rows_out"] = int(len(out))
    return out.reset_index(drop=True), info


def deduplicate(df: pd.DataFrame, features: list[str]) -> tuple[pd.DataFrame, dict]:
    h = row_hash(df[features])
    df = df.assign(_h=h)
    grp = df.groupby("_h", sort=False)
    size = grp["_h"].transform("size")
    n_labels = grp["label"].transform("nunique")
    n_binary = grp["y"].transform("nunique")

    dup_rows = df[size > 1]
    # Verify that hash-equal rows are truly identical (guards against 64-bit hash collisions).
    if len(dup_rows):
        first = dup_rows.groupby("_h", sort=False)[features].transform("first")
        same = (dup_rows[features].to_numpy() == first.to_numpy()) | (
            np.isnan(dup_rows[features].to_numpy()) & np.isnan(first.to_numpy()))
        if not same.all():
            raise RuntimeError("hash collision between different feature vectors; use exact grouping")

    conflict = n_labels > 1
    keep = (~conflict) & (~df.duplicated("_h", keep="first"))
    report = {
        "rows_in": int(len(df)),
        "unique_vectors": int(df["_h"].nunique()),
        "duplicate_rows_total": int((size > 1).sum()),
        "duplicate_rows_redundant": int(df.duplicated("_h", keep="first").sum()),
        "duplicate_groups": int(dup_rows["_h"].nunique()),
        "duplicate_rows_by_label": dup_rows["label"].value_counts().to_dict(),
        "conflicting_label_groups": int(df.loc[conflict, "_h"].nunique()),
        "conflicting_label_rows_removed": int(conflict.sum()),
        "conflicting_binary_groups": int(df.loc[n_binary > 1, "_h"].nunique()),
        "conflicting_binary_rows": int((n_binary > 1).sum()),
        "conflicting_label_pairs": (
            df.loc[conflict].groupby("_h")["label"].agg(lambda s: " | ".join(sorted(set(s))))
            .value_counts().head(20).to_dict()
        ),
    }
    out = df.loc[keep].drop(columns="_h").reset_index(drop=True)
    report["rows_out"] = int(len(out))
    assert out[features].duplicated().sum() == 0
    return out, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    features = cfg["data"]["features"]
    pdir = processed_dir(cfg, args.profile)

    df = pd.read_parquet(pdir / "sample.parquet")
    df, clean_info = clean(df, features)
    if clean_info["fraction_dropped"] > cfg["clean"]["max_nan_drop_fraction"]:
        raise SystemExit(f"{clean_info['fraction_dropped']:.2%} rows contain NaN/inf (> threshold); "
                         "switch to train-fitted imputation as documented in the plan")
    df, dedup_info = deduplicate(df, features)
    df.insert(0, "row_id", np.arange(len(df), dtype=np.int64))
    df.to_parquet(pdir / "clean.parquet", index=False)

    report = {"clean": clean_info, "dedup": dedup_info,
              "binary_counts_after": df["y"].value_counts().sort_index().to_dict(),
              "peak_memory_mb": peak_memory_mb()}
    write_json(results_dir(cfg, args.profile) / "dedup_report.json", report)
    print(f"[dedup] {clean_info['rows_in']:,} -> clean {clean_info['rows_out']:,} -> unique {len(df):,} "
          f"(redundant dups {dedup_info['duplicate_rows_redundant']:,}, conflicting groups "
          f"{dedup_info['conflicting_label_groups']:,})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
