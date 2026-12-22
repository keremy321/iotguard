"""End-to-end check of the evaluation code on a synthetic evaluation session (no broker).

The session is built from a seeded eval plan as if every message arrived at its planned time; this
only tests the evaluation logic and figure generation, never a reported result.
"""

import json

from iotguard.config import load_config
from iotguard.testbed.detectors import DETECTORS, IFOREST, RULE, STATUS_SCORED, fit_bundle, gate_rows
from iotguard.testbed.evaluate import event_results, false_alarms, score_session, summarise_events, window_metrics
from iotguard.testbed.figures import render_all
from iotguard.testbed.replay import plan_windows
from iotguard.testbed.simulator import build_session
from iotguard.testbed.storage import Storage
from iotguard.testbed.topics import TopicSchema

CFG = load_config("configs/testbed.toml")
T0 = 2_000_000.0


def _gated(rows):
    d = CFG["detection"]
    st = gate_rows(rows, d["warmup_windows"], d["inactive_after_windows"])
    return [r for r, s in zip(rows, st) if s == STATUS_SCORED]


def test_evaluation_end_to_end(tmp_path):
    train = _gated(plan_windows(CFG, build_session(CFG, "normal", "e2e_train", 900)[0]))
    cal = _gated(plan_windows(CFG, build_session(CFG, "normal", "e2e_cal", 300)[0]))
    bundle = fit_bundle(train, cal, profile="sim", window_s=5.0, step_s=1.0, det_cfg=CFG["detection"], seed=42,
                        training_meta={"train_sessions": [], "calibration_sessions": []})

    plan, injections, _ = build_session(CFG, "eval", "e2e_eval")
    topics = TopicSchema.from_config(CFG)
    store = Storage(tmp_path / "e2e.db")
    sid = store.create_session("e2e_eval", "sim_eval", 5.0, 1.0, started=T0)
    msgs, gts = [], []
    for p in plan:
        kind, dev, _ = topics.parse(p.topic)
        msgs.append((sid, T0 + p.t, p.topic, kind, dev, int(topics.is_allowed(p.topic)), len(p.payload), p.payload))
        if kind == "control":
            body = json.loads(p.payload)
            gts.append((sid, T0 + p.t, dev, body["scenario"], body["event"]))
    store.insert_messages(msgs)
    store.insert_ground_truth(gts)
    store.insert_windows(sid, plan_windows(CFG, plan, t0=T0))
    store.end_session(sid, T0 + plan[-1].t)
    store.commit()

    win, ivs, info = score_session(store, sid, bundle, 0.5)
    store.close()
    assert info["events"] == len(injections) == 8
    assert not info["live_vs_replay"]["live_scores_available"]
    wm = window_metrics(win, "replay")
    fa = false_alarms(win, "replay", 5.0, 1.0)
    fpr = wm[wm["scope"] == "all_scenarios"].set_index("detector")["fpr"].to_dict()
    ev = event_results(win, ivs, 5.0, fpr)
    es = summarise_events(ev)

    # every event belongs to exactly the injected device and scenario
    assert sorted((i["device_id"], i["scenario"]) for i in ivs) == sorted((j.device, j.scenario) for j in injections)
    hr = es[(es["scenario"] == "high_rate") & (es["detector"] == IFOREST)].iloc[0]
    assert hr["detection_rate"] == 1.0 and hr["latency_median_s"] < 6
    ut = es[(es["scenario"] == "unexpected_topic") & (es["detector"] == RULE)].iloc[0]
    assert ut["detection_rate"] == 1.0
    rule_fp = wm[(wm["scope"] == "all_scenarios") & (wm["detector"] == RULE)].iloc[0]["fp"]
    assert rule_fp == 0                                     # the rule never fires on normal traffic
    assert set(wm["detector"]) == {*DETECTORS, "any_detector"}

    render_all(win, wm, es, ev, fa, bundle, tmp_path)
    for theme in ("light", "dark"):
        for name in ("event_detection_rate", "window_recall", "detection_latency", "false_alarms", "timeline_e2e_eval"):
            assert (tmp_path / "figures" / theme / f"{name}.png").stat().st_size > 10_000
    assert "Event level" in (tmp_path / "metrics_tables.md").read_text()
