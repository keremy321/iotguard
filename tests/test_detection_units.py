"""Unit tests for Phase 3A: gating, calibration/ties, detectors, alarm logic, evaluation labelling,
storage migration and live detection inside the monitor (no broker needed)."""

import json
import math
import sqlite3
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from iotguard.config import load_config
from iotguard.testbed.alarm import ALARM, NORMAL, STALE, WARNING, AlarmStateMachine, AlarmView, make_payload, offline_payload
from iotguard.testbed.detectors import (
    BASELINE, DETECTORS, IFOREST, RULE, STATUS_INACTIVE, STATUS_SCORED, STATUS_WARMUP, DetectorBundle, WindowGate,
    calibrate, fit_bundle, gate_rows, is_alert)
from iotguard.testbed.evaluate import event_results, label_windows
from iotguard.testbed.features import FEATURE_NAMES
from iotguard.testbed.monitor import Monitor
from iotguard.testbed.replay import plan_windows
from iotguard.testbed.simulator import build_session
from iotguard.testbed.storage import Storage

CFG = load_config("configs/testbed.toml")
DET = CFG["detection"]


def _gated(rows):
    st = gate_rows(rows, DET["warmup_windows"], DET["inactive_after_windows"])
    return [r for r, s in zip(rows, st) if s == STATUS_SCORED]


@pytest.fixture(scope="module")
def bundle():
    train = _gated(plan_windows(CFG, build_session(CFG, "normal", "unit_train", 600)[0]))
    cal = _gated(plan_windows(CFG, build_session(CFG, "normal", "unit_cal", 300)[0]))
    return fit_bundle(train, cal, profile="sim", window_s=5.0, step_s=1.0, det_cfg=DET, seed=42,
                      training_meta={"train_sessions": [], "calibration_sessions": []})


def _row(**kw):
    base = {"device_id": "sim01", "t_end": 100.0, "message_count": 5.0, "total_payload_bytes": 330.0,
            "mean_payload": 66.0, "std_payload": 0.5, "mean_iat": 1.0, "std_iat": 0.05, "unique_topics": 1.0,
            "unexpected_topic_ratio": 0.0}
    return {**base, **kw}


# ------------------------------------------------------------------ gating
def test_gate_warmup_empty_inactive_and_reactivation():
    g = WindowGate(warmup_windows=5, inactive_after_windows=10)
    seq = [g.status("d", 1) for _ in range(7)]
    assert seq == [STATUS_WARMUP] * 5 + [STATUS_SCORED] * 2
    silent = [g.status("d", 0) for _ in range(12)]
    assert silent[:9] == [STATUS_SCORED] * 9           # empty windows are scored (silence 5..13 s)
    assert silent[9:] == [STATUS_INACTIVE] * 3          # from the 10th empty window on: inactive
    back = [g.status("d", 1) for _ in range(6)]
    assert back == [STATUS_WARMUP] * 5 + [STATUS_SCORED]  # re-appearing device warms up again
    assert g.status("other", 1) == STATUS_WARMUP         # per-device state


def test_gate_rows_orders_by_time_per_device():
    rows = [{"device_id": "a", "t_end": float(t), "message_count": 1} for t in range(10, 0, -1)]
    st = gate_rows(rows, 5, 10)
    assert [s for r, s in sorted(zip(rows, st), key=lambda x: x[0]["t_end"])] == ["warmup"] * 5 + ["scored"] * 5


# ------------------------------------------------------------------ thresholds and ties
def test_calibration_uses_observed_quantile_and_strict_comparison():
    scores = np.arange(1, 201, dtype=float)
    c = calibrate(scores, 0.99, 1e-9)
    assert c["threshold"] == 199.0                       # method="higher": an observed score
    assert c["calibration_alert_rate"] == pytest.approx(1 / 200)
    assert not is_alert(199.0, 199.0, 1e-9)              # tie -> no alert
    assert is_alert(199.5, 199.0, 1e-9)


def test_constant_calibration_scores():
    c = calibrate(np.full(500, 2.0), 0.99, 1e-9)
    assert c["constant_scores"] and c["threshold"] == 2.0 and c["calibration_alert_rate"] == 0.0
    assert not is_alert(2.0 + 1e-12, 2.0, 1e-9)          # within tolerance -> tie
    assert is_alert(2.1, 2.0, 1e-9)


