"""Alarm display self-test: publish a scripted alarm-state sequence (no detector, no model) so the
alarm LEDs (Arduino Uno panel via the bridge, or node03) and the software display can be checked.

    python -m iotguard.testbed.alarm_selftest [--config configs/testbed.hw.toml]

Sequence (heartbeat every 1 s, same payload format as the monitor, new boot id):
  normal 8 s -> warning 8 s -> alarm 8 s -> normal 6 s -> silence 8 s (heartbeat timeout: stale)
  -> normal 6 s -> offline (retained, like a clean monitor shutdown).
Expected on the panel: green, yellow, red, green, yellow blinking, green, yellow blinking. With the
Uno bridge (`python -m iotguard.testbed.alarm --serial COMx`) the first colour appears with the first
heartbeat; node03 shows it after the second (it cannot see the retain flag). Refuses to run while an
IoTGuard monitor is running (two alarm publishers would contradict each other).
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from iotguard.config import load_config
from iotguard.testbed.alarm import make_payload, new_boot_id, offline_payload

SEQUENCE = [("normal", 8), ("warning", 8), ("alarm", 8), ("normal", 6), (None, 8), ("normal", 6)]


def main(argv: list[str] | None = None) -> int:
    import paho.mqtt.client as mqtt

    from iotguard.testbed.launcher import running_iotguard

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    args = ap.parse_args(argv)
    others = [p for p in running_iotguard() if "monitor" in p[1] or "record" in p[1] or "hw_session" in p[1]]
    if others:
        print(f"refusing: a monitor is running ({others[0][1]}); stop it first", file=sys.stderr)
        return 2
    cfg = load_config(args.config)
    b, topic = cfg["broker"], cfg["topics"]["alarm_topic"]
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="iotguard-alarm-selftest", protocol=mqtt.MQTTv311)
    if b.get("username"):
        c.username_pw_set(b["username"], os.environ.get(b["password_env"], ""))
    c.connect(b["host"], int(b["port"]), keepalive=30)
    c.loop_start()
    boot, seq = new_boot_id(), 0
    try:
        for state, dur in SEQUENCE:
            print(f"[selftest] {state or 'silence (expect stale after 6 s)'} for {dur} s", flush=True)
            end = time.time() + dur
            while time.time() < end:
                if state:
                    seq += 1
                    c.publish(topic, make_payload(state, seq, boot, time.time(), 1.0, ["selftest"], []), qos=1, retain=True)
                time.sleep(1.0)
        print("[selftest] offline (retained)", flush=True)
        c.publish(topic, offline_payload(boot, "selftest-end"), qos=1, retain=True).wait_for_publish(5)
    finally:
        c.loop_stop()
        c.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
