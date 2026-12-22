"""Anomaly detectors for per-device MQTT window features (Experiment B, Phase 3A).

Three alert sources, kept distinct everywhere (scores, events, alarm colour):

    rule_allowlist     deterministic: at least one message on a non-allowlisted topic in the window.
                       Not trained, not calibrated. Severity: warning (yellow).
    baseline_zscore    max_j |x_j - mean_j| / sigma_j over the 8 features; mean/sigma from normal
                       training windows. Calibrated. Severity: warning (yellow).
    isolation_forest   sklearn IsolationForest trained on normal windows; score = -score_samples
                       (higher = more anomalous). Calibrated. Severity: alarm (red).

Explicit rules (all unit-tested):
  * Training uses normal sessions only; calibration uses *separate* held-out normal sessions only.
    No evaluation/scenario data is used for fitting or thresholds.
  * Threshold = empirical quantile q (default 0.99) of the calibration scores with
    numpy method="higher", i.e. an actually observed calibration score (no interpolation).
  * Comparison: alert  <=>  score > threshold + rel_tol * max(1, |threshold|).  A score equal to the
    threshold (a tie) is NOT an alert. Consequently, if all calibration scores are identical
    (constant), only strictly larger scores alert and the realised calibration alert rate is 0.
  * Zero-variance features: z-score uses sigma = max(std, zscore_std_floor), so any deviation from a
    constant training value gives a very large but finite z. Isolation Forest drops features that
    are constant in training (it cannot split on them); they are listed in the model card.
  * Missing values (NaN/inf, e.g. a damaged row): replaced by the training median of that feature for
    the learned detectors and flagged (`imputed`); the rule treats the window as having no evidence.
  * Empty windows (device silent for the whole window) are valid observations and are scored.
  * Warm-up: the first `warmup_windows` windows after a device (re)appears only partly cover
    observed time and are NOT scored (status "warmup").
  * Inactive: from the `inactive_after_windows`-th consecutive empty window on, the device is treated
    as gone and its windows are NOT scored (status "inactive") until it publishes again.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from iotguard.testbed.features import FEATURE_NAMES

RULE, BASELINE, IFOREST = "rule_allowlist", "baseline_zscore", "isolation_forest"
DETECTORS = (RULE, BASELINE, IFOREST)
SEVERITY = {RULE: "warning", BASELINE: "warning", IFOREST: "alarm"}
STATUS_SCORED, STATUS_WARMUP, STATUS_INACTIVE = "scored", "warmup", "inactive"


# ----------------------------------------------------------------------------- gating
class WindowGate:
    """Per-device decision whether a window is scored. Windows must arrive in t_end order per device
    (true for the live ticker and for replays sorted by t_end)."""

    def __init__(self, warmup_windows: int, inactive_after_windows: int):
        self.warmup_windows = int(warmup_windows)
        self.inactive_after = int(inactive_after_windows)
        self._since_active: dict[str, int] = {}
        self._empty_run: dict[str, int] = {}

    def status(self, device: str, message_count: float) -> str:
        empty = message_count == 0  # NaN counts as "not known to be empty"
        prev_run = self._empty_run.get(device, 0)
        run = prev_run + 1 if empty else 0
        self._empty_run[device] = run
        if run >= self.inactive_after:
            return STATUS_INACTIVE
        if prev_run >= self.inactive_after:  # device re-appeared after being inactive
            self._since_active[device] = 0
        n = self._since_active.get(device, 0) + 1
        self._since_active[device] = n
        return STATUS_WARMUP if n <= self.warmup_windows else STATUS_SCORED


def gate_rows(rows: Iterable[dict], warmup_windows: int, inactive_after_windows: int) -> list[str]:
    """Status for each row (rows may be in any order; evaluated per device in t_end order)."""
    rows = list(rows)
    gate = WindowGate(warmup_windows, inactive_after_windows)
    out = [""] * len(rows)
    for i in sorted(range(len(rows)), key=lambda i: (rows[i]["t_end"], rows[i]["device_id"])):
        out[i] = gate.status(rows[i]["device_id"], rows[i]["message_count"])
    return out


# ----------------------------------------------------------------------------- thresholds
def threshold_tol(threshold: float, rel_tol: float) -> float:
    return rel_tol * max(1.0, abs(threshold))


def is_alert(score, threshold: float, rel_tol: float):
    """Strict comparison with a small tolerance; ties (score == threshold) are not alerts."""
    return np.asarray(score) > threshold + threshold_tol(threshold, rel_tol)


def calibrate(scores: np.ndarray, quantile: float, rel_tol: float) -> dict:
    scores = np.asarray(scores, float)
    if scores.size == 0 or not np.all(np.isfinite(scores)):
        raise ValueError("calibration needs a non-empty set of finite scores")
    thr = float(np.quantile(scores, quantile, method="higher"))
    alerts = is_alert(scores, thr, rel_tol)
    return {"threshold": thr, "quantile": quantile, "n_calibration": int(scores.size),
            "calibration_alert_rate": float(alerts.mean()),
            "calibration_ties_at_threshold": int(np.sum(np.abs(scores - thr) <= threshold_tol(thr, rel_tol))),
            "constant_scores": bool(np.ptp(scores) == 0.0),
            "score_min": float(scores.min()), "score_median": float(np.median(scores)),
            "score_max": float(scores.max())}


# ----------------------------------------------------------------------------- bundle
def to_matrix(rows: Iterable[dict], features=FEATURE_NAMES) -> np.ndarray:
    return np.array([[float(r.get(f, math.nan)) for f in features] for r in rows], dtype=float).reshape(-1, len(features))


@dataclass
class DetectorBundle:
    profile: str                       # "sim" or "hw": models are never mixed between the two
    features: tuple[str, ...]
    window_s: float
    step_s: float
    warmup_windows: int
    inactive_after_windows: int
    rel_tol: float
    medians: np.ndarray
    z_mean: np.ndarray
    z_sigma: np.ndarray
    zero_variance: list[str]
    iforest: object
    if_columns: list[int]
    thresholds: dict[str, float]
    calibration: dict = field(default_factory=dict)
    training: dict = field(default_factory=dict)
    model_id: str = ""

    # ---- scoring ----
    def _impute(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        bad = ~np.isfinite(X)
        if bad.any():
            X = np.where(bad, self.medians[None, :], X)
        return X, bad.any(axis=1)

    def score(self, rows: list[dict]) -> dict[str, np.ndarray]:
        """Scores of every detector for each row (no gating), plus an `imputed` flag per row."""
        raw = to_matrix(rows, self.features)
        X, imputed = self._impute(raw)
        fi = {f: i for i, f in enumerate(self.features)}
        cnt, ratio = raw[:, fi["message_count"]], raw[:, fi["unexpected_topic_ratio"]]
        with np.errstate(invalid="ignore"):
            n_unexpected = np.where(np.isfinite(cnt) & np.isfinite(ratio), np.round(cnt * ratio), 0.0)
        z = np.abs(X - self.z_mean) / self.z_sigma
        out = {RULE: n_unexpected, BASELINE: z.max(axis=1) if len(X) else np.zeros(0)}
        out[IFOREST] = -self.iforest.score_samples(X[:, self.if_columns]) if len(X) else np.zeros(0)
        out["imputed"] = imputed
        return out

    def alerts(self, scores: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        return {d: is_alert(scores[d], self.thresholds[d], self.rel_tol) for d in DETECTORS}

    def card(self) -> dict:
        return {"profile": self.profile, "model_id": self.model_id, "features": list(self.features),
                "window_s": self.window_s, "step_s": self.step_s, "warmup_windows": self.warmup_windows,
                "inactive_after_windows": self.inactive_after_windows, "threshold_rel_tol": self.rel_tol,
                "thresholds": self.thresholds, "comparison": "alert iff score > threshold + rel_tol*max(1,|threshold|)",
                "zero_variance_features": self.zero_variance,
                "isolation_forest_features": [self.features[i] for i in self.if_columns],
                "zscore": {"mean": dict(zip(self.features, self.z_mean.round(6).tolist())),
                           "sigma_used": dict(zip(self.features, self.z_sigma.round(6).tolist()))},
                "imputation_medians": dict(zip(self.features, self.medians.round(6).tolist())),
                "calibration": self.calibration, "training": self.training}

    # ---- persistence ----
    def save(self, path: str | Path) -> None:
        import joblib

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path: str | Path) -> "DetectorBundle":
        import joblib

        b = joblib.load(path)
        if not isinstance(b, DetectorBundle):
            raise TypeError(f"{path} is not a DetectorBundle")
        return b


def fit_bundle(train_rows: list[dict], cal_rows: list[dict], *, profile: str, window_s: float, step_s: float,
               det_cfg: dict, seed: int, training_meta: dict | None = None) -> DetectorBundle:
    """Fit on normal training windows, calibrate on held-out normal windows (both already gated)."""
    from sklearn.ensemble import IsolationForest

    feats = tuple(FEATURE_NAMES)
    Xtr, Xcal = to_matrix(train_rows, feats), to_matrix(cal_rows, feats)
    if len(Xtr) < 50 or len(Xcal) < 50:
        raise ValueError(f"too few windows (train {len(Xtr)}, calibration {len(Xcal)})")
    medians = np.nanmedian(np.where(np.isfinite(Xtr), Xtr, np.nan), axis=0)
    medians = np.nan_to_num(medians, nan=0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, medians[None, :])
    mean, std = Xtr.mean(axis=0), Xtr.std(axis=0)
    floor = float(det_cfg["zscore_std_floor"])
    zero_var = [f for f, s in zip(feats, std) if s <= floor]
    sigma = np.maximum(std, floor)
    if_cols = [i for i, s in enumerate(std) if s > 0]
    iforest = IsolationForest(n_estimators=int(det_cfg["if_n_estimators"]),
                              max_samples=min(int(det_cfg["if_max_samples"]), len(Xtr)),
                              random_state=seed, n_jobs=1).fit(Xtr[:, if_cols])
    b = DetectorBundle(profile=profile, features=feats, window_s=window_s, step_s=step_s,
                       warmup_windows=int(det_cfg["warmup_windows"]),
                       inactive_after_windows=int(det_cfg["inactive_after_windows"]),
                       rel_tol=float(det_cfg["threshold_rel_tol"]), medians=medians, z_mean=mean, z_sigma=sigma,
                       zero_variance=zero_var, iforest=iforest, if_columns=if_cols,
                       thresholds={RULE: 0.0, BASELINE: math.nan, IFOREST: math.nan},
                       training={**(training_meta or {}), "n_train_windows": int(len(Xtr)),
                                 "n_calibration_windows": int(len(Xcal)), "seed": seed})
    cal_scores = b.score(cal_rows)
    q = float(det_cfg["calibration_quantile"])
    for d in (BASELINE, IFOREST):
        b.calibration[d] = calibrate(cal_scores[d], q, b.rel_tol)
        b.thresholds[d] = b.calibration[d]["threshold"]
    b.calibration[RULE] = {"threshold": 0.0, "note": "fixed rule: alert iff >= 1 non-allowlisted message",
                           "calibration_alert_rate": float(np.mean(cal_scores[RULE] > 0))}
    train_scores = b.score(train_rows)
    b.training["train_alert_rate"] = {d: float(np.mean(b.alerts(train_scores)[d])) for d in DETECTORS}
    b.model_id = hashlib.sha256(json.dumps(b.card(), sort_keys=True, default=str).encode()).hexdigest()[:12]
    return b