def test_calibration_rejects_empty_or_nonfinite():
    with pytest.raises(ValueError):
        calibrate(np.array([]), 0.99, 1e-9)
    with pytest.raises(ValueError):
        calibrate(np.array([1.0, np.nan]), 0.99, 1e-9)


# ------------------------------------------------------------------ detectors
def test_bundle_calibration_and_zero_variance(bundle):
    assert "unexpected_topic_ratio" in bundle.zero_variance
    assert FEATURE_NAMES.index("unexpected_topic_ratio") not in bundle.if_columns
    for d in (BASELINE, IFOREST):
        assert bundle.calibration[d]["calibration_alert_rate"] <= 0.01 + 1e-12
    assert np.all(np.isfinite(bundle.z_sigma)) and np.all(bundle.z_sigma > 0)


def test_rule_and_zero_variance_feature(bundle):
    s = bundle.score([_row(), _row(unexpected_topic_ratio=0.2)])
    a = bundle.alerts(s)
    assert s[RULE].tolist() == [0.0, 1.0] and a[RULE].tolist() == [False, True]
    assert np.isfinite(s[BASELINE][1]) and a[BASELINE][1]   # zero-variance feature: huge but finite z


def test_missing_values_are_imputed_and_flagged(bundle):
    s = bundle.score([_row(mean_payload=math.nan), _row(std_iat=math.inf)])
    assert s["imputed"].tolist() == [True, True]
    assert all(np.all(np.isfinite(s[d])) for d in DETECTORS)


def test_empty_window_scores_as_anomalous(bundle):
    empty = _row(message_count=0.0, total_payload_bytes=0.0, mean_payload=0.0, std_payload=0.0, mean_iat=5.0,
                 std_iat=0.0, unique_topics=0.0)
    a = bundle.alerts(bundle.score([empty]))
    assert a[BASELINE][0] and a[IFOREST][0] and not a[RULE][0]


def test_high_rate_window_alerts(bundle):
    burst = _row(message_count=100.0, total_payload_bytes=6600.0, mean_iat=0.05, std_iat=0.005)
    a = bundle.alerts(bundle.score([burst]))
    assert a[BASELINE][0] and a[IFOREST][0]


def test_bundle_roundtrip(bundle, tmp_path):
    p = tmp_path / "m" / "detectors.joblib"
    bundle.save(p)
    b2 = DetectorBundle.load(p)
    rows = [_row(), _row(message_count=50.0)]
    for d in DETECTORS:
        assert np.array_equal(bundle.score(rows)[d], b2.score(rows)[d])
    assert b2.model_id == bundle.model_id


# ------------------------------------------------------------------ alarm logic
def test_alarm_state_machine_priority_and_latch():
    m = AlarmStateMachine(red_latch_s=10, yellow_latch_s=5)
    assert m.state(0)[0] == NORMAL
    m.record_alert(BASELINE, "sim01", 100.0)
    assert m.state(101)[:2] == (WARNING, [BASELINE])
    m.record_alert(IFOREST, "sim02", 102.0)
    st, src, dev = m.state(103)
    assert st == ALARM and src == [IFOREST] and dev == ["sim02"]
    assert m.state(111.9)[0] == ALARM and m.state(112.0)[0] == NORMAL   # baseline latch already expired at 105


