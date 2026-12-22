"""Page 2 - Offline Experiments: Experiment A (CICIoT2023 offline NIDS) and the replay evaluations of
Experiment B (MQTT testbed; simulated and physical results in separate tabs, never pooled).

All values are read from results/ (written by the pipelines); this page only re-plots them.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from iotguard.config import project_path
from iotguard.dashboard.common import DETECTOR_COLOR, DETECTOR_LABEL, INK2, plot_layout
from iotguard.offline.figures import CATEGORY_ORDER, FS_LABEL, FS_ORDER, MODEL_LABEL, MODEL_ORDER, SCHEME_LABEL, THEMES

OFFLINE = project_path("results/offline/final")
TESTBED = project_path("results/testbed")
MODEL_COLOR = THEMES["dark"]["models"]
POLICY_COLOR = {"original": "#8b949e", "hybrid": "#e24d8b"}
METRICS = {"f1_macro": ("Macro-F1", False), "fpr": ("False-positive rate (benign flagged)", False),
           "recall": ("Recall (attack)", False), "infer_ms_per_1k": ("Inference time (ms / 1k rows)", True),
           "fit_time_s": ("Fit time (s)", True)}


@st.cache_data(show_spinner=False)
def _csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


@st.cache_data(show_spinner=False)
def _json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _exists(*parts) -> bool:
    return all((OFFLINE / p).exists() for p in parts)


def _legend_below(fig, b: int = 70):
    """Horizontal legend under the plot: the default top-right legend collides with subplot titles."""
    fig.update_layout(legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.14, yanchor="top",
                                  bgcolor="rgba(0,0,0,0)"),
                      margin=dict(l=10, r=10, t=40, b=b))
    return fig


# ----------------------------------------------------------------------------- Experiment A
def model_comparison_figure(m: pd.DataFrame, metric: str) -> go.Figure:
    """One panel per split scheme (S1, S2), grouped bars per feature set and model.

    Every trace is placed explicitly in its scheme's panel (row/col); without that Plotly puts all traces in the
    first panel and the second panel stays empty.
    """
    label, log = METRICS[metric]
    schemes = [s for s in SCHEME_LABEL if s in set(m["scheme"])]
    fig = make_subplots(rows=1, cols=len(schemes), subplot_titles=[SCHEME_LABEL[s] for s in schemes],
                        shared_yaxes=True, horizontal_spacing=0.05)
    for j, s in enumerate(schemes, 1):
        for model in MODEL_ORDER:
            g = m[(m["scheme"] == s) & (m["model"] == model)].set_index("feature_set").reindex(FS_ORDER)
            fig.add_bar(x=[FS_LABEL[f] for f in FS_ORDER], y=g[metric], name=MODEL_LABEL[model],
                        marker_color=MODEL_COLOR[model], showlegend=j == 1, legendgroup=model,
                        hovertemplate="%{x}<br>" + MODEL_LABEL[model] + ": %{y:.4f}<extra></extra>", row=1, col=j)
    plot_layout(fig, height=420, ytitle=label)
    for j in range(2, len(schemes) + 1):
        fig.update_yaxes(title_text=None, row=1, col=j)
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.06, hovermode="closest")
    _legend_below(fig)
    if log:
        fig.update_yaxes(type="log")
    return fig


def experiment_a():
    if not _exists("metrics.csv", "run_info.json"):
        st.info("No final offline results yet (results/offline/final). Run the Phase 1 pipeline first.")
        return
    m = _csv(str(OFFLINE / "metrics.csv"))
    info = _json(str(OFFLINE / "run_info.json"))
    prep = _json(str(OFFLINE / "prepare_report.json")) if _exists("prepare_report.json") else {}
    dedup = _json(str(OFFLINE / "dedup_report.json")) if _exists("dedup_report.json") else {}
    split = _json(str(OFFLINE / "split_report.json")) if _exists("split_report.json") else {}

    c = st.columns(4)
    c[0].metric("CSV rows in full release", f"{prep.get('total_rows_full_dataset', 0):,}")
    c[1].metric("Sampled rows (uniform rate)", f"{prep.get('sampled_rows', 0):,}")
    c[2].metric("After cleaning + dedup", f"{dedup.get('dedup', {}).get('rows_out', 0):,}")
    c[3].metric("Test rows per scheme", " / ".join(f"{int(n):,}" for n in m.groupby("scheme")["n_test"].first()))
    st.caption(f"Run {info.get('started_utc', '?')} · seed {info.get('seed')} · scikit-learn "
               f"{info.get('environment', {}).get('sklearn')} · XGBoost {info.get('environment', {}).get('xgboost')} · "
               "binary task, positive class = attack · models and thresholds chosen on validation only; test evaluated once.")

    t1, t2, t3, t4, t5, t6 = st.tabs(["Model comparison", "S1 vs S2 split", "Confusion matrices", "Feature ablation",
                                      "Per category", "Methodology & limitations"])
    with t1:
        metric = st.radio("Metric", list(METRICS), horizontal=True, format_func=lambda k: METRICS[k][0], key="a_metric")
        st.plotly_chart(model_comparison_figure(m, metric), width="stretch")
        show = m[["scheme", "feature_set", "model", "n_features", "f1_macro", "accuracy", "precision", "recall", "fpr",
                  "fnr", "roc_auc", "fit_time_s", "infer_ms_per_1k"]]
        st.dataframe(show, hide_index=True, width="stretch", height=300,
                     column_config={k: st.column_config.NumberColumn(format="%.4f") for k in
                                    ("f1_macro", "accuracy", "precision", "recall", "fpr", "fnr", "roc_auc")})
        st.caption("Inference time = median of 5 runs, CPU, per 1,000 rows (batch). Accuracy is shown but misleading "
                   "under the ~94-96 % attack majority; the majority-class dummy reaches it without learning anything.")
    with t2:
        p = m.pivot_table(index=["feature_set", "model"], columns="scheme", values=["f1_macro", "fpr"]).round(4)
        p.columns = [f"{a} {b}" for a, b in p.columns]
        if {"f1_macro S1_random", "f1_macro S2_capture"} <= set(p.columns):
            p["Δ macro-F1 (S2 − S1)"] = (p["f1_macro S2_capture"] - p["f1_macro S1_random"]).round(4)
        st.dataframe(p.reset_index(), hide_index=True, width="stretch")
        nd = split.get("checks", {})
        if nd:
            rows = [{"scheme": SCHEME_LABEL.get(s, s), "split": sp, "rows": v["rows"],
                     "share with rounded (3 s.f.) match in train": round(v["share"], 4)}
                    for s, d in nd.items() for sp, v in d.get("near_duplicate", {}).items()]
            st.markdown("**Near-duplicate overlap with the training split** (diagnostic, not removed):")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("S1 = random stratified split. S2 = hybrid capture-aware split: CSV files (captures) are assigned to "
                   "one split where a label has enough files, otherwise contiguous blocks within a file. Exact duplicates "
                   "cannot cross splits (deduplicated first); near-duplicates remain, so S2 is less optimistic than S1 but "
                   "is not a guarantee of generalisation to unseen networks. The two schemes also have different test "
                   "sets and class mixes, so their scores are not a paired comparison.")
    with t3:
        conf = _json(str(OFFLINE / "confusion_matrices.json"))
        c1, c2 = st.columns(2)
        s = c1.selectbox("Split scheme", list(SCHEME_LABEL), format_func=SCHEME_LABEL.get, key="a_cm_s")
        fs = c2.selectbox("Feature set", FS_ORDER, format_func=FS_LABEL.get, key="a_cm_f")
        cols = st.columns(4)
        for i, model in enumerate(MODEL_ORDER):
            mat = conf["matrices"].get(f"{s}|{fs}|{model}")
            if mat is None:
                continue
            a = np.array(mat, dtype=float)
            norm = a / a.sum(axis=1, keepdims=True)
            txt = [[f"{norm[r, c]:.3f}<br>({int(a[r, c]):,})" for c in range(2)] for r in range(2)]
            fig = go.Figure(go.Heatmap(z=norm, x=["pred benign", "pred attack"], y=["benign", "attack"], text=txt,
                                       texttemplate="%{text}", zmin=0, zmax=1, showscale=False,
                                       colorscale=[[0, "#161b22"], [1, "#2370cd"]]))
            fig.update_yaxes(autorange="reversed")
            cols[i].plotly_chart(plot_layout(fig, height=250, title=MODEL_LABEL[model]), width="stretch")
        st.caption("Row-normalised (each true class sums to 1); counts in brackets. " + conf.get("layout", ""))
    with t4:
        fsets = _json(str(OFFLINE / "feature_sets.json"))
        for s, sets in fsets.get("feature_sets", {}).items():
            f0, f1, f2 = (set(sets.get(k, [])) for k in FS_ORDER)
            st.markdown(f"**{SCHEME_LABEL.get(s, s)}** — F0: {len(f0)} features; F1 removes "
                        f"{', '.join(sorted(f0 - f1)) or 'nothing'}; F2 additionally removes "
                        f"{', '.join(sorted(f1 - f2)) or 'nothing (no single feature reached the shortcut threshold)'}.")
        audit = _csv(str(OFFLINE / "shortcut_audit.csv"))
        s = st.selectbox("Shortcut audit (single-feature depth-3 tree, validation macro-F1)", list(SCHEME_LABEL),
                         format_func=SCHEME_LABEL.get, key="a_audit_s")
        g = audit[audit["scheme"] == s].nlargest(15, "val_macro_f1").iloc[::-1]
        fig = go.Figure(go.Bar(x=g["val_macro_f1"], y=g["feature"], orientation="h", marker_color="#338ced"))
        thr = fsets.get("shortcut_threshold", 0.95)
        fig.add_vline(x=thr, line=dict(color="#f0585b", dash="dash"), annotation_text=f"shortcut threshold {thr}")
        st.plotly_chart(plot_layout(fig, height=420, ytitle=None), width="stretch")
        p = m.pivot_table(index=["scheme", "model"], columns="feature_set", values="f1_macro").round(4)
        st.dataframe(p.reset_index(), hide_index=True, width="stretch")
        st.caption("The ablation removes features that are a-priori window-count artefacts (F1) or strong single-feature "
                   "predictors on validation (F2). It reduces, but does not eliminate, the possibility of shortcut "
                   "learning: dataset-level artefacts can be spread over many features.")
    with t5:
        pl = _csv(str(OFFLINE / "per_label_test.csv"))
        c1, c2 = st.columns(2)
        s = c1.selectbox("Split scheme", list(SCHEME_LABEL), format_func=SCHEME_LABEL.get, key="a_cat_s")
        fs = c2.selectbox("Feature set", FS_ORDER, format_func=FS_LABEL.get, key="a_cat_f")
        g = pl[(pl["scheme"] == s) & (pl["feature_set"] == fs)].copy()
        g["correct"] = g["correct_rate"] * g["n_test"]
        agg = g.groupby(["category", "model"], as_index=False)[["correct", "n_test"]].sum()
        agg["rate"] = agg["correct"] / agg["n_test"]
        cats = [c for c in CATEGORY_ORDER if c in set(agg["category"])]
        n_by = agg.groupby("category")["n_test"].first()
        fig = go.Figure()
        for model in MODEL_ORDER:
            a = agg[agg["model"] == model].set_index("category").reindex(cats)
            fig.add_bar(x=[f"{c} (n={int(n_by[c]):,})" for c in cats], y=a["rate"], name=MODEL_LABEL[model],
                        marker_color=MODEL_COLOR[model])
        plot_layout(fig, height=380, ytitle="correctly classified (benign: specificity, attacks: recall)")
        fig.update_layout(barmode="group", hovermode="closest")
        st.plotly_chart(fig, width="stretch")
        st.caption("Small categories (Web, BruteForce) have few test rows: their rates are noisy.")
    with t6:
        st.markdown(f"""
