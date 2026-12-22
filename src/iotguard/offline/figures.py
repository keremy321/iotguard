"""Step 6 — publication figures (PNG, 300 dpi, light + dark variants) and a markdown table view.

Colour identity is fixed per model across every figure (Dummy = neutral gray, DT/RF/XGB = the
first three slots of the validated categorical palette). Confusion matrices use one sequential hue.

Usage:
    python -m iotguard.offline.figures --profile smoke|final
"""

from __future__ import annotations

import argparse
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from iotguard.config import load_config  # noqa: E402
from iotguard.offline.common import results_dir  # noqa: E402

MODEL_ORDER = ["dummy", "decision_tree", "random_forest", "xgboost"]
MODEL_LABEL = {"dummy": "Dummy (majority)", "decision_tree": "Decision Tree",
               "random_forest": "Random Forest", "xgboost": "XGBoost"}
FS_ORDER = ["F0_full", "F1_no_window_count", "F2_no_shortcuts"]
FS_LABEL = {"F0_full": "F0 all features", "F1_no_window_count": "F1 no window-count",
            "F2_no_shortcuts": "F2 no shortcuts"}
SCHEME_LABEL = {"S1_random": "S1 random stratified split", "S2_capture": "S2 hybrid capture-aware split (file- or block-disjoint)"}
CATEGORY_ORDER = ["Benign", "DDoS", "DoS", "Mirai", "Recon", "Spoofing", "Web", "BruteForce"]

THEMES = {
    "light": {
        "surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2",
        "models": {"dummy": "#a8a8a8", "decision_tree": "#257de0", "random_forest": "#f47230",
                   "xgboost": "#00b894"},
        "cats": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
        "seq": ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#0f4a96"],
    },
    "dark": {
        "surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030", "axis": "#474747",
        "models": {"dummy": "#6b6b6b", "decision_tree": "#338ced", "random_forest": "#e76624",
                   "xgboost": "#00a888"},
        "cats": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
        "seq": ["#191919", "#0e3d7e", "#1757ac", "#2370cd", "#519ced", "#b6d5f8"],
    },
}


