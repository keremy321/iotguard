"""Page 1 - Live Security Monitor (one session at a time; simulated and physical sessions are never mixed)."""

from __future__ import annotations

import os
import time
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from iotguard.dashboard.common import (DETECTOR_COLOR, DETECTOR_LABEL, DEVICE_COLORS, ENV_BADGE, INK2, STATE_COLOR,
                                       STATE_TO_DISPLAY, config_for, environment, fmt_ago, fmt_time, open_db,
                                       plot_layout, run_state)
from iotguard.testbed.alarm import AlarmPolicy
from iotguard.testbed.detectors import BASELINE, DETECTORS, IFOREST, RULE

LOCAL_TZ = datetime.now().astimezone().tzinfo
DISPLAY_TEXT = {"green": "NORMAL", "yellow": "WARNING", "red": "ALARM", "stale": "STALE / OFFLINE"}


@st.cache_resource(show_spinner=False)
def _alarm_client(config_path: str, port: int):
    """One MQTT alarm subscriber per dashboard process (alarm-panel semantics: heartbeat, stale, Last Will)."""
    from iotguard.config import load_config
    from iotguard.testbed.alarm import AlarmDisplayClient

    cfg = load_config(config_path)
    c = AlarmDisplayClient(cfg, client_id=f"iotguard-dashboard-{os.getpid()}")
    c.start()
    return c


def _badge(text: str, color: str) -> str:
    return (f"<span style='background:{color};color:#0d1117;font-weight:700;padding:4px 12px;border-radius:12px;"
            f"letter-spacing:.06em;font-size:.85rem'>{text}</span>")


def _lamp(display: str, detail: str) -> str:
    c = STATE_COLOR.get(display, STATE_COLOR["stale"])
    glow = "" if display == "stale" else f"box-shadow:0 0 28px 6px {c}88;"
    return (f"<div style='display:flex;align-items:center;gap:18px;padding:10px 4px'>"
            f"<div style='width:64px;height:64px;border-radius:50%;background:{c};{glow}border:3px solid #30363d'></div>"
            f"<div><div style='font-size:1.6rem;font-weight:800;color:{c};letter-spacing:.04em'>"
            f"{DISPLAY_TEXT.get(display, display.upper())}</div>"
            f"<div style='color:{INK2};font-size:.85rem'>{detail}</div></div></div>")


def _device_state(sc: pd.DataFrame, policy: AlarmPolicy, step: float) -> dict[str, tuple[str, str]]:
    """Per device: current hybrid level from the run of consecutive alerts ending at the latest window."""
    out = {}
    for dev, g in sc[sc["status"] == "scored"].groupby("device_id"):
        last = g["t_end"].max()
        best, why = "normal", "no current alert"
        for det in DETECTORS:
            gd = g[g["detector"] == det].sort_values("t_end", ascending=False)
            run, expect = 0, last
            for r in gd.itertuples():
                if abs(r.t_end - expect) > step / 2 or not r.is_alert:
                    break
                run, expect = run + 1, expect - step
            lv = policy.level(det, run)
            rank = {"normal": 0, "logged": 1, "warning": 2, "alarm": 3}
            cur = lv or ("logged" if run else "normal")
            if rank[cur] > rank[best]:
                best, why = cur, f"{DETECTOR_LABEL[det]}: {run} alert(s) in a row"
        out[dev] = (best, why)
    return out


