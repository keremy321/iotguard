"""Unit tests for the testbed: topic schema, window features, simulator plans, storage."""

import json
import math

import pytest

from iotguard.config import load_config
from iotguard.testbed.features import (
    FEATURE_NAMES, Msg, align_down, compute_windows, in_window, window_ends, window_features)
from iotguard.testbed.simulator import (
    SCENARIOS, Injection, build_plan, build_session, check_broker_host, eval_injections, session_seed,
    validate_scenarios)
from iotguard.testbed.storage import Storage
from iotguard.testbed.topics import KIND_ALARM, KIND_CONTROL, KIND_DEVICE, KIND_UNATTRIBUTED, TopicSchema

CFG = load_config("configs/testbed.toml")
T = TopicSchema.from_config(CFG)


# ------------------------------------------------------------------ topics
@pytest.mark.parametrize("topic,expected", [
    ("iotguard/dev/sim01/telemetry", (KIND_DEVICE, "sim01", "telemetry")),
    ("iotguard/dev/sim01/cmd/exec", (KIND_DEVICE, "sim01", "cmd/exec")),
    ("iotguard/dev/sim01", (KIND_DEVICE, "sim01", "")),
    ("iotguard/control/sim02/scenario", (KIND_CONTROL, "sim02", "scenario")),
    ("iotguard/alarm/state", (KIND_ALARM, None, "")),
    ("home/livingroom/lamp", (KIND_UNATTRIBUTED, "unattributed", "home/livingroom/lamp")),
    ("iotguard/dev//telemetry", (KIND_UNATTRIBUTED, "unattributed", "iotguard/dev//telemetry")),
])
def test_topic_parse(topic, expected):
    assert T.parse(topic) == expected


def test_allowlist():
    assert T.is_allowed("iotguard/dev/sim01/telemetry")
    assert T.is_allowed("iotguard/dev/sim01/status")
    assert not T.is_allowed("iotguard/dev/sim01/cmd/exec")
    assert not T.is_allowed("iotguard/control/sim01/scenario")
    assert not T.is_allowed("foreign/topic")


# ------------------------------------------------------------------ features
def M(t, size=100, topic="iotguard/dev/a/telemetry", allowed=True):
    return Msg(t, topic, size, allowed)


def test_features_empty_window():
    f = window_features([], 5.0)
    assert f == {"message_count": 0.0, "total_payload_bytes": 0.0, "mean_payload": 0.0, "std_payload": 0.0,
                 "mean_iat": 5.0, "std_iat": 0.0, "unique_topics": 0.0, "unexpected_topic_ratio": 0.0}


def test_features_one_message():
    f = window_features([M(1.0, 80)], 5.0)
    assert f["message_count"] == 1 and f["mean_payload"] == 80 and f["std_payload"] == 0
    assert f["mean_iat"] == 5.0 and f["std_iat"] == 0 and f["unique_topics"] == 1


def test_features_two_messages():
    f = window_features([M(1.0, 80), M(1.5, 120)], 5.0)
    assert f["mean_iat"] == pytest.approx(0.5) and f["std_iat"] == 0.0
    assert f["mean_payload"] == 100 and f["std_payload"] == pytest.approx(20.0)


def test_features_general_and_order_independent():
    msgs = [M(1.0, 100), M(2.0, 100, "iotguard/dev/a/cmd/exec", False), M(4.0, 400), M(3.0, 100)]
    f = window_features(msgs, 5.0)
    assert f == window_features(list(reversed(msgs)), 5.0)
    assert f["message_count"] == 4 and f["total_payload_bytes"] == 700
    assert f["mean_iat"] == pytest.approx(1.0) and f["std_iat"] == pytest.approx(0.0)
    assert f["unique_topics"] == 2 and f["unexpected_topic_ratio"] == pytest.approx(0.25)
    assert all(math.isfinite(v) for v in f.values())


def test_window_membership_is_half_open():
    msgs = [M(5.0), M(5.0001), M(10.0), M(10.0001)]
    assert [m.t for m in in_window(msgs, 10.0, 5.0)] == [5.0001, 10.0]


