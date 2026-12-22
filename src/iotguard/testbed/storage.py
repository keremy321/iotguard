"""SQLite storage for the testbed (WAL mode so the dashboard can read while the monitor writes).

Every row belongs to a recording session. A connection must be used from one thread only; the
monitor funnels all writes through a single writer thread.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from iotguard.testbed.features import FEATURE_NAMES, Msg

SCHEMA = f"""
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    kind        TEXT NOT NULL,              -- e.g. sim_train_normal, sim_val_normal, sim_eval, hw_*, live
    started     REAL NOT NULL,
    ended       REAL,
    window_s    REAL NOT NULL,
    step_s      REAL NOT NULL,
    config_json TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   INTEGER NOT NULL REFERENCES sessions(id),
    recv_time    REAL NOT NULL,             -- monitor receive time (single clock)
    topic        TEXT NOT NULL,
    kind         TEXT NOT NULL,             -- device | control | alarm | unattributed
    device_id    TEXT,
    allowed      INTEGER NOT NULL,          -- topic on the allowlist (device kind only)
    payload_size INTEGER NOT NULL,
    payload      BLOB
);
CREATE INDEX IF NOT EXISTS ix_messages_session_time ON messages(session_id, recv_time);

CREATE TABLE IF NOT EXISTS ground_truth (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    recv_time   REAL NOT NULL,
    device_id   TEXT NOT NULL,
    scenario    TEXT NOT NULL,
    event       TEXT NOT NULL CHECK (event IN ('start', 'end'))
);

CREATE TABLE IF NOT EXISTS windows (
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    device_id   TEXT NOT NULL,
    t_end       REAL NOT NULL,
    {", ".join(f"{f} REAL NOT NULL" for f in FEATURE_NAMES)},
    PRIMARY KEY (session_id, device_id, t_end)
);

CREATE TABLE IF NOT EXISTS scores (        -- live detector output, one row per window and detector (Phase 3)
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    device_id   TEXT NOT NULL,
    t_end       REAL NOT NULL,
    detector    TEXT NOT NULL,              -- rule_allowlist | baseline_zscore | isolation_forest
    status      TEXT NOT NULL,              -- scored | warmup | inactive  (only "scored" rows have a score)
    score       REAL,
    threshold   REAL,
    is_alert    INTEGER NOT NULL,
    imputed     INTEGER NOT NULL DEFAULT 0, -- a missing/non-finite feature was replaced by the training median
    emitted_at  REAL,                       -- wall-clock time the monitor produced this score (alert emission time)
    model_id    TEXT,
    PRIMARY KEY (session_id, device_id, t_end, detector)
);

