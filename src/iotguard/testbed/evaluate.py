"""Evaluate detectors on labelled evaluation sessions (live results from SQLite + deterministic replay).

Definitions (fixed before looking at evaluation results):
  * Ground truth: scenario intervals [start, end] per device from the control topic (receive times).
  * Windows considered: status "scored" and t_end <= the session's last device message.
  * Window label (per device; another device's scenario never labels this device's windows):
      anomalous  >= label_overlap_min (50 %) of the window overlaps a scenario interval of this device
      normal     no overlap with any scenario interval of this device
      transition 0 < overlap < 50 %   -> excluded from window-level metrics
  * Window metrics per detector: precision, recall, F1 (anomalous class), macro-F1 (mean of normal and
    anomalous F1), FPR = FP / (FP + TN). Per scenario: that scenario's anomalous windows vs all
    normal windows (FPR is therefore the overall FPR).
  * Event: one injected scenario interval. Detected by a detector if it alerts on the *affected
    device* in a window overlapping the interval. Latency = first such alert's emission time -
    scenario start:
        live    emission time = wall clock when the monitor produced the alert (scores.emitted_at)
        replay  emission time = window end t_end (earliest possible emission; no processing delay)
    Chance level = probability of at least one false alert among the event's windows at the
    detector's normal-window FPR, 1 - (1 - FPR)^n, i.e. detection expected without any signal.
  * False alarms: alerts in normal windows, split into (a) devices not under any scenario while
    another device is ("unaffected, concurrent") and (b) normal periods with no scenario anywhere.
    Alert incidents = runs of alerting normal windows of one device (gap > incident_merge_s splits).

Usage:
    python -m iotguard.testbed.evaluate --profile sim --sessions sim_eval_04 sim_eval_05 sim_eval_06

Alarm policies (original vs hybrid) are compared by replaying each policy over the same window alerts
(AlarmPolicy, the code the monitor runs). Per policy: event detection at alarm level (yellow or red)
and at red level, latency, false-alarm episodes per device-hour (triggers on normal windows of a device,
merged when closer than red_latch_s), durations of non-green display episodes, and the share of
no-scenario time with a green display ("no-scenario" = outside [start, end + window_s + red_latch_s]
of every interval). For the live sessions the same numbers are also computed from the alarm states the
monitor actually stored.
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from iotguard.config import load_config, project_path
from iotguard.testbed.alarm import ALARM, WARNING, AlarmPolicy
from iotguard.testbed.detectors import DETECTORS, STATUS_SCORED, DetectorBundle, gate_rows
from iotguard.testbed.monitor import resolve_model
from iotguard.testbed.storage import Storage

ANY = "any_detector"
ALL_DET = (*DETECTORS, ANY)
MODES = ("live", "replay")


def intervals(gt: list[dict]) -> list[dict]:
    out, open_ = [], {}
    for g in gt:
        key = (g["device_id"], g["scenario"])
        if g["event"] == "start":
            open_[key] = g["recv_time"]
        elif key in open_:
            out.append({"device_id": key[0], "scenario": key[1], "start": open_.pop(key), "end": g["recv_time"]})
    return out


def overlap_fraction(t_end: float, W: float, start: float, end: float) -> float:
    return max(0.0, min(t_end, end) - max(t_end - W, start)) / W


def label_windows(win: pd.DataFrame, ivs: list[dict], W: float, min_overlap: float) -> pd.DataFrame:
    win = win.copy()
    win["overlap"], win["scenario"], win["event_idx"], win["concurrent"] = 0.0, None, -1, False
    for k, iv in enumerate(ivs):
        frac = np.maximum(0.0, np.minimum(win["t_end"], iv["end"]) - np.maximum(win["t_end"] - W, iv["start"])) / W
        same = win["device_id"] == iv["device_id"]
        better = same & (frac > win["overlap"])
        win.loc[better, "overlap"] = frac[better]
        win.loc[better, "scenario"] = iv["scenario"]
        win.loc[better, "event_idx"] = k
        win.loc[~same & (frac > 0), "concurrent"] = True
    win["label"] = np.where(win["overlap"] >= min_overlap, "anomalous", np.where(win["overlap"] == 0, "normal", "transition"))
    win.loc[win["label"] != "normal", "concurrent"] = False
    return win


def score_session(store: Storage, sid: int, bundle: DetectorBundle, min_overlap: float,
                  red_latch_s: float = 10.0) -> tuple[pd.DataFrame, list[dict], dict]:
    sess = store.session(sid)
    W = sess["window_s"]
    rows = store.windows(sid)
    status = gate_rows(rows, bundle.warmup_windows, bundle.inactive_after_windows)
    win = pd.DataFrame(rows)
    win["status"] = status
    last = store.device_last_seen(sid)
    horizon = min(last.values())
    win = win[(win["status"] == STATUS_SCORED) & (win["t_end"] <= horizon)].reset_index(drop=True)

    sc = bundle.score(win.to_dict("records"))
    al = bundle.alerts(sc)
    for d in DETECTORS:
        win[f"replay_score_{d}"] = sc[d]
        win[f"replay_alert_{d}"] = al[d]
    win["replay_alert_any_detector"] = win[[f"replay_alert_{d}" for d in DETECTORS]].any(axis=1)

    live = pd.DataFrame(store.scores(sid))
    agree = {"live_scores_available": not live.empty}
    if not live.empty:
        live = live[live["model_id"] == bundle.model_id]
        piv = live.pivot_table(index=["device_id", "t_end"], columns="detector",
                               values=["score", "is_alert", "emitted_at"], aggfunc="first")
        piv.columns = [f"live_{a}_{b}" for a, b in piv.columns]
        win = win.merge(piv.reset_index(), on=["device_id", "t_end"], how="left")
        for d in DETECTORS:
            win[f"live_alert_{d}"] = win[f"live_is_alert_{d}"].fillna(0).astype(bool)
            win[f"live_emitted_{d}"] = win[f"live_emitted_at_{d}"]
        win["live_alert_any_detector"] = win[[f"live_alert_{d}" for d in DETECTORS]].any(axis=1)
        win["live_emitted_any_detector"] = win[[f"live_emitted_{d}" for d in DETECTORS]].min(axis=1)
        has = win[f"live_score_{DETECTORS[0]}"].notna()
        agree.update({
            "windows_scored_replay": int(len(win)), "windows_scored_live": int(has.sum()),
            "max_abs_score_diff": {d: float(np.nanmax(np.abs(win.loc[has, f"live_score_{d}"] - win.loc[has, f"replay_score_{d}"])))
                                   if has.any() else None for d in DETECTORS},
            "alert_disagreements": {d: int((win.loc[has, f"live_alert_{d}"] != win.loc[has, f"replay_alert_{d}"]).sum())
                                    for d in DETECTORS},
            "median_emission_delay_s": float(np.nanmedian(win.loc[has, f"live_emitted_{DETECTORS[0]}"] - win.loc[has, "t_end"]))
            if has.any() else None})

    ivs = intervals(store.ground_truth(sid))
    win = label_windows(win, ivs, W, min_overlap)
    win.insert(0, "session", sess["name"])
    span = (float(win["t_end"].min()), float(horizon))
    info = {"session": sess["name"], "session_id": sid, "kind": sess["kind"], "events": len(ivs), "span": span,
            "windows_evaluated": int(len(win)), "windows_by_label": win["label"].value_counts().to_dict(),
            "windows_excluded_warmup": status.count("warmup"), "windows_excluded_inactive": status.count("inactive"),
            "live_vs_replay": agree, "W": W}
    for iv in ivs:
        iv["session"] = sess["name"]
    info["stored_alarm"] = stored_alarm_green_share(store, sid, ivs, span[0], span[1], W, red_latch_s)
    return win, ivs, info


def _prf(tp, fp, tn, fn) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    pn = tn / (tn + fn) if tn + fn else 0.0
    rn = tn / (tn + fp) if tn + fp else 0.0
    f1n = 2 * pn * rn / (pn + rn) if pn + rn else 0.0
    return {"precision": p, "recall": r, "f1_anomalous": f1, "f1_normal": f1n, "macro_f1": (f1 + f1n) / 2,
            "fpr": fp / (fp + tn) if fp + tn else 0.0}


def window_metrics(win: pd.DataFrame, mode: str) -> pd.DataFrame:
    out = []
    lab = win[win["label"] != "transition"]
    scopes = [("all_scenarios", lab)] + [
        (s, lab[(lab["label"] == "normal") | (lab["scenario"] == s)]) for s in sorted(lab["scenario"].dropna().unique())]
    for scope, df in scopes:
        y = (df["label"] == "anomalous").to_numpy()
        for d in ALL_DET:
            a = df[f"{mode}_alert_{d}"].to_numpy(bool)
            tp, fp = int((a & y).sum()), int((a & ~y).sum())
            tn, fn = int((~a & ~y).sum()), int((~a & y).sum())
            out.append({"mode": mode, "scope": scope, "detector": d, "n_anomalous": int(y.sum()), "n_normal": int((~y).sum()),
                        "tp": tp, "fp": fp, "tn": tn, "fn": fn, **_prf(tp, fp, tn, fn)})
    return pd.DataFrame(out)


def event_results(win: pd.DataFrame, ivs: list[dict], W: float, fpr: dict) -> pd.DataFrame:
    rows = []
    for k, iv in enumerate(ivs):
        m = ((win["session"] == iv["session"]) & (win["device_id"] == iv["device_id"])
             & (win["t_end"] > iv["start"]) & (win["t_end"] - W < iv["end"]))
        ev = win[m]
        other = win[(win["session"] == iv["session"]) & (win["device_id"] != iv["device_id"])
                    & (win["t_end"] > iv["start"]) & (win["t_end"] - W < iv["end"])]
        for d in ALL_DET:
            base = {"session": iv["session"], "event": k, "device_id": iv["device_id"], "scenario": iv["scenario"],
                    "start": iv["start"], "duration_s": iv["end"] - iv["start"], "detector": d, "n_windows": int(len(ev)),
                    "chance_level": 1 - (1 - fpr[d]) ** len(ev)}
            for mode in MODES:
                col = f"{mode}_alert_{d}"
                if col not in ev:
                    continue
                hit = ev[ev[col]]
                if len(hit):
                    t_emit = float(hit["t_end"].min()) if mode == "replay" else float(hit[f"live_emitted_{d}"].min())
                    lat = t_emit - iv["start"]
                else:
                    lat = np.nan
                rows.append({**base, "mode": mode, "detected": bool(len(hit)), "latency_s": lat,
                             "alert_windows": int(len(hit)),
                             "alerts_on_other_devices": int(other[col].sum()) if col in other else 0})
    return pd.DataFrame(rows)


def false_alarms(win: pd.DataFrame, mode: str, merge_s: float, step_s: float) -> pd.DataFrame:
    out = []
    normal = win[win["label"] == "normal"]
    for ctx, df in (("normal_period", normal[~normal["concurrent"]]),
                    ("unaffected_device_during_scenario", normal[normal["concurrent"]])):
        for d in ALL_DET:
            a = df[df[f"{mode}_alert_{d}"]]
            runs = 0
            for _, g in a.sort_values("t_end").groupby(["session", "device_id"]):
                runs += 1 + int((np.diff(g["t_end"].to_numpy()) > merge_s).sum())
            hours = len(df) * step_s / 3600 if len(df) else np.nan
            out.append({"mode": mode, "context": ctx, "detector": d, "n_windows": int(len(df)), "false_alert_windows": int(len(a)),
                        "rate": len(a) / len(df) if len(df) else np.nan, "false_alert_incidents": runs,
                        "device_hours": hours, "incidents_per_device_hour": runs / hours if hours else np.nan})
    return pd.DataFrame(out)


LEVEL = {WARNING: 1, ALARM: 2}


def policy_triggers(win: pd.DataFrame, alarm_cfg: dict, kind: str, mode: str, step_s: float) -> pd.DataFrame:
    """Replay a policy over the window alerts of each session; trigger time = t_end (replay) or emission (live)."""
    out = []
    for sess, df in win.sort_values(["t_end", "device_id"]).groupby("session", sort=False):
        pol = AlarmPolicy({**alarm_cfg, "policy": kind}, step_s)
        for r in df.itertuples(index=False):
            r = r._asdict()
            now = r["t_end"] if mode == "replay" else r[f"live_emitted_{DETECTORS[0]}"]
            for lv, src, run in pol.observe(r["device_id"], r["t_end"], True,
                                            {d: bool(r[f"{mode}_alert_{d}"]) for d in DETECTORS}, now):
                out.append({"session": sess, "device_id": r["device_id"], "t_end": r["t_end"], "time": now,
                            "level": lv, "source": src, "run": run, "label": r["label"]})
    return pd.DataFrame(out, columns=["session", "device_id", "t_end", "time", "level", "source", "run", "label"])


def display_levels(trig: pd.DataFrame, t0: float, t1: float, red_latch: float, yellow_latch: float, dt: float = 0.1):
    """Display level on a time grid: 0 green, 1 yellow, 2 red (latches as in AlarmStateMachine)."""
    grid = np.arange(t0, t1, dt)
    lv = np.zeros(len(grid), dtype=int)
    for r in trig.itertuples(index=False):
        latch = red_latch if r.level == ALARM else yellow_latch
        a, b = np.searchsorted(grid, r.time), np.searchsorted(grid, r.time + latch)
        lv[a:b] = np.maximum(lv[a:b], LEVEL[r.level])
    return grid, lv


def _episodes(grid, lv):
    nz = lv > 0
    edges = np.flatnonzero(np.diff(np.r_[0, nz.astype(int), 0]))
    return [(grid[a], grid[b - 1] + (grid[1] - grid[0]), int(lv[a:b].max())) for a, b in zip(edges[::2], edges[1::2])]


def policy_metrics(name: str, mode: str, trig: pd.DataFrame, win: pd.DataFrame, ivs: list[dict], spans: dict,
                   W: float, red_latch: float, yellow_latch: float, step_s: float) -> tuple[list[dict], list[dict], dict]:
    """Event rows, display-episode rows and a summary for one policy/mode."""
    ev_rows, ep_rows = [], []
    for k, iv in enumerate(ivs):
        t = trig[(trig["session"] == iv["session"]) & (trig["device_id"] == iv["device_id"])
                 & (trig["t_end"] > iv["start"]) & (trig["t_end"] - W < iv["end"])]
        red = t[t["level"] == ALARM]
        ev_rows.append({"policy": name, "mode": mode, "session": iv["session"], "event": k, "scenario": iv["scenario"],
                        "device_id": iv["device_id"], "detected_alarm": bool(len(t)), "detected_red": bool(len(red)),
                        "latency_alarm_s": float(t["time"].min() - iv["start"]) if len(t) else np.nan,
                        "latency_red_s": float(red["time"].min() - iv["start"]) if len(red) else np.nan,
                        "first_source": t.sort_values("time")["source"].iloc[0] if len(t) else None})
    false = trig[trig["label"] == "normal"].sort_values("time")
    n_false = 0
    for _, g in false.groupby(["session", "device_id"]):
        n_false += 1 + int((np.diff(g["time"].to_numpy()) > red_latch).sum())
    normal_hours = (win["label"] == "normal").sum() * step_s / 3600
    green_s = quiet_s = 0.0
    for sess, (t0, t1) in spans.items():
        grid, lv = display_levels(trig[trig["session"] == sess], t0, t1, red_latch, yellow_latch)
        busy = np.zeros(len(grid), bool)
        for iv in ivs:
            if iv["session"] == sess:
                busy |= (grid >= iv["start"]) & (grid <= iv["end"] + W + red_latch)
        green_s += float(((lv == 0) & ~busy).sum()) * 0.1
        quiet_s += float((~busy).sum()) * 0.1
        for a, b, mx in _episodes(grid, lv):
            related = any(iv["session"] == sess and a <= iv["end"] + W and b >= iv["start"] for iv in ivs)
            ep_rows.append({"policy": name, "mode": mode, "session": sess, "start": a, "duration_s": b - a,
                            "max_level": "red" if mx == 2 else "yellow", "scenario_related": related})
    ev = pd.DataFrame(ev_rows)
    ep = pd.DataFrame(ep_rows, columns=["policy", "mode", "session", "start", "duration_s", "max_level", "scenario_related"])
    fe = ep[~ep["scenario_related"]]
    summary = {"policy": name, "mode": mode, "events": len(ev),
               "event_detection_alarm": float(ev["detected_alarm"].mean()), "event_detection_red": float(ev["detected_red"].mean()),
               "latency_alarm_median_s": float(ev["latency_alarm_s"].median()), "latency_red_median_s": float(ev["latency_red_s"].median()),
               "false_alarm_episodes": n_false, "normal_device_hours": normal_hours,
               "false_alarm_episodes_per_device_hour": n_false / normal_hours if normal_hours else np.nan,
               "no_scenario_time_s": quiet_s, "green_share_no_scenario": green_s / quiet_s if quiet_s else np.nan,
               "display_episodes_false": int(len(fe)), "display_false_episode_median_s": float(fe["duration_s"].median()) if len(fe) else 0.0,
               "display_episodes_scenario": int(ep["scenario_related"].sum()),
               "display_scenario_episode_median_s": float(ep.loc[ep["scenario_related"], "duration_s"].median()) if ep["scenario_related"].any() else np.nan}
    return ev_rows, ep_rows, summary


def stored_alarm_green_share(store: Storage, sid: int, ivs: list[dict], t0: float, t1: float, W: float, red_latch: float) -> dict:
    """Green share in no-scenario time from the alarm states the live monitor actually stored."""
    ev = [e for e in store.events(sid) if e["source"] == "alarm" and e["phase"] == "state"]
    if not ev:
        return {}
    grid = np.arange(t0, t1, 0.1)
    times = np.array([e["time"] for e in ev])
    idx = np.searchsorted(times, grid, side="right") - 1
    states = np.array([e["severity"] for e in ev])
    st = np.where(idx >= 0, states[np.clip(idx, 0, None)], "normal")
    busy = np.zeros(len(grid), bool)
    for iv in ivs:
        busy |= (grid >= iv["start"]) & (grid <= iv["end"] + W + red_latch)
    # policy recorded by the monitor in its alarm-state events (the final "offline" event carries none);
    # sessions recorded before the hybrid policy existed have no policy field: original policy
    policies = [json.loads(e["detail"] or "{}").get("policy") for e in ev]
    policy = next((x for x in reversed(policies) if x), "original")
    return {"policy": policy, "no_scenario_time_s": float((~busy).sum() * 0.1),
            "green_s": float(((st == "normal") & ~busy).sum() * 0.1)}


def summarise_events(ev: pd.DataFrame) -> pd.DataFrame:
    g = ev.groupby(["mode", "scenario", "detector"])
    s = g.agg(n_events=("event", "size"), detected=("detected", "sum"), latency_median_s=("latency_s", "median"),
              latency_min_s=("latency_s", "min"), latency_max_s=("latency_s", "max"),
              chance_level_mean=("chance_level", "mean")).reset_index()
    s["detection_rate"] = s["detected"] / s["n_events"]
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--profile", choices=["sim", "hw"], required=True)
    ap.add_argument("--sessions", nargs="+", required=True)
    ap.add_argument("--db")
    ap.add_argument("--model", help="detectors.joblib to use instead of the profile's current model")
    ap.add_argument("--out", help="output directory (default results/testbed/<profile>)")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    bundle = resolve_model(cfg, args.model or args.profile)
    if bundle.profile != args.profile:
        raise SystemExit(f"model profile {bundle.profile!r} != {args.profile!r}")
    out = project_path(args.out) if args.out else project_path(cfg["detection"]["results_dir"]) / args.profile
    out.mkdir(parents=True, exist_ok=True)
    min_overlap = float(cfg["evaluation"]["label_overlap_min"])

    store = Storage(project_path(args.db or cfg["storage"]["db_path"]))
    wins, ivs, infos = [], [], []
    try:
        used = {i["session"] for i in bundle.training["train_sessions"] + bundle.training["calibration_sessions"]}
        for name in args.sessions:
            if name in used:
                raise SystemExit(f"{name} was used for training/calibration")
            sid = store.session_id(name)
            if not store.session(sid)["kind"].startswith(args.profile + "_"):
                raise SystemExit(f"{name} is not a {args.profile} session")
            w, iv, info = score_session(store, sid, bundle, min_overlap, float(cfg["alarm"]["red_latch_s"]))
            wins.append(w)
            ivs += iv
            infos.append(info)
    finally:
        store.close()
    win = pd.concat(wins, ignore_index=True)
    W, step = infos[0]["W"], bundle.step_s
    modes = [m for m in MODES if f"{m}_alert_{DETECTORS[0]}" in win]

    wm = pd.concat([window_metrics(win, m) for m in modes], ignore_index=True)
    fa = pd.concat([false_alarms(win, m, cfg["detection"]["incident_merge_s"], step) for m in modes], ignore_index=True)
    fpr = wm[(wm["mode"] == "replay") & (wm["scope"] == "all_scenarios")].set_index("detector")["fpr"].to_dict()
    ev = event_results(win, ivs, W, fpr)
    es = summarise_events(ev)

    a_cfg = cfg["alarm"]
    spans = {i["session"]: tuple(i["span"]) for i in infos}
    pol_ev, pol_ep, pol_sum = [], [], []
    for kind in ("original", "hybrid"):
        for mode in modes:
            trig = policy_triggers(win, a_cfg, kind, mode, step)
            e_rows, ep_rows, summ = policy_metrics(kind, mode, trig, win, ivs, spans, W, a_cfg["red_latch_s"],
                                                   a_cfg["yellow_latch_s"], step)
            pol_ev += e_rows
            pol_ep += ep_rows
            pol_sum.append(summ)
    stored = [i["stored_alarm"] | {"session": i["session"]} for i in infos if i.get("stored_alarm")]
    for sa in stored:
        pol_sum.append({"policy": sa["policy"], "mode": f"live_stored_state:{sa['session']}",
                        "no_scenario_time_s": sa["no_scenario_time_s"],
                        "green_share_no_scenario": sa["green_s"] / sa["no_scenario_time_s"] if sa["no_scenario_time_s"] else np.nan})
    if len(stored) > 1 and len({sa["policy"] for sa in stored}) == 1:     # pooled over sessions (same live policy only)
        tot = sum(sa["no_scenario_time_s"] for sa in stored)
        pol_sum.append({"policy": stored[0]["policy"], "mode": "live_stored_state:all", "no_scenario_time_s": tot,
                        "green_share_no_scenario": sum(sa["green_s"] for sa in stored) / tot if tot else np.nan})
    pol_ev, pol_ep, pol_sum = pd.DataFrame(pol_ev), pd.DataFrame(pol_ep), pd.DataFrame(pol_sum)
    pol_scen = pol_ev.groupby(["policy", "mode", "scenario"]).agg(
        n_events=("event", "size"), detected_alarm=("detected_alarm", "sum"), detected_red=("detected_red", "sum"),
        latency_alarm_median_s=("latency_alarm_s", "median"), latency_red_median_s=("latency_red_s", "median"),
        latency_alarm_max_s=("latency_alarm_s", "max"), latency_red_max_s=("latency_red_s", "max")).reset_index()
    pol_ev.to_csv(out / "policy_events.csv", index=False)
    pol_ep.to_csv(out / "alarm_episodes.csv", index=False)
    pol_sum.to_csv(out / "policy_comparison.csv", index=False)
    pol_scen.to_csv(out / "policy_by_scenario.csv", index=False)

    wm.to_csv(out / "window_metrics.csv", index=False)
    fa.to_csv(out / "false_alarms.csv", index=False)
    ev.to_csv(out / "event_detection.csv", index=False)
    es.to_csv(out / "event_summary.csv", index=False)
    keep = ["session", "device_id", "t_end", "label", "scenario", "concurrent", "message_count", "mean_payload",
            "unexpected_topic_ratio"] + [c for c in win.columns if c.startswith(("replay_", "live_alert_", "live_emitted_"))]
    win[keep].to_csv(out / "window_scores.csv.gz", index=False)
    summary = {"profile": args.profile, "model_id": bundle.model_id, "sessions": infos,
               "events_per_scenario": pd.Series([i["scenario"] for i in ivs]).value_counts().to_dict(),
               "windows_by_label": win["label"].value_counts().to_dict(),
               "label_overlap_min": min_overlap, "thresholds": bundle.thresholds}
    (out / "evaluation_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    from iotguard.testbed.figures import render_all
    render_all(win, wm, es, ev, fa, bundle, out, pol_sum=pol_sum, pol_scen=pol_scen, cfg=cfg)
    pd.set_option("display.width", 220)
    print(wm[(wm["mode"] == "replay")].round(3).to_string(index=False))
    print(es.round(2).to_string(index=False))
    print(fa.round(4).to_string(index=False))
    print(json.dumps([i["live_vs_replay"] for i in infos], indent=1, default=str))
    print(pol_sum.round(3).to_string(index=False))
    print(pol_scen.round(2).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
