"""Integration test: real Mosquitto (loopback, private port) + simulator + monitor + SQLite.

The test starts its own broker on 127.0.0.1 with a free port, so it needs no firewall change and does
not interfere with a broker already running on 1883. Skipped if mosquitto.exe is not installed.
"""

import copy
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest

from iotguard.config import load_config
from iotguard.testbed.record import record
from iotguard.testbed.storage import Storage

MOSQUITTO = shutil.which("mosquitto") or r"C:\Program Files\mosquitto\mosquitto.exe"

pytestmark = pytest.mark.integration


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def broker(tmp_path_factory):
    if not Path(MOSQUITTO).exists():
        pytest.skip("mosquitto not installed")
    port = _free_port()
    conf = tmp_path_factory.mktemp("broker") / "mosquitto.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
    proc = subprocess.Popen([MOSQUITTO, "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.skip("mosquitto did not start")
    yield port
    proc.terminate()
    proc.wait(5)


@pytest.fixture()
def cfg(broker, tmp_path):
    c = copy.deepcopy(load_config("configs/testbed.toml"))
    c["broker"]["port"] = broker
    c["storage"]["db_path"] = str(tmp_path / "it.db")
    c["scenarios"]["high_rate"]["duration_s"] = 6.0
    return c


def test_end_to_end_inject_session(cfg):
    res = record(cfg, "it_inject", "test", "inject", duration=22.0, scenario="high_rate", device="sim02")

    # every published message was received and stored
    assert res["published"] == res["planned"]["messages"]
    assert res["stored_messages"] == res["published"]
    # ground truth recorded from the control topic, and only from there
    assert res["ground_truth_rows"] == 2
    assert res["stored_control_messages"] == 2
    assert res["stored_feature_messages"] == res["published"] - 2
    # live windows equal an offline replay of the stored raw messages
    assert res["replay_check"]["identical"], res["replay_check"]

    store = Storage(cfg["storage"]["db_path"])
    sid = store.session_id("it_inject")
    gt = store.ground_truth(sid)
    assert [(g["device_id"], g["scenario"], g["event"]) for g in gt] == [
        ("sim02", "high_rate", "start"), ("sim02", "high_rate", "end")]
    wins = store.windows(sid)
    assert {w["device_id"] for w in wins} == {"sim01", "sim02", "sim03"}  # no control/alarm pseudo-devices
    start, end = gt[0]["recv_time"], gt[1]["recv_time"]
    during = [w["message_count"] for w in wins if w["device_id"] == "sim02" and start + 5 <= w["t_end"] <= end]
    before = [w["message_count"] for w in wins if w["device_id"] == "sim02" and w["t_end"] < start - 1
              and w["t_end"] >= wins[0]["t_end"] + 5]
    assert during and before
    assert min(during) > 3 * max(before)  # the burst is visible in the window features
    store.close()
