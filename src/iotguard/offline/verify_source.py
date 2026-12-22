"""Verify that the per-pcap CSV files are capture-derived (not shuffled merged partitions).

Checks (written to results/offline/source_verification.json):
  1. Schema: every file has exactly the 39 README features in order and no label column.
  2. Single class per file: by construction (one class folder per file); folder vocabulary listed.
  3. Row order: lag-1 autocorrelation of several features in original file order vs. a random
     permutation of the same rows. Capture-ordered files show clear positive autocorrelation;
     shuffled partitions show ~0 (as the MERGED_CSV sample does).
  4. Window size per class: distribution of `Number` (packets per window) per class folder.
  5. Containment: rows of the MERGED_CSV head sample (small classes only) are found in the per-pcap
     files of the same class (values compared after rounding to 6 significant figures).

Usage:
    python -m iotguard.offline.verify_source [--config configs/offline.toml]
"""

from __future__ import annotations

import argparse
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from iotguard.config import load_config, project_path
from iotguard.offline.common import label_from_folder, round_sig, write_json

AC_FEATURES = ["Rate", "IAT", "Header_Length", "Tot size", "Time_To_Live", "AVG"]
AC_ROWS = 20_000


def lag1(x: np.ndarray) -> float | None:
    x = x[np.isfinite(x)]
    if len(x) < 3 or x.std() == 0:
        return None
    return float(np.corrcoef(x[:-1], x[1:])[0, 1])


def autocorr_check(files: list[Path], features: list[str], seed: int) -> pd.DataFrame:
    rows = []
    for f in files:
        df = pd.read_csv(f, nrows=AC_ROWS)
        rng = np.random.default_rng([seed, zlib.crc32(f.name.encode())])
        perm = rng.permutation(len(df))
        for c in features:
            x = df[c].to_numpy(float)
            a, p = lag1(x), lag1(x[perm])
            if a is not None:
                rows.append({"file": f.parent.name + "/" + f.name, "feature": c,
                             "lag1_file_order": a, "lag1_permuted": p})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    d = cfg["data"]
    features = d["features"]
    raw = project_path(d["raw_dir"])
    files = sorted((raw / d["remote_prefix"]).glob("*/*.pcap.csv"))
    out_dir = project_path(cfg["evaluation"]["results_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. schema
    bad_schema = []
    for f in files:
        with f.open("r", encoding="utf-8") as fh:
            header = fh.readline().rstrip("\r\n").split(",")
        if header != features:
            bad_schema.append(f.name)

    # 2. class folders
    folders = sorted({f.parent.name for f in files})
    labels = {fo: label_from_folder(fo, d["benign_folder"], d["benign_label"]) for fo in folders}
    files_per_class = pd.Series([f.parent.name for f in files]).value_counts().sort_index().to_dict()

    # 3. row-order autocorrelation: first file of every class
    first_files = [sorted((raw / d["remote_prefix"] / fo).glob("*.pcap.csv"))[0] for fo in folders]
    ac = autocorr_check(first_files, AC_FEATURES, cfg["seed"])
    ac.to_csv(out_dir / "source_autocorrelation.csv", index=False)
    per_file = ac.groupby("file")[["lag1_file_order", "lag1_permuted"]].median()

    # 4. window size (Number) per class, from the first 20k rows of every file of the class
    win = {}
    for fo in folders:
        vals = pd.concat([pd.read_csv(f, usecols=["Number"], nrows=AC_ROWS)["Number"]
                          for f in sorted((raw / d["remote_prefix"] / fo).glob("*.pcap.csv"))])
        vc = vals.round().value_counts(normalize=True)
        win[labels[fo]] = {"share_10": float(vc.get(10, 0.0)), "share_100": float(vc.get(100, 0.0)),
                           "median": float(vals.median())}

    # 5. containment of MERGED_CSV sample rows (labels with <= 2 files, cheap to scan fully)
    merged_path = raw / "sample" / "Merged01_head.csv"
    containment = {}
    if merged_path.exists():
        m = pd.read_csv(merged_path)
        m = m.iloc[:-1] if m.iloc[-1].isna().any() else m  # last line of a byte-range sample may be cut
        small = {lab: fo for fo, lab in labels.items() if files_per_class[fo] <= 4}
        for lab, fo in small.items():
            mm = m[m["Label"] == lab]
            if mm.empty:
                continue
            key = lambda X: pd.util.hash_pandas_object(  # noqa: E731
                pd.DataFrame(round_sig(X[features].to_numpy(float), 6)), index=False)
            pool = set()
            for f in sorted((raw / d["remote_prefix"] / fo).glob("*.pcap.csv")):
                pool.update(key(pd.read_csv(f)).tolist())
            hits = key(mm).isin(pool)
            containment[lab] = {"merged_rows": int(len(mm)), "found_in_per_pcap": int(hits.sum())}

    report = {
        "n_files": len(files),
        "schema_mismatches": bad_schema,
        "n_class_folders": len(folders),
        "label_map": labels,
        "files_per_class": files_per_class,
        "autocorrelation": {
            "files_tested": len(per_file),
            "median_lag1_file_order": float(per_file["lag1_file_order"].median()),
            "median_lag1_permuted": float(per_file["lag1_permuted"].median()),
            "files_with_file_order_lag1_gt_0.1": int((per_file["lag1_file_order"] > 0.1).sum()),
            "merged_sample_lag1": {c: lag1(pd.read_csv(merged_path)[c].to_numpy(float))
                                   for c in AC_FEATURES} if merged_path.exists() else None,
        },
        "window_size_by_label": win,
        "merged_sample_containment": containment,
    }
    write_json(out_dir / "source_verification.json", report)
    print(f"[verify] {len(files)} files, {len(folders)} classes, schema mismatches: {len(bad_schema)}")
    print(f"[verify] lag-1 autocorr median: file order {report['autocorrelation']['median_lag1_file_order']:.3f} "
          f"vs permuted {report['autocorrelation']['median_lag1_permuted']:.3f}; "
          f"{report['autocorrelation']['files_with_file_order_lag1_gt_0.1']}/{len(per_file)} files > 0.1")
    print(f"[verify] containment: {containment}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