CREATE TABLE IF NOT EXISTS events (        -- security events: incidents per (device, source) and alarm-state changes
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    time        REAL NOT NULL,              -- emission time (monitor wall clock)
    device_id   TEXT,
    source      TEXT NOT NULL,              -- rule_allowlist | baseline_zscore | isolation_forest | alarm
    severity    TEXT NOT NULL,              -- warning | alarm (incidents); normal | warning | alarm | offline (alarm)
    phase       TEXT NOT NULL,              -- open | close (incidents), state (alarm-state change)
    score       REAL,
    t_end       REAL,                       -- window end of the alert that opened/closed the incident
    model_id    TEXT,
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS ix_events_session_time ON events(session_id, time);

CREATE VIEW IF NOT EXISTS device_summary AS
    SELECT session_id, device_id, MIN(recv_time) AS first_seen, MAX(recv_time) AS last_seen,
           COUNT(*) AS n_messages, SUM(payload_size) AS total_bytes
    FROM messages WHERE kind IN ('device', 'unattributed')
    GROUP BY session_id, device_id;
"""


class Storage:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, timeout=30)
        self._migrate()
        self.conn.executescript(SCHEMA)

    def _migrate(self) -> None:
        """Phase 2 databases have older, still empty scores/events tables: recreate them."""
        required = {"scores": "emitted_at", "events": "phase"}
        for table, col in required.items():
            cols = [r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")]
            if cols and col not in cols:
                n = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if n:
                    raise RuntimeError(f"{self.path}: table {table} has an old schema and {n} rows; use a new database")
                self.conn.execute(f"DROP TABLE {table}")
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---------- sessions ----------
    def create_session(self, name: str, kind: str, window_s: float, step_s: float, config: dict | None = None,
                       started: float | None = None) -> int:
        cur = self.conn.execute(
            "INSERT INTO sessions(name, kind, started, window_s, step_s, config_json) VALUES (?,?,?,?,?,?)",
            (name, kind, started if started is not None else time.time(), window_s, step_s,
             json.dumps(config or {}, default=str)))
        self.conn.commit()
        return int(cur.lastrowid)

    def end_session(self, session_id: int, ended: float | None = None) -> None:
        self.conn.execute("UPDATE sessions SET ended=? WHERE id=?",
                          (ended if ended is not None else time.time(), session_id))
        self.conn.commit()

    def session_id(self, name: str) -> int:
        row = self.conn.execute("SELECT id FROM sessions WHERE name=?", (name,)).fetchone()
        if row is None:
            raise KeyError(f"no session named {name!r}")
        return int(row[0])

    def session(self, session_id: int) -> dict:
        cur = self.conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,))
        cols = [c[0] for c in cur.description]
        return dict(zip(cols, cur.fetchone()))

    # ---------- batched writes ----------
    def insert_messages(self, rows: list[tuple]) -> None:
        """rows: (session_id, recv_time, topic, kind, device_id, allowed, payload_size, payload)."""
        self.conn.executemany(
            "INSERT INTO messages(session_id, recv_time, topic, kind, device_id, allowed, payload_size, payload)"
            " VALUES (?,?,?,?,?,?,?,?)", rows)

    def insert_ground_truth(self, rows: list[tuple]) -> None:
        """rows: (session_id, recv_time, device_id, scenario, event)."""
        self.conn.executemany(
            "INSERT INTO ground_truth(session_id, recv_time, device_id, scenario, event) VALUES (?,?,?,?,?)", rows)

    def insert_windows(self, session_id: int, rows: list[dict]) -> None:
        cols = ("device_id", "t_end", *FEATURE_NAMES)
        self.conn.executemany(
            f"INSERT OR REPLACE INTO windows(session_id, {', '.join(cols)}) VALUES ({', '.join('?' * (len(cols) + 1))})",
            [(session_id, *(r[c] for c in cols)) for r in rows])

    def insert_scores(self, rows: list[tuple]) -> None:
        """rows: (session_id, device_id, t_end, detector, status, score, threshold, is_alert, imputed,
        emitted_at, model_id)."""
        self.conn.executemany(
            "INSERT OR REPLACE INTO scores(session_id, device_id, t_end, detector, status, score, threshold, is_alert,"
            " imputed, emitted_at, model_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)

    def insert_events(self, rows: list[tuple]) -> None:
        """rows: (session_id, time, device_id, source, severity, phase, score, t_end, model_id, detail)."""
        self.conn.executemany(
            "INSERT INTO events(session_id, time, device_id, source, severity, phase, score, t_end, model_id, detail)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)", rows)

    def commit(self) -> None:
        self.conn.commit()

    # ---------- reads ----------
    def feature_messages(self, session_id: int) -> tuple[dict[str, list[Msg]], dict[str, float]]:
        """Feature-eligible messages per device and each device's first-seen time."""
        cur = self.conn.execute(
            "SELECT device_id, recv_time, topic, payload_size, allowed FROM messages "
            "WHERE session_id=? AND kind IN ('device','unattributed') ORDER BY recv_time, id", (session_id,))
        msgs: dict[str, list[Msg]] = {}
        first: dict[str, float] = {}
        for device, t, topic, size, allowed in cur:
            msgs.setdefault(device, []).append(Msg(t, topic, int(size), bool(allowed)))
            first.setdefault(device, t)
        return msgs, first

    def windows(self, session_id: int) -> list[dict]:
        cur = self.conn.execute("SELECT * FROM windows WHERE session_id=? ORDER BY t_end, device_id", (session_id,))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur]

    def ground_truth(self, session_id: int) -> list[dict]:
        cur = self.conn.execute("SELECT * FROM ground_truth WHERE session_id=? ORDER BY recv_time, id",
                                (session_id,))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur]

    def _rows(self, query: str, args: tuple) -> list[dict]:
        cur = self.conn.execute(query, args)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur]

    def scores(self, session_id: int) -> list[dict]:
        return self._rows("SELECT * FROM scores WHERE session_id=? ORDER BY t_end, device_id, detector", (session_id,))

    def events(self, session_id: int) -> list[dict]:
        return self._rows("SELECT * FROM events WHERE session_id=? ORDER BY time, id", (session_id,))

    def sessions(self) -> list[dict]:
        return self._rows("SELECT * FROM sessions WHERE ?=1 ORDER BY id", (1,))

    def device_last_seen(self, session_id: int) -> dict[str, float]:
        cur = self.conn.execute("SELECT device_id, MAX(recv_time) FROM messages WHERE session_id=? AND kind='device'"
                                " GROUP BY device_id", (session_id,))
        return {d: float(t) for d, t in cur}

    def count(self, table: str, session_id: int, where: str = "") -> int:
        assert table in {"messages", "ground_truth", "windows", "scores", "events"}
        q = f"SELECT COUNT(*) FROM {table} WHERE session_id=?" + (f" AND {where}" if where else "")
        return int(self.conn.execute(q, (session_id,)).fetchone()[0])
