"""Shared helpers for the IoTGuard dashboard: read-only data access, run state, theme.

Every number shown by the dashboard is read from the SQLite database written by the monitor or from
result files under results/; nothing is hard-coded. The database is opened read-only (SQLite URI
mode=ro), so the dashboard can never modify recordings.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

import pandas as pd

from iotguard.config import load_config, project_path

# overridable for tests: IOTGUARD_RUN_STATE (launcher state file), IOTGUARD_DASHBOARD_CONFIG (testbed config)
RUN_STATE = project_path(os.environ.get("IOTGUARD_RUN_STATE", "data/run/demo.json"))
DEFAULT_CONFIG = "configs/testbed.toml"

# dark SOC palette (matches the dark figure theme of the offline/testbed figures)
INK, INK2, GRID, SURFACE, PANEL = "#e6edf3", "#9aa4ae", "#2a313a", "#0d1117", "#161b22"
DETECTOR_COLOR = {"rule_allowlist": "#338ced", "baseline_zscore": "#e76624", "isolation_forest": "#00a888"}
DETECTOR_LABEL = {"rule_allowlist": "Topic allowlist rule", "baseline_zscore": "z-score baseline",
                  "isolation_forest": "Isolation Forest", "alarm": "Alarm policy"}
DEVICE_COLORS = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#9887ef"]
STATE_COLOR = {"green": "#2fbf71", "yellow": "#f5b72e", "red": "#f0585b", "stale": "#6e7681",
               "normal": "#2fbf71", "warning": "#f5b72e", "alarm": "#f0585b", "offline": "#6e7681", "logged": "#9aa4ae"}
STATE_TO_DISPLAY = {"normal": "green", "warning": "yellow", "alarm": "red", "offline": "stale"}


def run_state() -> dict | None:
    try:
        return json.loads(RUN_STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def config_for(run: dict | None = None) -> dict:
    return load_config(os.environ.get("IOTGUARD_DASHBOARD_CONFIG") or (run or {}).get("config") or DEFAULT_CONFIG)


def environment(kind: str | None) -> str:
    """'sim' or 'hw' from the session kind prefix ('other' for test/legacy sessions)."""
    k = (kind or "").lower()
    return "sim" if k.startswith("sim") else "hw" if k.startswith("hw") else "other"


ENV_BADGE = {"sim": ("SIMULATION", "#338ced"), "hw": ("PHYSICAL HARDWARE", "#e76624"),
             "other": ("OTHER / TEST SESSION", "#6e7681")}


class ReadOnlyDB:
    """Read-only view on the testbed database (safe while the monitor is writing: WAL mode)."""

    def __init__(self, path: str | Path):
        self.path = project_path(path)
        self.conn = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True, check_same_thread=False,
                                    timeout=5)

    def df(self, query: str, args: tuple = ()) -> pd.DataFrame:
        return pd.read_sql_query(query, self.conn, params=args)

    def sessions(self) -> pd.DataFrame:
        return self.df("SELECT id, name, kind, started, ended FROM sessions ORDER BY id DESC")

    def last_t_end(self, sid: int) -> float | None:
        r = self.conn.execute("SELECT MAX(t_end) FROM windows WHERE session_id=?", (sid,)).fetchone()
        return r[0]

    def windows(self, sid: int, since: float) -> pd.DataFrame:
        return self.df("SELECT * FROM windows WHERE session_id=? AND t_end>? ORDER BY t_end", (sid, since))

    def scores(self, sid: int, since: float) -> pd.DataFrame:
        return self.df("SELECT device_id, t_end, detector, status, score, threshold, is_alert, emitted_at, model_id "
                       "FROM scores WHERE session_id=? AND t_end>? ORDER BY t_end", (sid, since))

    def events(self, sid: int, since: float = 0.0, limit: int | None = None) -> pd.DataFrame:
        q = "SELECT * FROM events WHERE session_id=? AND time>? ORDER BY time DESC, id DESC"
        return self.df(q + (f" LIMIT {int(limit)}" if limit else ""), (sid, since))

    def ground_truth(self, sid: int) -> pd.DataFrame:
        return self.df("SELECT recv_time, device_id, scenario, event FROM ground_truth WHERE session_id=? ORDER BY recv_time",
                       (sid,))

    def violations(self, sid: int, limit: int = 50) -> pd.DataFrame:
        return self.df("SELECT recv_time, device_id, kind, topic, payload_size FROM messages WHERE session_id=? "
                       "AND kind IN ('device', 'unattributed') AND allowed=0 ORDER BY recv_time DESC LIMIT ?", (sid, limit))

    def violation_count(self, sid: int) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM messages WHERE session_id=? AND kind IN ('device','unattributed') "
                                 "AND allowed=0", (sid,)).fetchone()[0]

    def message_stats(self, sid: int, since: float) -> pd.DataFrame:
        return self.df("SELECT device_id, COUNT(*) AS n, AVG(payload_size) AS mean_size, MAX(payload_size) AS max_size, "
                       "MAX(recv_time) AS last_seen FROM messages WHERE session_id=? AND kind IN ('device','unattributed') "
                       "AND recv_time>? GROUP BY device_id", (sid, since))

    def last_seen(self, sid: int) -> pd.DataFrame:
        return self.df("SELECT device_id, MAX(recv_time) AS last_seen, COUNT(*) AS total FROM messages WHERE session_id=? "
                       "AND kind IN ('device','unattributed') GROUP BY device_id", (sid,))


def open_db(cfg: dict) -> ReadOnlyDB | None:
    path = project_path(cfg["storage"]["db_path"])
    return ReadOnlyDB(path) if path.exists() else None


def fmt_time(t: float | None) -> str:
    return "–" if t is None or pd.isna(t) else time.strftime("%H:%M:%S", time.localtime(float(t)))


def fmt_ago(t: float | None, now: float) -> str:
    if t is None or pd.isna(t):
        return "never"
    d = max(0.0, now - float(t))
    return f"{d:.0f} s ago" if d < 120 else f"{d / 60:.0f} min ago" if d < 7200 else f"{d / 3600:.1f} h ago"


def plot_layout(fig, height=260, title=None, ytitle=None):
    fig.update_layout(template="plotly_dark", height=height, margin=dict(l=10, r=10, t=36 if title else 10, b=10),
                      paper_bgcolor=PANEL, plot_bgcolor=PANEL, font=dict(color=INK, size=12),
                      title=dict(text=title, font=dict(size=14)) if title else None,
                      legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom", bgcolor="rgba(0,0,0,0)"),
                      hovermode="x unified")
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, title_text=ytitle)
    return fig


def incidents(ev: pd.DataFrame) -> pd.DataFrame:
    """Pair incident open/escalate/close events per (session, device, detector) into one row per incident."""
    cols = ["session_id", "device_id", "detector", "opened", "closed", "duration_s", "severity", "max_score",
            "windows", "first_t_end", "last_t_end", "recovery", "model_id"]
    if ev.empty:
        return pd.DataFrame(columns=cols)
    inc = ev[ev["phase"].isin(["open", "escalate", "close"])].sort_values(["time", "id"])
    rows, openi = [], {}
    rank = {"logged": 0, "warning": 1, "alarm": 2}
    for e in inc.itertuples():
        key = (e.session_id, e.device_id, e.source)
        if e.phase == "open":
            openi[key] = {"session_id": e.session_id, "device_id": e.device_id, "detector": e.source, "opened": e.time,
                          "closed": None, "severity": e.severity, "max_score": e.score, "windows": 1,
                          "first_t_end": e.t_end, "last_t_end": e.t_end, "recovery": "ongoing", "model_id": e.model_id}
        elif key in openi:
            r = openi[key]
            if rank.get(e.severity, 0) > rank.get(r["severity"], 0):
                r["severity"] = e.severity
            if e.score is not None and not pd.isna(e.score):
                r["max_score"] = max(r["max_score"], e.score) if r["max_score"] is not None else e.score
            r["last_t_end"] = e.t_end
            if e.phase == "close":
                try:
                    r["windows"] = int(json.loads(e.detail or "{}").get("windows", r["windows"]))
                except ValueError:
                    pass
                r["closed"], r["recovery"] = e.time, "recovered"
                rows.append(openi.pop(key))
    rows += list(openi.values())
    df = pd.DataFrame(rows, columns=[c for c in cols if c != "duration_s"])
    # duration of the anomalous evidence: first to last alerting window (+ window length is not added)
    df["duration_s"] = (df["last_t_end"] - df["first_t_end"]).astype(float)
    return df[cols].sort_values("opened", ascending=False).reset_index(drop=True)


def alarm_episodes(ev: pd.DataFrame, session_end: float | None) -> pd.DataFrame:
    """Alarm-state changes -> episodes (state, start, end, duration, sources, devices)."""
    st = ev[(ev["source"] == "alarm") & (ev["phase"] == "state")].sort_values(["time", "id"])
    rows = []
    for i, e in enumerate(st.itertuples()):
        nxt = st.iloc[i + 1]["time"] if i + 1 < len(st) else session_end
        try:
            d = json.loads(e.detail or "{}")
        except ValueError:
            d = {}
        rows.append({"session_id": e.session_id, "state": e.severity, "start": e.time, "end": nxt,
                     "duration_s": None if nxt is None else float(nxt - e.time),
                     "sources": ", ".join(d.get("src") or []), "devices": ", ".join(d.get("dev") or []),
                     "policy": d.get("policy", "")})
    return pd.DataFrame(rows, columns=["session_id", "state", "start", "end", "duration_s", "sources", "devices", "policy"])
