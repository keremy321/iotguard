"""Integration test: simulator service + live monitor over real MQTT (own broker on a free loopback port).

Checks
 * continuous normal traffic; the 4 bounded scenarios started through the control channel, one at a time;
 * an overlapping request and a request with a wrong token are refused;
 * ground-truth markers are recorded, every scenario raises an alert on the targeted device, and the
   expected detector fires for unexpected_topic (topic rule);
 * telemetry timing stays regular across segment boundaries (no artificial interval anomalies);
 * stop files shut the monitor and the service down cleanly (retained "offline/shutdown" state, state file removed).
Scenario durations and the cool-down are shortened in a private config copy to keep the test fast.
"""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from iotguard.config import load_config
from iotguard.testbed.alarm import AlarmDisplayClient
from iotguard.testbed.detectors import STATUS_SCORED, fit_bundle, gate_rows
from iotguard.testbed.replay import plan_windows
from iotguard.testbed.sim_service import send_request
from iotguard.testbed.simulator import SCENARIOS, build_session
from iotguard.testbed.storage import Storage

from test_integration_alarm import MOSQUITTO, Broker, _free_port, _tree, _wait

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.integration


def _gated(cfg, rows):
    d = cfg["detection"]
    st = gate_rows(rows, d["warmup_windows"], d["inactive_after_windows"])
    return [r for r, s in zip(rows, st) if s == STATUS_SCORED]


def _stop(proc, timeout=30):
    """Wait for a clean exit after its stop file was created; kill the process tree if it does not exit."""
    if proc is None:
        return 0
    try:
        return proc.wait(timeout)
    except subprocess.TimeoutExpired:
        for p in _tree(proc):
            p.kill()
        return "killed"


