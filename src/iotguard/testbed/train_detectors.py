"""Train the baseline and Isolation Forest on normal sessions; calibrate on held-out normal sessions.

Only sessions recorded without any scenario are accepted (checked: zero ground-truth rows). The
simulator model (profile "sim") and the hardware model (profile "hw") are trained, stored and
reported separately; a profile only accepts sessions whose kind starts with "<profile>_".

Windows used: status "scored" (warm-up and inactive windows removed, see detectors.py) and ending
no later than the session's last device message (windows after the traffic stops are excluded).

Usage:
    python -m iotguard.testbed.train_detectors --profile sim --train sim_train_normal --calibrate sim_val_normal
Outputs:
    models/testbed/<profile>/detectors.joblib     (git-ignored model weights)
    results/testbed/<profile>/model_card.json     (thresholds, calibration statistics, sessions, counts)
"""

from __future__ import annotations

import argparse
import json
import sys

from iotguard.config import load_config, project_path
from iotguard.testbed.detectors import STATUS_SCORED, fit_bundle, gate_rows
from iotguard.testbed.storage import Storage


def session_windows(store: Storage, name: str, profile: str, det_cfg: dict, require_normal: bool) -> tuple[list[dict], dict]:
    sid = store.session_id(name)
    sess = store.session(sid)
    if not sess["kind"].startswith(profile + "_"):
        raise SystemExit(f"session {name!r} has kind {sess['kind']!r}, not usable for profile {profile!r}")
    if require_normal and store.count("ground_truth", sid):
        raise SystemExit(f"session {name!r} contains scenario ground truth; only normal sessions may be used")
    rows = store.windows(sid)
    status = gate_rows(rows, det_cfg["warmup_windows"], det_cfg["inactive_after_windows"])
    last = store.device_last_seen(sid)
    horizon = min(last.values()) if last else float("-inf")
    used = [r for r, st in zip(rows, status) if st == STATUS_SCORED and r["t_end"] <= horizon]
    info = {"session": name, "session_id": sid, "kind": sess["kind"], "duration_s": round(sess["ended"] - sess["started"], 1),
            "devices": sorted(last), "windows_total": len(rows), "windows_used": len(used),
            "windows_warmup": status.count("warmup"), "windows_inactive": status.count("inactive"),
            "windows_after_traffic_end": sum(1 for r, st in zip(rows, status) if st == STATUS_SCORED and r["t_end"] > horizon),
            "window_s": sess["window_s"], "step_s": sess["step_s"]}
    return used, info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--profile", choices=["sim", "hw"], required=True)
    ap.add_argument("--train", nargs="+", required=True, help="normal training session name(s)")
    ap.add_argument("--calibrate", nargs="+", required=True, help="held-out normal calibration session name(s)")
    ap.add_argument("--db")
    args = ap.parse_args(argv)
    if set(args.train) & set(args.calibrate):
        raise SystemExit("training and calibration sessions must be different")
    cfg = load_config(args.config)
    det = cfg["detection"]
    store = Storage(project_path(args.db or cfg["storage"]["db_path"]))
    try:
        train, train_info, cal, cal_info = [], [], [], []
        for name in args.train:
            rows, info = session_windows(store, name, args.profile, det, True)
            train += rows
            train_info.append(info)
        for name in args.calibrate:
            rows, info = session_windows(store, name, args.profile, det, True)
            cal += rows
            cal_info.append(info)
    finally:
        store.close()
    for info in train_info + cal_info:
        if (info["window_s"], info["step_s"]) != (cfg["features"]["window_s"], cfg["features"]["step_s"]):
            raise SystemExit(f"session {info['session']} was recorded with different window parameters")
    bundle = fit_bundle(train, cal, profile=args.profile, window_s=cfg["features"]["window_s"],
                        step_s=cfg["features"]["step_s"], det_cfg=det, seed=int(cfg["seed"]),
                        training_meta={"train_sessions": train_info, "calibration_sessions": cal_info})
    model_path = project_path(det["model_dir"]) / args.profile / "detectors.joblib"
    bundle.save(model_path)
    out = project_path(det["results_dir"]) / args.profile
    out.mkdir(parents=True, exist_ok=True)
    card = bundle.card()
    (out / "model_card.json").write_text(json.dumps(card, indent=2))
    print(json.dumps({"model": str(model_path), "model_id": bundle.model_id, "thresholds": bundle.thresholds,
                      "zero_variance_features": bundle.zero_variance,
                      "calibration_alert_rate": {d: c["calibration_alert_rate"] for d, c in bundle.calibration.items()},
                      "train_alert_rate": bundle.training["train_alert_rate"],
                      "windows": {"train": len(train), "calibration": len(cal)}}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