def _sim_controls(cfg: dict, env: str, live: bool):
    from iotguard.testbed.sim_service import send_request
    from iotguard.testbed.simulator import SCENARIOS

    st.subheader("Simulation controls")
    if env != "sim" or not live:
        st.caption("Available only for a live simulated session started by the launcher. Physical scenarios are "
                   "started with the node02 push button.")
        return
    status = send_request({"cmd": "status"})
    if not status.get("ok"):
        st.warning(f"Simulator service: {status.get('error')}")
        return
    st.caption(f"Simulator service: {status['sent']} messages sent, run time {status['uptime_s']:.0f} s "
               f"(limit {status['max_duration_s']:.0f} s); one bounded scenario at a time on the loopback broker.")
    c1, c2, c3 = st.columns([2, 2, 1.4])
    scen = c1.selectbox("Scenario", SCENARIOS, key="sim_scenario")
    dev = c2.selectbox("Device", status["devices"], key="sim_device")
    busy = status["busy"]
    c3.write("")
    if c3.button("Start scenario", type="primary", disabled=busy, width="stretch"):
        r = send_request({"cmd": "inject", "scenario": scen, "device": dev})
        if r.get("ok"):
            st.success(f"{r['scenario']} on {r['device']} from {fmt_time(r['start'])} for {r['duration_s']:.0f} s")
        else:
            st.error(r.get("error"))
    if status.get("active"):
        a = status["active"]
        st.info(f"Running: {a['scenario']} on {a['device']} until {fmt_time(a['end'])}")
    elif busy and status.get("busy_until"):
        st.info(f"Cool-down (normal traffic only) until {fmt_time(status['busy_until'])}")
    if status.get("history"):
        h = pd.DataFrame(status["history"])
        h["start"], h["end"] = h["start"].map(fmt_time), h["end"].map(fmt_time)
        st.dataframe(h[["scenario", "device", "start", "end", "duration_s"]], hide_index=True, width="stretch")


def render():
    run = run_state()
    cfg = config_for(run)
    db = open_db(cfg)
    st.title("Live Security Monitor")
    if db is None:
        st.info("No testbed database yet. Start the demo: `.\\scripts\\demo.ps1 start` (see README).")
        return
    sessions = db.sessions()
    if sessions.empty:
        st.info("The database has no sessions yet.")
        return
    labels = {r.id: f"{r.name}  ·  {r.kind}" + ("  ·  running" if pd.isna(r.ended) else "") for r in sessions.itertuples()}
    default = 0
    if run:
        hit = sessions.index[sessions["name"] == run["session"]]
        default = int(hit[0]) if len(hit) else 0
    with st.sidebar:
        sid = st.selectbox("Session", list(labels), index=default, format_func=labels.get, key="live_session")
        horizon = st.select_slider("Chart window", options=[60, 120, 300, 600, 900], value=300,
                                   format_func=lambda s: f"{s // 60} min" if s >= 60 else f"{s} s")
    srow = sessions.set_index("id").loc[sid]
    env = environment(srow["kind"])
    live = bool(run and run["session"] == srow["name"] and pd.isna(srow["ended"]))
    text, color = ENV_BADGE[env]
    st.markdown(_badge(text, color) + "&nbsp;&nbsp;" + _badge("LIVE" if live else "RECORDED", "#2fbf71" if live else "#6e7681")
                + f"&nbsp;&nbsp;<span style='color:{INK2}'>session <b>{srow['name']}</b> ({srow['kind']}), started "
                f"{fmt_time(srow['started'])}</span>", unsafe_allow_html=True)
    if env == "other":
        st.caption("Test/legacy session: neither a simulated (sim_*) nor a physical (hw_*) recording.")
    panel(cfg, run, int(sid), live, horizon, env)
    st.divider()
    _sim_controls(cfg, env, live)


