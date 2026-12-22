"""Collect every number and trace drawn on the slides into deck_data.json (read-only).

Sources: results/offline/final/, results/testbed/sim/ and the recorded session sim_eval_04 in
data/testbed/iotguard.db (opened read-only). Nothing is recomputed except the display strip of the two
alarm policies, which reuses the project's own evaluate.policy_triggers / display_levels.

    .\\.venv\\Scripts\\python.exe docs/presentation/extract_deck_data.py
"""
import json
import sqlite3
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from iotguard.testbed.evaluate import display_levels, policy_triggers

ROOT = Path(__file__).resolve().parents[2]
OFF, SIM = ROOT / "results/offline/final", ROOT / "results/testbed/sim"
F1 = "F1_no_window_count"
SESSION, CALM = "sim_eval_04", "sim_cal_normal_20m"
out = {}

# ---------- Experiment A
dd = json.loads((OFF / "dedup_report.json").read_text())["dedup"]
kept, conflict = dd["rows_out"], dd["conflicting_label_rows_removed"]
copies = dd["rows_in"] - kept - conflict
assert kept == dd["unique_vectors"] - dd["conflicting_label_groups"]
out["dedup"] = dict(rows_in=dd["rows_in"], kept=kept, conflict_rows=conflict, copies_removed=copies,
                    conflict_groups=dd["conflicting_label_groups"], dup_rows=dd["duplicate_rows_total"])
m = pd.read_csv(OFF / "metrics.csv")
out["metrics"] = m[["scheme", "feature_set", "model", "accuracy", "f1_macro", "fpr", "fnr", "roc_auc", "infer_ms_per_1k",
                    "tn", "fp", "fn", "tp", "n_test"]].to_dict("records")
p = pd.read_csv(OFF / "per_label_test.csv").query("feature_set == @F1")
p["ok"] = p.n_test * p.correct_rate
g = p.groupby(["scheme", "model", "category"])[["n_test", "ok"]].sum().reset_index()
g["rate"] = g.ok / g.n_test
out["category"] = g[["scheme", "model", "category", "n_test", "rate"]].to_dict("records")
a = pd.read_csv(OFF / "shortcut_audit.csv")
out["audit_S2"] = a[a.scheme == "S2_capture"].sort_values("val_macro_f1", ascending=False).head(8)[["feature", "val_macro_f1"]].values.tolist()

# ---------- Experiment B (simulator results)
ev = pd.read_csv(SIM / "event_detection.csv").query("mode == 'live'")
out["events"] = ev[["session", "scenario", "detector", "detected", "latency_s"]].replace({np.nan: None}).to_dict("records")
w = pd.read_csv(SIM / "window_metrics.csv")
out["window"] = w[w["mode"] == "live"].replace({np.nan: None}).to_dict("records")
out["policy"] = pd.read_csv(SIM / "policy_comparison.csv").replace({np.nan: None}).to_dict("records")

con = sqlite3.connect(f"file:{(ROOT / 'data/testbed/iotguard.db').as_posix()}?mode=ro", uri=True)
sid = {n: i for i, n in con.execute("SELECT id, name FROM sessions")}
msgs = pd.read_sql_query("SELECT recv_time t, device_id dev, allowed, payload_size size FROM messages WHERE session_id=? AND kind='device' ORDER BY t",
                         con, params=(sid[SESSION],))
gt = pd.read_sql_query("SELECT recv_time t, device_id dev, scenario, event FROM ground_truth WHERE session_id=? ORDER BY t", con, params=(sid[SESSION],))
win = pd.read_csv(SIM / "window_scores.csv.gz").query("session == @SESSION")
t0 = win.t_end.min()
ivs, open_ = [], {}
for r in gt.itertuples():
    if r.event == "start":
        open_[r.dev, r.scenario] = r.t
    else:
        ivs.append(dict(dev=r.dev, scenario=r.scenario, start=round(open_.pop((r.dev, r.scenario)) - t0, 2), end=round(r.t - t0, 2)))
out["intervals"] = ivs
out["raster"] = [[round(r.t - t0, 3), r.dev, int(r.allowed), int(r.size)] for r in msgs.itertuples()]
calm = pd.read_sql_query("SELECT recv_time t, device_id dev FROM messages WHERE session_id=? AND kind='device' ORDER BY t", con, params=(sid[CALM],))
c0 = calm.t.min() + 60
out["calm"] = [[round(r.t - c0, 3), r.dev] for r in calm.itertuples() if 0 <= r.t - c0 <= 110]

cfg = tomllib.loads((ROOT / "configs/testbed.toml").read_text(encoding="utf-8"))["alarm"]
strips = {}
for pol in ("original", "hybrid"):
    trig = policy_triggers(win, cfg, pol, "live", 1.0)
    grid, lv = display_levels(trig, t0, win.t_end.max(), cfg["red_latch_s"], cfg["yellow_latch_s"])
    e = np.flatnonzero(np.diff(np.r_[-1, lv, -1]))
    strips[pol] = [[round(float(grid[i] - t0), 1), round(float(grid[j - 1] - t0) + 0.1, 1), int(lv[i])] for i, j in zip(e[:-1], e[1:])]
out["strips"], out["t_max"] = strips, round(float(win.t_end.max() - t0), 1)
out["if_scores"] = {d: [[round(t - t0, 1), round(s, 4)] for t, s in zip(x.t_end, x.replay_score_isolation_forest)] for d, x in win.sort_values("t_end").groupby("device_id")}
out["alerts"] = {d: {k: [round(t - t0, 1) for t in x.t_end[x["replay_alert_" + k]]] for k in ("rule_allowlist", "baseline_zscore")}
                 for d, x in win.sort_values("t_end").groupby("device_id")}
out["if_threshold"] = json.loads((SIM / "model_card.json").read_text())["thresholds"]["isolation_forest"]

dst = Path(__file__).with_name("deck_data.json")
dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(dst, dst.stat().st_size, "bytes")
print(out["dedup"]); print(ivs); print(strips); print(out["t_max"], len(out["raster"]), len(out["calm"]))
