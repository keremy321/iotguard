"""Monitor message handling without a broker: attribution, control-topic exclusion, ground truth."""

import json
from types import SimpleNamespace

from iotguard.config import load_config
from iotguard.testbed.monitor import Monitor

CFG = load_config("configs/testbed.toml")


def _msg(topic, payload):
    return SimpleNamespace(topic=topic, payload=payload if isinstance(payload, bytes) else json.dumps(payload).encode())


def _drain(q):
    items = []
    while not q.empty():
        items.append(q.get_nowait())
    return items


def test_control_and_alarm_topics_never_reach_feature_buffers(tmp_path):
    mon = Monitor(CFG, "unit", "test", str(tmp_path / "m.db"))
    mon._on_message(None, None, _msg("iotguard/dev/sim01/telemetry", {"t": 1}))
    mon._on_message(None, None, _msg("iotguard/dev/sim01/cmd/exec", {"x": 1}))
    mon._on_message(None, None, _msg("iotguard/control/sim01/scenario",
                                     {"device": "sim01", "scenario": "high_rate", "event": "start"}))
    mon._on_message(None, None, _msg("iotguard/alarm/state", {"state": "normal"}))
    mon._on_message(None, None, _msg("other/topic", b"zz"))

    assert set(mon._buffers) == {"sim01", "unattributed"}
    assert [m.allowed for m in mon._buffers["sim01"]] == [True, False]
    items = _drain(mon._q)
    kinds = [it[0] for it in items]
    assert kinds.count("msg") == 5            # every message is stored raw
    gt = [it[1] for it in items if it[0] == "gt"]
    assert len(gt) == 1 and gt[0][1:] == ("sim01", "high_rate", "start")
    assert mon.stats["control"] == 1 and mon.stats["malformed_control"] == 0


def test_malformed_control_payload_is_counted_not_crashing(tmp_path):
    mon = Monitor(CFG, "unit2", "test", str(tmp_path / "m.db"))
    mon._on_message(None, None, _msg("iotguard/control/sim01/scenario", b"not json"))
    assert mon.stats["malformed_control"] == 1
    assert not any(it[0] == "gt" for it in _drain(mon._q))
    assert mon._buffers == {}


def test_compute_tick_emits_windows_for_seen_devices(tmp_path):
    mon = Monitor(CFG, "unit3", "test", str(tmp_path / "m.db"))
    mon._on_message(None, None, _msg("iotguard/dev/sim01/telemetry", {"t": 1}))
    t = mon._buffers["sim01"][0].t
    got = []
    mon.window_listeners.append(lambda t_end, rows: got.extend(rows))
    mon._compute_tick(t + 1.0)
    mon._compute_tick(t + 100.0)   # device silent -> still a window with count 0
    assert [r["message_count"] for r in got] == [1.0, 0.0]


def test_ticker_never_computes_before_window_end(tmp_path):
    """Event.wait can return early on Windows; the ticker must still compute only after t_end."""
    import threading
    import time

    mon = Monitor(CFG, "unit4", "test", str(tmp_path / "m.db"))
    calls = []
    mon._compute_tick = lambda t_end: calls.append((time.time(), t_end))

    class EarlyWake:                       # wakes after half the requested delay
        def __init__(self):
            self.ev = threading.Event()

        def wait(self, d):
            return self.ev.wait(d / 2)

        def is_set(self):
            return self.ev.is_set()

        def set(self):
            self.ev.set()

    mon._stop = EarlyWake()
    th = threading.Thread(target=mon._ticker, daemon=True)
    th.start()
    time.sleep(2.6)
    mon._stop.set()
    th.join(2)
    assert len(calls) >= 2
    assert all(now > t_end for now, t_end in calls)
