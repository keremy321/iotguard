"""Integration test: live detection + alarm state over real MQTT, including failure and recovery.

Own Mosquitto broker on a free 127.0.0.1 port (no firewall change, does not touch port 1883). The monitor
runs as a separate process so that it can be suspended (hung service) and killed (crash) like a real
service; the software alarm display (node03 stand-in) observes the published alarm state.

Sequence:
 1. normal traffic -> green
 2. bounded high_rate scenario on sim02 -> red (Isolation Forest), then back to green after the latch
 3. monitor hung (process suspended) -> stale by heartbeat timeout; resumed -> live state again
 4. monitor killed -> stale; retained Last Will "offline" received
 5. monitor restarted -> green
 6. broker stopped -> stale (disconnected); broker restarted -> monitor and display reconnect -> green
 7. monitor shuts down cleanly -> explicit retained "offline (shutdown)"
Detection scores, incidents and alarm-state events are persisted in SQLite (checked at the end).
"""

import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil
import pytest

from iotguard.config import load_config
from iotguard.testbed.alarm import AlarmDisplayClient
from iotguard.testbed.detectors import STATUS_SCORED, fit_bundle, gate_rows
from iotguard.testbed.replay import plan_windows
from iotguard.testbed.simulator import Injection, build_plan, build_session, publish_plan, session_seed
from iotguard.testbed.storage import Storage

