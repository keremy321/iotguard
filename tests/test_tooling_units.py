"""Unit tests for the demo tooling: config include, simulator service scheduling and request bounds,
launcher state handling, stop-file helper (no broker needed)."""

import threading
import time

import pytest

from iotguard.config import load_config
from iotguard.testbed import launcher
from iotguard.testbed.runctl import run_until_stopped, watch_stop_file
from iotguard.testbed.sim_service import SimService
from iotguard.testbed.simulator import build_plan, session_seed


def test_hw_config_include_overrides_only_listed_keys():
    base, hw = load_config("configs/testbed.toml"), load_config("configs/testbed.hw.toml")
    assert hw["broker"]["username"] == "iotguard" and base["broker"]["username"] == ""
    assert hw["broker"]["port"] == base["broker"]["port"] and hw["alarm"] == base["alarm"]
    assert hw["simulator"]["devices"] == ["node02"]
    assert hw["simulator"]["telemetry_interval_s"] == base["simulator"]["telemetry_interval_s"]
    assert "include" not in hw


def test_start_offsets_keep_plans_deterministic_and_continue_timing():
    cfg = load_config("configs/testbed.toml")
    seed = session_seed(42, "offsets")
    a = build_plan(cfg, 30.0, [], seed)
    b = build_plan(cfg, 30.0, [], session_seed(42, "offsets"), None)
    assert [(p.t, p.topic) for p in a] == [(p.t, p.topic) for p in b]          # unchanged without offsets
    c = build_plan(cfg, 30.0, [], session_seed(42, "offsets"), {"sim01": (0.25, 3.0)})
    tele = [p.t for p in c if p.client == "sim01" and p.topic.endswith("telemetry")]
    status = [p.t for p in c if p.client == "sim01" and p.topic.endswith("status")]
    assert tele[0] == pytest.approx(0.25) and status[0] == pytest.approx(3.0)


def test_service_next_offset():
    f = SimService._next_offset
    assert f(None, 1.0, 10.0) is None                      # never published: seeded random phase
    assert f(9.6, 1.0, 10.0) == pytest.approx(0.6)          # continue the 1 s grid across the cut
    assert f(8.5, 1.0, 10.0) == 0.0                          # overdue -> immediately, never negative
    assert f(9.99, 30.0, 10.0) == pytest.approx(29.99)


def test_service_request_validation_without_publishing():
    cfg = load_config("configs/testbed.toml")
    svc = SimService(cfg, "unit")                            # not started: no MQTT connection
    assert "unknown scenario" in svc.request("rm -rf", "sim01")["error"]
    assert "unknown device" in svc.request("high_rate", "node99")["error"]
    svc.busy_until = time.time() + 30
    assert "busy" in svc.request("high_rate", "sim01")["error"]
    svc.busy_until = 0
    svc.history = [{}] * svc.svc["max_scenarios"]
    assert "limit" in svc.request("high_rate", "sim01")["error"]
    svc.history = []
    svc.stop()
    assert "stopping" in svc.request("high_rate", "sim01")["error"]
    st = svc.status()
    assert st["ok"] and not st["running"] and st["max_duration_s"] <= 7200


def test_service_rejects_public_broker():
    cfg = load_config("configs/testbed.toml")
    cfg["broker"]["host"] = "8.8.8.8"
    with pytest.raises(SystemExit):
        SimService(cfg, "unit")


def test_stop_file_and_run_until_stopped(tmp_path):
    stop = threading.Event()
    f = tmp_path / "stop"
    watch_stop_file(f, stop, poll_s=0.05)
    t0 = time.monotonic()
    threading.Timer(0.3, f.touch).start()
    run_until_stopped(stop, duration_s=10, tick_s=0.1)
    assert stop.is_set() and time.monotonic() - t0 < 3
    t0 = time.monotonic()
    run_until_stopped(threading.Event(), duration_s=0.3, tick_s=0.1)       # duration bound
    assert 0.25 < time.monotonic() - t0 < 2


def test_launcher_state_and_alive_check(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "STATE", tmp_path / "demo.json")
    monkeypatch.setattr(launcher, "RUN_DIR", tmp_path)
    assert launcher.read_state() is None
    assert launcher.stop() == 0                                             # nothing to stop
    import os

    import psutil
    me = {"pid": os.getpid(), "created": psutil.Process().create_time()}
    assert launcher._alive(me)
    assert not launcher._alive({**me, "created": me["created"] - 100})     # pid reuse is not mistaken for ours
    assert not launcher._alive({"pid": 2 ** 22 + 12345, "created": 0})
    assert launcher.status() == 1


