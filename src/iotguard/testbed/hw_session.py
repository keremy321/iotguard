"""Guided recording of a PHYSICAL testbed session (ESP32 nodes; nothing is simulated here).

    python -m iotguard.testbed.hw_session --session hw_train_normal   --kind hw_train_normal --duration 1200
    python -m iotguard.testbed.hw_session --session hw_cal_normal_20m --kind hw_val_normal   --duration 1200
    python -m iotguard.testbed.hw_session --session hw_eval_01        --kind hw_eval --model hw --eval

The monitor runs in this process against the authenticated testbed broker (configs/testbed.hw.toml,
password from $env:IOTGUARD_MQTT_PASSWORD). Pre-check: every expected node must publish within the
first 20 s, otherwise the session is aborted. Normal sessions (train / calibration) must contain no
scenario marker. With --eval the operator is prompted when to press the node02 button: 60 s warm-up,
then 8 scenarios (each of the 4 twice, the firmware cycles through them), each followed by >= 60 s of
normal traffic; every press is confirmed by its ground-truth marker. Afterwards the same replay check
as for simulated recordings is run and a summary is written to data/testbed/sessions/<session>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time

from iotguard.config import load_config, project_path
from iotguard.testbed.monitor import Monitor, resolve_model
from iotguard.testbed.replay import verify_replay
from iotguard.testbed.runctl import watch_stop_file
from iotguard.testbed.storage import Storage

EVAL_WARMUP_S, EVAL_GAP_S, EVAL_SCENARIOS = 60.0, 60.0, 8


def _say(msg: str) -> None:
    print(f"[hw session {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _gt(store: Storage, sid: int) -> list[dict]:
    return store.ground_truth(sid)


def run(cfg: dict, session: str, kind: str, *, duration: float | None, model: str | None, eval_mode: bool,
        expected: list[str], stop: threading.Event) -> dict:
    if not kind.startswith("hw_"):
        raise SystemExit("hardware sessions must use a kind starting with hw_ (environments are never mixed)")
    bundle = resolve_model(cfg, model) if model else None
    if bundle is not None and bundle.profile != "hw":
        raise SystemExit(f"model profile {bundle.profile!r} must not be used for a hardware session")
    if eval_mode and bundle is None:
        _say("note: evaluation session without --model: no live scores (replay evaluation still possible)")
    mon = Monitor(cfg, session, kind, client_id=f"iotguard-hwrec-{session}", detectors=bundle)
    mon.start()
    store = Storage(mon.db_path)
    sid = store.session_id(session)
    t0 = time.time()
    try:
        _say(f"recording {session!r} ({kind}); waiting up to 20 s for {', '.join(expected)} ...")
        while time.time() - t0 < 20 and not stop.is_set():
            seen = set(store.device_last_seen(sid))
            if set(expected) <= seen:
                break
            stop.wait(1.0)
        missing = sorted(set(expected) - set(store.device_last_seen(sid)))
        if missing:
            raise SystemExit(f"pre-check failed: no message from {', '.join(missing)} within 20 s "
                             "(check power, Wi-Fi, secrets.h, broker password and firewall; see docs/hardware_day.md)")
        _say("pre-check passed: all expected nodes publish")
        if eval_mode:
            _eval_prompts(store, sid, stop, t0)
        else:
            end = t0 + float(duration or 0)
            while not stop.is_set() and time.time() < end:
                left = end - time.time()
                if int(left) % 60 == 0:
                    _say(f"{left / 60:.0f} min left; normal operation only (do NOT press the node02 button)")
                stop.wait(min(1.0, max(left, 0)))
        time.sleep(cfg["features"]["window_s"] + cfg["features"]["step_s"])
    finally:
        mon.stop()
    gts = _gt(store, sid)
    result = {
        "session": session, "session_id": sid, "kind": kind, "environment": "physical hardware",
        "duration_s": round(time.time() - t0, 1), "expected_devices": expected,
        "messages_by_device": {d: n for d, n in store.conn.execute(
            "SELECT device_id, COUNT(*) FROM messages WHERE session_id=? GROUP BY device_id", (sid,)).fetchall()},
        "stored_messages": store.count("messages", sid), "ground_truth_rows": len(gts),
        "scenarios": [g["scenario"] for g in gts if g["event"] == "start"],
        "windows": store.count("windows", sid), "replay_check": verify_replay(store, sid), "monitor_stats": mon.stats,
        "broker": f"{cfg['broker']['host']}:{cfg['broker']['port']}",
    }
    if bundle is not None:
        result["detection"] = {"profile": bundle.profile, "model_id": bundle.model_id,
                               "window_alerts": mon.detection.alerts, "stored_scores": store.count("scores", sid)}
    store.close()
    if not eval_mode and gts:
        result["warning"] = "scenario markers in a normal session: it cannot be used for training/calibration"
    out = project_path("data/testbed/sessions") / f"{session}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    return result


def _eval_prompts(store: Storage, sid: int, stop: threading.Event, t0: float) -> None:
    _say(f"warm-up: {EVAL_WARMUP_S:.0f} s of normal traffic")
    if stop.wait(max(0.0, t0 + EVAL_WARMUP_S - time.time())):
        return
    for k in range(EVAL_SCENARIOS):
        n_before = len([g for g in _gt(store, sid) if g["event"] == "start"])
        _say(f">>> PRESS THE NODE02 BUTTON NOW  (scenario {k + 1}/{EVAL_SCENARIOS}) <<<")
        t_prompt = time.time()
        started = None
        while not stop.is_set() and time.time() - t_prompt < 30:
            starts = [g for g in _gt(store, sid) if g["event"] == "start"]
            if len(starts) > n_before:
                started = starts[-1]
                break
            stop.wait(0.5)
        if stop.is_set():
            return
        if started is None:
            _say("no scenario start marker within 30 s - check node02 (serial monitor) and press again")
            continue
        _say(f"confirmed: {started['scenario']} on {started['device_id']}; wait for it to end ...")
        while not stop.is_set():
            ends = [g for g in _gt(store, sid) if g["event"] == "end" and g["recv_time"] >= started["recv_time"]]
            if ends:
                break
            stop.wait(0.5)
        _say(f"scenario ended; {EVAL_GAP_S:.0f} s of normal traffic (do not press)")
        if stop.wait(EVAL_GAP_S):
            return
    _say("all scenarios done")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.hw.toml")
    ap.add_argument("--session", required=True)
    ap.add_argument("--kind", required=True, help="hw_train_normal | hw_val_normal | hw_eval")
    ap.add_argument("--duration", type=float, help="seconds (normal sessions)")
    ap.add_argument("--model", help="live detection with the hardware model (profile hw)")
    ap.add_argument("--eval", action="store_true", help="prompted evaluation session (button scenarios)")
    ap.add_argument("--expect", nargs="+", default=None, help="devices that must publish (default: [simulator] devices)")
    ap.add_argument("--stop-file")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if not args.eval and not args.duration:
        ap.error("normal sessions need --duration")
    stop = threading.Event()
    watch_stop_file(args.stop_file, stop)
    try:
        res = run(cfg, args.session, args.kind, duration=args.duration, model=args.model, eval_mode=args.eval,
                  expected=args.expect or list(cfg["simulator"]["devices"]), stop=stop)
    except KeyboardInterrupt:
        stop.set()
        return 130
    print(json.dumps(res, indent=2))
    ok = res["replay_check"]["identical"] and "warning" not in res
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
