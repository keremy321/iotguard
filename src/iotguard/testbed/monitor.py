"""MQTT monitoring service: subscribe, timestamp, store, and compute per-device window features.

Threads:
  * paho network thread  -> on_message: stamps receive time and appends under one lock
  * ticker thread        -> every step_s: window features for every known device (at aligned t_end)
  * writer thread        -> the only SQLite user; batches inserts and commits

Because messages are stamped and appended under the same lock, a window computed at tick t_end
(after t_end has passed) sees every message stamped <= t_end, so live windows equal an offline
replay of the stored messages (verified by tests).

With a detector bundle (`--model sim`), every window batch is also gated, scored by the three
detectors (see detectors.py), stored in `scores` (with the wall-clock emission time), grouped into
incidents in `events`, and turned into an alarm state that is published on the alarm topic
(heartbeat thread + immediate publish on change; Last Will = retained "offline"; see alarm.py).
paho reconnects automatically after a broker outage and re-subscribes in on_connect.

Usage:
    python -m iotguard.testbed.monitor --session live_demo [--kind live] [--duration 0] [--model sim]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import queue
import sys
import threading
import time
from collections import deque
from collections.abc import Callable

from iotguard.config import load_config, project_path
from iotguard.testbed.alarm import LEVEL_RANK, LOGGED, AlarmPolicy, make_payload, new_boot_id, offline_payload
from iotguard.testbed.detectors import DETECTORS, STATUS_SCORED, DetectorBundle, WindowGate
from iotguard.testbed.runctl import run_until_stopped, watch_stop_file
from iotguard.testbed.features import FEATURE_NAMES, Msg, align_down, in_window, window_features
from iotguard.testbed.storage import Storage
from iotguard.testbed.topics import FEATURE_KINDS, KIND_CONTROL, TopicSchema

_STOP = object()


def resolve_model(cfg: dict, model: str) -> DetectorBundle:
    """`model` is a profile name (sim, hw) or a path to a detectors.joblib file."""
    path = project_path(model) if model.endswith(".joblib") else project_path(cfg["detection"]["model_dir"]) / model / "detectors.joblib"
    if not path.exists():
        raise SystemExit(f"model not found: {path} (train it with iotguard.testbed.train_detectors)")
    return DetectorBundle.load(path)


class LiveDetection:
    """Scores window batches, keeps incidents and the alarm state, and emits rows for storage."""

    def __init__(self, bundle: DetectorBundle, cfg: dict, enqueue: Callable[[tuple], None],
                 publish: Callable[[bytes], None], session_id_fn: Callable[[], int]):
        a = cfg["alarm"]
        self.bundle, self.enqueue, self.publish, self._sid = bundle, enqueue, publish, session_id_fn
        self.gate = WindowGate(bundle.warmup_windows, bundle.inactive_after_windows)
        self.policy = AlarmPolicy(a, bundle.step_s)
        self.heartbeat_s = float(a["heartbeat_s"])
        self.merge_s = float(cfg["detection"]["incident_merge_s"])
        self.boot = new_boot_id()
        self.seq = 0
        self.state: str | None = None
        self._state_key: tuple | None = None
        self.triggers = {"warning": 0, "alarm": 0}
        self.incidents: dict[tuple[str, str], dict] = {}
        self.alerts = {d: 0 for d in DETECTORS}
        self.publishes = 0
        self._lock = threading.Lock()

    def on_windows(self, t_end: float, rows: list[dict]) -> None:
        statuses = [self.gate.status(r["device_id"], r["message_count"]) for r in rows]
        idx = [i for i, st in enumerate(statuses) if st == STATUS_SCORED]
        scores = self.bundle.score([rows[i] for i in idx]) if idx else None
        alerts = self.bundle.alerts(scores) if idx else None
        now = time.time()  # alert emission time
        sid, mid = self._sid(), self.bundle.model_id
        score_rows, events = [], []
        pos = {i: k for k, i in enumerate(idx)}
        with self._lock:
            for i, r in enumerate(rows):
                dev = r["device_id"]
                if i not in pos:
                    self.policy.observe(dev, t_end, False, {}, now)
                    trig = {}
                else:
                    k = pos[i]
                    trig = {}
                    for lv, src, run in self.policy.observe(dev, t_end, True, {d: bool(alerts[d][k]) for d in DETECTORS},
                                                            now):
                        self.triggers[lv] += 1
                        trig[src] = (lv, run)
                for det in DETECTORS:
                    thr = self.bundle.thresholds[det]
                    if i not in pos:
                        score_rows.append((sid, dev, t_end, det, statuses[i], None, thr, 0, 0, now, mid))
                        continue
                    k = pos[i]
                    sc, al = float(scores[det][k]), bool(alerts[det][k])
                    score_rows.append((sid, dev, t_end, det, statuses[i], sc, thr, int(al), int(scores["imputed"][k]),
                                       now, mid))
                    if al:
                        self.alerts[det] += 1
                        lv, run = trig.get(det, (LOGGED, 1))
                        inc = self.incidents.get((dev, det))
                        if inc is None:
                            self.incidents[(dev, det)] = {"opened": now, "first_t_end": t_end, "last_t_end": t_end,
                                                          "n": 1, "max": sc, "level": lv}
                            events.append((sid, now, dev, det, lv, "open", sc, t_end, mid,
                                           json.dumps({"threshold": thr, "run": run, "policy": self.policy.kind})))
                        else:
                            inc.update(last_t_end=t_end, n=inc["n"] + 1, max=max(inc["max"], sc))
                            if LEVEL_RANK[lv] > LEVEL_RANK[inc["level"]]:   # incident escalated (e.g. 3rd alert in a row -> red)
                                inc["level"] = lv
                                events.append((sid, now, dev, det, lv, "escalate", sc, t_end, mid,
                                               json.dumps({"threshold": thr, "run": run, "policy": self.policy.kind})))
            events += self._close_incidents(t_end, now, force=False)
        if score_rows:
            self.enqueue(("scores", score_rows))
        if events:
            self.enqueue(("events", events))
        self.update_alarm(now, t_end)

    def _close_incidents(self, t_end: float, now: float, force: bool) -> list[tuple]:
        out = []
        for key in list(self.incidents):
            inc = self.incidents[key]
            if force or t_end - inc["last_t_end"] > self.merge_s:
                dev, det = key
                out.append((self._sid(), now, dev, det, inc["level"], "close", inc["max"], inc["last_t_end"],
                            self.bundle.model_id, json.dumps({"windows": inc["n"], "first_t_end": inc["first_t_end"],
                                                              "opened": inc["opened"]})))
                del self.incidents[key]
        return out

    def update_alarm(self, now: float, t_end: float | None = None, heartbeat: bool = False) -> None:
        with self._lock:
            state, src, dev = self.policy.state(now)
            changed = state != self.state
            key = (state, tuple(src), tuple(dev))
            if key != self._state_key:  # stored on any change of state, sources or devices
                self._state_key = key
                self.enqueue(("events", [(self._sid(), now, None, "alarm", state, "state", None, t_end,
                                          self.bundle.model_id, json.dumps({"src": src, "dev": dev,
                                                                            "policy": self.policy.kind}))]))
            if changed:
                self.state = state
            if changed or heartbeat:
                self.seq += 1
                self.publishes += 1
                payload = make_payload(state, self.seq, self.boot, now, self.heartbeat_s, src, dev)
        if changed or heartbeat:
            self.publish(payload)

    def close(self, now: float) -> None:
        with self._lock:
            events = self._close_incidents(math.inf, now, force=True)
        if events:
            self.enqueue(("events", events))


class Monitor:
    def __init__(self, cfg: dict, session_name: str, session_kind: str, db_path: str | None = None,
                 client_id: str | None = None, detectors: DetectorBundle | None = None):
        self.cfg = cfg
        self.topics = TopicSchema.from_config(cfg)
        self.window_s = float(cfg["features"]["window_s"])
        self.step_s = float(cfg["features"]["step_s"])
        self.db_path = str(project_path(db_path or cfg["storage"]["db_path"]))
        self.session_name, self.session_kind = session_name, session_kind
        self.client_id = client_id or f"iotguard-monitor-{os.getpid()}"

        self._lock = threading.Lock()
        self._buffers: dict[str, deque[Msg]] = {}
        self._first_seen: dict[str, float] = {}
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._threads: list[threading.Thread] = []
        self.session_id: int | None = None
        self.window_listeners: list[Callable[[float, list[dict]], None]] = []
        self.stats = {"messages": 0, "control": 0, "windows": 0, "malformed_control": 0, "connects": 0,
                      "disconnects": 0}
        self._client = None
        self.detection: LiveDetection | None = None
        if detectors is not None:
            if (detectors.window_s, detectors.step_s) != (self.window_s, self.step_s):
                raise ValueError("detector bundle was trained with different window_s/step_s")
            self.detection = LiveDetection(detectors, cfg, self._q.put, self._publish_alarm, lambda: self.session_id)
            self.window_listeners.append(self.detection.on_windows)

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        import paho.mqtt.client as mqtt

        self._threads.append(threading.Thread(target=self._writer, name="writer", daemon=True))
        self._threads[-1].start()
        self._ready.wait(10)
        if self.session_id is None:
            raise RuntimeError("storage did not initialise")

        b = self.cfg["broker"]
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.client_id, protocol=mqtt.MQTTv311)
        if b.get("username"):
            c.username_pw_set(b["username"], os.environ.get(b["password_env"], ""))
        subscribed = threading.Event()
        if self.detection is not None:
            c.will_set(self.cfg["topics"]["alarm_topic"], offline_payload(self.detection.boot, "lwt"), qos=1, retain=True)
        c.reconnect_delay_set(1, 5)

        def on_connect(cl, ud, fl, rc, pr):
            if rc.is_failure:
                return
            self.stats["connects"] += 1
            cl.subscribe(self.cfg["topics"]["monitor_subscription"], qos=0)
            if self.detection is not None:  # announce the current state right away (overwrites a retained "offline")
                threading.Thread(target=self.detection.update_alarm, args=(time.time(),),
                                 kwargs={"heartbeat": True}, daemon=True).start()

        def on_disconnect(cl, ud, fl, rc, pr):
            self.stats["disconnects"] += 1

        c.on_connect, c.on_disconnect = on_connect, on_disconnect
        c.on_subscribe = lambda cl, ud, mid, rcs, pr: subscribed.set()
        c.on_message = self._on_message
        self._client = c
        c.connect(b["host"], int(b["port"]), keepalive=int(b["keepalive_s"]))
        c.loop_start()
        if not subscribed.wait(10):
            raise RuntimeError("could not subscribe to the broker")

        self._threads.append(threading.Thread(target=self._ticker, name="ticker", daemon=True))
        self._threads[-1].start()
        if self.detection is not None:
            self._threads.append(threading.Thread(target=self._heartbeat, name="heartbeat", daemon=True))
            self._threads[-1].start()

    def stop(self) -> None:
        self._stop.set()
        for t in self._threads[1:]:
            t.join(5)
        self._compute_tick(align_down(time.time(), self.step_s))  # final aligned window
        if self._client is not None:
            if self.detection is not None:  # clean shutdown: say so explicitly (the Last Will is not sent)
                now = time.time()
                self.detection.close(now)
                self._q.put(("events", [(self.session_id, now, None, "alarm", "offline", "state", None, None,
                                         self.detection.bundle.model_id, json.dumps({"reason": "shutdown"}))]))
                info = self._client.publish(self.cfg["topics"]["alarm_topic"],
                                            offline_payload(self.detection.boot, "shutdown"), qos=1, retain=True)
                try:
                    info.wait_for_publish(2)
                except (RuntimeError, ValueError):
                    pass
            self._client.disconnect()
            self._client.loop_stop()
        self._q.put(_STOP)
        self._threads[0].join(10)

    # ------------------------------------------------------------------ alarm
    def _publish_alarm(self, payload: bytes) -> None:
        if self._client is not None and self._client.is_connected():
            self._client.publish(self.cfg["topics"]["alarm_topic"], payload, qos=1, retain=True)

    def _heartbeat(self) -> None:
        hb = self.detection.heartbeat_s
        while not self._stop.wait(hb):
            self.detection.update_alarm(time.time(), heartbeat=True)

    # ------------------------------------------------------------------ MQTT
    def _on_message(self, client, userdata, msg) -> None:
        kind, device, _ = self.topics.parse(msg.topic)
        payload = bytes(msg.payload)
        with self._lock:
            t = time.time()
            allowed = self.topics.is_allowed(msg.topic)
            if kind in FEATURE_KINDS:
                self._buffers.setdefault(device, deque()).append(Msg(t, msg.topic, len(payload), allowed))
                self._first_seen.setdefault(device, t)
        self.stats["messages"] += 1
        self._q.put(("msg", (t, msg.topic, kind, device, int(allowed), len(payload), payload)))
        if kind == KIND_CONTROL:
            self.stats["control"] += 1
            try:
                body = json.loads(payload)
                if body.get("event") in ("start", "end"):
                    self._q.put(("gt", (t, device, str(body.get("scenario")), body["event"])))
                    return
            except (ValueError, AttributeError):
                pass
            self.stats["malformed_control"] += 1

    # ------------------------------------------------------------------ windows
    def _ticker(self) -> None:
        next_end = align_down(time.time(), self.step_s) + self.step_s
        while not self._stop.is_set():
            delay = next_end - time.time()
            if delay >= 0:
                # Event.wait may return slightly early (Windows timer granularity): re-check the clock, so
                # a window is computed only once the time is strictly past t_end (live == replay).
                if self._stop.wait(max(delay, 0.001)):
                    break
                continue
            self._compute_tick(round(next_end, 6))
            next_end += self.step_s

    def _compute_tick(self, t_end: float) -> None:
        rows = []
        with self._lock:
            for device in sorted(self._buffers):
                buf = self._buffers[device]
                while buf and buf[0].t <= t_end - self.window_s - 1.0:  # keep a little history
                    buf.popleft()
                if self._first_seen[device] > t_end:
                    continue
                msgs = in_window(buf, t_end, self.window_s)
                rows.append({"device_id": device, "t_end": t_end, **window_features(msgs, self.window_s)})
        if rows:
            self.stats["windows"] += len(rows)
            self._q.put(("win", rows))
            for listener in self.window_listeners:
                listener(t_end, rows)

    # ------------------------------------------------------------------ storage
    def _writer(self) -> None:
        store = Storage(self.db_path)
        self.session_id = store.create_session(
            self.session_name, self.session_kind, self.window_s, self.step_s,
            {"features": FEATURE_NAMES, "topics": self.cfg["topics"], "features_cfg": self.cfg["features"]})
        self._ready.set()
        sid = self.session_id
        last_commit = time.monotonic()
        done = False
        while not done:
            try:
                item = self._q.get(timeout=0.5)
            except queue.Empty:
                item = None
            batch = [item] if item is not None else []
            while True:
                try:
                    batch.append(self._q.get_nowait())
                except queue.Empty:
                    break
            msgs, gts, wins, scores, events = [], [], [], [], []
            for it in batch:
                if it is _STOP:
                    done = True
                elif it[0] == "msg":
                    msgs.append((sid, *it[1]))
                elif it[0] == "gt":
                    gts.append((sid, *it[1]))
                elif it[0] == "win":
                    wins.extend(it[1])
                elif it[0] == "scores":
                    scores.extend(it[1])
                elif it[0] == "events":
                    events.extend(it[1])
            if msgs:
                store.insert_messages(msgs)
            if gts:
                store.insert_ground_truth(gts)
            if wins:
                store.insert_windows(sid, wins)
            if scores:
                store.insert_scores(scores)
            if events:
                store.insert_events(events)
            if done or time.monotonic() - last_commit > 0.5:
                store.commit()
                last_commit = time.monotonic()
        store.end_session(sid)
        store.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--session", required=True, help="unique session name")
    ap.add_argument("--kind", default="live")
    ap.add_argument("--db")
    ap.add_argument("--duration", type=float, default=0, help="seconds to run (0 = until Ctrl+C)")
    ap.add_argument("--model", help="enable live detection: profile name (sim, hw) or path to detectors.joblib")
    ap.add_argument("--port", type=int, help="override broker port")
    ap.add_argument("--stop-file", help="shut down cleanly as soon as this file exists (used by the launcher)")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.port:
        cfg["broker"]["port"] = args.port
    bundle = resolve_model(cfg, args.model) if args.model else None
    mon = Monitor(cfg, args.session, args.kind, args.db, detectors=bundle)
    mon.start()
    print(f"[monitor] session {args.session!r} (id {mon.session_id}) -> {mon.db_path}"
          + (f"; detection: {bundle.profile} model {bundle.model_id}" if bundle else "; detection off"), flush=True)
    def report():
        det = mon.detection
        extra = f" alarm={det.state} alerts={det.alerts}" if det else ""
        print(f"[monitor] {mon.stats}{extra}", flush=True)

    stop = threading.Event()
    watch_stop_file(args.stop_file, stop)
    try:
        run_until_stopped(stop, args.duration, 5.0, report)
    finally:
        mon.stop()
    print(f"[monitor] stopped: {mon.stats}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