def test_alarm_view_semantics():
    v = AlarmView(stale_after_s=6)
    assert v.display(0) == STALE                                         # nothing yet
    v.on_connect()
    v.on_message(make_payload(NORMAL, 7, "b1", 0, 2), retained=True, now=0.0)
    assert v.display(0.1) == STALE and v.ignored["retained"] == 1        # retained green is not trusted
    v.on_message(make_payload(NORMAL, 8, "b1", 1, 2), retained=False, now=1.0)
    assert v.display(1.5) == "green"
    v.on_message(make_payload(ALARM, 8, "b1", 2, 2), retained=False, now=2.0)
    assert v.display(2.0) == "green" and v.ignored["old_seq"] == 1       # duplicate seq ignored
    v.on_message(make_payload(ALARM, 9, "b1", 3, 2), retained=False, now=3.0)
    assert v.display(3.0) == "red"
    v.on_message(make_payload(WARNING, 1, "b2", 4, 2), retained=False, now=4.0)
    assert v.display(4.0) == "yellow"                                    # new monitor boot: seq restarts
    assert v.display(10.01) == STALE and v.reason == "heartbeat timeout"  # > 6 s without live message
    v.on_message(make_payload(NORMAL, 2, "b2", 11, 2), retained=False, now=11.0)
    assert v.display(11.0) == "green"
    v.on_message(offline_payload("b2", "lwt"), retained=True, now=12.0)  # retained offline IS accepted
    assert v.display(12.0) == STALE and "lwt" in v.reason
    v.on_message(make_payload(NORMAL, 3, "b2", 13, 2), retained=False, now=13.0)
    v.on_disconnect()
    assert v.display(13.0) == STALE
    v.on_message(b"garbage", retained=False, now=14.0)
    assert v.ignored["malformed"] == 1


def test_alarm_view_without_retain_flag_needs_confirmation():
    """PubSubClient (node03) cannot see the retain flag: first message after connect is never trusted."""
    v = AlarmView(stale_after_s=6, retain_flag_available=False)
    v.on_connect()
    v.on_message(make_payload(NORMAL, 41, "b1", 0, 2), retained=False, now=0.0)   # maybe a stale retained copy
    assert v.display(0.0) == STALE and v.ignored["unconfirmed"] == 1
    v.on_message(make_payload(NORMAL, 42, "b1", 2, 2), retained=False, now=2.0)   # next live heartbeat
    assert v.display(2.0) == "green"
    v.on_message(offline_payload("b1", "lwt"), retained=False, now=3.0)
    v.on_message(make_payload(NORMAL, 1, "b2", 4, 2), retained=False, now=4.0)    # new monitor: confirm again
    assert v.display(4.0) == STALE
    v.on_message(make_payload(ALARM, 2, "b2", 5, 2), retained=False, now=5.0)
    assert v.display(5.0) == "red"
    v.on_connect()                                                                # reconnect resets trust
    v.on_message(make_payload(NORMAL, 3, "b2", 6, 2), retained=False, now=6.0)
    assert v.ignored["unconfirmed"] == 3


# ------------------------------------------------------------------ evaluation labelling
def _win(device, ends):
    return pd.DataFrame([{"session": "s", "device_id": device, "t_end": float(e)} for e in ends])


def test_labels_are_device_specific():
    ivs = [{"session": "s", "device_id": "sim02", "scenario": "high_rate", "start": 100.0, "end": 120.0}]
    win = pd.concat([_win("sim01", range(95, 131)), _win("sim02", range(95, 131))], ignore_index=True)
    lab = label_windows(win, ivs, 5.0, 0.5).set_index(["device_id", "t_end"])
    assert lab.loc[("sim02", 110.0), "label"] == "anomalous"
    assert lab.loc[("sim02", 101.0), "label"] == "transition"        # 1 s of 5 s overlaps
    assert lab.loc[("sim02", 103.0), "label"] == "anomalous"         # 3 s of 5 s
    assert lab.loc[("sim02", 100.0), "label"] == "normal"            # (95, 100] does not overlap [100, 120]
    assert lab.loc[("sim02", 124.0), "label"] == "transition"
    assert lab.loc[("sim01", 110.0), "label"] == "normal" and lab.loc[("sim01", 110.0), "concurrent"]
    assert not lab.loc[("sim01", 130.0), "concurrent"]


