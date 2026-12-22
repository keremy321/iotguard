"""Shared helpers for Experiment A: labels, paths, hashing, run bookkeeping."""

from __future__ import annotations

import json
import platform
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import psutil

from iotguard.config import project_path

# 34-class label -> 8-category mapping (paper's category grouping; README.pdf "Attacks Executed").
_CATEGORY_PREFIXES = [
    ("DDOS-", "DDoS"),
    ("DOS-", "DoS"),
    ("MIRAI-", "Mirai"),
    ("RECON-", "Recon"),
]
_CATEGORY_EXACT = {
    "BENIGN": "Benign",
    "VULNERABILITYSCAN": "Recon",
    "MITM-ARPSPOOFING": "Spoofing",
    "DNS_SPOOFING": "Spoofing",
    "DICTIONARYBRUTEFORCE": "BruteForce",
    "SQLINJECTION": "Web",
    "COMMANDINJECTION": "Web",
    "BACKDOOR_MALWARE": "Web",
    "UPLOADING_ATTACK": "Web",
    "XSS": "Web",
    "BROWSERHIJACKING": "Web",
}

# Paper Table 3 category counts (Neto et al., 2023) — used only as a reference for distribution checks.
PAPER_CATEGORY_COUNTS = {
    "Benign": 1_098_195, "DDoS": 33_984_560, "DoS": 8_090_738, "Mirai": 2_634_124,
    "Spoofing": 486_504, "Recon": 354_565, "Web": 24_829, "BruteForce": 13_064,
}

POSITIVE = 1  # attack
NEGATIVE = 0  # benign


def label_from_folder(folder: str, benign_folder: str, benign_label: str) -> str:
    """Per-pcap CSVs carry no label column; the label is the class folder name."""
    return benign_label if folder == benign_folder else folder.upper()


def category_of(label: str) -> str:
    if label in _CATEGORY_EXACT:
        return _CATEGORY_EXACT[label]
    for prefix, cat in _CATEGORY_PREFIXES:
        if label.startswith(prefix):
            return cat
    raise ValueError(f"unknown CICIoT2023 label: {label!r}")


def to_binary(labels: pd.Series | np.ndarray, benign_label: str) -> np.ndarray:
    """Binary encoding: 0 = benign, 1 = attack (positive class)."""
    return (np.asarray(labels) != benign_label).astype(np.int8)


def row_hash(X: pd.DataFrame) -> np.ndarray:
    """64-bit hash of each feature vector (as float32, with -0.0 normalised to 0.0)."""
    norm = X.astype(np.float32) + np.float32(0.0)
    return pd.util.hash_pandas_object(norm, index=False).to_numpy()


def round_sig(X: np.ndarray, digits: int) -> np.ndarray:
    """Round every value to `digits` significant figures (0 stays 0)."""
    X = np.asarray(X, dtype=np.float64)
    with np.errstate(all="ignore"):  # inf/NaN inputs stay non-finite; they are handled by callers
        mag = np.where(X == 0, 0, np.floor(np.log10(np.abs(X))))
        scale = 10.0 ** (digits - 1 - mag)
        return np.where(X == 0, 0.0, np.round(X * scale) / scale)


def processed_dir(cfg: dict, profile: str) -> Path:
    p = project_path(cfg["data"]["processed_dir"]) / profile
    p.mkdir(parents=True, exist_ok=True)
    return p


def results_dir(cfg: dict, profile: str) -> Path:
    p = project_path(cfg["evaluation"]["results_dir"]) / profile
    p.mkdir(parents=True, exist_ok=True)
    return p


def peak_memory_mb() -> float:
    info = psutil.Process().memory_info()
    peak = getattr(info, "peak_wset", None) or getattr(info, "peak_rss", None) or info.rss
    return round(peak / 2**20, 1)


def environment_info() -> dict[str, Any]:
    import sklearn
    import xgboost

    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "logical_cpus": psutil.cpu_count(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "sklearn": sklearn.__version__,
        "xgboost": xgboost.__version__,
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=_json_default))


def _json_default(o: Any):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


class Timer:
    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.seconds = time.perf_counter() - self.t0