def test_stored_alarm_policy_label_ignores_final_offline_event(tmp_path):
    import json as _json

    from iotguard.testbed.evaluate import stored_alarm_green_share
    from iotguard.testbed.storage import Storage

    st = Storage(tmp_path / "x.db")
    sid = st.create_session("s", "sim_eval", 5.0, 1.0, started=100.0)
    hyb = _json.dumps({"src": [], "dev": [], "policy": "hybrid"})
    st.insert_events([(sid, 100.0, None, "alarm", "normal", "state", None, None, "m", hyb),
                      (sid, 150.0, None, "alarm", "alarm", "state", None, None, "m", hyb),
                      (sid, 160.0, None, "alarm", "normal", "state", None, None, "m", hyb),
                      (sid, 200.0, None, "alarm", "offline", "state", None, None, "m", None)])
    st.commit()
    r = stored_alarm_green_share(st, sid, [], 100.0, 200.0, 5.0, 10.0)
    assert r["policy"] == "hybrid"
    assert r["no_scenario_time_s"] == pytest.approx(100.0, abs=0.2)
    assert r["green_s"] == pytest.approx(90.0, abs=0.2)
    st.close()


# ----------------------------------------------------------------------------- Uno alarm panel (USB serial)
class _FakeSerial:
    def __init__(self, fail_after=None):
        self.written, self.closed, self.fail_after = [], False, fail_after

    def write(self, data):
        if self.fail_after is not None and len(self.written) >= self.fail_after:
            raise OSError("device disconnected")
        self.written.append(data)

    def close(self):
        self.closed = True


def test_serial_frames_are_fail_safe():
    from iotguard.testbed.alarm import STALE, serial_frame
    assert [serial_frame(d) for d in ("green", "yellow", "red", STALE)] == [b"G\n", b"Y\n", b"R\n", b"S\n"]
    assert serial_frame("offline") == b"S\n" and serial_frame("") == b"S\n"


def test_serial_output_waits_for_reset_reopens_and_ends_stale():
    from iotguard.testbed.alarm import SerialAlarmOutput
    t = [0.0]
    ports = [_FakeSerial(fail_after=2), _FakeSerial()]
    opened, logs, display = [], [], ["green"]

    def opener():
        if not ports:
            raise OSError("no port")
        opened.append(ports.pop(0))
        return opened[-1]

    out = SerialAlarmOutput("COM9", lambda: display[0], settle_s=2.5, retry_s=2.0, opener=opener,
                            log=logs.append, clock=lambda: t[0])
    assert not out.step() and len(opened) == 1              # opened; Uno resets -> no frame yet
    t[0] = 2.0
    assert not out.step()
    t[0] = 2.6
    assert out.step()
    display[0] = "red"
    t[0] = 3.1
    assert out.step() and opened[0].written == [b"G\n", b"R\n"]
    t[0] = 3.6
    assert not out.step() and opened[0].closed               # write error -> port closed
    t[0] = 4.0
    assert not out.step() and len(opened) == 1              # waits retry_s before reopening
    t[0] = 5.7
    assert not out.step() and len(opened) == 2              # reopened, settling again
    t[0] = 8.3
    assert out.step() and opened[1].written == [b"R\n"]
    assert any("write to COM9 failed" in m for m in logs)


def test_serial_output_logs_open_failure_once_and_sends_stale_on_stop():
    from iotguard.testbed.alarm import SerialAlarmOutput
    logs = []
    out = SerialAlarmOutput("COM9", lambda: "green", opener=lambda: (_ for _ in ()).throw(OSError("busy")),
                            retry_s=0.0, log=logs.append)
    for _ in range(3):
        assert not out.step()
    assert len(logs) == 1 and "cannot open COM9" in logs[0]

    port = _FakeSerial()
    out = SerialAlarmOutput("COM9", lambda: "green", opener=lambda: port, period_s=0.01, settle_s=0.0,
                            log=lambda m: None)
    stop = threading.Event()
    th = threading.Thread(target=out.run, args=(stop,))
    th.start()
    time.sleep(0.2)
    stop.set()
    th.join(2)
    assert port.written[0] == b"G\n" and port.written[-1] == b"S\n" and port.closed


def test_launcher_alarm_port_needs_display(capsys):
    assert launcher.start("sim", None, display=False, alarm_port="COM9") == 2
    assert "needs the alarm display" in capsys.readouterr().err
