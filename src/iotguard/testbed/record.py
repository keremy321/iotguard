"""Record a simulator session: monitor + seeded simulator in one process, against the local broker.

The session name doubles as the simulator's seed tag, so each named session is reproducible and
different sessions get different (independent) random streams.

Usage (broker must be running, see scripts/run_broker.ps1):
    python -m iotguard.testbed.record --session sim_train_normal --kind sim_train_normal --mode normal --duration 1200
    python -m iotguard.testbed.record --session sim_val_normal   --kind sim_val_normal   --mode normal --duration 300
    python -m iotguard.testbed.record --session sim_eval_01      --kind sim_eval         --mode eval --model sim

With --model the monitor runs live detection during the recording (scores, events, alarm state).
"""

from __future__ import annotations

import argparse
import json
import sys
import time

from iotguard.config import load_config, project_path
from iotguard.testbed.detectors import DetectorBundle
from iotguard.testbed.monitor import Monitor, resolve_model
from iotguard.testbed.replay import verify_replay
from iotguard.testbed.simulator import build_session, plan_summary, publish_plan
from iotguard.testbed.storage import Storage


def record(cfg: dict, session: str, kind: str, mode: str, duration: float | None = None,
           scenario: str | None = None, device: str | None = None, db_path: str | None = None,
           detectors: DetectorBundle | None = None) -> dict:
    if detectors is not None and kind[:3] in ("sim", "hw_") and not kind.startswith(detectors.profile + "_"):
        raise ValueError(f"{detectors.profile!r} model must not be used for a {kind!r} session")
    plan, injections, dur = build_session(cfg, mode, session, duration, scenario, device)
    summary = plan_summary(plan, injections, dur)
    mon = Monitor(cfg, session, kind, db_path, client_id=f"iotguard-recorder-{session}", detectors=detectors)
    mon.start()
    try:
        time.sleep(1.0)
        sent = publish_plan(cfg, plan, client_prefix=f"sim-{session}")
        time.sleep(cfg["features"]["window_s"] + cfg["features"]["step_s"])  # let trailing windows close
    finally:
        mon.stop()
    store = Storage(mon.db_path)
    try:
        sid = store.session_id(session)
        result = {
            "session": session, "session_id": sid, "kind": kind, "mode": mode,
            "planned": summary, "published": sent,
            "stored_messages": store.count("messages", sid),
            "stored_feature_messages": store.count("messages", sid, "kind IN ('device','unattributed')"),
            "stored_control_messages": store.count("messages", sid, "kind = 'control'"),
            "ground_truth_rows": store.count("ground_truth", sid),
            "windows": store.count("windows", sid),
            "replay_check": verify_replay(store, sid),
            "monitor_stats": mon.stats,
            "broker": f"{cfg['broker']['host']}:{cfg['broker']['port']}",
        }
        if mon.detection is not None:
            result["detection"] = {"profile": detectors.profile, "model_id": detectors.model_id,
                                   "window_alerts": mon.detection.alerts,
                                   "alarm_publishes": mon.detection.publishes,
                                   "stored_scores": store.count("scores", sid),
                                   "stored_events": store.count("events", sid)}
    finally:
        store.close()
    out = project_path("data/testbed/sessions") / f"{session}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--session", required=True)
    ap.add_argument("--kind", required=True)
    ap.add_argument("--mode", choices=["normal", "eval", "inject"], required=True)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--scenario")
    ap.add_argument("--device")
    ap.add_argument("--db")
    ap.add_argument("--model", help="run live detection with this model (profile name or detectors.joblib path)")
    ap.add_argument("--port", type=int, help="override broker port (e.g. a second loopback broker for parallel recordings)")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.port:
        cfg["broker"]["port"] = args.port
    bundle = resolve_model(cfg, args.model) if args.model else None
    res = record(cfg, args.session, args.kind, args.mode, args.duration, args.scenario, args.device, args.db, bundle)
    print(json.dumps({k: v for k, v in res.items() if k != "planned"}, indent=2))
    return 0 if res["replay_check"]["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
