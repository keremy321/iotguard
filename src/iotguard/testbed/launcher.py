"""Demo launcher: start / stop / inspect the whole live system with one command.

    python -m iotguard.testbed.launcher start --mode sim          # simulated devices (loopback broker)
    python -m iotguard.testbed.launcher start --mode hw           # physical ESP32 nodes (authenticated testbed broker)
    python -m iotguard.testbed.launcher status
    python -m iotguard.testbed.launcher stop

Components (each a background process with its own log under data/run/logs/):
    broker      Mosquitto, only if nothing listens on the configured port yet (then also stopped by `stop`)
    monitor     live detection with the profile's model (sim | hw), new session <mode>_demo_<timestamp>
    simulator   simulator service (sim mode only; scenarios are started from the dashboard or the CLI)
    display     software alarm display (node03 stand-in), log only; with --alarm-port COMx it also
                drives the Arduino Uno alarm panel over USB (single-ESP32 setup, firmware/uno_alarm)
    dashboard   Streamlit on http://127.0.0.1:8501 (bound to loopback)

Safety: refuses to start while another IoTGuard monitor / recorder / simulator is running (no
duplicate recordings, no duplicated devices); simulated and physical sessions are separate sessions
with separate models and kinds (sim_demo / hw_demo). `stop` shuts components down cleanly through
stop files (the monitor publishes its retained "offline (shutdown)" state) and kills only processes
it started itself.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

from iotguard.config import PROJECT_ROOT, load_config, project_path

RUN_DIR = project_path("data/run")
STATE = RUN_DIR / "demo.json"
MODULES = ("iotguard.testbed.monitor", "iotguard.testbed.record", "iotguard.testbed.sim_service",
           "iotguard.testbed.simulator", "iotguard.testbed.hw_session", "iotguard.testbed.alarm_selftest")
CONFIGS = {"sim": "configs/testbed.toml", "hw": "configs/testbed.hw.toml"}
BROKER_CONF = {"sim": "configs/mosquitto/mosquitto.local.conf", "hw": "configs/mosquitto/mosquitto.testbed.conf"}
MOSQUITTO = shutil.which("mosquitto") or r"C:\Program Files\mosquitto\mosquitto.exe"
FLAGS = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW) if os.name == "nt" else 0


def _psutil():
    import psutil
    return psutil


def _listening(host: str, port: int) -> bool:
    try:
        socket.create_connection((host, port), timeout=0.5).close()
        return True
    except OSError:
        return False


def _alive(info: dict) -> bool:
    """True if the recorded process still exists and is the one we started (pid reuse safe)."""
    ps = _psutil()
    try:
        p = ps.Process(info["pid"])
        return abs(p.create_time() - info["created"]) < 1.0 and p.status() != ps.STATUS_ZOMBIE
    except (ps.NoSuchProcess, ps.AccessDenied, KeyError):
        return False


def running_iotguard() -> list[tuple[int, str]]:
    """Other IoTGuard producers/recorders currently running (any origin)."""
    ps, out = _psutil(), []
    for p in ps.process_iter(["pid", "cmdline"]):
        cl = p.info["cmdline"] or []
        for m in MODULES:
            if m in cl and p.info["pid"] != os.getpid():
                # the venv python.exe launcher and its child carry the same command line: report once
                parent = None
                try:
                    parent = p.parent()
                except ps.Error:
                    pass
                if parent is None or m not in (parent.cmdline() if parent else []):
                    out.append((p.info["pid"], " ".join(cl[cl.index("-m"):] if "-m" in cl else cl)[:160]))
    return out


def read_state() -> dict | None:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _spawn(name: str, args: list[str], logs: Path, stop_file: Path | None = None) -> dict:
    log = logs / f"{name}.log"
    fh = open(log, "a", encoding="utf-8")
    fh.write(f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(args)}\n")
    fh.flush()
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    proc = subprocess.Popen(args, cwd=PROJECT_ROOT, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            creationflags=FLAGS, env=env)
    fh.close()
    created = _psutil().Process(proc.pid).create_time()
    return {"pid": proc.pid, "created": created, "log": str(log), "args": args,
            "stop_file": str(stop_file) if stop_file else None}


def start(mode: str, session: str | None, *, dashboard: bool = True, display: bool = True, no_retain_flag: bool = False,
          dashboard_port: int = 8501, alarm_port: str | None = None) -> int:
    cfg_path = CONFIGS[mode]
    if alarm_port and not display:
        print("[launcher] --alarm-port needs the alarm display (do not combine with --no-display)", file=sys.stderr)
        return 2
    cfg = load_config(cfg_path)
    st = read_state()
    if st and any(_alive(c) for c in st["components"].values()):
        print(f"[launcher] a demo is already running (session {st['session']}); run `stop` first", file=sys.stderr)
        return 2
    others = running_iotguard()
    if others:
        print("[launcher] refusing to start: other IoTGuard processes are running "
              "(they would duplicate recordings or devices):", file=sys.stderr)
        for pid, cl in others:
            print(f"    pid {pid}: {cl}", file=sys.stderr)
        return 2
    model = project_path(cfg["detection"]["model_dir"]) / mode / "detectors.joblib"
    if not model.exists():
        print(f"[launcher] model missing: {model} (train it first, see README / docs/hardware_day.md)", file=sys.stderr)
        return 2
    if mode == "hw" and cfg["broker"].get("username") and not os.environ.get(cfg["broker"]["password_env"]):
        print(f"[launcher] set ${cfg['broker']['password_env']} (MQTT password) in this shell first", file=sys.stderr)
        return 2

    session = session or f"{mode}_demo_{time.strftime('%Y%m%d_%H%M%S')}"
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    logs = RUN_DIR / "logs" / session
    logs.mkdir(parents=True, exist_ok=True)
    for f in RUN_DIR.glob("stop_*"):
        f.unlink()
    py = sys.executable
    comps: dict[str, dict] = {}
    state = {"mode": mode, "session": session, "kind": f"{mode}_demo", "config": cfg_path, "started": time.time(),
             "dashboard_url": f"http://127.0.0.1:{dashboard_port}" if dashboard else None, "components": comps}

    def save():
        STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    try:
        b = cfg["broker"]
        if not _listening(b["host"], int(b["port"])):
            conf = project_path(BROKER_CONF[mode])
            if not conf.exists():
                raise RuntimeError(f"broker config {conf} missing (hardware day: copy the .example, see docs/hardware_day.md)")
            if not Path(MOSQUITTO).exists():
                raise RuntimeError("mosquitto not found")
            comps["broker"] = _spawn("broker", [MOSQUITTO, "-c", str(conf), "-v"], logs)
            save()
            for _ in range(50):
                if _listening(b["host"], int(b["port"])):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("broker did not start (see its log)")
            print(f"[launcher] broker started ({conf.name})")
        else:
            print(f"[launcher] using the broker already listening on {b['host']}:{b['port']}")

        stop_mon = RUN_DIR / "stop_monitor"
        comps["monitor"] = _spawn("monitor", [py, "-m", "iotguard.testbed.monitor", "--config", cfg_path,
                                              "--session", session, "--kind", f"{mode}_demo", "--model", mode,
                                              "--stop-file", str(stop_mon)], logs, stop_mon)
        save()
        time.sleep(2.0)
        if display:
            stop_disp = RUN_DIR / "stop_display"
            args = [py, "-m", "iotguard.testbed.alarm", "--config", cfg_path, "--stop-file", str(stop_disp),
                    "--log", str(logs / "alarm_display.jsonl")]
            args += ["--no-retain-flag"] if no_retain_flag else []
            args += ["--serial", alarm_port] if alarm_port else []
            comps["display"] = _spawn("display", args, logs, stop_disp)
            save()
        if mode == "sim":
            stop_sim = RUN_DIR / "stop_simulator"
            comps["simulator"] = _spawn("simulator", [py, "-m", "iotguard.testbed.sim_service", "--config", cfg_path,
                                                      "serve", "--tag", session, "--stop-file", str(stop_sim)],
                                        logs, stop_sim)
            save()
        if dashboard:
            comps["dashboard"] = _spawn("dashboard", [py, "-m", "streamlit", "run",
                                                      str(PROJECT_ROOT / "src/iotguard/dashboard/app.py"),
                                                      "--server.address", "127.0.0.1", "--server.port", str(dashboard_port),
                                                      "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                                        logs)
            save()
        time.sleep(3.0)
        dead = [n for n, c in comps.items() if not _alive(c)]
        if dead:
            raise RuntimeError(f"component(s) exited early: {', '.join(dead)} (see {logs})")
    except Exception as exc:
        print(f"[launcher] start failed: {exc}; stopping what was started", file=sys.stderr)
        save()
        stop()
        return 1
    print(f"[launcher] {mode} demo running: session {session}")
    for n, c in comps.items():
        print(f"    {n:10s} pid {c['pid']:>6}  log {c['log']}")
    if dashboard:
        print(f"[launcher] dashboard: {state['dashboard_url']}")
    return 0


def _kill_tree(info: dict) -> None:
    ps = _psutil()
    try:
        p = ps.Process(info["pid"])
        procs = [*p.children(recursive=True), p]
    except ps.NoSuchProcess:
        return
    for q in procs:
        try:
            q.kill()
        except ps.Error:
            pass
    ps.wait_procs(procs, timeout=5)


def _wait_exit(info: dict, timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if not _alive(info):
            return True
        time.sleep(0.2)
    return False


def stop() -> int:
    st = read_state()
    if not st:
        print("[launcher] nothing to stop (no data/run/demo.json)")
        return 0
    comps = st["components"]
    report = {}
    # order: traffic first, then the monitor (final windows, offline state), then observers, then the broker
    for name in ("simulator", "monitor", "display", "dashboard", "broker"):
        c = comps.get(name)
        if not c:
            continue
        if not _alive(c):
            report[name] = "already exited"
            continue
        if c.get("stop_file"):
            Path(c["stop_file"]).touch()
            if _wait_exit(c, 25 if name == "monitor" else 15):
                report[name] = "stopped cleanly"
                continue
        _kill_tree(c)
        report[name] = "killed" if c.get("stop_file") else "terminated"
    for f in RUN_DIR.glob("stop_*"):
        f.unlink(missing_ok=True)
    STATE.unlink(missing_ok=True)
    for n, r in report.items():
        print(f"[launcher] {n:10s} {r}")
    print(f"[launcher] demo session {st['session']} stopped")
    return 0


def status() -> int:
    st = read_state()
    if not st:
        print("[launcher] no demo running")
        others = running_iotguard()
        for pid, cl in others:
            print(f"    other IoTGuard process pid {pid}: {cl}")
        return 1
    print(f"[launcher] {st['mode']} demo, session {st['session']}, started "
          f"{time.strftime('%H:%M:%S', time.localtime(st['started']))}")
    for n, c in st["components"].items():
        print(f"    {n:10s} pid {c['pid']:>6}  {'running' if _alive(c) else 'EXITED'}")
    if st.get("dashboard_url"):
        print(f"    dashboard  {st['dashboard_url']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--mode", choices=["sim", "hw"], default="sim")
    s.add_argument("--session")
    s.add_argument("--no-dashboard", action="store_true")
    s.add_argument("--no-display", action="store_true")
    s.add_argument("--no-retain-flag", action="store_true", help="display emulates node03 (PubSubClient) semantics")
    s.add_argument("--dashboard-port", type=int, default=8501)
    s.add_argument("--alarm-port", help="serial port of the Arduino Uno alarm panel (e.g. COM6)")
    sub.add_parser("stop")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    if args.cmd == "start":
        return start(args.mode, args.session, dashboard=not args.no_dashboard, display=not args.no_display,
                     no_retain_flag=args.no_retain_flag, dashboard_port=args.dashboard_port,
                     alarm_port=args.alarm_port)
    return stop() if args.cmd == "stop" else status()


if __name__ == "__main__":
    sys.exit(main())