MOSQUITTO = shutil.which("mosquitto") or r"C:\Program Files\mosquitto\mosquitto.exe"
ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.integration


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Broker:
    def __init__(self, port: int, workdir: Path):
        self.port, self.conf = port, workdir / "mosquitto.conf"
        self.conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
        self.proc = None

    def start(self):
        for _ in range(20):  # the port may need a moment to be re-bindable after a restart
            self.proc = subprocess.Popen([MOSQUITTO, "-c", str(self.conf)], stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
            for _ in range(30):
                try:
                    socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                    return
                except OSError:
                    if self.proc.poll() is not None:
                        break
                    time.sleep(0.1)
            self.proc.kill()
            time.sleep(0.5)
        raise RuntimeError("broker did not start")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(5)


def _tree(proc) -> list:
    """The process and its children (on Windows the venv python.exe is a launcher with a child)."""
    p = psutil.Process(proc.pid)
    return [p, *p.children(recursive=True)]


def _wait(pred, timeout, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return False


def _gated(cfg, rows):
    d = cfg["detection"]
    st = gate_rows(rows, d["warmup_windows"], d["inactive_after_windows"])
    return [r for r, s in zip(rows, st) if s == STATUS_SCORED]


def test_alarm_pipeline_failure_and_recovery(tmp_path):
    if not Path(MOSQUITTO).exists():
        pytest.skip("mosquitto not installed")
    port = _free_port()
    broker = Broker(port, tmp_path)
    broker.start()

    # config copy: private port, own database, short latches to keep the test fast
    text = (ROOT / "configs/testbed.toml").read_text(encoding="utf-8")
    text = text.replace("port = 1883", f"port = {port}").replace("red_latch_s = 10.0", "red_latch_s = 3.0") \
               .replace("yellow_latch_s = 5.0", "yellow_latch_s = 2.0")
    text = text.replace('db_path = "data/testbed/iotguard.db"', f'db_path = "{(tmp_path / "alarm.db").as_posix()}"')
    cfg_path = tmp_path / "testbed.toml"
    cfg_path.write_text(text, encoding="utf-8")
    cfg = load_config(cfg_path)
    assert cfg["broker"]["port"] == port and cfg["alarm"]["red_latch_s"] == 3.0

    # simulator-profile model trained/calibrated on synthetic normal plans (not on this test's traffic)
    train = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "it_alarm_train", 600)[0]))
    cal = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "it_alarm_cal", 300)[0]))
    bundle = fit_bundle(train, cal, profile="sim", window_s=5.0, step_s=1.0, det_cfg=cfg["detection"], seed=42,
                        training_meta={"train_sessions": [], "calibration_sessions": []})
    model = tmp_path / "detectors.joblib"
    bundle.save(model)

    def start_monitor(session, duration=0):
        log = open(tmp_path / f"{session}.log", "w")
        return subprocess.Popen([sys.executable, "-m", "iotguard.testbed.monitor", "--config", str(cfg_path),
                                 "--session", session, "--kind", "test", "--model", str(model),
                                 "--duration", str(duration)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)

    display = AlarmDisplayClient(cfg, client_id="it-alarm-display")
    display.start()
    stop_sim = threading.Event()
    plan = build_plan(cfg, 400.0, [Injection("high_rate", "sim02", 25.0, 8.0)], session_seed(42, "it_alarm"))
    sim = threading.Thread(target=publish_plan, args=(cfg, plan, stop_sim, "it-sim"), daemon=True)
    procs = []
    try:
        m1 = start_monitor("it_alarm_1")
        procs.append(m1)
        assert _wait(lambda: display.current() == "green", 20), display.history
        t_sim = time.time()
        sim.start()

        # 2. scenario -> red on the affected traffic, then green again
        assert _wait(lambda: any(d == "red" and t >= t_sim + 25 for t, d, _ in display.history), 30), display.history
        t_red = time.time()
        assert _wait(lambda: any(d == "green" and t > t_red for t, d, _ in display.history), 30), display.history

        # 3. hung monitor -> stale by heartbeat timeout, resumed -> live again
        tree = _tree(m1)
        for p in tree:
            p.suspend()
        t_susp = time.time()
        assert _wait(lambda: display.current() == "stale", 10), display.history
        stale_after = time.time() - t_susp
        assert display.view.reason == "heartbeat timeout"
        assert stale_after <= cfg["alarm"]["stale_after_s"] + 2.5
        for p in tree:
            p.resume()
        assert _wait(lambda: display.current() in ("green", "yellow", "red"), 10), display.history

        # 4. crash -> stale; retained Last Will received
        for p in reversed(_tree(m1)):
            p.kill()
        m1.wait(5)
        assert _wait(lambda: display.current() == "stale", 8), display.history
        assert _wait(lambda: "lwt" in display.view.reason, 15), display.view.reason

        # 5. restart -> green
        m2 = start_monitor("it_alarm_2", duration=70)
        procs.append(m2)
        t_m2 = time.time()
        assert _wait(lambda: display.current() == "green", 20), display.history

        # 6. broker outage and recovery
        time.sleep(8)
        broker.stop()
        assert _wait(lambda: display.current() == "stale", 5), display.history
        time.sleep(3)
        broker.start()
        t_up = time.time()
        assert _wait(lambda: display.current() in ("green", "yellow", "red"), 20), display.history
        assert _wait(lambda: any(d == "green" and t > t_up for t, d, _ in display.history), 40), display.history

        # 7. clean shutdown -> explicit offline
        m2.wait(max(5, 70 - (time.time() - t_m2) + 15))
        assert m2.returncode == 0
        assert _wait(lambda: "shutdown" in display.view.reason, 10), display.view.reason
    finally:
        stop_sim.set()
        for pr in procs:
            if pr.poll() is None:
                for p in reversed(_tree(pr)):
                    p.kill()
        display.stop()
        broker.stop()

    store = Storage(tmp_path / "alarm.db")
    s1, s2 = store.session_id("it_alarm_1"), store.session_id("it_alarm_2")
    assert store.session(s1)["ended"] is None and store.session(s2)["ended"] is not None  # crash vs clean stop
    sc1 = store.scores(s1)
    gt = store.ground_truth(s1)
    assert [(g["device_id"], g["event"]) for g in gt] == [("sim02", "start"), ("sim02", "end")]
    start, end = gt[0]["recv_time"], gt[1]["recv_time"]
    hits = [r for r in sc1 if r["detector"] == "isolation_forest" and r["is_alert"] and r["device_id"] == "sim02"
            and start < r["t_end"] <= end + 5.0]
    assert hits, "Isolation Forest did not alert on the affected device during the scenario"
    assert all(r["emitted_at"] >= r["t_end"] for r in sc1)
    ev1 = store.events(s1)
    assert any(e["source"] == "isolation_forest" and e["phase"] == "open" and e["device_id"] == "sim02" for e in ev1)
    assert any(e["source"] == "alarm" and e["severity"] == "alarm" for e in ev1)
    ev2 = store.events(s2)
    assert ev2[-1]["source"] == "alarm" and ev2[-1]["severity"] == "offline"
    store.close()
