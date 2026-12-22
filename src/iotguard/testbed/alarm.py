"""Alarm semantics: monitor-side state machine, alarm-state payload, subscriber-side display logic.

Monitor side (`AlarmPolicy` -> triggers, `AlarmStateMachine` -> latches):
    alarm   (red)    a red trigger within the last red_latch_s seconds
    warning (yellow) otherwise, a yellow trigger within the last yellow_latch_s seconds
    normal  (green)  otherwise
    Triggers come from the configured policy ("hybrid" by default; see AlarmPolicy).
The monitor publishes the state on the alarm topic every heartbeat_s and immediately on a change,
with QoS 1 and retain=True. Its MQTT Last Will is a retained {"state": "offline"}; on a clean
shutdown it publishes the same explicitly before disconnecting.

Subscriber side (`AlarmView`, the reference logic for the node03 firmware and the software display):
    * A retained message delivered on (re)subscription may be stale (it can be from a monitor that has
      since hung): it is only accepted if it says "offline". A green/yellow/red display needs a
      *live* (non-retained) message. (MQTT 3.1.1 brokers forward live messages with retain=0.)
    * Clients whose MQTT library does not expose the retain flag (PubSubClient on the ESP32) use the
      equivalent rule `retain_flag_available=False`: after every (re)connect or "offline", the first
      non-offline message only primes (boot, seq); the state is shown once a second message of the
      same boot with a higher seq arrives (a live monitor sends one within heartbeat_s).
    * Messages carry `boot` (random per monitor run) and `seq`; a message with seq <= last seq of the
      same boot is ignored (duplicates / out of order).
    * No accepted live message for stale_after_s, a broker disconnect, or state "offline"
      -> display "stale" (fail-safe; node03 blinks yellow). Green is never shown without a fresh
      heartbeat.

Software display (stand-in for node03 until the hardware exists):
    python -m iotguard.testbed.alarm [--log display.jsonl] [--no-retain-flag]
Physical alarm panel on an Arduino Uno/Nano over USB (single-ESP32 setup, firmware/uno_alarm):
    python -m iotguard.testbed.alarm --config configs/testbed.hw.toml --serial COM6
    The display computed here (same AlarmView rules) is sent as one character twice per second
    (G / Y / R / S = stale); the Uno blinks yellow by itself if frames stop for 3 s.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import uuid

from iotguard.testbed.detectors import DETECTORS, IFOREST, RULE

NORMAL, WARNING, ALARM, OFFLINE = "normal", "warning", "alarm", "offline"
DISPLAY = {NORMAL: "green", WARNING: "yellow", ALARM: "red"}
STALE = "stale"


class AlarmStateMachine:
    """Latches: red for red_latch_s after the last red trigger, yellow for yellow_latch_s after the last
    yellow trigger (red has priority). A trigger is (level, source, device, time)."""

    def __init__(self, red_latch_s: float, yellow_latch_s: float):
        self.red_latch_s, self.yellow_latch_s = float(red_latch_s), float(yellow_latch_s)
        self._last: dict[tuple[str, str, str], float] = {}  # (level, source, device) -> time of last trigger

    def record(self, level: str, source: str, device: str, t: float) -> None:
        key = (level, source, device)
        self._last[key] = max(t, self._last.get(key, t))

    def record_alert(self, source: str, device: str, t: float) -> None:
        """Original policy: an Isolation Forest alert is red, any other alert yellow."""
        self.record(ALARM if source == IFOREST else WARNING, source, device, t)

    def state(self, now: float) -> tuple[str, list[str], list[str]]:
        """(state, active sources, active devices) at time `now`."""
        red = [(s, d) for (lv, s, d), t in self._last.items() if lv == ALARM and now - t < self.red_latch_s]
        if red:
            active, state = red, ALARM
        else:
            active = [(s, d) for (lv, s, d), t in self._last.items() if lv == WARNING and now - t < self.yellow_latch_s]
            state = WARNING if active else NORMAL
        return state, sorted({s for s, _ in active}), sorted({d for _, d in active})


LOGGED = "logged"                        # incident severity: alert(s) recorded, but no alarm trigger (hybrid isolated alert)
LEVEL_RANK = {LOGGED: 0, "warning": 1, "alarm": 2}


class AlarmPolicy:
    """Maps per-window detector alerts to alarm triggers (shared by the live monitor and the replay).

    policy "hybrid" (frozen before the fresh evaluation sessions, see methodology §B.10):
        rule_allowlist alert                                    -> yellow (immediately; never red by itself)
        baseline_zscore / isolation_forest, same device:
            1 alert (isolated)                                  -> logged only, alarm stays green
            >= yellow_consecutive (2) consecutive alerts        -> yellow
            >= red_consecutive (3) consecutive alerts           -> red
    policy "original" (first Phase 3A iteration):
        isolation_forest alert -> red;  rule_allowlist / baseline_zscore alert -> yellow
    "Consecutive" = scored windows of the same device and detector with t_end exactly one step apart;
    a warm-up/inactive window or a missing window resets the run.
    """

    def __init__(self, alarm_cfg: dict, step_s: float):
        self.kind = alarm_cfg.get("policy", "hybrid")
        if self.kind not in ("hybrid", "original"):
            raise ValueError(f"unknown alarm policy {self.kind!r}")
        self.yellow_n = int(alarm_cfg.get("yellow_consecutive", 2))
        self.red_n = int(alarm_cfg.get("red_consecutive", 3))
        if not 1 <= self.yellow_n <= self.red_n:
            raise ValueError("need 1 <= yellow_consecutive <= red_consecutive")
        self.step_s = float(step_s)
        self.machine = AlarmStateMachine(alarm_cfg["red_latch_s"], alarm_cfg["yellow_latch_s"])
        self._runs: dict[tuple[str, str], tuple[int, float]] = {}

    def level(self, source: str, run: int) -> str | None:
        if run < 1:
            return None
        if self.kind == "original":
            return ALARM if source == IFOREST else WARNING
        if source == RULE:
            return WARNING
        if run >= self.red_n:
            return ALARM
        if run >= self.yellow_n:
            return WARNING
        return None

    def observe(self, device: str, t_end: float, scored: bool, alerts: dict[str, bool], now: float) -> list[tuple]:
        """Feed one window of one device. Returns triggers [(level, source, run)] and records them."""
        out = []
        for src in DETECTORS:
            key = (device, src)
            if not scored or not alerts.get(src, False):
                self._runs.pop(key, None)
                continue
            prev = self._runs.get(key)
            run = prev[0] + 1 if prev and abs(t_end - prev[1] - self.step_s) < 0.5 * self.step_s else 1
            self._runs[key] = (run, t_end)
            lv = self.level(src, run)
            if lv:
                self.machine.record(lv, src, device, now)
                out.append((lv, src, run))
        return out

    def state(self, now: float) -> tuple[str, list[str], list[str]]:
        return self.machine.state(now)


def make_payload(state: str, seq: int, boot: str, now: float, heartbeat_s: float, sources=(), devices=(),
                 reason: str = "") -> bytes:
    body = {"state": state, "seq": seq, "boot": boot, "ts": round(now, 3), "hb": heartbeat_s,
            "src": list(sources), "dev": list(devices)}
    if reason:
        body["reason"] = reason
    return json.dumps(body, separators=(",", ":")).encode()


def offline_payload(boot: str, reason: str) -> bytes:
    return json.dumps({"state": OFFLINE, "boot": boot, "reason": reason}, separators=(",", ":")).encode()


def new_boot_id() -> str:
    return uuid.uuid4().hex[:8]


class AlarmView:
    """Subscriber-side display logic (pure; the caller supplies the clock)."""

    def __init__(self, stale_after_s: float, retain_flag_available: bool = True):
        self.stale_after_s = float(stale_after_s)
        self.retain_flag_available = retain_flag_available
        self._confirmed = False
        self._probe: tuple[str, int] | None = None
        self.connected = False
        self.state: str | None = None
        self.reason = "no live message yet"
        self.last_live: float | None = None
        self.boot: str | None = None
        self.seq = -1
        self.ignored = {"retained": 0, "old_seq": 0, "malformed": 0, "unconfirmed": 0}
        self.sources: list[str] = []
        self.devices: list[str] = []

    def on_connect(self) -> None:
        self.connected = True
        self._confirmed, self._probe = False, None

    def on_disconnect(self) -> None:
        self.connected = False
        self.reason = "disconnected from broker"

    def on_message(self, payload: bytes, retained: bool, now: float) -> None:
        try:
            body = json.loads(payload)
            state = body["state"]
        except (ValueError, KeyError, TypeError):
            self.ignored["malformed"] += 1
            return
        if state == OFFLINE:
            self.state, self.last_live, self.reason = OFFLINE, None, f"monitor offline ({body.get('reason', '?')})"
            self._confirmed, self._probe = False, None
            return
        if retained:
            self.ignored["retained"] += 1
            return
        boot, seq = body.get("boot"), int(body.get("seq", -1))
        if not self.retain_flag_available and not self._confirmed:
            if self._probe is not None and self._probe[0] == boot and seq > self._probe[1]:
                self._confirmed = True
            else:
                self._probe = (boot, seq)
                self.ignored["unconfirmed"] += 1
                return
        if boot == self.boot and seq <= self.seq:
            self.ignored["old_seq"] += 1
            return
        self.boot, self.seq = boot, seq
        self.state, self.last_live, self.reason = state, now, "live"
        self.sources, self.devices = list(body.get("src") or []), list(body.get("dev") or [])

    def display(self, now: float) -> str:
        if not self.connected or self.state is None or self.state == OFFLINE or self.last_live is None:
            return STALE
        if now - self.last_live > self.stale_after_s:
            self.reason = "heartbeat timeout"
            return STALE
        return DISPLAY.get(self.state, STALE)


# ----------------------------------------------------------------------------- software display client
class AlarmDisplayClient:
    """MQTT client that feeds an AlarmView and reports display changes (software stand-in for node03)."""

    def __init__(self, cfg: dict, client_id: str | None = None, on_change=None, retain_flag_available: bool = True):
        import paho.mqtt.client as mqtt

        self.cfg = cfg
        self.view = AlarmView(cfg["alarm"]["stale_after_s"], retain_flag_available)
        self.on_change = on_change
        self.history: list[tuple[float, str, str]] = []  # (time, display, reason)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        b = cfg["broker"]
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id or f"iotguard-alarmview-{os.getpid()}",
                                  protocol=mqtt.MQTTv311)
        if b.get("username"):
            self.client.username_pw_set(b["username"], os.environ.get(b["password_env"], ""))
        self.client.reconnect_delay_set(1, 2)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self._thread = threading.Thread(target=self._tick, daemon=True)

    def _on_connect(self, cl, ud, flags, rc, props):
        cl.subscribe(self.cfg["topics"]["alarm_topic"], qos=1)
        with self._lock:
            self.view.on_connect()
        self._check()

    def _on_disconnect(self, cl, ud, flags, rc, props):
        with self._lock:
            self.view.on_disconnect()
        self._check()

    def _on_message(self, cl, ud, msg):
        with self._lock:
            self.view.on_message(bytes(msg.payload), bool(msg.retain), time.time())
        self._check()

    def _check(self):
        now = time.time()
        with self._lock:
            disp, reason = self.view.display(now), self.view.reason
            changed = not self.history or self.history[-1][1] != disp
            if changed:
                self.history.append((now, disp, reason))
        if changed and self.on_change:
            self.on_change(now, disp, reason)

    def _tick(self):
        while not self._stop.wait(0.2):
            self._check()

    def start(self):
        b = self.cfg["broker"]
        self.client.connect_async(b["host"], int(b["port"]), keepalive=int(b["keepalive_s"]))
        self.client.loop_start()
        self._thread.start()

    def stop(self):
        self._stop.set()
        self.client.disconnect()
        self.client.loop_stop()

    def current(self) -> str:
        with self._lock:
            return self.view.display(time.time())

    def snapshot(self) -> dict:
        """Display state plus context (for the dashboard's virtual alarm)."""
        now = time.time()
        with self._lock:
            v = self.view
            disp = v.display(now)
            return {"display": disp, "state": v.state, "reason": v.reason, "connected": v.connected,
                    "age_s": None if v.last_live is None else now - v.last_live, "sources": list(v.sources),
                    "devices": list(v.devices), "seq": v.seq}


# ----------------------------------------------------------------------------- Arduino Uno alarm panel (USB)
SERIAL_FRAMES = {"green": b"G\n", "yellow": b"Y\n", "red": b"R\n", STALE: b"S\n"}


def serial_frame(display: str) -> bytes:
    """One frame for firmware/uno_alarm; anything unknown is sent as stale (fail-safe)."""
    return SERIAL_FRAMES.get(display, SERIAL_FRAMES[STALE])


class SerialAlarmOutput:
    """Sends the current display to the Uno every period_s. Opening the port resets the Uno (DTR), so
    frames start settle_s later; after a write/open error the port is reopened every retry_s (cable
    pulled and plugged back). The Uno itself falls back to blinking yellow after 3 s without frames."""

    def __init__(self, port: str, current, *, baud: int = 115200, period_s: float = 0.5, settle_s: float = 2.5,
                 retry_s: float = 2.0, opener=None, log=print, clock=time.monotonic):
        self.port, self.baud, self.current = port, baud, current
        self.period_s, self.settle_s, self.retry_s = period_s, settle_s, retry_s
        self.opener = opener or self._open_serial
        self.log, self.clock = log, clock
        self._ser = None
        self._ready_at = 0.0
        self._retry_at = 0.0
        self._error_logged = False
        self.frames_sent = 0

    def _open_serial(self):
        import serial  # pyserial, optional dependency (pip install -e ".[hw]")
        return serial.Serial(self.port, self.baud, timeout=0, write_timeout=1)

    def _close(self):
        try:
            if self._ser is not None:
                self._ser.close()
        except Exception:
            pass
        self._ser = None

    def step(self) -> bool:
        """Open the port if needed and send one frame; True if a frame was written."""
        now = self.clock()
        if self._ser is None:
            if now < self._retry_at:
                return False
            try:
                self._ser = self.opener()
            except Exception as exc:
                self._retry_at = now + self.retry_s
                if not self._error_logged:
                    self.log(f"[alarm panel] cannot open {self.port}: {exc} (retrying every {self.retry_s:.0f} s)")
                    self._error_logged = True
                return False
            self._ready_at, self._error_logged = now + self.settle_s, False
            self.log(f"[alarm panel] {self.port} open; frames start in {self.settle_s:.1f} s (Uno reset)")
        if now < self._ready_at:
            return False
        try:
            self._ser.write(serial_frame(self.current()))
            self.frames_sent += 1
            return True
        except Exception as exc:
            self.log(f"[alarm panel] write to {self.port} failed: {exc}; reopening")
            self._close()
            self._retry_at = now + self.retry_s
            return False

    def run(self, stop: threading.Event) -> None:
        try:
            while not stop.wait(self.period_s):
                self.step()
        finally:
            if self._ser is not None:
                try:
                    self._ser.write(serial_frame(STALE))   # panel shows stale at once instead of after 3 s
                except Exception:
                    pass
            self._close()


def main(argv: list[str] | None = None) -> int:
    from iotguard.config import load_config

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--port", type=int, help="override broker port")
    ap.add_argument("--log", help="append display changes as JSON lines to this file")
    ap.add_argument("--no-retain-flag", action="store_true",
                    help="emulate node03 (PubSubClient): ignore the retain flag, confirm by a second heartbeat")
    ap.add_argument("--stop-file", help="exit cleanly as soon as this file exists (used by the launcher)")
    ap.add_argument("--serial", metavar="PORT", help="also drive the Arduino Uno alarm panel on this port (e.g. COM6)")
    ap.add_argument("--serial-baud", type=int, default=115200)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.port:
        cfg["broker"]["port"] = args.port

    def show(t, disp, reason):
        line = {"time": round(t, 3), "display": disp, "reason": reason}
        print(f"[alarm display] {time.strftime('%H:%M:%S', time.localtime(t))}  {disp.upper():6s}  ({reason})", flush=True)
        if args.log:
            with open(args.log, "a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")

    client = AlarmDisplayClient(cfg, on_change=show, retain_flag_available=not args.no_retain_flag)
    client.start()
    from iotguard.testbed.runctl import run_until_stopped, watch_stop_file

    stop = threading.Event()
    watch_stop_file(args.stop_file, stop)
    panel = None
    if args.serial:
        out = SerialAlarmOutput(args.serial, client.current, baud=args.serial_baud,
                                log=lambda m: print(m, flush=True))
        panel = threading.Thread(target=out.run, args=(stop,), daemon=True)
        panel.start()
    try:
        run_until_stopped(stop, 0.0, 1.0)
    finally:
        stop.set()
        if panel:
            panel.join(timeout=3)
        client.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
