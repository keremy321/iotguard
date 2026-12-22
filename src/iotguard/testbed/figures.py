"""Evaluation figures for the MQTT testbed (PNG 300 dpi, light + dark) and a markdown table view.

Detector colours are fixed across figures: rule = categorical slot 1, z-score baseline = slot 2,
Isolation Forest = slot 3, "any detector" = neutral gray. Only real evaluation outputs are plotted.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from iotguard.offline.figures import THEMES, new_fig, save, style  # noqa: E402
from iotguard.testbed.detectors import BASELINE, IFOREST, RULE  # noqa: E402

ANY = "any_detector"
DET_ORDER = [RULE, BASELINE, IFOREST, ANY]
DET_LABEL = {RULE: "Topic allowlist rule", BASELINE: "z-score baseline", IFOREST: "Isolation Forest",
             ANY: "Any detector (alarm)"}
SCEN_ORDER = ["high_rate", "large_payload", "unexpected_topic", "irregular_interval"]
SCEN_LABEL = {"high_rate": "High rate", "large_payload": "Large payload", "unexpected_topic": "Unexpected topic",
              "irregular_interval": "Irregular interval"}
SHORT_LABEL = {"high_rate": "rate", "large_payload": "payload", "unexpected_topic": "topic", "irregular_interval": "irregular"}


def det_colors(t):
    c = t["cats"]
    return {RULE: c[0], BASELINE: c[1], IFOREST: c[2], ANY: t["models"]["dummy"]}


def _legend(ax, t, **kw):
    leg = ax.legend(fontsize=7.5, frameon=False, **kw)
    for txt in leg.get_texts():
        txt.set_color(t["ink"])
    return leg


def bars_by_scenario(df, t, value, ylabel, title, n_col=None, ylim=(0, 1.05)):
    colors = det_colors(t)
    scen = [s for s in SCEN_ORDER if s in set(df["scenario"])]
    fig, ax = new_fig(t, 1, 1, (8.2, 3.4))
    w = 0.19
    x = np.arange(len(scen))
    for i, d in enumerate(DET_ORDER):
        vals = [df.loc[(df["scenario"] == s) & (df["detector"] == d), value].squeeze() for s in scen]
        ax.bar(x + (i - 1.5) * (w + 0.015), vals, w, color=colors[d], label=DET_LABEL[d], edgecolor=t["surface"], linewidth=0.8)
    if "chance_level_mean" in df:
        for i, d in enumerate(DET_ORDER):
            ch = [df.loc[(df["scenario"] == s) & (df["detector"] == d), "chance_level_mean"].squeeze() for s in scen]
            xc = x + (i - 1.5) * (w + 0.015)
            ax.hlines(ch, xc - w / 2, xc + w / 2, color=t["ink"], linewidth=1.6, zorder=3,
                      label="Chance level (false alerts alone)" if i == 0 else None)
    labels = [SCEN_LABEL[s] + (f"\n(n={int(df.loc[df['scenario'] == s, n_col].iloc[0])})" if n_col else "") for s in scen]
    ax.set_xticks(x, labels)
    ax.set_ylim(*ylim)
    ax.set_ylabel(ylabel, fontsize=8.5)
    style(ax, t)
    _legend(ax, t, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


def latency_chart(ev, t):
    colors = det_colors(t)
    scen = [s for s in SCEN_ORDER if s in set(ev["scenario"])]
    fig, axes = new_fig(t, 1, len(scen), (2.6 * len(scen) + 1.6, 3.4), sharey=True, squeeze=False)
    for ax, s in zip(axes[0], scen):
        for i, d in enumerate(DET_ORDER):
            for j, mode in enumerate(("live", "replay")):
                v = ev[(ev["scenario"] == s) & (ev["detector"] == d) & (ev["mode"] == mode) & ev["detected"]]["latency_s"]
                xs = np.full(len(v), i + (j - 0.5) * 0.3)
                ax.scatter(xs, v, s=26, color=colors[d] if mode == "live" else t["surface"],
                           edgecolor=colors[d], linewidth=1.2, zorder=3,
                           label=("live (emission time)" if mode == "live" else "replay (window end)") if (i == 0 and s == scen[0]) else None)
                if len(v):
                    ax.hlines(np.median(v), i + (j - 0.5) * 0.3 - 0.12, i + (j - 0.5) * 0.3 + 0.12, color=t["ink"], linewidth=1.5, zorder=4)
        ax.set_xticks(range(len(DET_ORDER)), ["Rule", "z-score", "IF", "Any"], fontsize=8)
        ax.set_title(SCEN_LABEL[s], fontsize=9.5, loc="left")
        ax.set_xlim(-0.6, len(DET_ORDER) - 0.4)
        style(ax, t)
    axes[0][0].set_ylabel("Latency after scenario start (s)", fontsize=8.5)
    handles, labels = axes[0][0].get_legend_handles_labels()
    if handles:
        leg = axes[0][-1].legend(handles, labels, fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
        for txt in leg.get_texts():
            txt.set_color(t["ink"])
        for h, lab in zip(leg.legend_handles, labels):
            h.set_edgecolor(t["ink2"])
            h.set_facecolor(t["ink2"] if lab.startswith("live") else t["surface"])
    fig.suptitle("Detection latency per event (dots; bar = median). Undetected events are not shown",
                 x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


def false_alarm_chart(fa, t):
    colors = det_colors(t)
    ctx = [("normal_period", "Normal periods"), ("unaffected_device_during_scenario", "Unaffected devices\nduring a scenario")]
    fig, ax = new_fig(t, 1, 1, (6.8, 3.2))
    w = 0.19
    x = np.arange(len(ctx))
    for i, d in enumerate(DET_ORDER):
        vals = [fa.loc[(fa["context"] == c) & (fa["detector"] == d), "rate"].squeeze() * 100 for c, _ in ctx]
        ax.bar(x + (i - 1.5) * (w + 0.015), vals, w, color=colors[d], label=DET_LABEL[d], edgecolor=t["surface"], linewidth=0.8)
    ns = [int(fa.loc[fa["context"] == c, "n_windows"].iloc[0]) for c, _ in ctx]
    ax.set_xticks(x, [f"{lab}\n(n={n:,} windows)" for (_, lab), n in zip(ctx, ns)])
    ax.set_ylabel("Normal windows with an alert (%)", fontsize=8.5)
    style(ax, t)
    _legend(ax, t, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.suptitle("False alarms on normal windows (replay)", x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


STATUS = {"light": {0: "#1f9d55", 1: "#f2a600", 2: "#e5383b"}, "dark": {0: "#2fbf71", 1: "#f5b72e", 2: "#f0585b"}}


def timeline(win, ivs_session, bundle, t, session, cfg=None):
    colors = det_colors(t)
    df = win[win["session"] == session]
    devices = sorted(df["device_id"].unique())
    t0 = df["t_end"].min()
    strip = cfg is not None
    fig, axes = new_fig(t, len(devices) + strip, 1, (10, 1.9 * len(devices) + 0.6 + 0.5 * strip), sharex=True, squeeze=False,
                        gridspec_kw={"height_ratios": ([0.35] if strip else []) + [1] * len(devices)})
    if strip:
        from iotguard.testbed.evaluate import display_levels, policy_triggers
        a = cfg["alarm"]
        trig = policy_triggers(df, a, a.get("policy", "hybrid"), "replay", bundle.step_s)
        grid, lv = display_levels(trig, t0, df["t_end"].max(), a["red_latch_s"], a["yellow_latch_s"])
        ax0 = axes[0, 0]
        pal = STATUS["dark" if t["surface"] != "#ffffff" else "light"]
        edges = np.flatnonzero(np.diff(np.r_[-1, lv, -1]))
        for i0, i1 in zip(edges[:-1], edges[1:]):
            ax0.axvspan(grid[i0] - t0, grid[i1 - 1] - t0 + 0.1, color=pal[int(lv[i0])], linewidth=0)
        ax0.set_yticks([])
        ax0.set_ylabel(f"alarm\n({a.get('policy', 'hybrid')})", fontsize=8, rotation=0, ha="right", va="center")
        style(ax0, t, ygrid=False)
        axes = axes[1:]
    thr = bundle.thresholds[IFOREST]
    for ax, dev in zip(axes[:, 0], devices):
        d = df[df["device_id"] == dev].sort_values("t_end")
        x = d["t_end"] - t0
        for k, (_, iv) in enumerate(ivs_session[ivs_session["device_id"] == dev].sort_values("start").iterrows()):
            ax.axvspan(iv["start"] - t0, iv["end"] - t0, color=t["grid"], alpha=0.9, zorder=0, linewidth=0)
            ax.text((iv["start"] + iv["end"]) / 2 - t0, 1.0 + 0.09 * (k % 2), SHORT_LABEL[iv["scenario"]],
                    transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=7, color=t["ink2"])
        ax.plot(x, d[f"replay_score_{IFOREST}"], color=colors[IFOREST], linewidth=1.2, label="Isolation Forest score")
        ax.axhline(thr, color=t["ink2"], linewidth=0.9, linestyle=(0, (4, 3)), label="IF threshold (calibrated)")
        lo, hi = ax.get_ylim()
        for k, det in enumerate((RULE, BASELINE)):
            a = d[d[f"replay_alert_{det}"]]
            ax.scatter(a["t_end"] - t0, np.full(len(a), lo + (0.04 + 0.07 * k) * (hi - lo)), marker="|", s=40,
                       color=colors[det], linewidth=1.2, label=f"{DET_LABEL[det]} alert")
        ax.set_ylabel(dev, fontsize=8.5, rotation=0, ha="right", va="center")
        style(ax, t)
    axes[-1, 0].set_xlabel("Time since first evaluated window (s)", fontsize=8.5)
    _legend(axes[0, 0], t, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.suptitle(f"Session {session}: alarm state (replay) and Isolation Forest score per device; shaded = injected scenario",
                 x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


POL_ORDER = ["original", "hybrid"]
POL_LABEL = {"original": "Original policy (any single alert)", "hybrid": "Hybrid policy (consecutive alerts)"}


def pol_colors(t):
    return {"original": t["models"]["dummy"], "hybrid": t["cats"][4]}


def policy_overview(ps, t):
    colors = pol_colors(t)
    rep = ps[ps["mode"] == "replay"].set_index("policy")
    panels = [("green_share_no_scenario", "Green display, no-scenario time (%)", 100, (0, 105)),
              ("false_alarm_episodes_per_device_hour", "False-alarm episodes per device-hour", 1, None),
              ("event_detection_alarm", "Events raising the alarm (%)", 100, (0, 105)),
              ("event_detection_red", "Events reaching red (%)", 100, (0, 105))]
    fig, axes = new_fig(t, 1, 4, (11, 3.0), squeeze=False)
    for ax, (col, title, mul, ylim) in zip(axes[0], panels):
        vals = [rep.loc[p, col] * mul if p in rep.index else np.nan for p in POL_ORDER]
        bars = ax.bar(range(2), vals, 0.6, color=[colors[p] for p in POL_ORDER], edgecolor=t["surface"])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.1f}" if mul == 1 else f"{v:.0f}", ha="center", va="bottom",
                    fontsize=8, color=t["ink"])
        ax.set_xticks(range(2), ["Original", "Hybrid"])
        ax.set_title(title, fontsize=9, loc="left")
        if ylim:
            ax.set_ylim(*ylim)
        style(ax, t)
    if "hybrid" in rep.index:
        axes[0][0].axhline(95, color=t["ink2"], linewidth=0.9, linestyle=(0, (4, 3)))
        axes[0][0].text(-0.45, 96, "95 % target", ha="left", va="bottom", fontsize=7, color=t["ink2"])
    fig.suptitle("Alarm policies on the same evaluation sessions (replay)", x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


def policy_detection(pscen, t):
    colors = pol_colors(t)
    rep = pscen[pscen["mode"] == "replay"]
    scen = [s for s in SCEN_ORDER if s in set(rep["scenario"])]
    fig, axes = new_fig(t, 1, 2, (10, 3.2), sharey=True, squeeze=False)
    for ax, (col, title) in zip(axes[0], (("detected_alarm", "Alarm raised (yellow or red)"), ("detected_red", "Red reached"))):
        x = np.arange(len(scen))
        for i, p in enumerate(POL_ORDER):
            sub = rep[rep["policy"] == p].set_index("scenario")
            vals = [sub.loc[s, col] / sub.loc[s, "n_events"] if s in sub.index else np.nan for s in scen]
            ax.bar(x + (i - 0.5) * 0.36, vals, 0.34, color=colors[p], label=POL_LABEL[p], edgecolor=t["surface"])
        ax.set_xticks(x, [SCEN_LABEL[s].replace(" ", "\n", 1) for s in scen], fontsize=8)
        ax.set_title(title, fontsize=9.5, loc="left")
        ax.set_ylim(0, 1.05)
        style(ax, t)
    axes[0][0].set_ylabel("Share of events (n per scenario in table)", fontsize=8.5)
    _legend(axes[0][-1], t, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.suptitle("Event detection by alarm policy (replay, alert on the affected device)", x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


def markdown_tables(wm, es, fa) -> str:
    lines = ["## Window level (replay; transition windows excluded)", "",
             "| scope | detector | n anomalous | n normal | precision | recall | macro-F1 | FPR |", "|---|---|---|---|---|---|---|---|"]
    for _, r in wm[wm["mode"] == "replay"].iterrows():
        lines.append(f"| {r.scope} | {r.detector} | {r.n_anomalous} | {r.n_normal} | {r.precision:.3f} | {r.recall:.3f} | "
                     f"{r.macro_f1:.3f} | {r.fpr:.4f} |")
    lines += ["", "## Event level", "", "| mode | scenario | detector | detected / events | median latency s | min | max | chance level |",
              "|---|---|---|---|---|---|---|---|"]
    for _, r in es.iterrows():
        lines.append(f"| {r['mode']} | {r.scenario} | {r.detector} | {int(r.detected)} / {int(r.n_events)} | {r.latency_median_s:.2f} | "
                     f"{r.latency_min_s:.2f} | {r.latency_max_s:.2f} | {r.chance_level_mean:.2f} |")
    lines += ["", "## False alarms on normal windows", "", "| mode | context | detector | windows | alert windows | rate | incidents | per device-hour |",
              "|---|---|---|---|---|---|---|---|"]
    for _, r in fa.iterrows():
        lines.append(f"| {r['mode']} | {r.context} | {r.detector} | {r.n_windows} | {r.false_alert_windows} | {r.rate:.4f} | "
                     f"{r.false_alert_incidents} | {r.incidents_per_device_hour:.2f} |")
    return "\n".join(lines) + "\n"


def render_all(win, wm, es, ev, fa, bundle, out, pol_sum=None, pol_scen=None, cfg=None):
    rec = wm[(wm["mode"] == "replay") & (wm["scope"] != "all_scenarios")].rename(columns={"scope": "scenario"})
    det = es[es["mode"] == "live"] if (es["mode"] == "live").any() else es[es["mode"] == "replay"]
    fa_r = fa[fa["mode"] == "replay"]
    ivs = ev.drop_duplicates(["session", "event"])[["session", "device_id", "scenario", "start", "duration_s"]].copy()
    ivs["end"] = ivs["start"] + ivs["duration_s"]
    sessions = sorted(win["session"].unique())
    for theme, t in THEMES.items():
        with matplotlib.rc_context({"text.color": t["ink"], "axes.titlecolor": t["ink"], "axes.labelcolor": t["ink2"],
                                    "xtick.color": t["ink2"], "ytick.color": t["ink2"]}):
            o = out / "figures" / theme
            save(bars_by_scenario(det, t, "detection_rate", "Events detected (share)",
                                  "Event-level detection rate per scenario (alert on the affected device)", n_col="n_events"),
                 o, "event_detection_rate")
            save(bars_by_scenario(rec, t, "recall", "Anomalous windows detected (recall)",
                                  "Window-level recall per scenario (replay)", n_col="n_anomalous"), o, "window_recall")
            save(latency_chart(ev, t), o, "detection_latency")
            save(false_alarm_chart(fa_r, t), o, "false_alarms")
            save(timeline(win, ivs[ivs["session"] == sessions[0]], bundle, t, sessions[0], cfg), o, f"timeline_{sessions[0]}")
            if pol_sum is not None and len(pol_sum):
                save(policy_overview(pol_sum, t), o, "policy_comparison")
                save(policy_detection(pol_scen, t), o, "policy_detection")
    (out / "metrics_tables.md").write_text(markdown_tables(wm, es, fa))
    plt.close("all")