def style(ax, t, ygrid=True):
    ax.set_facecolor(t["surface"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(t["axis"])
    ax.tick_params(colors=t["ink2"], labelsize=8, length=0)
    if ygrid:
        ax.yaxis.grid(True, color=t["grid"], linewidth=0.8)
        ax.set_axisbelow(True)
    ax.title.set_color(t["ink"])
    ax.xaxis.label.set_color(t["ink2"])
    ax.yaxis.label.set_color(t["ink2"])


def new_fig(t, *size, **kw):
    fig, axes = plt.subplots(*size[:2], figsize=size[2], **kw)
    fig.patch.set_facecolor(t["surface"])
    return fig, axes


def save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / f"{name}.png", dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def grouped_bars(metrics, t, metric, ylabel, title, log=False, ylim=None):
    schemes = [s for s in SCHEME_LABEL if s in set(metrics["scheme"])]
    fig, axes = new_fig(t, 1, len(schemes), (5.2 * len(schemes), 3.4), sharey=True, squeeze=False)
    width = 0.19
    for ax, scheme in zip(axes[0], schemes):
        sub = metrics[metrics["scheme"] == scheme]
        x = np.arange(len(FS_ORDER))
        for i, model in enumerate(MODEL_ORDER):
            vals = [sub.loc[(sub["feature_set"] == fs) & (sub["model"] == model), metric].squeeze()
                    if ((sub["feature_set"] == fs) & (sub["model"] == model)).any() else np.nan for fs in FS_ORDER]
            ax.bar(x + (i - 1.5) * (width + 0.015), vals, width, color=t["models"][model],
                   label=MODEL_LABEL[model], edgecolor=t["surface"], linewidth=0.8)
        ax.set_xticks(x, [FS_LABEL[f] for f in FS_ORDER])
        ax.set_title(SCHEME_LABEL[scheme], fontsize=9.5, loc="left")
        if log:
            ax.set_yscale("log")
        if ylim:
            ax.set_ylim(*ylim)
        style(ax, t)
    axes[0][0].set_ylabel(ylabel, fontsize=8.5)
    leg = axes[0][-1].legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    for txt in leg.get_texts():
        txt.set_color(t["ink"])
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=t["ink"])
    fig.tight_layout()
    return fig


def confusion_grid(conf, t, scheme, fs):
    cmap = LinearSegmentedColormap.from_list("seq", t["seq"])
    fig, axes = new_fig(t, 1, 4, (11, 2.9))
    for ax, model in zip(axes, MODEL_ORDER):
        key = f"{scheme}|{fs}|{model}"
        m = np.array(conf.get(key, [[0, 0], [0, 0]]), dtype=float)
        norm = m / np.maximum(m.sum(axis=1, keepdims=True), 1)
        ax.imshow(norm, cmap=cmap, vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                dark_cell = norm[i, j] > 0.55
                color = ("#ffffff" if dark_cell else t["ink"]) if t["surface"] == "#ffffff" else (
                    "#0b0b0b" if dark_cell else t["ink"])
                ax.text(j, i, f"{norm[i, j]:.3f}\n(n={int(m[i, j]):,})", ha="center", va="center",
                        fontsize=7.5, color=color)
        ax.set_xticks([0, 1], ["Benign", "Attack"])
        ax.set_yticks([0, 1], ["Benign", "Attack"])
        ax.set_xlabel("Predicted", fontsize=8)
        ax.set_title(MODEL_LABEL[model], fontsize=9, loc="left")
        style(ax, t, ygrid=False)
        ax.spines["bottom"].set_visible(False)
    axes[0].set_ylabel("True", fontsize=8)
    fig.suptitle(f"Confusion matrices (row-normalised, test set) — {SCHEME_LABEL[scheme]}, {FS_LABEL[fs]}",
                 x=0.01, ha="left", fontsize=10.5, color=t["ink"])
    fig.tight_layout()
    return fig


def shortcut_chart(audit, t, scheme, threshold, f1_drop):
    sub = audit[audit["scheme"] == scheme].sort_values("val_macro_f1")
    fig, ax = new_fig(t, 1, 1, (6.4, 7.6))
    labels = [f + ("  †" if f in f1_drop else "") for f in sub["feature"]]
    ax.barh(labels, sub["val_macro_f1"], color=t["models"]["decision_tree"], height=0.7,
            edgecolor=t["surface"], linewidth=0.6)
    ax.axvline(threshold, color=t["ink2"], linewidth=1)
    ax.text(threshold, len(sub) - 0.3, f" threshold {threshold}", color=t["ink2"], fontsize=7.5, va="bottom")
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("Validation macro-F1 of a depth-3 tree on this single feature", fontsize=8)
    ax.xaxis.grid(True, color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    style(ax, t, ygrid=False)
    ax.tick_params(axis="y", labelsize=7)
    ax.set_title(f"Shortcut audit — {SCHEME_LABEL[scheme]}\n† = a-priori window-count feature (removed in F1)",
                 fontsize=9.5, loc="left")
    fig.tight_layout()
    return fig


def distribution_chart(dist, t):
    sub = dist[dist["level"] == "category"]
    rows = [(s, sp) for s in SCHEME_LABEL if s in set(sub["scheme"]) for sp in ("train", "val", "test")]
    fig, ax = new_fig(t, 1, 1, (8.5, 3.2))
    for r, (scheme, split) in enumerate(rows):
        left = 0.0
        d = sub[(sub["scheme"] == scheme) & (sub["split"] == split)].set_index("class")["share"]
        for c, cat in enumerate(CATEGORY_ORDER):
            w = float(d.get(cat, 0.0))
            ax.barh(r, w, left=left, color=t["cats"][c], height=0.7, edgecolor=t["surface"], linewidth=0.8,
                    label=cat if r == 0 else None)
            left += w
    ax.set_yticks(range(len(rows)), [f"{s.split('_')[0]} {sp}" for s, sp in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of rows (benign share is the first segment)", fontsize=8)
    style(ax, t, ygrid=False)
    leg = ax.legend(ncol=8, fontsize=7, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.22))
    for txt in leg.get_texts():
        txt.set_color(t["ink"])
    ax.set_title("Category distribution per split (after deduplication)", fontsize=10.5, loc="left", pad=10)
    fig.tight_layout()
    return fig


def per_category_chart(per_label, t, fs):
    """Benign: share kept benign (1 - FPR). Attack categories: detection rate. Test set, per scheme."""
    pl = per_label[per_label["feature_set"] == fs]
    schemes = [s for s in SCHEME_LABEL if s in set(pl["scheme"])]
    fig, axes = new_fig(t, len(schemes), 1, (9.0, 3.2 * len(schemes)), squeeze=False)
    width = 0.19
    for ax, scheme in zip(axes[:, 0], schemes):
        sub = pl[pl["scheme"] == scheme]
        agg = sub.groupby(["category", "model"]).agg(n=("n_test", "sum"), pa=("predicted_attack", "sum")).reset_index()
        agg["rate"] = np.where(agg["category"] == "Benign", 1 - agg["pa"] / agg["n"], agg["pa"] / agg["n"])
        cats = [c for c in CATEGORY_ORDER if c in set(agg["category"])]
        x = np.arange(len(cats))
        for i, model in enumerate(MODEL_ORDER):
            vals = [agg.loc[(agg["category"] == c) & (agg["model"] == model), "rate"].squeeze()
                    if ((agg["category"] == c) & (agg["model"] == model)).any() else np.nan for c in cats]
            ax.bar(x + (i - 1.5) * (width + 0.015), vals, width, color=t["models"][model], label=MODEL_LABEL[model],
                   edgecolor=t["surface"], linewidth=0.8)
        n_by_cat = agg.groupby("category")["n"].first()
        ax.set_xticks(x, [f"{c}\n(n={int(n_by_cat[c]):,})" for c in cats])
        ax.set_ylim(0, 1.0)
        ax.set_ylabel("Correct rate (test)", fontsize=8.5)
        ax.set_title(SCHEME_LABEL[scheme], fontsize=9.5, loc="left")
        style(ax, t)
    leg = axes[0, 0].legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    for txt in leg.get_texts():
        txt.set_color(t["ink"])
    fig.suptitle(f"Per-category results, {FS_LABEL[fs]} — Benign: share correctly kept benign; "
                 "attacks: detection rate", x=0.01, ha="left", fontsize=10.5, color=t["ink"])
    fig.tight_layout()
    return fig


def markdown_table(metrics) -> str:
    cols = ["scheme", "feature_set", "model", "n_features", "f1_macro", "accuracy", "precision", "recall",
            "fpr", "fnr", "roc_auc", "fit_time_s", "infer_ms_per_1k"]
    m = metrics[cols].copy()
    for c in ("f1_macro", "accuracy", "precision", "recall", "fpr", "fnr", "roc_auc"):
        m[c] = m[c].map(lambda v: f"{v:.4f}")
    m["fit_time_s"] = m["fit_time_s"].map(lambda v: f"{v:.2f}")
    m["infer_ms_per_1k"] = m["infer_ms_per_1k"].map(lambda v: f"{v:.3f}")
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in row) + " |" for row in m.itertuples(index=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/offline.toml")
    ap.add_argument("--profile", required=True)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    res = results_dir(cfg, args.profile)

    metrics = pd.read_csv(res / "metrics.csv")
    conf = json.loads((res / "confusion_matrices.json").read_text())["matrices"]
    audit = pd.read_csv(res / "shortcut_audit.csv")
    dist = pd.read_csv(res / "split_distribution.csv")
    per_label = pd.read_csv(res / "per_label_test.csv")
    f1_drop = set(cfg["feature_sets"]["F1_drop"])

    for theme, t in THEMES.items():
        with matplotlib.rc_context({"text.color": t["ink"], "axes.titlecolor": t["ink"],
                                    "axes.labelcolor": t["ink2"], "xtick.color": t["ink2"],
                                    "ytick.color": t["ink2"]}):
            render_theme(cfg, metrics, conf, audit, dist, per_label, f1_drop, t, res / "figures" / theme)

    (res / "metrics_table.md").write_text(markdown_table(metrics) + "\n")
    print(f"[figures] written to {res / 'figures'}", flush=True)
    return 0


def render_theme(cfg, metrics, conf, audit, dist, per_label, f1_drop, t, out):
    save(grouped_bars(metrics, t, "f1_macro", "Macro-F1 (test)", "Binary detection — macro-F1 on the test set",
                      ylim=(0, 1.0)), out, "macro_f1")
    err = metrics.assign(f1_error=(1 - metrics["f1_macro"]).clip(lower=1e-5))
    save(grouped_bars(err, t, "f1_error", "1 − macro-F1 (log scale, lower is better)",
                      "Binary detection — error rate view of macro-F1 (test set)", log=True), out,
         "macro_f1_error")
    save(grouped_bars(metrics, t, "fpr", "False positive rate (test)",
                      "Benign traffic flagged as attack — FPR on the test set"), out, "fpr")
    save(grouped_bars(metrics, t, "fit_time_s", "Training time (s, log scale)",
                      "Training time of the selected configuration", log=True), out, "fit_time")
    save(grouped_bars(metrics, t, "infer_ms_per_1k", "ms per 1,000 rows (log scale)",
                      "Inference time (median of repeated runs)", log=True), out, "inference_time")
    for scheme in cfg["split"]["schemes"]:
        for fs in FS_ORDER:
            save(confusion_grid(conf, t, scheme, fs), out, f"confusion_{scheme}_{fs}")
        save(shortcut_chart(audit, t, scheme, cfg["feature_sets"]["shortcut_threshold"], f1_drop), out,
             f"shortcut_audit_{scheme}")
    save(distribution_chart(dist, t), out, "split_distribution")
    for fs in FS_ORDER:
        save(per_category_chart(per_label, t, fs), out, f"per_category_{fs}")


if __name__ == "__main__":
    sys.exit(main())