def test_window_ends_alignment():
    assert window_ends(10.2, 13.0, 1.0) == [11.0, 12.0, 13.0]
    assert align_down(12.7, 1.0) == 12.0


def test_compute_windows_respects_first_seen():
    msgs = {"a": [M(1.0)], "b": [M(3.5)]}
    rows = compute_windows(msgs, {"a": 1.0, "b": 3.5}, [2.0, 3.0, 4.0, 8.0], 5.0)
    assert [(r["device_id"], r["t_end"]) for r in rows] == [("a", 2.0), ("a", 3.0), ("a", 4.0), ("b", 4.0),
                                                           ("a", 8.0), ("b", 8.0)]
    by_key = {(r["device_id"], r["t_end"]): r for r in rows}
    assert by_key[("a", 8.0)]["message_count"] == 0  # silence is represented, not skipped
    assert by_key[("b", 8.0)]["message_count"] == 1


# ------------------------------------------------------------------ simulator
def test_scenario_config_within_limits():
    validate_scenarios(CFG)


def test_limits_are_enforced():
    bad = json.loads(json.dumps(CFG))
    bad["scenarios"]["high_rate"]["rate_hz"] = 500.0
    with pytest.raises(ValueError):
        validate_scenarios(bad)
    bad = json.loads(json.dumps(CFG))
    bad["scenarios"]["large_payload"]["payload_max_bytes"] = 100_000
    with pytest.raises(ValueError):
        validate_scenarios(bad)


def test_broker_host_guard():
    check_broker_host("127.0.0.1")
    check_broker_host("192.168.137.1")
    with pytest.raises(SystemExit):
        check_broker_host("8.8.8.8")


def test_plan_is_deterministic_and_seed_dependent():
    a, _, _ = build_session(CFG, "normal", "tag-a", duration=60)
    b, _, _ = build_session(CFG, "normal", "tag-a", duration=60)
    c, _, _ = build_session(CFG, "normal", "tag-b", duration=60)
    key = lambda plan: [(p.t, p.topic, p.payload) for p in plan]  # noqa: E731
    assert key(a) == key(b)
    assert key(a) != key(c)


def test_normal_plan_properties():
    plan, inj, dur = build_session(CFG, "normal", "n", duration=120)
    assert inj == []
    assert all(T.is_allowed(p.topic) for p in plan)
    for d in CFG["simulator"]["devices"]:
        tele = [p.t for p in plan if p.topic == T.device_topic(d, "telemetry")]
        gaps = [b - a for a, b in zip(tele, tele[1:])]
        assert 0.85 <= min(gaps) and max(gaps) <= 1.15
        assert len(tele) == pytest.approx(120, abs=3)


def _scenario_plan(name):
    inj = [Injection(name, "sim02", 20.0, CFG["scenarios"][name]["duration_s"])]
    return build_plan(CFG, 80.0, inj, session_seed(42, "s-" + name)), inj[0]


def _in(plan, inj, device="sim02"):
    return [p for p in plan if p.client == device and inj.start <= p.t < inj.start + inj.duration]


def test_high_rate_scenario():
    plan, inj = _scenario_plan("high_rate")
    n = len([p for p in _in(plan, inj) if p.topic.endswith("/telemetry")])
    assert n == pytest.approx(CFG["scenarios"]["high_rate"]["rate_hz"] * inj.duration, rel=0.1)


def test_large_payload_scenario_bounded():
    plan, inj = _scenario_plan("large_payload")
    sizes = [len(p.payload) for p in _in(plan, inj) if p.topic.endswith("/telemetry")]
    lp = CFG["scenarios"]["large_payload"]
    assert sizes and min(sizes) >= lp["payload_min_bytes"] and max(sizes) <= lp["payload_max_bytes"]
    assert max(len(p.payload) for p in plan) <= CFG["limits"]["max_payload_bytes"]