@st.fragment(run_every=2.0)
def panel(cfg: dict, run: dict | None, sid: int, live: bool, horizon: int, env: str):
    db = open_db(cfg)
    now = time.time()
    last = db.last_t_end(sid)
    ref = now if live else (last or now)            # recorded session: show its final minutes
    step = float(cfg["features"]["step_s"])
    sc = db.scores(sid, ref - horizon)
    win = db.windows(sid, ref - horizon)
    ev = db.events(sid)
    policy = AlarmPolicy(cfg["alarm"], step)

    # ---------------------------------------------------------------- alarm + headline numbers
    a, b = st.columns([1.35, 2])
    with a:
        if live:
            snap = _alarm_client(cfg["_config_path"], int(cfg["broker"]["port"])).snapshot()
            disp = snap["display"]
            if disp == "stale":
                detail = f"{snap['reason']}"
            else:
                srcs = ", ".join(DETECTOR_LABEL.get(s, s) for s in snap["sources"]) or "no active trigger"
                detail = f"{srcs}{' on ' + ', '.join(snap['devices']) if snap['devices'] else ''} · heartbeat " \
                         f"{snap['age_s']:.1f} s ago"
            st.markdown(_lamp(disp, detail), unsafe_allow_html=True)
            st.caption("Virtual alarm = MQTT subscriber with the same rules as the physical alarm panel (heartbeat, stale after "
                       f"{cfg['alarm']['stale_after_s']:.0f} s, Last Will).")
        else:
            states = ev[(ev["source"] == "alarm") & (ev["phase"] == "state")]
            final = states.iloc[0]["severity"] if len(states) else None
            st.markdown(_lamp(STATE_TO_DISPLAY.get(final, "stale"),
                              f"final stored state: {final or 'none'} (session not live)"), unsafe_allow_html=True)
    with b:
        ms = db.message_stats(sid, ref - 60)
        inc_now = ev[ev["phase"].isin(["open", "escalate"]) & (ev["time"] > ref - horizon)]
        c = st.columns(4)
        c[0].metric("Devices (last 60 s)", int((ms["device_id"] != "unattributed").sum()) if len(ms) else 0)
        c[1].metric("Messages / s (last 60 s)", f"{ms['n'].sum() / 60:.1f}" if len(ms) else "0.0")
        c[2].metric("Alerts in window", int(sc["is_alert"].sum()) if len(sc) else 0)
        c[3].metric("Topic violations (session)", db.violation_count(sid))
        model = sc["model_id"].dropna().iloc[-1] if len(sc) and sc["model_id"].notna().any() else "–"
        st.caption(f"Model {model} · alarm policy **{cfg['alarm']['policy']}** (rule → yellow; z-score / IF: "
                   f"1 alert logged, {cfg['alarm']['yellow_consecutive']} in a row → yellow, "
                   f"{cfg['alarm']['red_consecutive']} in a row → red) · {len(inc_now)} incident event(s) in window")

    # ---------------------------------------------------------------- device cards
    seen = db.last_seen(sid)
    stats10 = db.message_stats(sid, ref - 10).set_index("device_id")
    dstate = _device_state(sc, policy, step) if len(sc) else {}
    latest = sc[sc["status"] == "scored"].sort_values("t_end").groupby(["device_id", "detector"]).tail(1)
    devs = [d for d in seen["device_id"].tolist() if d != "unattributed"] + \
           (["unattributed"] if "unattributed" in seen["device_id"].tolist() else [])
    if devs:
        cols = st.columns(min(len(devs), 4))
        for i, dev in enumerate(devs):
            with cols[i % len(cols)].container(border=True):
                srow = seen.set_index("device_id").loc[dev]
                lv, why = dstate.get(dev, ("normal", "not scored yet (warm-up)"))
                st.markdown(f"**{dev}** &nbsp; <span style='color:{STATE_COLOR.get(lv, INK2)};font-weight:700'>"
                            f"{lv.upper()}</span>", unsafe_allow_html=True)
                st.caption(f"last seen {fmt_ago(srow['last_seen'], now if live else ref)} · {int(srow['total'])} msgs · {why}")
                if dev in stats10.index:
                    r10 = stats10.loc[dev]
                    st.caption(f"rate {r10['n'] / 10:.1f} msg/s · payload mean {r10['mean_size']:.0f} B, max {r10['max_size']:.0f} B")
                else:
                    st.caption("no messages in the last 10 s")
                lat = latest[latest["device_id"] == dev].set_index("detector")
                parts = []
                for det, short in ((IFOREST, "IF"), (BASELINE, "z"), (RULE, "rule")):
                    if det in lat.index:
                        r = lat.loc[det]
                        mark = "🔴" if r["is_alert"] else "·"
                        parts.append(f"{short} {r['score']:.3f}/{r['threshold']:.3f} {mark}")
                if parts:
                    st.caption(" | ".join(parts))

    # ---------------------------------------------------------------- charts
    tabs = st.tabs(["Message rate", "Payload", "Isolation Forest score", "z-score", "Topic violations"])
    devices = sorted(win["device_id"].unique()) if len(win) else []
    dcol = {d: DEVICE_COLORS[i % len(DEVICE_COLORS)] for i, d in enumerate(devices)}

    def ts(x):                                      # epoch seconds -> local wall-clock datetimes for the x-axis
        s = pd.Series(x, dtype=float).reset_index(drop=True)
        return pd.to_datetime(s, unit="s", utc=True).dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)

    with tabs[0]:
        fig = go.Figure()
        for d in devices:
            g = win[win["device_id"] == d]
            fig.add_scatter(x=ts(g["t_end"]), y=g["message_count"] / float(cfg["features"]["window_s"]), name=d,
                            mode="lines", line=dict(width=2, color=dcol[d]))
        st.plotly_chart(plot_layout(fig, ytitle="messages / s (5 s window)"), width="stretch")
    with tabs[1]:
        fig = go.Figure()
        for d in devices:
            g = win[win["device_id"] == d]
            fig.add_scatter(x=ts(g["t_end"]), y=g["mean_payload"], name=d, mode="lines", line=dict(width=2, color=dcol[d]))
        st.plotly_chart(plot_layout(fig, ytitle="mean payload (bytes)"), width="stretch")
    for tab, det in ((tabs[2], IFOREST), (tabs[3], BASELINE)):
        with tab:
            g0 = sc[(sc["detector"] == det) & (sc["status"] == "scored")]
            fig = go.Figure()
            for d in sorted(g0["device_id"].unique()):
                g = g0[g0["device_id"] == d]
                c = dcol.get(d, DEVICE_COLORS[-1])
                fig.add_scatter(x=ts(g["t_end"]), y=g["score"], name=d, mode="lines", line=dict(width=2, color=c))
                al = g[g["is_alert"] == 1]
                if len(al):
                    fig.add_scatter(x=ts(al["t_end"]), y=al["score"], name=f"{d} alert", mode="markers",
                                    marker=dict(size=9, color=c, line=dict(width=2, color="#0d1117"), symbol="diamond"),
                                    showlegend=False)
            if len(g0):
                thr = float(g0["threshold"].iloc[-1])
                fig.add_hline(y=thr, line=dict(color=DETECTOR_COLOR[det], dash="dash", width=1.5),
                              annotation_text=f"threshold {thr:.3f}", annotation_position="top left")
            ylab = "anomaly score (−score_samples)" if det == IFOREST else "max |z| over 8 features"
            st.plotly_chart(plot_layout(fig, ytitle=ylab), width="stretch")
            if det == BASELINE and len(g0):
                st.caption("Large out-of-range windows can push |z| far above the threshold; the y-axis is linear.")
    with tabs[4]:
        v = db.violations(sid)
        if v.empty:
            st.caption("No message on a non-allowlisted topic in this session.")
        else:
            v["time"] = v["recv_time"].map(fmt_time)
            st.dataframe(v[["time", "device_id", "topic", "payload_size", "kind"]], hide_index=True,
                         width="stretch", height=220)

    # ---------------------------------------------------------------- event timeline
    st.subheader("Event timeline")
    gt = db.ground_truth(sid)
    tl = ev.head(60).copy()
    rows = []
    for e in tl.itertuples():
        if e.source == "alarm":
            what = f"alarm state → {e.severity.upper()}"
        else:
            verb = {"open": "alert", "escalate": "escalated to", "close": "incident closed"}[e.phase] \
                if e.phase in ("open", "escalate", "close") else e.phase
            what = f"{verb} ({e.severity})" if e.phase != "escalate" else f"escalated → {e.severity.upper()}"
        rows.append({"time": e.time, "device": e.device_id or "–", "detector": DETECTOR_LABEL.get(e.source, e.source),
                     "event": what, "score": None if pd.isna(e.score) else round(float(e.score), 4)})
    for g in gt.itertuples():
        if g.recv_time >= (tl["time"].min() if len(tl) else 0):
            rows.append({"time": g.recv_time, "device": g.device_id, "detector": "ground truth (control topic)",
                         "event": f"scenario {g.scenario} {g.event}", "score": None})
    if rows:
        t = pd.DataFrame(rows).sort_values("time", ascending=False).head(60)
        t["time"] = t["time"].map(fmt_time)
        st.dataframe(t, hide_index=True, width="stretch", height=300)
        st.caption("Ground-truth markers come from the scenario control topic; they are shown for the operator and are "
                   "never a detector input.")
    else:
        st.caption("No events yet.")