def test_sim_service_end_to_end(tmp_path):
    if not Path(MOSQUITTO).exists():
        pytest.skip("mosquitto not installed")
    port = _free_port()
    broker = Broker(port, tmp_path)
    broker.start()
    ctrl_port = _free_port()
    text = (ROOT / "configs/testbed.toml").read_text(encoding="utf-8")
    text = (text.replace("port = 1883", f"port = {port}")
            .replace("control_port = 18900", f"control_port = {ctrl_port}")
            .replace("segment_s = 60.0", "segment_s = 7.0").replace("cooldown_s = 30.0", "cooldown_s = 6.0")
            .replace("duration_s = 20.0", "duration_s = 10.0").replace("duration_s = 30.0", "duration_s = 12.0")
            .replace("red_latch_s = 10.0", "red_latch_s = 3.0").replace("yellow_latch_s = 5.0", "yellow_latch_s = 2.0")
            .replace('db_path = "data/testbed/iotguard.db"', f'db_path = "{(tmp_path / "svc.db").as_posix()}"'))
    cfg_path = tmp_path / "testbed.toml"
    cfg_path.write_text(text, encoding="utf-8")
    cfg = load_config(cfg_path)
    assert cfg["service"]["segment_s"] == 7.0 and cfg["scenarios"]["high_rate"]["duration_s"] == 10.0

    train = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "it_svc_train", 600)[0]))
    cal = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "it_svc_cal", 300)[0]))
    bundle = fit_bundle(train, cal, profile="sim", window_s=5.0, step_s=1.0, det_cfg=cfg["detection"], seed=42,
                        training_meta={"train_sessions": [], "calibration_sessions": []})
    model = tmp_path / "detectors.joblib"
    bundle.save(model)

    state = tmp_path / "sim_service.json"
    stop_mon, stop_sim = tmp_path / "stop_monitor", tmp_path / "stop_sim"
    logs = {n: open(tmp_path / f"{n}.log", "w") for n in ("monitor", "service")}
    mon = subprocess.Popen([sys.executable, "-m", "iotguard.testbed.monitor", "--config", str(cfg_path), "--session",
                            "it_svc", "--kind", "test_svc", "--model", str(model), "--stop-file", str(stop_mon)],
                           cwd=ROOT, stdout=logs["monitor"], stderr=subprocess.STDOUT)
    display = AlarmDisplayClient(cfg, client_id="it-svc-display")
    display.start()
    svc = None
    try:
        assert _wait(lambda: display.current() == "green", 25), display.history
        svc = subprocess.Popen([sys.executable, "-m", "iotguard.testbed.sim_service", "--config", str(cfg_path),
                                "--state-file", str(state), "serve", "--tag", "it_svc", "--stop-file", str(stop_sim),
                                "--max-duration", "600"], cwd=ROOT, stdout=logs["service"], stderr=subprocess.STDOUT)
        assert _wait(state.exists, 20)
        assert _wait(lambda: send_request({"cmd": "status"}, state).get("sent", 0) > 30, 30)

        # wrong token is refused
        st = json.loads(state.read_text())
        with socket.create_connection(("127.0.0.1", st["port"]), timeout=5) as s:
            s.sendall(b'{"cmd":"status","token":"nope"}\n')
            assert json.loads(s.makefile().readline())["error"] == "unauthorised"
        assert st["host"] == "127.0.0.1"

        time.sleep(12)                       # normal traffic across at least one segment boundary first
        targets = dict(zip(SCENARIOS, ["sim02", "sim01", "sim03", "sim02"]))
        accepted = []
        for k, (sc, dev) in enumerate(targets.items()):
            r = send_request({"cmd": "inject", "scenario": sc, "device": dev}, state)
            assert r["ok"], r
            accepted.append(r)
            if k == 0:                       # overlapping request is refused
                r2 = send_request({"cmd": "inject", "scenario": "large_payload", "device": "sim03"}, state)
                assert not r2["ok"] and "busy" in r2["error"]
            assert _wait(lambda: not send_request({"cmd": "status"}, state)["busy"], 60)
        assert send_request({"cmd": "inject", "scenario": "bogus", "device": "sim01"}, state)["ok"] is False
        time.sleep(4)
    finally:
        stop_sim.touch()
        rc_svc = _stop(svc)
        stop_mon.touch()
        rc_mon = _stop(mon)
        stopped = _wait(lambda: display.current() != "green", 10)
        display.stop()
        broker.stop()
        for f in logs.values():
            f.close()
    assert rc_svc == 0 and rc_mon == 0, (rc_svc, rc_mon)
    assert stopped and "offline (shutdown)" in display.history[-1][2], display.history[-3:]
    assert not state.exists()                # service removed its state file

    store = Storage(tmp_path / "svc.db")
    sid = store.conn.execute("SELECT id FROM sessions WHERE name='it_svc'").fetchone()[0]
    gt = store.conn.execute("SELECT recv_time, device_id, scenario, event FROM ground_truth WHERE session_id=? ORDER BY recv_time",
                            (sid,)).fetchall()
    assert [(g[1], g[2], g[3]) for g in gt] == [x for sc, dev in targets.items() for x in
                                                ((dev, sc, "start"), (dev, sc, "end"))]
    ivs = [(gt[i][0], gt[i + 1][0], gt[i][1], gt[i][2]) for i in range(0, len(gt), 2)]
    for (s, e, dev, sc), r in zip(ivs, accepted):
        assert abs(s - r["start"]) < 1.0 and abs((e - s) - r["duration_s"]) < 1.0
        hits = store.conn.execute("SELECT DISTINCT detector FROM scores WHERE session_id=? AND device_id=? AND is_alert=1 "
                                  "AND t_end > ? AND t_end - 5 < ?", (sid, dev, s, e)).fetchall()
        assert hits, f"no alert for {sc} on {dev}"
        if sc == "unexpected_topic":
            assert ("rule_allowlist",) in hits
    # telemetry stays regular outside scenarios (segment boundaries invisible): gaps within interval +/- jitter
    rows = store.conn.execute("SELECT device_id, recv_time FROM messages WHERE session_id=? AND topic LIKE '%/telemetry' "
                              "ORDER BY device_id, recv_time", (sid,)).fetchall()
    for dev in cfg["simulator"]["devices"]:
        t = np.array([r[1] for r in rows if r[0] == dev])
        mid = (t[1:] + t[:-1]) / 2
        quiet = np.array([all(not (s - 2 <= m <= e + 2) for s, e, *_ in ivs) for m in mid])
        gaps = np.diff(t)[quiet]
        assert len(gaps) > 30 and gaps.min() > 0.75 and gaps.max() < 1.25, (dev, gaps.min(), gaps.max())
    store.close()
