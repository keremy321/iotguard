"""Summarise a recorded session: per-scenario feature contrast (descriptive only, no detection).

For every ground-truth interval, windows of the affected device that lie fully inside the interval are
compared with that device's windows that do not overlap any scenario interval.

Usage:
    python -m iotguard.testbed.inspect_session --session phase2_check_eval
"""

from __future__ import annotations

import argparse
import sys

import pandas as pd

from iotguard.config import load_config, project_path
from iotguard.testbed.features import FEATURE_NAMES
from iotguard.testbed.storage import Storage


def intervals(gt: list[dict]) -> pd.DataFrame:
    rows, open_ = [], {}
    for g in gt:
        key = (g["device_id"], g["scenario"])
        if g["event"] == "start":
            open_[key] = g["recv_time"]
        elif key in open_:
            rows.append({"device_id": key[0], "scenario": key[1], "start": open_.pop(key), "end": g["recv_time"]})
    return pd.DataFrame(rows)


def summarise(store: Storage, session_id: int) -> tuple[pd.DataFrame, dict]:
    sess = store.session(session_id)
    W = sess["window_s"]
    win = pd.DataFrame(store.windows(session_id))
    iv = intervals(store.ground_truth(session_id))
    win["overlaps_any"] = False
    for r in iv.itertuples():
        m = (win["device_id"] == r.device_id) & (win["t_end"] > r.start) & (win["t_end"] - W < r.end)
        win.loc[m, "overlaps_any"] = True
    normal = win[~win["overlaps_any"]]
    rows = []
    for r in iv.itertuples():
        inside = win[(win["device_id"] == r.device_id) & (win["t_end"] - W >= r.start) & (win["t_end"] <= r.end)]
        base = normal[normal["device_id"] == r.device_id]
        row = {"scenario": r.scenario, "device": r.device_id, "duration_s": round(r.end - r.start, 1),
               "windows_inside": len(inside)}
        for f in FEATURE_NAMES:
            row[f"{f}"] = f"{inside[f].mean():.2f} (normal {base[f].mean():.2f})"
        rows.append(row)
    overall = {"windows": len(win), "normal_windows": len(normal),
               "normal_message_count_mean": float(normal["message_count"].mean()),
               "normal_mean_payload_mean": float(normal["mean_payload"].mean())}
    return pd.DataFrame(rows), overall


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--session", required=True)
    ap.add_argument("--db")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    store = Storage(project_path(args.db or cfg["storage"]["db_path"]))
    table, overall = summarise(store, store.session_id(args.session))
    store.close()
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 20)
    print(overall)
    print(table.sort_values("scenario").to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
