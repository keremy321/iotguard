"""Step 5 — model selection on validation, single final evaluation on test.

For every split scheme x feature set x model:
  1. fit each grid configuration on train, score binary macro-F1 on validation;
  2. keep the best configuration (ties -> first in grid order);
  3. evaluate that fitted model ONCE on test (metrics, confusion matrix, inference time).

Binary encoding: 0 = benign, 1 = attack (positive). Imbalance handling (no resampling):
  DT / RF: class_weight="balanced"; XGBoost: scale_pos_weight = n_benign_train / n_attack_train.

Usage:
    python -m iotguard.offline.train_eval --profile smoke|final
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from iotguard.config import load_config
from iotguard.metrics import binary_metrics
from iotguard.offline.audit import load_split_frame
from iotguard.offline.common import Timer, environment_info, peak_memory_mb, results_dir, write_json

MODELS = ("dummy", "decision_tree", "random_forest", "xgboost")
FEATURE_SETS = ("F0_full", "F1_no_window_count", "F2_no_shortcuts")


def _depth(d: int):
    return None if int(d) == 0 else int(d)


def build_model(name: str, params: dict, cfg: dict, scale_pos_weight: float):
    seed, n_jobs = cfg["seed"], cfg["n_jobs"]
    m = cfg["models"][name]
    if name == "dummy":
        return DummyClassifier(strategy=params["strategy"])
    if name == "decision_tree":
        return DecisionTreeClassifier(max_depth=_depth(params["max_depth"]),
                                      min_samples_leaf=params["min_samples_leaf"],
                                      class_weight="balanced", random_state=seed)
    if name == "random_forest":
        return RandomForestClassifier(n_estimators=m["n_estimators"], max_depth=_depth(params["max_depth"]),
                                      max_features=params["max_features"], class_weight="balanced",
                                      n_jobs=n_jobs, random_state=seed)
    if name == "xgboost":
        return XGBClassifier(n_estimators=m["n_estimators"], max_depth=params["max_depth"],
                             learning_rate=params["learning_rate"], subsample=m["subsample"],
                             colsample_bytree=m["colsample_bytree"], tree_method="hist", device="cpu",
                             objective="binary:logistic", eval_metric="logloss",
                             scale_pos_weight=scale_pos_weight, n_jobs=n_jobs, random_state=seed)
    raise ValueError(name)


def positive_score(model, X: np.ndarray) -> np.ndarray:
    proba = model.predict_proba(X)
    classes = list(model.classes_)
    return proba[:, classes.index(1)] if 1 in classes else np.zeros(len(X))


def inference_ms_per_1k(model, X: np.ndarray, repeats: int) -> float:
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        model.predict(X)
        times.append(time.perf_counter() - t0)
    return statistics.median(times) / len(X) * 1000 * 1000


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--models", nargs="*", default=list(MODELS))
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    res = results_dir(cfg, args.profile)

    fs_path = res / "feature_sets.json"
    if not fs_path.exists():
        raise SystemExit("feature_sets.json missing: run iotguard.offline.audit first (freezes feature sets)")
    fs_bytes = fs_path.read_bytes()
    feature_sets = json.loads(fs_bytes)["feature_sets"]

    df = load_split_frame(cfg, args.profile)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    grid_rows, metric_rows, confusions, spw_log, per_label = [], [], {}, {}, []

    for scheme in cfg["split"]["schemes"]:
        tr, va, te = (df[scheme] == s for s in ("train", "val", "test"))
        ytr, yva, yte = (df.loc[m, "y"].to_numpy() for m in (tr, va, te))
        lab_te = df.loc[te, "label"].to_numpy()
        cat_te = df.loc[te, "category"].to_numpy()
        n_neg, n_pos = int((ytr == 0).sum()), int((ytr == 1).sum())
        spw = n_neg / n_pos
        spw_log[scheme] = {"n_benign_train": n_neg, "n_attack_train": n_pos, "scale_pos_weight": spw}
        print(f"[train] {scheme}: train={tr.sum():,} val={va.sum():,} test={te.sum():,} "
              f"scale_pos_weight={spw:.5f}", flush=True)

        for fs_name in FEATURE_SETS:
            cols = feature_sets[scheme][fs_name]
            Xtr = df.loc[tr, cols].to_numpy(np.float32)
            Xva = df.loc[va, cols].to_numpy(np.float32)
            for name in args.models:
                best = None
                for gi, params in enumerate(cfg["models"][name]["grid"]):
                    model = build_model(name, params, cfg, spw)
                    with Timer() as t:
                        model.fit(Xtr, ytr)
                    f1 = binary_metrics(yva, model.predict(Xva))["f1_macro"]
                    grid_rows.append({"scheme": scheme, "feature_set": fs_name, "model": name, "grid_index": gi,
                                      "params": json.dumps(params), "val_f1_macro": f1, "fit_time_s": t.seconds})
                    if best is None or f1 > best[0]:
                        best = (f1, gi, params, model, t.seconds)
                    else:
                        del model
                val_f1, gi, params, model, fit_s = best

                # ---- single test evaluation of the selected configuration ----
                Xte = df.loc[te, cols].to_numpy(np.float32)
                yhat = model.predict(Xte)
                met = binary_metrics(yte, yhat, positive_score(model, Xte))
                infer = inference_ms_per_1k(model, Xte, cfg["evaluation"]["inference_repeats"])
                metric_rows.append({"scheme": scheme, "feature_set": fs_name, "model": name,
                                    "n_features": len(cols), "best_params": json.dumps(params),
                                    "val_f1_macro": val_f1, **met, "fit_time_s": fit_s,
                                    "infer_ms_per_1k": infer, "n_test": int(len(yte))})
                confusions[f"{scheme}|{fs_name}|{name}"] = [[met["tn"], met["fp"]], [met["fn"], met["tp"]]]
                pl = pd.DataFrame({"label": lab_te, "category": cat_te, "pred_attack": yhat.astype(int)})
                for (label, cat), g in pl.groupby(["label", "category"], sort=True):
                    n_att = int(g["pred_attack"].sum())
                    per_label.append({"scheme": scheme, "feature_set": fs_name, "model": name, "label": label,
                                      "category": cat, "n_test": len(g), "predicted_attack": n_att,
                                      # benign: share correctly kept benign (TNR); attacks: detection rate
                                      "correct_rate": (len(g) - n_att) / len(g) if label == "BENIGN"
                                      else n_att / len(g)})
                print(f"[train] {scheme} {fs_name:20s} {name:14s} val F1={val_f1:.4f} | test F1={met['f1_macro']:.4f} "
                      f"FPR={met['fpr']:.4f} FNR={met['fnr']:.4f} fit={fit_s:.1f}s", flush=True)
                del model, best

    pd.DataFrame(grid_rows).to_csv(res / "grid_results.csv", index=False)
    pd.DataFrame(metric_rows).to_csv(res / "metrics.csv", index=False)
    pd.DataFrame(per_label).to_csv(res / "per_label_test.csv", index=False)
    write_json(res / "confusion_matrices.json", {"layout": "[[TN, FP], [FN, TP]]; positive = attack",
                                                 "matrices": confusions})
    write_json(res / "run_info.json", {
        "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": args.profile,
        "seed": cfg["seed"],
        "n_jobs": cfg["n_jobs"],
        "label_encoding": {"0": "benign", "1": "attack (positive)"},
        "scale_pos_weight": spw_log,
        "feature_sets_sha256": hashlib.sha256(fs_bytes).hexdigest(),
        "config_sha256": hashlib.sha256(open(cfg["_config_path"], "rb").read()).hexdigest(),
        "environment": environment_info(),
        "peak_memory_mb": peak_memory_mb(),
    })
    return 0


if __name__ == "__main__":
    sys.exit(main())