* **Data:** CICIoT2023 CSV feature release (UNB CIC), all {prep.get('n_files', '?')} part files; seeded uniform-rate
  row sample (no class quotas), cleaned, then exact duplicates removed and conflicting-label groups dropped
  ({dedup.get('dedup', {}).get('conflicting_label_rows_removed', 0):,} rows) before splitting.
* **Splits:** S1 random stratified 70/15/15; S2 hybrid capture-aware (file- or block-disjoint). Same splits for every model.
* **Selection:** small predefined grids per model, chosen by validation macro-F1; each best configuration evaluated once on test.
* **Limitations:** rows are packet-window averages without capture/device identifiers or timestamps, so capture-level
  leakage cannot be excluded completely (near-duplicate overlap above); the attack majority makes accuracy uninformative;
  results describe this dataset and do not validate the MQTT testbed detectors (different data, layer and learning setup).
* Full write-up: `docs/methodology.md` (Experiment A) and `docs/data_provenance.md`.
""")


# ----------------------------------------------------------------------------- Experiment B (replay evaluation)
def experiment_b(profile: str):
    d = TESTBED / profile
    summ = d / "evaluation_summary.json"
    if not summ.exists():
        st.info(f"No {'simulated' if profile == 'sim' else 'physical hardware'} evaluation results yet "
                f"(results/testbed/{profile}/). " + ("Recorded on hardware day, see docs/hardware_day.md." if profile == "hw"
                                                      else "Run `python -m iotguard.testbed.evaluate --profile sim ...`."))
        return
    s = _json(str(summ))
    card = _json(str(d / "model_card.json")) if (d / "model_card.json").exists() else {}
    c = st.columns(4)
    c[0].metric("Model", s.get("model_id", "?"))
    c[1].metric("Evaluation sessions", len(s.get("sessions", [])))
    c[2].metric("Scenario events", int(sum(s.get("events_per_scenario", {}).values())))
    c[3].metric("Calibration windows", card.get("calibration", {}).get("isolation_forest", {}).get("n_calibration", "–"))
    st.caption("Sessions: " + ", ".join(x if isinstance(x, str) else x.get("session", "?") for x in s.get("sessions", []))
               + " · thresholds: " + ", ".join(f"{DETECTOR_LABEL.get(k, k)} {v:.4f}" for k, v in s.get("thresholds", {}).items()))
    tabs = st.tabs(["Alarm policies", "Detectors (events)", "Detectors (windows)", "False alarms", "Figures"])
    with tabs[0]:
        p = d / "policy_comparison.csv"
        if p.exists():
            pc = _csv(str(p))
            mode = st.radio("Timing", ["live", "replay"], horizontal=True, key=f"b_mode_{profile}",
                            help="live = alert emission times recorded by the monitor; replay = deterministic re-scoring")
            g = pc[pc["mode"] == mode].set_index("policy")
            k = st.columns(len(g) * 2)
            for i, (pol, r) in enumerate(g.iterrows()):
                k[2 * i].metric(f"{pol}: green time (no scenario)", f"{100 * r['green_share_no_scenario']:.1f} %")
                k[2 * i + 1].metric(f"{pol}: false episodes / device-h", f"{r['false_alarm_episodes_per_device_hour']:.1f}")
            fig = make_subplots(rows=1, cols=3, subplot_titles=["Event detection (any alarm / red)",
                                                                "Median latency to red (s)",
                                                                "Green time without scenario"])
            for pol, r in g.iterrows():
                col = POLICY_COLOR.get(pol, "#8b949e")
                fig.add_bar(x=["any alarm", "red"], y=[r["event_detection_alarm"], r["event_detection_red"]], name=pol,
                            marker_color=col, row=1, col=1, legendgroup=pol)
                fig.add_bar(x=[pol], y=[r["latency_red_median_s"]], marker_color=col, showlegend=False, row=1, col=2)
                fig.add_bar(x=[pol], y=[r["green_share_no_scenario"]], marker_color=col, showlegend=False, row=1, col=3)
            fig.add_hline(y=0.95, line=dict(color="#f5b72e", dash="dash"), annotation_text="95 % target", row=1, col=3)
            plot_layout(fig, height=360)
            fig.update_layout(barmode="group", hovermode="closest")
            _legend_below(fig)
            st.plotly_chart(fig, width="stretch")
            st.dataframe(pc, hide_index=True, width="stretch")
            if (d / "policy_by_scenario.csv").exists():
                st.dataframe(_csv(str(d / "policy_by_scenario.csv")), hide_index=True, width="stretch")
            st.caption("95 % green time is an engineering target, not a guarantee; values are measured on the listed "
                       "sessions only. 'No scenario' excludes each scenario interval plus window length and red latch.")
        else:
            st.caption("No policy comparison in this result set.")
    with tabs[1]:
        es = _csv(str(d / "event_summary.csv"))
        mode = st.radio("Timing", sorted(es["mode"].unique()), horizontal=True, key=f"b_es_{profile}")
        g = es[es["mode"] == mode]
        fig = go.Figure()
        for det in [*DETECTOR_COLOR, "any_detector"]:
            gd = g[g["detector"] == det]
            fig.add_bar(x=gd["scenario"], y=gd["detection_rate"], name=DETECTOR_LABEL.get(det, "any detector"),
                        marker_color=DETECTOR_COLOR.get(det, "#8b949e"))
        plot_layout(fig, height=330, ytitle="event detection rate")
        fig.update_layout(barmode="group", hovermode="closest")
        st.plotly_chart(fig, width="stretch")
        st.dataframe(g, hide_index=True, width="stretch")
    with tabs[2]:
        wm = _csv(str(d / "window_metrics.csv"))
        st.dataframe(wm, hide_index=True, width="stretch", height=420)
    with tabs[3]:
        st.dataframe(_csv(str(d / "false_alarms.csv")), hide_index=True, width="stretch")
        st.caption("normal_period = no scenario anywhere; other_device = an unaffected device while another device runs a scenario.")
    with tabs[4]:
        figs = sorted((d / "figures" / "dark").glob("*.png"))
        if not figs:
            st.caption("No figures.")
        for f in figs:
            st.image(str(f), caption=f.stem, width="stretch")


def render():
    st.title("Offline Experiments")
    st.caption("Two scientifically separate experiments. Experiment A (CICIoT2023, packet-window features) does not "
               "validate Experiment B (MQTT subscriber-level behaviour in our own testbed), and simulated and physical "
               "testbed results are reported separately.")
    a, b, c = st.tabs(["Experiment A — CICIoT2023 offline NIDS", "Experiment B — testbed evaluation (simulated)",
                       "Experiment B — testbed evaluation (physical hardware)"])
    with a:
        experiment_a()
    with b:
        experiment_b("sim")
    with c:
        experiment_b("hw")
    st.markdown(f"<div style='color:{INK2};font-size:.8rem'>Source files: results/offline/final, results/testbed/sim, "
                "results/testbed/hw</div>", unsafe_allow_html=True)
