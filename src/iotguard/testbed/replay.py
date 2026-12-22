"""Offline replay: recompute window features from stored raw messages and compare with live windows.

Usage (e.g. for monitor-only hardware recordings):
    python -m iotguard.testbed.replay --session hw_train_normal
"""

from __future__ import annotations

from iotguard.testbed.features import FEATURE_NAMES, compute_windows
from iotguard.testbed.storage import Storage


def replay_windows(store: Storage, session_id: int, ends: list[float] | None = None) -> list[dict]:
    sess = store.session(session_id)
    msgs, first = store.feature_messages(session_id)
    if ends is None:
        ends = sorted({w["t_end"] for w in store.windows(session_id)})
    return compute_windows(msgs, first, ends, sess["window_s"])


def verify_replay(store: Storage, session_id: int) -> dict:
    """Compare live windows with an offline recomputation at the same window ends."""
    live = {(w["device_id"], w["t_end"]): w for w in store.windows(session_id)}
    replay = {(r["device_id"], r["t_end"]): r for r in replay_windows(store, session_id)}
    missing_live = sorted(set(replay) - set(live))
    missing_replay = sorted(set(live) - set(replay))
    max_diff, mismatched = 0.0, 0
    for key in set(live) & set(replay):
        diffs = [abs(live[key][f] - replay[key][f]) for f in FEATURE_NAMES]
        d = max(diffs)
        max_diff = max(max_diff, d)
        mismatched += d > 0
    return {"live_windows": len(live), "replay_windows": len(replay), "only_in_replay": len(missing_live),
            "only_in_live": len(missing_replay), "mismatched_windows": mismatched, "max_abs_diff": max_diff,
            "identical": not missing_live and not missing_replay and mismatched == 0}


def plan_windows(cfg: dict, plan, t0: float = 1_000_000.0) -> list[dict]:
    """Windows of a simulator plan as if every message arrived exactly at its planned time (t0 + offset).
    Used for tests and quick offline checks; recorded sessions are always used for reported results."""
    from iotguard.testbed.features import Msg, window_ends
    from iotguard.testbed.topics import FEATURE_KINDS, TopicSchema

    topics = TopicSchema.from_config(cfg)
    msgs: dict[str, list[Msg]] = {}
    first: dict[str, float] = {}
    for p in plan:
        kind, device, _ = topics.parse(p.topic)
        if kind in FEATURE_KINDS:
            t = t0 + p.t
            msgs.setdefault(device, []).append(Msg(t, p.topic, len(p.payload), topics.is_allowed(p.topic)))
            first.setdefault(device, t)
    last = max(m.t for ms in msgs.values() for m in ms)
    ends = window_ends(min(first.values()), last, cfg["features"]["step_s"])
    return compute_windows(msgs, first, ends, cfg["features"]["window_s"])


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    from iotguard.config import load_config, project_path

    ap = argparse.ArgumentParser(description="Verify that live windows equal an offline replay of the raw messages.")
    ap.add_argument("--config", default="configs/testbed.toml")
    ap.add_argument("--session", required=True)
    ap.add_argument("--db")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    store = Storage(project_path(args.db or cfg["storage"]["db_path"]))
    try:
        res = verify_replay(store, store.session_id(args.session))
    finally:
        store.close()
    print(json.dumps(res, indent=2))
    return 0 if res["identical"] else 1


if __name__ == "__main__":
    import sys

    sys.exit(main())