def test_event_detection_requires_affected_device_and_uses_emission_time():
    ivs = [{"session": "s", "device_id": "sim02", "scenario": "high_rate", "start": 100.0, "end": 120.0}]
    win = pd.concat([_win("sim01", range(95, 131)), _win("sim02", range(95, 131))], ignore_index=True)
    win = label_windows(win, ivs, 5.0, 0.5)
    for d in (*DETECTORS, "any_detector"):
        for mode in ("live", "replay"):
            win[f"{mode}_alert_{d}"] = False
        win[f"live_emitted_{d}"] = win["t_end"] + 0.05
    # only an unrelated device alerts during the event -> not detected
    win.loc[(win["device_id"] == "sim01") & (win["t_end"] == 105.0), ["replay_alert_isolation_forest", "live_alert_isolation_forest"]] = True
    ev = event_results(win, ivs, 5.0, {d: 0.01 for d in (*DETECTORS, "any_detector")}).set_index(["detector", "mode"])
    assert not ev.loc[(IFOREST, "replay"), "detected"] and ev.loc[(IFOREST, "replay"), "alerts_on_other_devices"] == 1
    # affected device alerts at t_end 103 -> replay latency 3.0, live latency 3.05 (emission time)
    win.loc[(win["device_id"] == "sim02") & (win["t_end"] >= 103.0) & (win["t_end"] <= 110.0),
            ["replay_alert_isolation_forest", "live_alert_isolation_forest"]] = True
    ev = event_results(win, ivs, 5.0, {d: 0.01 for d in (*DETECTORS, "any_detector")}).set_index(["detector", "mode"])
    assert ev.loc[(IFOREST, "replay"), "latency_s"] == pytest.approx(3.0)
    assert ev.loc[(IFOREST, "live"), "latency_s"] == pytest.approx(3.05)
    n = ev.loc[(IFOREST, "replay"), "n_windows"]
    assert n == 24 and ev.loc[(IFOREST, "replay"), "chance_level"] == pytest.approx(1 - 0.99 ** n)


# ------------------------------------------------------------------ storage migration
def test_storage_migrates_empty_phase2_tables(tmp_path):
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE scores (session_id INTEGER, device_id TEXT, t_end REAL, detector TEXT, score REAL, "
                "threshold REAL, is_alert INTEGER)")
    con.commit()
    con.close()
    s = Storage(p)
    cols = [r[1] for r in s.conn.execute("PRAGMA table_info(scores)")]
    assert "emitted_at" in cols and "status" in cols
    s.close()


def test_storage_refuses_old_tables_with_data(tmp_path):
    p = tmp_path / "old2.db"
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE events (id INTEGER, session_id INTEGER, time REAL, source TEXT)")
    con.execute("INSERT INTO events VALUES (1, 1, 0.0, 'x')")
    con.commit()
    con.close()
    with pytest.raises(RuntimeError):
        Storage(p)


# ------------------------------------------------------------------ live detection in the monitor (no broker)
def _drain(q):
    out = []
    while not q.empty():
        out.append(q.get_nowait())
    return out


def test_monitor_live_detection_scores_events_and_alarm(bundle, tmp_path, monkeypatch):
    published = []
    mon = Monitor(CFG, "unit_live", "test", str(tmp_path / "m.db"), detectors=bundle)
    mon.session_id = 1
    monkeypatch.setattr(mon, "_publish_alarm", lambda payload: published.append(json.loads(payload)))
    mon.detection.publish = mon._publish_alarm
    clock = {"t": 5000.0}
    monkeypatch.setattr("iotguard.testbed.monitor.time.time", lambda: clock["t"])

    def send(topic, n=1, size=66):
        for _ in range(n):
            mon._on_message(None, None, SimpleNamespace(topic=topic, payload=b"x" * size))

    for k in range(12):                       # 12 s of normal 1 Hz telemetry
        clock["t"] = 5000.0 + k + 0.5
        send("iotguard/dev/sim01/telemetry")
        mon._compute_tick(5001.0 + k)
    for k in range(6):                        # 6 s of 20 msg/s
        clock["t"] = 5012.0 + k + 0.5
        send("iotguard/dev/sim01/telemetry", n=20)
        mon._compute_tick(5013.0 + k)
    items = _drain(mon._q)
    scores = [r for it in items if it[0] == "scores" for r in it[1]]
    events = [r for it in items if it[0] == "events" for r in it[1]]
    statuses = [r[4] for r in scores if r[3] == IFOREST]
    assert statuses[:5] == [STATUS_WARMUP] * 5 and statuses[5] == STATUS_SCORED
    assert all(r[5] is None for r in scores if r[4] != STATUS_SCORED)
    assert any(r[3] == IFOREST and r[7] == 1 for r in scores)                  # IF alert during the burst
    assert all(r[9] == pytest.approx(clock["t"]) or r[9] < clock["t"] for r in scores)  # emitted_at recorded
    assert any(e[3] == IFOREST and e[5] == "open" for e in events)
    states = [p["state"] for p in published]
    assert states[0] == NORMAL and ALARM in states
    assert [p["seq"] for p in published] == sorted({p["seq"] for p in published})
    # incidents are closed on shutdown
    mon.detection.close(clock["t"])
    closes = [r for it in _drain(mon._q) if it[0] == "events" for r in it[1] if r[5] == "close"]
    assert closes


