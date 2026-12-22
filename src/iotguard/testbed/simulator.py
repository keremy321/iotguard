"""Seeded software IoT devices: normal telemetry plus bounded anomaly scenarios.

A session is first built as a deterministic *plan* (pure function of config, seed, mode), then
replayed to the broker in real time. Scenario start/end markers are published on
iotguard/control/<device>/scenario (ground truth only; the monitor never uses them as features).

Safety: every scenario parameter is checked against [limits] in the config, and the publisher only
connects to loopback or private (RFC 1918) broker addresses.

Usage:
    python -m iotguard.testbed.simulator --mode normal --duration 600 --tag demo
    python -m iotguard.testbed.simulator --mode eval --tag sim_eval_01
    python -m iotguard.testbed.simulator --mode inject --scenario high_rate --device sim02
    python -m iotguard.testbed.simulator --mode eval --tag x --dry-run      # print the plan only
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import socket
import sys
import threading
import time
import zlib
from dataclasses import dataclass, field

import numpy as np

from iotguard.config import load_config
from iotguard.testbed.topics import TopicSchema

SCENARIOS = ("high_rate", "large_payload", "unexpected_topic", "irregular_interval")


@dataclass(order=True)
class Planned:
    t: float                                   # offset from session start (s)
    order: int                                 # tie-breaker for identical times
    client: str = field(compare=False)         # device id, or "controller" for ground-truth markers
    topic: str = field(compare=False)
    payload: bytes = field(compare=False)


@dataclass(frozen=True)
class Injection:
    scenario: str
    device: str
    start: float
    duration: float


# ----------------------------------------------------------------------------- validation
def validate_scenarios(cfg: dict) -> None:
    lim, sc = cfg["limits"], cfg["scenarios"]
    for name in SCENARIOS:
        if sc[name]["duration_s"] > lim["max_scenario_duration_s"]:
            raise ValueError(f"{name}: duration exceeds max_scenario_duration_s")
    if sc["high_rate"]["rate_hz"] > lim["max_rate_hz"]:
        raise ValueError("high_rate: rate_hz exceeds max_rate_hz")
    if sc["unexpected_topic"]["rate_hz"] + 1 / cfg["simulator"]["telemetry_interval_s"] > lim["max_rate_hz"]:
        raise ValueError("unexpected_topic: total rate exceeds max_rate_hz")
    if 1 / sc["irregular_interval"]["burst_gap_s"] > lim["max_rate_hz"]:
        raise ValueError("irregular_interval: burst rate exceeds max_rate_hz")
    lp = sc["large_payload"]
    if not 0 < lp["payload_min_bytes"] <= lp["payload_max_bytes"] <= lim["max_payload_bytes"]:
        raise ValueError("large_payload: payload sizes outside (0, max_payload_bytes]")


def check_broker_host(host: str) -> None:
    """Refuse anything that is not loopback or a private address (isolated test environment only)."""
    ip = ipaddress.ip_address(socket.gethostbyname(host))
    if not (ip.is_loopback or ip.is_private):
        raise SystemExit(f"refusing to publish to non-private broker address {ip}")


def session_seed(base_seed: int, tag: str) -> np.random.SeedSequence:
    return np.random.SeedSequence([base_seed, zlib.crc32(tag.encode())])


# ----------------------------------------------------------------------------- payloads
def _json(obj: dict) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode()


def _padded(obj: dict, target: int) -> bytes:
    base = _json({**obj, "blob": ""})
    return _json({**obj, "blob": "A" * max(0, target - len(base))})


class _Sensor:
    """Slow random walk for temperature/humidity, per device.

    Payload fields are fixed-length strings (zero-padded counters, fixed decimals), so the size of a
    normal message does not drift with uptime or sequence number (payload v2; v1 used plain numbers,
    whose growing digit count made normal payload size depend on session age)."""

    def __init__(self, rng: np.random.Generator):
        self.rng = rng
        self.temp = float(rng.uniform(21.0, 25.0))
        self.hum = float(rng.uniform(40.0, 55.0))
        self.rssi = int(rng.integers(-70, -50))

    def read(self) -> tuple[float, float, int]:
        self.temp = float(np.clip(self.temp + self.rng.normal(0, 0.03), 15, 35))
        self.hum = float(np.clip(self.hum + self.rng.normal(0, 0.1), 20, 80))
        rssi = int(np.clip(self.rssi + self.rng.integers(-2, 3), -90, -30))
        return round(self.temp, 2), round(self.hum, 1), rssi


# ----------------------------------------------------------------------------- plan building
def _times_regular(rng, start, stop, interval, jitter):
    out, t = [], start
    while t < stop:
        out.append(t)
        t += interval + rng.uniform(-jitter, jitter)
    return out


def build_plan(cfg: dict, duration: float, injections: list[Injection], seed: np.random.SeedSequence,
               start_offsets: dict[str, tuple[float | None, float | None]] | None = None) -> list[Planned]:
    """Deterministic plan of every publish in a session (offsets in seconds).

    start_offsets (service mode): per device (first telemetry offset, first status offset); a value
    of None keeps the seeded random phase. Used to continue each device's timing across segments."""
    validate_scenarios(cfg)
    sim, sc = cfg["simulator"], cfg["scenarios"]
    topics = TopicSchema.from_config(cfg)
    devices = sim["devices"]
    children = seed.spawn(len(devices) + 1)
    by_device = {d: [i for i in injections if i.device == d] for d in devices}
    for inj in injections:
        if inj.device not in devices or inj.scenario not in SCENARIOS:
            raise ValueError(f"bad injection {inj}")
        if inj.start + inj.duration > duration:
            raise ValueError(f"injection {inj} ends after the session")

    plan: list[Planned] = []
    order = 0
    for d, child in zip(devices, children):
        rng = np.random.default_rng(child)
        sensor = _Sensor(rng)
        interval, jitter = sim["telemetry_interval_s"], sim["telemetry_jitter_s"]
        tele_off, status_off = (start_offsets or {}).get(d, (None, None))
        tele_start = float(rng.uniform(0, interval))
        tele = _times_regular(rng, tele_start if tele_off is None else tele_off, duration, interval, jitter)
        # (time, suffix, kind) kind: tele | tele_large | status | unexpected
        events: list[tuple[float, str, str]] = [(t, "telemetry", "tele") for t in tele]
        status_start = float(rng.uniform(0, sim["status_interval_s"]))
        status_start = status_start if status_off is None else status_off
        events += [(t, "status", "status") for t in
                   _times_regular(rng, status_start, duration, sim["status_interval_s"], 0.5)]
        for inj in by_device[d]:
            s, e, p = inj.start, inj.start + inj.duration, sc[inj.scenario]
            if inj.scenario == "high_rate":
                events = [ev for ev in events if not (ev[2] == "tele" and s <= ev[0] < e)]
                events += [(t, "telemetry", "tele") for t in
                           _times_regular(rng, s, e, 1 / p["rate_hz"], 0.1 / p["rate_hz"])]
            elif inj.scenario == "irregular_interval":
                events = [ev for ev in events if not (ev[2] == "tele" and s <= ev[0] < e)]
                t = s
                while t < e:
                    for k in range(p["burst_size"]):
                        if t + k * p["burst_gap_s"] < e:
                            events.append((t + k * p["burst_gap_s"], "telemetry", "tele"))
                    t += p["burst_size"] * p["burst_gap_s"] + float(rng.uniform(p["pause_min_s"], p["pause_max_s"]))
            elif inj.scenario == "large_payload":
                events = [(t, suf, "tele_large" if (k == "tele" and s <= t < e) else k) for t, suf, k in events]
            elif inj.scenario == "unexpected_topic":
                events += [(t, str(rng.choice(p["suffixes"])), "unexpected") for t in
                           _times_regular(rng, s + 0.5 / p["rate_hz"], e, 1 / p["rate_hz"], 0.05)]
            plan.append(Planned(s - 1e-3, order, "controller", topics.control_topic(d),
                                _json({"device": d, "scenario": inj.scenario, "event": "start"})))
            plan.append(Planned(e, order + 1, "controller", topics.control_topic(d),
                                _json({"device": d, "scenario": inj.scenario, "event": "end"})))
            order += 2

        events.sort()
        seq, lp = 0, sc["large_payload"]
        for t, suffix, kind in events:
            if kind in ("tele", "tele_large"):
                temp, hum, rssi = sensor.read()
                body = {"d": d, "seq": f"{seq:08d}", "temp": f"{temp:05.2f}", "hum": f"{hum:04.1f}",
                        "rssi": f"{rssi:+04d}", "up": f"{int(t):08d}"}
                payload = _json(body) if kind == "tele" else _padded(
                    body, int(rng.integers(lp["payload_min_bytes"], lp["payload_max_bytes"] + 1)))
                seq += 1
            elif kind == "status":
                payload = _json({"d": d, "up": f"{int(t):08d}", "heap": f"{int(rng.integers(180_000, 220_000)):06d}",
                                 "fw": "sim-1.0"})
            else:
                payload = _json({"d": d, "op": suffix, "arg": f"{int(rng.integers(0, 1_000_000)):06d}"})
            plan.append(Planned(round(t, 6), order, d, topics.device_topic(d, suffix), payload))
            order += 1
    plan.sort()
    return plan


