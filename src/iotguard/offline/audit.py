"""Step 4 — shortcut audit and feature-set freezing (uses ONLY train and validation rows).

For each split scheme and each feature, a depth-limited decision tree is trained on that single
feature (train split) and scored by binary macro-F1 on the validation split. Then:

    F0_full            = all 39 features
    F1_no_window_count = F0 minus the a-priori window-count features (config `F1_drop`)
    F2_no_shortcuts    = F1 minus features with single-feature val macro-F1 >= threshold

The feature sets are written to results/offline/<profile>/feature_sets.json together with a
timestamp; train_eval refuses to run without this file and records its SHA-256.

Usage:
    python -m iotguard.offline.audit --profile smoke|final
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.tree import DecisionTreeClassifier

from iotguard.config import load_config
from iotguard.offline.common import peak_memory_mb, processed_dir, results_dir, write_json


def load_split_frame(cfg: dict, profile: str) -> pd.DataFrame:
    pdir = processed_dir(cfg, profile)
    df = pd.read_parquet(pdir / "clean.parquet")
    splits = pd.read_parquet(pdir / "splits.parquet")
    if not (df["row_id"].to_numpy() == splits["row_id"].to_numpy()).all():
        raise SystemExit("splits.parquet does not match clean.parquet; re-run split")
    for col in splits.columns.drop("row_id"):
        df[col] = splits[col].to_numpy()
    return df


def single_feature_scores(df: pd.DataFrame, features: list[str], scheme: str, depth: int, seed: int
                          ) -> pd.DataFrame:
    tr, va = df[df[scheme] == "train"], df[df[scheme] == "val"]
    rows = []
    for f in features:
        clf = DecisionTreeClassifier(max_depth=depth, class_weight="balanced", random_state=seed)
        clf.fit(tr[[f]].to_numpy(), tr["y"].to_numpy())
        pred = clf.predict(va[[f]].to_numpy())
        rows.append({"scheme": scheme, "feature": f,
                     "val_macro_f1": f1_score(va["y"], pred, average="macro", zero_division=0)})
    return pd.DataFrame(rows).sort_values("val_macro_f1", ascending=False)


def window_size_evidence(df: pd.DataFrame, scheme: str) -> dict:
    """How the `Number` (packets per window) feature is distributed per category (train only)."""
    tr = df[df[scheme] == "train"]
    out = {}
    for cat, s in tr.groupby("category")["Number"]:
        out[cat] = {"rows": int(len(s)), "median": float(s.median()),
                    "share_eq_10": float((s == 10).mean()), "share_eq_100": float((s == 100).mean())}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    features: list[str] = cfg["data"]["features"]
    fs_cfg = cfg["feature_sets"]
    res = results_dir(cfg, args.profile)

    df = load_split_frame(cfg, args.profile)  # test rows are present but never used in this step
    unknown = set(fs_cfg["F1_drop"]) - set(features)
    if unknown:
        raise SystemExit(f"F1_drop lists unknown features: {unknown}")
    f1_set = [f for f in features if f not in set(fs_cfg["F1_drop"])]

    all_scores, feature_sets, evidence = [], {}, {}
    for scheme in cfg["split"]["schemes"]:
        scores = single_feature_scores(df, features, scheme, fs_cfg["shortcut_tree_depth"], cfg["seed"])
        all_scores.append(scores)
        flagged = scores.loc[scores["val_macro_f1"] >= fs_cfg["shortcut_threshold"], "feature"].tolist()
        f2_set = [f for f in f1_set if f not in set(flagged)]
        feature_sets[scheme] = {
            "F0_full": features,
            "F1_no_window_count": f1_set,
            "F2_no_shortcuts": f2_set,
            "F2_removed_by_audit": [f for f in f1_set if f in set(flagged)],
        }
        evidence[scheme] = window_size_evidence(df, scheme)
        print(f"[audit] {scheme}: top features " + ", ".join(
            f"{r.feature}={r.val_macro_f1:.3f}" for r in scores.head(5).itertuples()), flush=True)
        print(f"[audit] {scheme}: F0={len(features)} F1={len(f1_set)} F2={len(f2_set)} "
              f"(audit removed {feature_sets[scheme]['F2_removed_by_audit']})", flush=True)

    pd.concat(all_scores).to_csv(res / "shortcut_audit.csv", index=False)
    write_json(res / "feature_sets.json", {
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Computed from train/validation rows only, before any test evaluation.",
        "shortcut_threshold": fs_cfg["shortcut_threshold"],
        "feature_sets": feature_sets,
    })
    write_json(res / "audit_report.json", {"window_size_evidence_train": evidence,
                                           "peak_memory_mb": peak_memory_mb()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
