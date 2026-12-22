"""Page 3 - Event History: incidents and alarm episodes of recorded sessions, searchable, filterable, exportable.

Sessions of one environment only (simulation or physical hardware) can be selected together, so
the two environments are never mixed in one table or export.
"""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from iotguard.dashboard.common import (DETECTOR_LABEL, ENV_BADGE, alarm_episodes, config_for, environment, fmt_time,
                                       incidents, open_db, run_state)


def _fmt_ts(df: pd.DataFrame, cols) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        out[c] = out[c].map(lambda v: "–" if v is None or pd.isna(v) else
                            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(v))))
    return out


def render():
    run = run_state()
    cfg = config_for(run)
    db = open_db(cfg)
    st.title("Event History")
    if db is None:
        st.info("No testbed database yet.")
        return
    sessions = db.sessions()
    sessions["env"] = sessions["kind"].map(environment)
    with st.sidebar:
        envs = [e for e in ("sim", "hw", "other") if (sessions["env"] == e).any()]
        if not envs:
            st.info("No sessions.")
            return
        env = st.radio("Environment", envs, format_func=lambda e: ENV_BADGE[e][0].title(), key="hist_env")
        cand = sessions[sessions["env"] == env]
        with_events = set(db.df("SELECT DISTINCT session_id FROM events")["session_id"])
        cand = cand[cand["id"].isin(with_events)]
        if cand.empty:
            st.info("No session with detection events in this environment.")
            return
        names = dict(zip(cand["id"], cand["name"] + "  ·  " + cand["kind"]))
        default = [int(cand["id"].iloc[0])]
        if run:
            hit = cand.index[cand["name"] == run["session"]]
            default = [int(cand.loc[hit[0], "id"])] if len(hit) else default
        sel = st.multiselect("Sessions", list(names), default=default, format_func=names.get, key=f"hist_sessions_{env}")
    if not sel:
        st.info("Select at least one session.")
        return
    ev = pd.concat([db.events(int(s)) for s in sel], ignore_index=True)
    ends = {int(s): (sessions.set_index("id").loc[int(s), "ended"]) for s in sel}
    name_of = sessions.set_index("id")["name"].to_dict()
    inc = incidents(ev)
    inc.insert(0, "session", inc["session_id"].map(name_of))
    eps = pd.concat([alarm_episodes(ev[ev["session_id"] == s], None if pd.isna(ends[int(s)]) else ends[int(s)])
                     for s in sel], ignore_index=True)
    eps.insert(0, "session", eps["session_id"].map(name_of))
    st.markdown(f"**{ENV_BADGE[env][0]}** · {len(sel)} session(s) · {len(inc)} incident(s) · "
                f"{len(eps)} alarm-state period(s)")

    tab_inc, tab_alarm, tab_gt = st.tabs(["Detector incidents", "Alarm states", "Scenario ground truth"])
    with tab_inc:
        c = st.columns([2, 2, 2, 2, 3])
        devs = c[0].multiselect("Device", sorted(inc["device_id"].dropna().unique()), key=f"hist_dev_{env}")
        dets = c[1].multiselect("Detector", sorted(inc["detector"].unique()), format_func=lambda d: DETECTOR_LABEL.get(d, d),
                                key=f"hist_det_{env}")
        sevs = c[2].multiselect("Severity", ["logged", "warning", "alarm"], key="hist_sev",
                                help="Highest level the incident reached under the alarm policy: logged = alert recorded "
                                     "without alarm trigger (hybrid: isolated alert).")
        rec = c[3].multiselect("Recovery", ["recovered", "ongoing"], key="hist_rec")
        q = c[4].text_input("Search", placeholder="text in any column", key="hist_q")
        f = inc
        if devs:
            f = f[f["device_id"].isin(devs)]
        if dets:
            f = f[f["detector"].isin(dets)]
        if sevs:
            f = f[f["severity"].isin(sevs)]
        if rec:
            f = f[f["recovery"].isin(rec)]
        if len(f):
            lo, hi = float(f["opened"].min()), float(f["opened"].max())
            if hi > lo:
                rng = st.slider("Opened between", min_value=lo, max_value=hi, value=(lo, hi), step=1.0,
                                format="", key=f"hist_range_{env}")
                st.caption(f"{fmt_time(rng[0])} – {fmt_time(rng[1])}")
                f = f[(f["opened"] >= rng[0]) & (f["opened"] <= rng[1])]
        shown = _fmt_ts(f, ["opened", "closed", "first_t_end", "last_t_end"])
        shown["detector"] = shown["detector"].map(lambda d: DETECTOR_LABEL.get(d, d))
        if q:
            mask = shown.astype(str).apply(lambda col: col.str.contains(q, case=False, regex=False)).any(axis=1)
            shown, f = shown[mask], f[mask.values]
        st.dataframe(shown.drop(columns=["session_id"]), hide_index=True, width="stretch", height=420,
                     column_config={"max_score": st.column_config.NumberColumn(format="%.4f"),
                                    "duration_s": st.column_config.NumberColumn("evidence span (s)", format="%.0f")})
        st.caption("Evidence span = first to last alerting window end of the incident (alerts of one device and detector "
                   f"closer than {cfg['detection']['incident_merge_s']:.0f} s are merged). Recovery = incident closed "
                   "after the alerts stopped.")
        st.download_button("Export incidents (CSV)", f.drop(columns=["session_id"]).to_csv(index=False).encode(),
                           file_name=f"iotguard_incidents_{env}.csv", mime="text/csv")
    with tab_alarm:
        states = st.multiselect("State", ["normal", "warning", "alarm", "offline"], key="hist_states")
        g = eps[eps["state"].isin(states)] if states else eps
        shown = _fmt_ts(g, ["start", "end"])
        st.dataframe(shown.drop(columns=["session_id"]), hide_index=True, width="stretch", height=380,
                     column_config={"duration_s": st.column_config.NumberColumn(format="%.1f")})
        if len(g):
            dur = g.dropna(subset=["duration_s"]).groupby("state")["duration_s"].agg(["count", "sum", "median"])
            st.caption("Totals over the selection (s): " + "; ".join(
                f"{s}: {int(r['count'])} period(s), {r['sum']:.0f} s total, median {r['median']:.1f} s"
                for s, r in dur.iterrows()))
        st.download_button("Export alarm states (CSV)", g.drop(columns=["session_id"]).to_csv(index=False).encode(),
                           file_name=f"iotguard_alarm_states_{env}.csv", mime="text/csv")
    with tab_gt:
        gt = pd.concat([db.ground_truth(int(s)).assign(session=name_of[int(s)]) for s in sel], ignore_index=True)
        if gt.empty:
            st.caption("No scenario markers in the selected sessions.")
        else:
            st.dataframe(_fmt_ts(gt, ["recv_time"]).rename(columns={"recv_time": "time"}), hide_index=True,
                         width="stretch", height=320)
            st.caption("Scenario start/end markers from the control topic (ground truth; never a detector input).")
