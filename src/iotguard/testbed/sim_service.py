"""Simulator *service*: continuous normal traffic from the simulated devices, plus bounded anomaly
scenarios started on request (dashboard buttons, launcher, CLI).

Traffic is produced in seeded segments built by `simulator.build_plan`; each segment continues every
device's telemetry/status timing from the previous one, so segment boundaries do not show up as
interval anomalies. A scenario request cuts the current normal segment and starts a segment that
contains exactly one scenario (lead time, scenario, cool-down). Safety bounds:

* only one scenario at a time; a new one is accepted only after the previous one has ended and the
  normal-only cool-down has passed (no overlapping scenarios);
* every scenario uses the bounded parameters validated against [limits] (rate, payload, duration);
* the run itself is bounded ([service] max_duration_s, max_scenarios) and publishes only to a
  loopback / private broker (`check_broker_host`);
* the control channel listens on 127.0.0.1 only and requires the random token written to the
  state file (readable only by local users of this account's data folder).

Scenario start/end markers go to iotguard/control/<device>/scenario exactly as in recorded sessions
(ground truth for the event history; never a model feature).

Usage:
    python -m iotguard.testbed.sim_service serve --tag demo_sim [--stop-file data/run/stop_sim]
    python -m iotguard.testbed.sim_service status
    python -m iotguard.testbed.sim_service inject --scenario high_rate --device sim02
    python -m iotguard.testbed.sim_service stop
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import socketserver
import sys
import threading
import time
from pathlib import Path

from iotguard.config import load_config, project_path
from iotguard.testbed.runctl import watch_stop_file
from iotguard.testbed.simulator import (SCENARIOS, Injection, _json, _make_client, build_plan, check_broker_host,
                                        session_seed, validate_scenarios)
from iotguard.testbed.topics import TopicSchema

DEFAULT_STATE = "data/run/sim_service.json"
SERVICE_DEFAULTS = {"control_port": 18900, "segment_s": 60.0, "lead_s": 2.0, "cooldown_s": 30.0,
                    "max_duration_s": 7200.0, "max_scenarios": 60}


def service_cfg(cfg: dict) -> dict:
    return {**SERVICE_DEFAULTS, **cfg.get("service", {})}


class SimService:
    def __init__(self, cfg: dict, tag: str, *, max_duration_s: float | None = None, client_prefix="iotguard-simsvc"):
        validate_scenarios(cfg)
        check_broker_host(cfg["broker"]["host"])
        self.cfg, self.tag, self.client_prefix = cfg, tag, client_prefix
        self.svc = service_cfg(cfg)
        if max_duration_s:
            self.svc["max_duration_s"] = min(float(max_duration_s), float(self.svc["max_duration_s"]))
        self.devices = list(cfg["simulator"]["devices"])
        self.topics = TopicSchema.from_config(cfg)
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.lock = threading.Lock()
        self.pending: tuple[str, str, threading.Event, dict] | None = None
        self.active: dict | None = None            # scenario currently scheduled or running
        self.busy_until = 0.0                      # wall time before which no new scenario is accepted
        self.history: list[dict] = []
        self.sent = 0
        self.started_at = time.time()
        self.segment = 0
        self.thread: threading.Thread | None = None
        self.error: str | None = None

    # ---------------------------------------------------------------- requests (any thread)
    def status(self) -> dict:
        with self.lock:
            now = time.time()
            return {"ok": True, "tag": self.tag, "running": self.thread is not None and self.thread.is_alive(),
                    "uptime_s": round(now - self.started_at, 1), "sent": self.sent, "segment": self.segment,
                    "devices": self.devices, "scenarios": list(SCENARIOS),
                    "active": self.active, "busy": bool(self.pending) or now < self.busy_until,
                    "busy_until": self.busy_until if now < self.busy_until else None,
                    "history": self.history[-20:], "max_duration_s": self.svc["max_duration_s"],
                    "max_scenarios": self.svc["max_scenarios"], "error": self.error}

    def request(self, scenario: str, device: str, timeout: float = 5.0) -> dict:
        if scenario not in SCENARIOS:
            return {"ok": False, "error": f"unknown scenario (allowed: {', '.join(SCENARIOS)})"}
        if device not in self.devices:
            return {"ok": False, "error": f"unknown device (allowed: {', '.join(self.devices)})"}
        done, reply = threading.Event(), {}
        with self.lock:
            now = time.time()
            if self.stop_event.is_set():
                return {"ok": False, "error": "service is stopping"}
            if self.pending or now < self.busy_until:
                return {"ok": False, "error": "busy: a scenario is running or cooling down",
                        "busy_until": self.busy_until}
            if len(self.history) >= self.svc["max_scenarios"]:
                return {"ok": False, "error": "scenario limit for this run reached"}
            self.pending = (scenario, device, done, reply)
        self.wake.set()
        if not done.wait(timeout):
            return {"ok": False, "error": "publisher did not schedule the scenario in time"}
        return reply

    def stop(self) -> None:
        self.stop_event.set()
        self.wake.set()

    # ---------------------------------------------------------------- publisher (one thread)
    def start(self) -> None:
        self.thread = threading.Thread(target=self._run_safe, name="sim-service", daemon=True)
        self.thread.start()

    def _run_safe(self) -> None:
        try:
            self._run()
        except Exception as exc:                 # keep the reason visible in status / logs
            self.error = f"{type(exc).__name__}: {exc}"
            print(f"[sim service] stopped on error: {self.error}", flush=True)
            self.stop_event.set()

    @staticmethod
    def _next_offset(last: float | None, interval: float, cut: float) -> float | None:
        return None if last is None else min(interval, max(0.0, last + interval - cut))

    def _run(self) -> None:
        sim = self.cfg["simulator"]
        clients = {name: _make_client(self.cfg, f"{self.client_prefix}-{name}") for name in [*self.devices, "controller"]}
        last_tele: dict[str, float | None] = {d: None for d in self.devices}
        last_status: dict[str, float | None] = {d: None for d in self.devices}
        t0 = time.monotonic()
        wall0 = time.time() - 0.0
        seg_start = 0.0
        open_gt: dict | None = None
        try:
            while not self.stop_event.is_set():
                left = self.svc["max_duration_s"] - seg_start
                if left <= 0.5:
                    print("[sim service] max_duration_s reached", flush=True)
                    break
                with self.lock:
                    req, self.pending = self.pending, None
                injections, seg_len = [], min(self.svc["segment_s"], left)
                if req:
                    scenario, device, done, reply = req
                    dur = float(self.cfg["scenarios"][scenario]["duration_s"])
                    need = self.svc["lead_s"] + dur + self.svc["cooldown_s"]
                    if need > left:
                        reply.update({"ok": False, "error": "not enough run time left for this scenario"})
                        done.set()
                    else:
                        injections, seg_len = [Injection(scenario, device, self.svc["lead_s"], dur)], need
                offsets = {d: (self._next_offset(last_tele[d], sim["telemetry_interval_s"], seg_start),
                               self._next_offset(last_status[d], sim["status_interval_s"], seg_start))
                           for d in self.devices}
                plan = build_plan(self.cfg, seg_len, injections, session_seed(self.cfg["seed"], f"{self.tag}#{self.segment}"),
                                  offsets)
                self.segment += 1
                if injections:
                    inj = injections[0]
                    start_w = wall0 + seg_start + inj.start
                    info = {"scenario": inj.scenario, "device": inj.device, "start": round(start_w, 3),
                            "end": round(start_w + inj.duration, 3), "duration_s": inj.duration}
                    with self.lock:
                        self.active = info
                        self.busy_until = info["end"] + self.svc["cooldown_s"]
                        self.history.append(info)
                    reply.update({"ok": True, **info, "cooldown_until": self.busy_until})
                    done.set()
                    print(f"[sim service] scenario {inj.scenario} on {inj.device} "
                          f"{time.strftime('%H:%M:%S', time.localtime(start_w))} for {inj.duration:.0f} s", flush=True)
                cut = None
                for p in plan:
                    while True:
                        delay = t0 + seg_start + p.t - time.monotonic()
                        if self.stop_event.is_set():
                            break
                        if not injections and self.pending is not None:
                            cut = time.monotonic() - t0          # new scenario request: end this normal segment now
                            break
                        if delay <= 0:
                            break
                        self.wake.wait(min(delay, 0.5))
                        self.wake.clear()
                    if self.stop_event.is_set() or cut is not None:
                        break
                    clients[p.client].publish(p.topic, p.payload, qos=0)
                    with self.lock:
                        self.sent += 1
                    t_abs = seg_start + p.t
                    if p.client == "controller":
                        open_gt = json.loads(p.payload) if b'"start"' in p.payload else None
                    else:
                        suffix = p.topic.rsplit("/", 1)[-1]
                        if suffix == "telemetry":
                            last_tele[p.client] = t_abs
                        elif suffix == "status":
                            last_status[p.client] = t_abs
                if injections:
                    with self.lock:
                        self.active = None
                if self.stop_event.is_set():
                    break
                seg_start = cut if cut is not None else seg_start + seg_len
                if cut is None:          # wait for the segment end exactly (plan may end earlier)
                    end_delay = t0 + seg_start - time.monotonic()
                    if end_delay > 0:
                        self.stop_event.wait(end_delay)
        finally:
            if open_gt:                  # stopped inside a scenario: close its ground-truth interval now
                d = open_gt["device"]
                clients["controller"].publish(self.topics.control_topic(d), _json(
                    {"device": d, "scenario": open_gt["scenario"], "event": "end", "truncated": True}), qos=1)
            with self.lock:
                self.active = None
            time.sleep(0.3)
            for c in clients.values():
                c.loop_stop()
                c.disconnect()
            self.stop_event.set()


# ----------------------------------------------------------------------------- control channel
class _Handler(socketserver.StreamRequestHandler):
    timeout = 10

    def handle(self):
        svc: SimService = self.server.svc        # type: ignore[attr-defined]
        try:
            line = self.rfile.readline(4096)
            req = json.loads(line.decode("utf-8"))
            if not isinstance(req, dict) or not secrets.compare_digest(str(req.get("token", "")), self.server.token):
                reply = {"ok": False, "error": "unauthorised"}
            elif req.get("cmd") == "status":
                reply = svc.status()
            elif req.get("cmd") == "inject":
                reply = svc.request(str(req.get("scenario")), str(req.get("device")))
            elif req.get("cmd") == "stop":
                svc.stop()
                reply = {"ok": True, "stopping": True}
            else:
                reply = {"ok": False, "error": "unknown command"}
        except (ValueError, UnicodeDecodeError):
            reply = {"ok": False, "error": "bad request"}
        self.wfile.write((json.dumps(reply) + "\n").encode())


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = False


def serve(cfg: dict, tag: str, state_file: str | Path, *, port: int | None = None, stop_file: str | None = None,
          max_duration_s: float | None = None) -> int:
    svc = SimService(cfg, tag, max_duration_s=max_duration_s)
    port = int(port if port is not None else service_cfg(cfg)["control_port"])
    server = _Server(("127.0.0.1", port), _Handler)
    server.svc, server.token = svc, secrets.token_hex(16)        # type: ignore[attr-defined]
    state_path = project_path(state_file)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = {"pid": os.getpid(), "tag": tag, "host": "127.0.0.1", "port": server.server_address[1],
             "token": server.token, "started": svc.started_at, "broker_port": cfg["broker"]["port"]}
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
    watch_stop_file(stop_file, svc.stop_event)
    svc.start()
    print(f"[sim service] tag {tag!r}, devices {svc.devices}, control 127.0.0.1:{state['port']}, "
          f"max {svc.svc['max_duration_s']:.0f} s", flush=True)
    try:
        while not svc.stop_event.wait(10):
            st = svc.status()
            print(f"[sim service] sent={st['sent']} segment={st['segment']} active={st['active']}", flush=True)
    except KeyboardInterrupt:
        svc.stop()
    svc.thread.join(timeout=10)
    server.shutdown()
    server.server_close()
    try:
        if json.loads(state_path.read_text(encoding="utf-8")).get("pid") == os.getpid():
            state_path.unlink()
    except (OSError, ValueError):
        pass
    print(f"[sim service] stopped: sent {svc.sent} messages, {len(svc.history)} scenario(s)"
          + (f", error: {svc.error}" if svc.error else ""), flush=True)
    return 1 if svc.error else 0


def send_request(req: dict, state_file: str | Path = DEFAULT_STATE, timeout: float = 8.0) -> dict:
    """Client side: send one request to a running service (reads port + token from the state file)."""
    try:
        state = json.loads(project_path(state_file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "error": "simulator service is not running (no state file)"}
    try:
        with socket.create_connection(("127.0.0.1", int(state["port"])), timeout=timeout) as s:
            s.sendall((json.dumps({**req, "token": state["token"]}) + "\n").encode())
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        return json.loads(buf.decode("utf-8"))
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": f"simulator service not reachable: {exc}"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--state-file", default=DEFAULT_STATE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--tag", required=True, help="selects the seeded random streams of this run")
    s.add_argument("--port", type=int, help="override broker port")
    s.add_argument("--control-port", type=int)
    s.add_argument("--max-duration", type=float, help="seconds (capped by [service] max_duration_s)")
    s.add_argument("--stop-file")
    sub.add_parser("status")
    i = sub.add_parser("inject")
    i.add_argument("--scenario", choices=SCENARIOS, required=True)
    i.add_argument("--device", required=True)
    sub.add_parser("stop")
    args = ap.parse_args(argv)
    if args.cmd == "serve":
        cfg = load_config(args.config)
        if args.port:
            cfg["broker"]["port"] = args.port
        return serve(cfg, args.tag, args.state_file, port=args.control_port, stop_file=args.stop_file,
                     max_duration_s=args.max_duration)
    req = {"cmd": args.cmd}
    if args.cmd == "inject":
        req.update(scenario=args.scenario, device=args.device)
    reply = send_request(req, args.state_file)
    print(json.dumps(reply, indent=2))
    return 0 if reply.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
