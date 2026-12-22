"""Dashboard tests (Streamlit AppTest, no browser, no broker).

A synthetic database is built from a seeded simulator plan and scored by the real LiveDetection code
(model fitted on synthetic normal plans), plus a small physical-hardware session, so the tests check
the pages against data with known content: no exceptions, the environment badge, incidents with the
responsible detector, hybrid severities, and environment separation in the Event History.
"""

import json
import os
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from iotguard.config import load_config
from iotguard.dashboard.common import alarm_episodes, incidents
from iotguard.testbed.detectors import STATUS_SCORED, fit_bundle, gate_rows
from iotguard.testbed.monitor import LiveDetection
from iotguard.testbed.replay import plan_windows
from iotguard.testbed.simulator import Injection, build_plan, build_session, session_seed
from iotguard.testbed.storage import Storage
from iotguard.testbed.topics import TopicSchema

ROOT = Path(__file__).resolve().parents[1]
T0 = 1_900_000_000.0


def _gated(cfg, rows):
    d = cfg["detection"]
    st = gate_rows(rows, d["warmup_windows"], d["inactive_after_windows"])
    return [r for r, s in zip(rows, st) if s == STATUS_SCORED]


def _record(cfg, store, bundle, name, kind, plan, t0):
    topics = TopicSchema.from_config(cfg)
    sid = store.create_session(name, kind, 5.0, 1.0, started=t0)
    msgs, gts = [], []
    for p in plan:
        k, dev, _ = topics.parse(p.topic)
        msgs.append((sid, t0 + p.t, p.topic, k, dev, int(topics.is_allowed(p.topic)), len(p.payload), p.payload))
        if k == "control":
            b = json.loads(p.payload)
            gts.append((sid, t0 + p.t, dev, b["scenario"], b["event"]))
    store.insert_messages(msgs)
    store.insert_ground_truth(gts)
    rows = plan_windows(cfg, plan, t0=t0)
    store.insert_windows(sid, rows)
    out = {"scores": [], "events": []}
    det = LiveDetection(bundle, cfg, lambda item: out[item[0]].extend(item[1]), lambda payload: None, lambda: sid)
    by_t = {}
    for r in rows:
        by_t.setdefault(r["t_end"], []).append(r)
    for t in sorted(by_t):
        det.on_windows(t, by_t[t])
    det.close(0.0)
    store.insert_scores(out["scores"])
    store.insert_events(out["events"])
    store.end_session(sid, t0 + plan[-1].t)
    store.commit()
    return sid


@pytest.fixture(scope="module")
def dash_env(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("dash")
    text = (ROOT / "configs/testbed.toml").read_text(encoding="utf-8")
    text = text.replace('db_path = "data/testbed/iotguard.db"', f'db_path = "{(tmp / "dash.db").as_posix()}"')
    cfg_path = tmp / "testbed.toml"
    cfg_path.write_text(text, encoding="utf-8")
    cfg = load_config(cfg_path)
    train = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "dash_train", 600)[0]))
    cal = _gated(cfg, plan_windows(cfg, build_session(cfg, "normal", "dash_cal", 300)[0]))
    bundle = fit_bundle(train, cal, profile="sim", window_s=5.0, step_s=1.0, det_cfg=cfg["detection"], seed=42,
                        training_meta={"train_sessions": [], "calibration_sessions": []})
    store = Storage(tmp / "dash.db")
    plan = build_plan(cfg, 150.0, [Injection("high_rate", "sim02", 40.0, 20.0), Injection("unexpected_topic", "sim01", 90.0, 20.0)],
                      session_seed(42, "dash_sim"))
    sim_sid = _record(cfg, store, bundle, "sim_demo_test", "sim_demo", plan, T0)
    hw_cfg = {**cfg, "simulator": {**cfg["simulator"], "devices": ["node01", "node02"]}}
    hw_plan = build_plan(hw_cfg, 90.0, [Injection("large_payload", "node02", 30.0, 20.0)], session_seed(42, "dash_hw"))
    hw_sid = _record(hw_cfg, store, bundle, "hw_demo_test", "hw_demo", hw_plan, T0 + 10_000)
    store.close()
    old = {k: os.environ.get(k) for k in ("IOTGUARD_DASHBOARD_CONFIG", "IOTGUARD_RUN_STATE")}
    os.environ["IOTGUARD_DASHBOARD_CONFIG"] = str(cfg_path)
    os.environ["IOTGUARD_RUN_STATE"] = str(tmp / "no_demo_running.json")
    yield {"cfg": cfg, "db": tmp / "dash.db", "sim_sid": sim_sid, "hw_sid": hw_sid}
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def _page(mod: str) -> AppTest:
    at = AppTest.from_string(f"from iotguard.dashboard import {mod}\n{mod}.render()", default_timeout=90)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_incident_pairing_and_hybrid_severity(dash_env):
    store = Storage(dash_env["db"])
    ev = pd.DataFrame(store.events(dash_env["sim_sid"]))
    store.close()
    inc = incidents(ev)
    assert len(inc) and set(inc["recovery"]) == {"recovered"}                  # close() closed every incident
    ut = inc[(inc["device_id"] == "sim01") & (inc["detector"] == "rule_allowlist")]
    assert len(ut) >= 1 and set(ut["severity"]) == {"warning"}                 # rule -> yellow, never red
    hr = inc[(inc["device_id"] == "sim02") & (inc["severity"] == "alarm")]
    assert len(hr) >= 1                                                        # sustained high_rate escalated to red
    assert (ev["phase"] == "escalate").any()
    assert set(inc["severity"]) <= {"logged", "warning", "alarm"}
    eps = alarm_episodes(ev, None)
    assert {"alarm", "warning"} <= set(eps["state"])