# ------------------------------------------------------------------ alarm policy (hybrid / original)
from iotguard.testbed.alarm import AlarmPolicy  # noqa: E402

_ACFG = {"red_latch_s": 10.0, "yellow_latch_s": 5.0, "yellow_consecutive": 2, "red_consecutive": 3}


def _feed(pol, seq, device="sim01", start=100.0):
    """seq: list of dicts of alerts per consecutive window; returns triggers per window."""
    return [pol.observe(device, start + k, True, a, start + k) for k, a in enumerate(seq)]


def test_hybrid_policy_consecutive_alerts():
    pol = AlarmPolicy({**_ACFG, "policy": "hybrid"}, 1.0)
    trig = _feed(pol, [{BASELINE: True}, {BASELINE: True}, {BASELINE: True}, {}])
    assert trig[0] == []                                          # isolated alert: logged only
    assert trig[1] == [("warning", BASELINE, 2)]
    assert trig[2] == [("alarm", BASELINE, 3)]
    assert pol.state(102.5)[0] == ALARM and pol.state(112.0)[0] == NORMAL


def test_hybrid_policy_isolated_alerts_keep_green_and_runs_need_same_detector():
    pol = AlarmPolicy({**_ACFG, "policy": "hybrid"}, 1.0)
    trig = _feed(pol, [{IFOREST: True}, {BASELINE: True}, {IFOREST: True}, {BASELINE: True}])
    assert all(t == [] for t in trig) and pol.state(104.0)[0] == NORMAL


def test_hybrid_policy_rule_is_yellow_at_once_and_never_red():
    pol = AlarmPolicy({**_ACFG, "policy": "hybrid"}, 1.0)
    trig = _feed(pol, [{RULE: True}] * 5)
    assert all(t == [("warning", RULE, k + 1)] for k, t in enumerate(trig))
    assert pol.state(104.5)[0] == WARNING


def test_hybrid_policy_runs_reset_on_gap_unscored_window_or_other_device():
    pol = AlarmPolicy({**_ACFG, "policy": "hybrid"}, 1.0)
    pol.observe("sim01", 100.0, True, {IFOREST: True}, 100.0)
    pol.observe("sim01", 101.0, False, {}, 101.0)                 # warm-up/inactive window resets
    assert pol.observe("sim01", 102.0, True, {IFOREST: True}, 102.0) == []
    assert pol.observe("sim01", 104.0, True, {IFOREST: True}, 104.0) == []   # missing window (gap) resets
    assert pol.observe("sim02", 105.0, True, {IFOREST: True}, 105.0) == []   # other device has its own run
    assert pol.observe("sim01", 105.0, True, {IFOREST: True}, 105.0) == [("warning", IFOREST, 2)]


def test_original_policy_single_alerts():
    pol = AlarmPolicy({**_ACFG, "policy": "original"}, 1.0)
    assert _feed(pol, [{IFOREST: True}])[0] == [("alarm", IFOREST, 1)]
    pol2 = AlarmPolicy({**_ACFG, "policy": "original"}, 1.0)
    assert _feed(pol2, [{BASELINE: True}])[0] == [("warning", BASELINE, 1)]


def test_policy_config_validation():
    with pytest.raises(ValueError):
        AlarmPolicy({**_ACFG, "policy": "magic"}, 1.0)
    with pytest.raises(ValueError):
        AlarmPolicy({**_ACFG, "yellow_consecutive": 4}, 1.0)