def test_unexpected_topic_scenario():
    plan, inj = _scenario_plan("unexpected_topic")
    bad = [p for p in plan if p.client == "sim02" and not T.is_allowed(p.topic)]
    assert bad and all(inj.start <= p.t < inj.start + inj.duration for p in bad)
    assert all(T.parse(p.topic)[1] == "sim02" for p in bad)


def test_irregular_interval_scenario():
    plan, inj = _scenario_plan("irregular_interval")
    t = sorted(p.t for p in _in(plan, inj) if p.topic.endswith("/telemetry"))
    gaps = [b - a for a, b in zip(t, t[1:])]
    assert min(gaps) < 0.1 and max(gaps) > 3.0


def test_ground_truth_markers_and_other_devices_untouched():
    for name in SCENARIOS:
        plan, inj = _scenario_plan(name)
        ctrl = [json.loads(p.payload) for p in plan if p.client == "controller"]
        assert [c["event"] for c in ctrl] == ["start", "end"] and ctrl[0]["scenario"] == name
        assert all(T.is_allowed(p.topic) and len(p.payload) < 300 for p in plan if p.client == "sim01")


def test_eval_schedule_covers_every_scenario():
    inj, dur = eval_injections(CFG, session_seed(42, "eval"))
    reps = CFG["simulator"]["eval"]["repeats_per_scenario"]
    assert sorted(i.scenario for i in inj) == sorted(s for s in SCENARIOS for _ in range(reps))
    assert inj[0].start == CFG["simulator"]["eval"]["warmup_s"]
    for a, b in zip(inj, inj[1:]):
        assert b.start - (a.start + a.duration) == pytest.approx(CFG["simulator"]["eval"]["gap_s"])
    assert all(i.start + i.duration <= dur for i in inj)


def test_max_publish_rate_bounded():
    plan, _, _ = build_session(CFG, "eval", "rate-check")
    for d in CFG["simulator"]["devices"]:
        t = sorted(p.t for p in plan if p.client == d)
        # no more than max_rate_hz messages in any 1-second span
        j, worst = 0, 0
        for i in range(len(t)):
            while t[i] - t[j] >= 1.0:
                j += 1
            worst = max(worst, i - j + 1)
        assert worst <= CFG["limits"]["max_rate_hz"]


# ------------------------------------------------------------------ storage
def test_storage_roundtrip(tmp_path):
    s = Storage(tmp_path / "t.db")
    sid = s.create_session("s1", "test", 5.0, 1.0)
    s.insert_messages([(sid, 1.0, "iotguard/dev/a/telemetry", "device", "a", 1, 10, b"x" * 10),
                       (sid, 1.5, "iotguard/control/a/scenario", "control", "a", 0, 5, b"{}"),
                       (sid, 2.0, "foo/bar", "unattributed", "unattributed", 0, 3, b"abc")])
    s.insert_ground_truth([(sid, 1.5, "a", "high_rate", "start")])
    s.insert_windows(sid, [{"device_id": "a", "t_end": 2.0, **{f: 1.0 for f in FEATURE_NAMES}}])
    s.commit()
    msgs, first = s.feature_messages(sid)
    assert set(msgs) == {"a", "unattributed"} and first["a"] == 1.0
    assert s.count("ground_truth", sid) == 1 and len(s.windows(sid)) == 1
    with pytest.raises(Exception):
        s.create_session("s1", "test", 5.0, 1.0)  # unique session names
    s.close()


def test_normal_payload_size_does_not_drift_with_uptime():
    """Payload v2: fixed-length fields, so telemetry size is the same early and late in a session."""
    plan, _, _ = build_session(CFG, "normal", "size_drift", 1500)
    tele = [(p.t, len(p.payload)) for p in plan if p.topic == "iotguard/dev/sim01/telemetry"]
    early = {n for t, n in tele if t < 60}
    late = {n for t, n in tele if t > 1400}
    assert early == late and len(early) == 1
    status = {len(p.payload) for p in plan if p.topic == "iotguard/dev/sim01/status"}
    assert len(status) == 1