def test_live_page_recorded_session(dash_env):
    at = _page("live")
    assert at.title[0].value == "Live Security Monitor"
    badges = " ".join(m.value for m in at.markdown)
    assert "SIMULATION" in badges or "PHYSICAL HARDWARE" in badges
    assert "RECORDED" in badges                                                # no launcher run: not live
    labels = {m.label: m.value for m in at.metric}
    assert "Topic violations (session)" in labels
    assert any("Simulation controls" == s.value for s in at.subheader)
    # select the simulated session explicitly and check its violations count is the planned unexpected-topic traffic
    at.sidebar.selectbox[0].select(dash_env["sim_sid"]).run()
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert int(labels["Topic violations (session)"]) >= 15
    assert "SIMULATION" in " ".join(m.value for m in at.markdown)


def test_event_history_separates_environments(dash_env):
    at = _page("history")
    assert at.sidebar.radio[0].value == "sim"
    df = at.dataframe[0].value
    assert len(df) and set(df["session"]) == {"sim_demo_test"}
    assert {"Topic allowlist rule"} <= set(df["detector"])
    at.sidebar.radio[0].set_value("hw").run()
    assert not at.exception
    df = at.dataframe[0].value
    assert len(df) and set(df["session"]) == {"hw_demo_test"} and set(df["device_id"]) <= {"node01", "node02"}
    # filters: severity alarm only
    at.multiselect(key="hist_sev").set_value(["alarm"]).run()
    df = at.dataframe[0].value
    assert set(df["severity"]) <= {"alarm"}


def test_offline_page_renders(dash_env):
    at = _page("offline")
    assert at.title[0].value == "Offline Experiments"
    assert len(at.tabs) >= 3


def test_model_comparison_one_panel_per_scheme():
    """Regression: S2 traces were drawn into the S1 panel (missing row/col) and the legend covered the S2 title."""
    from iotguard.dashboard.offline import METRICS, model_comparison_figure
    rows = [{"scheme": s, "feature_set": f, "model": mo, "f1_macro": 0.5 + 0.01 * i, "fpr": 0.1, "recall": 0.9,
             "infer_ms_per_1k": 1.0, "fit_time_s": 1.0}
            for i, (s, f, mo) in enumerate((s, f, mo) for s in ("S1_random", "S2_capture")
                                           for f in ("F0_full", "F1_no_window_count", "F2_no_shortcuts")
                                           for mo in ("dummy", "decision_tree", "random_forest", "xgboost"))]
    m = pd.DataFrame(rows)
    for metric in METRICS:
        fig = model_comparison_figure(m, metric)
        assert len(fig.data) == 8
        axes = [(t.xaxis, t.yaxis) for t in fig.data]
        assert axes[:4] == [("x", "y")] * 4 and axes[4:] == [("x2", "y2")] * 4   # S1 traces left, S2 traces right
        assert [t.showlegend for t in fig.data] == [True] * 4 + [False] * 4      # one legend entry per model
        assert fig.layout.legend.y < 0                                           # legend below the panels
        want = (m[(m["scheme"] == "S2_capture") & (m["model"] == "dummy")]
                .set_index("feature_set").reindex(["F0_full", "F1_no_window_count", "F2_no_shortcuts"])[metric])
        assert list(fig.data[4].y) == list(want)                                 # S2 panel shows S2 values
