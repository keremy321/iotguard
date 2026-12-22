"""Binary detection metrics shared by Experiment A and B. Positive class (1) = attack/anomaly."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score


def _div(a: float, b: float) -> float:
    return float(a / b) if b else 0.0


def binary_metrics(y_true, y_pred, y_score=None) -> dict:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    p_att, r_att = _div(tp, tp + fp), _div(tp, tp + fn)
    p_ben, r_ben = _div(tn, tn + fn), _div(tn, tn + fp)
    f1_att = _div(2 * p_att * r_att, p_att + r_att)
    f1_ben = _div(2 * p_ben * r_ben, p_ben + r_ben)
    out = {
        "accuracy": _div(tp + tn, tp + tn + fp + fn),
        "precision": p_att,
        "recall": r_att,
        "f1_attack": f1_att,
        "precision_benign": p_ben,
        "recall_benign": r_ben,
        "f1_benign": f1_ben,
        "f1_macro": (f1_att + f1_ben) / 2,
        "balanced_accuracy": (r_att + r_ben) / 2,
        "fpr": _div(fp, fp + tn),
        "fnr": _div(fn, fn + tp),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "roc_auc": float("nan"),
    }
    if y_score is not None and len(np.unique(y_true)) == 2:
        out["roc_auc"] = float(roc_auc_score(y_true, np.asarray(y_score)))
    return out