def eval_injections(cfg: dict, seed: np.random.SeedSequence) -> tuple[list[Injection], float]:
    """Scripted evaluation schedule: warm-up, then every scenario `repeats` times in seeded random
    order on seeded random devices, each followed by a normal-only gap."""
    ev, sc = cfg["simulator"]["eval"], cfg["scenarios"]
    rng = np.random.default_rng(seed.spawn(1)[0])
    names = [s for s in SCENARIOS for _ in range(ev["repeats_per_scenario"])]
    rng.shuffle(names)
    t, out = ev["warmup_s"], []
    for name in names:
        dur = sc[name]["duration_s"]
        out.append(Injection(name, str(rng.choice(cfg["simulator"]["devices"])), t, dur))
        t += dur + ev["gap_s"]
    return out, t


# ----------------------------------------------------------------------------- publishing
def _make_client(cfg: dict, client_id: str):
    import os

    import paho.mqtt.client as mqtt

    b = cfg["broker"]
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, protocol=mqtt.MQTTv311)
    if b.get("username"):
        c.username_pw_set(b["username"], os.environ.get(b["password_env"], ""))
    c.connect(b["host"], int(b["port"]), keepalive=int(b["keepalive_s"]))
    c.loop_start()
    return c


def publish_plan(cfg: dict, plan: list[Planned], stop: threading.Event | None = None,
                 client_prefix: str = "iotguard-sim") -> int:
    """Replay a plan to the broker in real time. Returns the number of messages published."""
    check_broker_host(cfg["broker"]["host"])
    stop = stop or threading.Event()
    clients = {name: _make_client(cfg, f"{client_prefix}-{name}") for name in sorted({p.client for p in plan})}
    sent = 0
    try:
        t0 = time.monotonic()
        for p in plan:
            delay = t0 + p.t - time.monotonic()
            if delay > 0 and stop.wait(delay):
                break
            if stop.is_set():
                break
            clients[p.client].publish(p.topic, p.payload, qos=0)
            sent += 1
        time.sleep(0.3)  # let the network threads flush
    finally:
        for c in clients.values():
            c.loop_stop()
            c.disconnect()
    return sent


def plan_summary(plan: list[Planned], injections: list[Injection], duration: float) -> dict:
    return {
        "duration_s": duration,
        "messages": len(plan),
        "messages_by_client": {c: sum(1 for p in plan if p.client == c) for c in sorted({p.client for p in plan})},
        "max_payload_bytes": max((len(p.payload) for p in plan), default=0),
        "injections": [inj.__dict__ for inj in injections],
    }


def build_session(cfg: dict, mode: str, tag: str, duration: float | None = None, scenario: str | None = None,
                  device: str | None = None) -> tuple[list[Planned], list[Injection], float]:
    seed = session_seed(cfg["seed"], tag)
    if mode == "normal":
        if not duration:
            raise ValueError("normal mode needs a duration")
        injections = []
    elif mode == "eval":
        injections, duration = eval_injections(cfg, seed)
    elif mode == "inject":
        if scenario not in SCENARIOS:
            raise ValueError(f"scenario must be one of {SCENARIOS}")
        dur = cfg["scenarios"][scenario]["duration_s"]
        lead = 10.0
        injections = [Injection(scenario, device or cfg["simulator"]["devices"][0], lead, dur)]
        duration = duration or lead + dur + 15.0
    else:
        raise ValueError(mode)
    return build_plan(cfg, float(duration), injections, seed), injections, float(duration)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--mode", choices=["normal", "eval", "inject"], required=True)
    ap.add_argument("--tag", default="adhoc", help="session tag; selects the seeded random stream")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--scenario", choices=SCENARIOS)
    ap.add_argument("--device")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    plan, injections, duration = build_session(cfg, args.mode, args.tag, args.duration, args.scenario, args.device)
    print(json.dumps(plan_summary(plan, injections, duration), indent=2))
    if args.dry_run:
        return 0
    try:
        sent = publish_plan(cfg, plan)
    except KeyboardInterrupt:
        return 130
    print(f"[simulator] published {sent} messages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
