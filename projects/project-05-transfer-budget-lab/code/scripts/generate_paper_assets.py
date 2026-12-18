#!/usr/bin/env python3
"""Generate ALL publication-grade vector PDF/PNG figures (300 DPI) and LaTeX tables
directly from the completed experiment CSVs (Exp 0 - Exp 8). Zero manual copying!

Run inside WSL2 .venv:
    python scripts/generate_paper_assets.py
Outputs:
    paper/figures/fig1_rank_reversal.{pdf,png}
    paper/figures/fig2_mechanism_diagnosis.{pdf,png}
    paper/figures/fig3_imagenet_main.{pdf,png}
    paper/figures/fig4_cifar_heatmap_plugplay.{pdf,png}
    paper/figures/fig5_ablations.{pdf,png}
    paper/figures/fig6_3d_budget_heldout.{pdf,png}
    paper/tables/table1_imagenet_main.tex
    paper/tables/table2_cifar_matrix.tex
    paper/tables/table3_heldout_ci.tex
    paper/tables/table4_ablations.tex
    paper/tables/table5_3d_budget.tex
    paper/tables/table6_common_targets_ci.tex
    paper/tables/table7_exp9_exp10.tex
"""
from __future__ import annotations

from collections import defaultdict
import argparse
import csv
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
AGGREGATE_REPORTS = PROJECT_ROOT / "experiment" / "aggregate-reports"
PAPER_ROOT = PROJECT_ROOT / "paper"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

plt = None
np = None


def _setup_matplotlib():
    global plt, np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as _plt
    import numpy as _np
    plt = _plt
    np = _np
    # Publication-quality Matplotlib rcParams (IEEE/CVPR/CCF-B clean styling)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.2,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "grid.linestyle": "--",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def _mean(vals: list[float]) -> float:
    return sum(vals) / float(len(vals)) if vals else float("nan")

# Colorblind-safe Okabe-Ito inspired scientific palette
COLORS = {
    "MI-fixed": "#5C6BC0",
    "MI-scaled": "#90A4AE",
    "DI-M1-fixed": "#26A69A",
    "SIM-M2-fixed": "#8D6E63",
    "SIA-M2-fixed": "#7E57C2",
    "BSR-M2-scaled": "#FB8C00",
    "BSR-M2-fixed": "#EF5350",
    "AdaBudget-Global": "#42A5F5",
    "AdaBudget-BSR": "#D81B60",
    "AdaBudget-V2-M1M2": "#00897B",
    "AdaBudget-V2-Hybrid": "#C62828",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save_fig(fig, out_stem: Path):
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_stem.with_suffix(".pdf"))
    fig.savefig(out_stem.with_suffix(".png"))
    plt.close(fig)
    print(f"  [fig] saved {out_stem.name}.pdf / .png")


# ---------------------------------------------------------------------------
# Figure 1: Equal-Budget Rank Reversal & Crossover Curves (Exp 0 + Exp 1)
# ---------------------------------------------------------------------------
def make_fig1(fig_dir: Path):
    diag_rows = read_csv(AGGREGATE_REPORTS / "mechanism_diagnosis_v1" / "diagnosis_summary.csv")
    exp1_rows = read_csv(AGGREGATE_REPORTS / "exp1_comparison" / "comparison.csv")

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 3.7))

    panels = [
        ("cifar10_resnet20", "cifar10_mobilenetv2_x1_0", "(a) ResNet20 $\\rightarrow$ MobileNetV2"),
        ("cifar10_resnet20", "cifar10_vgg11_bn", "(b) ResNet20 $\\rightarrow$ VGG11-BN (MI Overfits)"),
        ("cifar10_vgg11_bn", "cifar10_resnet20", "(c) VGG11-BN $\\rightarrow$ ResNet20 (BSR Collapses)"),
    ]

    for ax, (src, tgt, title) in zip(axes, panels):
        # Dense curves from Exp 0 (deduplicated by gradient budget)
        series_exp0 = defaultdict(dict)
        for r in diag_rows:
            if r["source_model"] == src and r["target_model"] == tgt:
                series_exp0[r["family"]][int(r["gradient_budget"])] = float(r["target_asr"]) * 100.0

        # Exp 1 curves (BSR-fixed, AdaBudget-Sample)
        series_exp1 = defaultdict(dict)
        for r in exp1_rows:
            if r["source_model"] == src and r["target_model"] == tgt:
                series_exp1[r["label"]][int(r["gradient_budget"])] = float(r["asr"]) * 100.0

        plot_specs = [
            (series_exp0, "MI (fixed eps/10)", "MI-FGSM (fixed)", COLORS["MI-fixed"], "--", "o", 1.7),
            (series_exp0, "MI (scaled eps/T)", "MI-FGSM (scaled)", COLORS["MI-scaled"], ":", "^", 1.5),
            (series_exp0, "BSR (M=2, scaled)", "BSR (M=2, scaled)", COLORS["BSR-M2-scaled"], "-.", "s", 1.9),
            (series_exp1, "BSR-M2 (fixed)", "BSR (M=2, fixed)", COLORS["BSR-M2-fixed"], "-", "D", 1.8),
            (series_exp1, "AdaBudget-Sample (fixed)", "AdaBudget (Ours)", COLORS["AdaBudget-BSR"], "-", "*", 2.5),
        ]
        for store, key, label, color, ls, mk, lw in plot_specs:
            pts = sorted(store.get(key, {}).items())
            if not pts:
                continue
            xs, ys = zip(*pts)
            ms = 7.5 if mk == "*" else 4.2
            ax.plot(xs, ys, label=label, color=color, linestyle=ls, marker=mk, linewidth=lw, markersize=ms)

        ax.set_title(title)
        ax.set_xlabel("Gradient Budget $G = T \\times M$")
        ax.set_ylabel("Black-Box Transfer ASR (%)")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save_fig(fig, fig_dir / "fig1_rank_reversal")


# ---------------------------------------------------------------------------
# Figure 2: 3-Panel Mechanistic Diagnosis (ASR Decomp + Linf Sat + Exp 2 Dynamics)
# ---------------------------------------------------------------------------
def make_fig2(fig_dir: Path):
    diag_rows = read_csv(AGGREGATE_REPORTS / "mechanism_diagnosis_v1" / "diagnosis_summary.csv")
    dyn_rows = read_csv(AGGREGATE_REPORTS / "exp2_dynamics" / "dynamics.csv")

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 3.85))

    # Panel (a): VGG11-BN -> ResNet20 ASR Decomposition across G=20, 40, 80, 160, 200
    ax = axes[0]
    gs = [20, 40, 80, 160, 200]
    lookup = {(r["family"], int(r["gradient_budget"])): r
              for r in diag_rows
              if r["source_model"] == "cifar10_vgg11_bn" and r["target_model"] == "cifar10_resnet20"}
    bsr_tgt = [float(lookup[("BSR (M=2, scaled)", g)]["target_asr"]) * 100 for g in gs]
    bsr_q = [float(lookup[("BSR (M=2, scaled)", g)]["p_src_fail_on_tgt_ok"]) * 100 for g in gs]
    bsr_cond = [float(lookup[("BSR (M=2, scaled)", g)]["cond_transfer_given_src_fail"]) * 100 for g in gs]
    mi_fix = [float(lookup[("MI (fixed eps/10)", g)]["target_asr"]) * 100 for g in gs]
    mi_sca = [float(lookup[("MI (scaled eps/T)", g)]["target_asr"]) * 100 for g in gs]

    ax.plot(gs, mi_fix, "--o", color=COLORS["MI-fixed"], label="MI (fixed) Overall", linewidth=1.7)
    ax.plot(gs, mi_sca, ":^", color=COLORS["MI-scaled"], label="MI (scaled) Overall", linewidth=1.6)
    ax.plot(gs, bsr_cond, "-s", color=COLORS["AdaBudget-V2-M1M2"], label="BSR Cond. $u=P(F|S)$", linewidth=2.1)
    ax.plot(gs, bsr_q, "-.^", color=COLORS["BSR-M2-fixed"], label="BSR Surr. $q=P(S|C_t)$", linewidth=1.7)
    ax.plot(gs, bsr_tgt, "-D", color=COLORS["BSR-M2-scaled"], label="BSR Overall $P(F)$", linewidth=2.0)
    ax.fill_between(gs, bsr_tgt, bsr_cond, color=COLORS["BSR-M2-scaled"], alpha=0.11)
    ax.set_title("(a) Conditional Decomposition (VGG11 $\\rightarrow$ RN20)")
    ax.set_xlabel("Gradient Budget $G$")
    ax.set_ylabel("Rate (%)")
    ax.set_ylim(55, 102)
    ax.legend(fontsize=6.9, loc="lower right", frameon=True, framealpha=0.88)

    # Panel (b): L_inf Boundary Occupancy Rate (VGG11-BN, G=20..200)
    ax = axes[1]
    sat_mi_fix = [float(lookup[("MI (fixed eps/10)", g)]["eps_boundary_sat_rate"]) * 100 for g in gs]
    sat_mi_sca = [float(lookup[("MI (scaled eps/T)", g)]["eps_boundary_sat_rate"]) * 100 for g in gs]
    sat_bsr_sca = [float(lookup[("BSR (M=2, scaled)", g)]["eps_boundary_sat_rate"]) * 100 for g in gs]
    x = np.arange(len(gs))
    w = 0.26
    ax.bar(x - w, sat_mi_fix, width=w, color=COLORS["MI-fixed"], label="MI (fixed $\\epsilon/10$)")
    ax.bar(x, sat_mi_sca, width=w, color=COLORS["MI-scaled"], label="MI (scaled $\\epsilon/T$)")
    ax.bar(x + w, sat_bsr_sca, width=w, color=COLORS["BSR-M2-scaled"], label="BSR (scaled $\\epsilon/T$)")
    ax.set_xticks(x)
    ax.set_xticklabels([f"G={g}" for g in gs])
    ax.set_title("(b) $L_\\infty$ Boundary Occupancy Rate")
    ax.set_ylabel("Pixels at $|\\delta| \\geq 0.95\\epsilon$ (%)")
    ax.set_ylim(0, 102)
    ax.legend(fontsize=7.6, loc="upper left", frameon=True, framealpha=0.85)

    # Panel (c): Exp 2 Online Branch-B Switch Fraction & View Cosine Similarity vs g
    ax = axes[2]
    for src, lbl, col, ls in (
        ("cifar10_resnet20", "ResNet20: Branch-B Switch %", "#00897B", "-"),
        ("cifar10_vgg11_bn", "VGG11-BN: Branch-B Switch %", "#D81B60", "-"),
    ):
        pts = sorted({
            int(r["g"]): float(r["diversify_fraction"]) * 100.0
            for r in dyn_rows
            if r["source_model"] == src and r["method"] == "adabudget_sample"
        }.items())
        xs, ys = zip(*pts)
        ax.plot(xs, ys, ls, color=col, linewidth=2.2, label=lbl)

    # Plot BSR source_asr on VGG vs AdaBudget source_asr on VGG
    for meth, lbl, col, ls in (
        ("bsr_m2_scaled", "VGG: BSR-scaled source_asr", COLORS["BSR-M2-scaled"], "--"),
        ("adabudget_sample", "VGG: AdaBudget source_asr", "#455A64", ":"),
    ):
        pts = sorted({
            int(r["g"]): float(r["source_asr"]) * 100.0
            for r in dyn_rows
            if r["source_model"] == "cifar10_vgg11_bn" and r["method"] == meth
        }.items())
        xs, ys = zip(*pts)
        ax.plot(xs, ys, ls, color=col, linewidth=1.8, label=lbl)

    ax.set_xlim(0, 42)
    ax.set_ylim(0, 105)
    ax.set_title("(c) Self-Adaptive Branch-B Switching ($g \\leq 40$)")
    ax.set_xlabel("Consumed Gradient Evaluations $g$")
    ax.set_ylabel("Sample Fraction / Surrogate ASR (%)")
    ax.legend(fontsize=7.2, loc="lower right", frameon=True, framealpha=0.85)

    fig.tight_layout()
    save_fig(fig, fig_dir / "fig2_mechanism_diagnosis")


# ---------------------------------------------------------------------------
# Figure 3: ImageNet-1K Main Results (CNN vs ViT/Swin vs Defense + Wall-Clock Pareto)
# ---------------------------------------------------------------------------
def make_fig3(fig_dir: Path):
    r50 = read_csv(AGGREGATE_REPORTS / "imagenet_resnet50_n1000" / "imagenet_summary.csv")
    v16 = read_csv(AGGREGATE_REPORTS / "imagenet_vgg16_bn_n1000" / "imagenet_summary.csv")

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 3.9))

    # (a) ImageNet ResNet-50 ASR vs Budget G (All Black-Box Mean)
    ax = axes[0]
    for m, lbl in [
        ("MI-fixed", "MI (fixed)"),
        ("DI-M1-fixed", "DI (M=1)"),
        ("SIM-M2-fixed", "SIM (M=2)"),
        ("BSR-M2-scaled", "BSR (scaled)"),
        ("BSR-M2-fixed", "BSR (fixed)"),
        ("AdaBudget-V2-Hybrid", "AdaBudget-V2 (Hybrid)"),
        ("AdaBudget-V2-M1M2", "AdaBudget-V2 (M1→M2)"),
    ]:
        pts = sorted((int(r["gradient_budget"]), float(r["bb_all_mean"]) * 100) for r in r50 if r["method"] == m)
        xs, ys = zip(*pts)
        lw = 2.6 if "V2-M1M2" in m else (2.0 if "V2" in m else 1.6)
        mk = "*" if "V2-M1M2" in m else "o"
        ms = 8.0 if mk == "*" else 4.5
        ax.plot(xs, ys, marker=mk, markersize=ms, linewidth=lw, color=COLORS[m], label=lbl)
    ax.set_title("(a) Imagenette-10 (ResNet-50): 5-Target Mean")
    ax.set_xlabel("Gradient Budget $G$")
    ax.set_ylabel("Mean Black-Box ASR (%)")
    ax.set_xticks([20, 40, 80])
    ax.legend(fontsize=6.8, loc="center right", bbox_to_anchor=(0.99, 0.43), frameon=True, framealpha=0.90)

    # (b) Imagenette-10 ResNet-50 G=80: CNN vs ViT/Swin vs Defense
    ax = axes[1]
    show_m = ["MI-fixed", "DI-M1-fixed", "BSR-M2-scaled", "BSR-M2-fixed", "AdaBudget-V2-Hybrid", "AdaBudget-V2-M1M2"]
    short_l = ["MI", "DI", "BSR\n(scaled)", "BSR\n(fixed)", "AdaV2\n(Hybrid)", "AdaV2\n(M1→M2)"]
    row80 = {r["method"]: r for r in r50 if int(r["gradient_budget"]) == 80}
    x = np.arange(len(show_m))
    w = 0.25
    ax.bar(x - w, [float(row80[m]["bb_cnn_mean"]) * 100 for m in show_m], width=w, color="#1E88E5", label="3 CNN Targets")
    ax.bar(x, [float(row80[m]["bb_vit_mean"]) * 100 for m in show_m], width=w, color="#F4511E", label="2 ViT/Swin Targets")
    ax.bar(x + w, [float(row80[m]["defense_mean"]) * 100 for m in show_m], width=w, color="#43A047", label="3 Defended Targets")
    ax.set_xticks(x)
    ax.set_xticklabels(short_l, fontsize=7.6)
    ax.set_ylim(0, 105)
    ax.set_title("(b) ResNet-50 ($G=80$): Target Groups")
    ax.set_ylabel("ASR (%)")
    ax.legend(fontsize=7.4, loc="upper left", frameon=True, framealpha=0.88)

    # (c) Elapsed Time vs ASR (Imagenette-10 ResNet-50)
    ax = axes[2]
    for m, lbl, mk in [
        ("MI-fixed", "MI (fixed)", "o"),
        ("DI-M1-fixed", "DI (M=1)", "^"),
        ("BSR-M2-scaled", "BSR (scaled)", "s"),
        ("BSR-M2-fixed", "BSR (fixed)", "D"),
        ("AdaBudget-V2-Hybrid", "AdaBudget-V2 (Hybrid)", "v"),
        ("AdaBudget-V2-M1M2", "AdaBudget-V2 (M1→M2)", "*"),
    ]:
        pts = sorted((float(r["mean_attack_seconds"]) / 60.0, float(r["bb_all_mean"]) * 100) for r in r50 if r["method"] == m)
        xs, ys = zip(*pts)
        lw = 2.5 if "V2-M1M2" in m else (1.9 if "V2" in m else 1.5)
        ms = 8.2 if mk == "*" else 4.6
        ax.plot(xs, ys, marker=mk, markersize=ms, linewidth=lw, color=COLORS[m], label=lbl)
    ax.set_title("(c) Imagenette-10 (ResNet-50): ASR vs Time")
    ax.set_xlabel("Elapsed Generation Time for 1,000 Images (min)")
    ax.set_ylabel("Mean Black-Box ASR (%)")
    ax.legend(fontsize=6.7, loc="center right", bbox_to_anchor=(0.99, 0.41), frameon=True, framealpha=0.90)

    fig.tight_layout()
    save_fig(fig, fig_dir / "fig3_imagenet_main")


# ---------------------------------------------------------------------------
# Figure 4: CIFAR-10 Cross-Architecture Heatmap + Plug-and-Play Gains
# ---------------------------------------------------------------------------
def make_fig4(fig_dir: Path):
    rows = read_csv(AGGREGATE_REPORTS / "exp3_cifar_matrix" / "exp3_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.1), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # (a) Heatmap at G=80: AdaBudget-BSR (or V2-M1M2) transfer across 3 Proxies x 7 Targets
    ax = axes[0]
    proxies = ["cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"]
    targets = [
        "cifar10_resnet20", "cifar10_resnet56", "cifar10_vgg11_bn", "cifar10_vgg16_bn",
        "cifar10_mobilenetv2_x1_0", "cifar10_shufflenetv2_x1_0", "cifar10_repvgg_a0",
    ]
    short = ["RN20", "RN56", "VGG11", "VGG16", "MBV2", "ShufV2", "RepVGG"]
    p_short = ["ResNet20", "VGG11-BN", "MobileNetV2"]

    # Show delta (Best AdaBudget - BSR-M2-scaled) or raw AdaBudget ASR; let's show raw AdaBudget-V2-Hybrid / AdaBudget-BSR!
    lookup = {(r["source_model"], r["target_eval"], r["method"], int(r["gradient_budget"])): float(r["asr"]) * 100
              for r in rows}
    mat = np.zeros((len(proxies), len(targets)))
    delta_mat = np.zeros((len(proxies), len(targets)))
    for i, p in enumerate(proxies):
        best_m = "AdaBudget-V2-M1M2" if p == "cifar10_mobilenetv2_x1_0" else "AdaBudget-BSR"
        for j, t in enumerate(targets):
            mat[i, j] = lookup.get((p, t, best_m, 80), 0.0)
            delta_mat[i, j] = mat[i, j] - lookup.get((p, t, "BSR-M2-scaled", 80), 0.0)

    im = ax.imshow(mat, cmap="YlGnBu", vmin=35, vmax=100, aspect="auto")
    ax.set_xticks(range(len(targets)))
    ax.set_xticklabels(short, rotation=20, ha="right")
    ax.set_yticks(range(len(proxies)))
    ax.set_yticklabels(p_short)
    ax.set_title("(a) CIFAR-10 Transfer Matrix ($G=80$, ASR & $\\Delta$ vs BSR-scaled)")
    for i in range(len(proxies)):
        for j in range(len(targets)):
            val = mat[i, j]
            d = delta_mat[i, j]
            txt = f"{val:.1f}%\n({d:+.1f})" if proxies[i] != targets[j] else f"{val:.1f}%\n(WB)"
            col = "white" if val > 72 else "black"
            ax.text(j, i, txt, ha="center", va="center", color=col, fontsize=7.6, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03, label="ASR (%)")

    # (b) Plug-and-play AdaBudget gains on VGG11-BN (G=20 & G=80) across DI, SIM, SIA, BSR
    ax = axes[1]
    families = ["DI-M2", "SIM-M2", "SIA-M2", "BSR-M2"]
    base_names = ["DI-M2-fixed", "SIM-M2-fixed", "SIA-M2-fixed", "BSR-M2-fixed"]
    ada_names = ["AdaBudget-DI", "AdaBudget-SIM", "AdaBudget-SIA", "AdaBudget-BSR"]
    clean_tgts = [t for t in targets if t != "cifar10_vgg11_bn"]

    def mean_bb(mname, g):
        return np.mean([lookup[("cifar10_vgg11_bn", t, mname, g)] for t in clean_tgts])

    x = np.arange(len(families))
    w = 0.2
    ax.bar(x - 1.5 * w, [mean_bb(m, 20) for m in base_names], width=w, color="#90CAF9", label="Static Base (G=20)")
    ax.bar(x - 0.5 * w, [mean_bb(m, 20) for m in ada_names], width=w, color="#1565C0", label="+ AdaBudget (G=20)")
    ax.bar(x + 0.5 * w, [mean_bb(m, 80) for m in base_names], width=w, color="#FFAB91", label="Static Base (G=80)")
    ax.bar(x + 1.5 * w, [mean_bb(m, 80) for m in ada_names], width=w, color="#C62828", label="+ AdaBudget (G=80)")
    ax.set_xticks(x)
    ax.set_xticklabels(families)
    ax.set_ylim(50, 98)
    ax.set_ylabel("Mean Black-Box ASR across 6 Targets (%)")
    ax.set_title("(b) Plug-and-Play Compatibility (VGG11-BN)")
    ax.legend(fontsize=7.3, loc="lower right", ncol=2, frameon=True, framealpha=0.88)

    fig.tight_layout()
    save_fig(fig, fig_dir / "fig4_cifar_heatmap_plugplay")


# ---------------------------------------------------------------------------
# Figure 5: Exp 4 Ablation & Sensitivity 4-Panel Figure
# ---------------------------------------------------------------------------
def make_fig5(fig_dir: Path):
    rows = read_csv(AGGREGATE_REPORTS / "exp4_ablations" / "exp4_ablations.csv")
    fig, axes = plt.subplots(1, 4, figsize=(14.4, 3.35))

    # (a) 4A: kappa sensitivity
    ax = axes[0]
    kappas = [0.0, 0.5, 1.0, 2.0, 5.0]
    for src, g, lbl, col, ls in [
        ("cifar10_resnet20", 40, "RN20 G=40", "#1E88E5", "--"),
        ("cifar10_resnet20", 80, "RN20 G=80", "#0D47A1", "-"),
        ("cifar10_vgg11_bn", 40, "VGG11 G=40", "#EF5350", "--"),
        ("cifar10_vgg11_bn", 80, "VGG11 G=80", "#B71C1C", "-"),
    ]:
        ys = [float(next(r["blackbox_mean_asr"] for r in rows
                         if r["group"] == "4A_kappa" and r["source_model"] == src
                         and int(r["gradient_budget"]) == g and r["setting"] == f"kappa={k}")) * 100
              for k in kappas]
        ax.plot(kappas, ys, ls, marker="o", color=col, linewidth=1.9, markersize=4.5, label=lbl)
    ax.set_title("(a) Margin Threshold $\\kappa$")
    ax.set_xlabel("Logit Margin Threshold $\\kappa$")
    ax.set_ylabel("Mean Black-Box ASR (%)")
    ax.set_ylim(82, 96)
    ax.legend(fontsize=7.0, loc="lower right")

    # (b) 4B: Step size & schedule (G=20 & G=80 on VGG11-BN)
    ax = axes[1]
    settings = ["alpha=eps/5 (const)", "alpha=eps/10 (const)", "alpha=eps/20 (const)", "alpha=eps/5 (cosine)", "alpha=eps/10 (cosine)"]
    s_lbl = ["$\\epsilon/5$\nconst", "$\\epsilon/10$\nconst", "$\\epsilon/20$\nconst", "$\\epsilon/5$\ncos", "$\\epsilon/10$\ncos"]
    x = np.arange(len(settings))
    w = 0.34
    y20 = [float(next(r["blackbox_mean_asr"] for r in rows if r["group"] == "4B_step" and r["source_model"] == "cifar10_vgg11_bn" and int(r["gradient_budget"]) == 20 and r["setting"] == s)) * 100 for s in settings]
    y80 = [float(next(r["blackbox_mean_asr"] for r in rows if r["group"] == "4B_step" and r["source_model"] == "cifar10_vgg11_bn" and int(r["gradient_budget"]) == 80 and r["setting"] == s)) * 100 for s in settings]
    ax.bar(x - w / 2, y20, width=w, color="#42A5F5", label="VGG11 G=20")
    ax.bar(x + w / 2, y80, width=w, color="#D81B60", label="VGG11 G=80")
    ax.set_xticks(x)
    ax.set_xticklabels(s_lbl, fontsize=7.2)
    ax.set_ylim(55, 98)
    ax.set_title("(b) Step Size & Schedule")
    ax.legend(fontsize=7.2, loc="lower right")

    # (c) 4C: Micro-round granularity b=2 vs b=4
    ax = axes[2]
    gs = [20, 40, 80]
    x = np.arange(len(gs))
    w = 0.2
    for idx, (src, b, lbl, col) in enumerate([
        ("cifar10_resnet20", 2, "RN20 b=2", "#1565C0"),
        ("cifar10_resnet20", 4, "RN20 b=4", "#90CAF9"),
        ("cifar10_vgg11_bn", 2, "VGG b=2", "#C62828"),
        ("cifar10_vgg11_bn", 4, "VGG b=4", "#FFAB91"),
    ]):
        ys = [float(next(r["blackbox_mean_asr"] for r in rows if r["group"] == "4C_granularity" and r["source_model"] == src and int(r["gradient_budget"]) == g and r["setting"] == f"b={b}")) * 100 for g in gs]
        ax.bar(x + (idx - 1.5) * w, ys, width=w, color=col, label=lbl)
    ax.set_xticks(x)
    ax.set_xticklabels([f"G={g}" for g in gs])
    ax.set_ylim(60, 98)
    ax.set_title("(c) Micro-Round Size $b$")
    ax.legend(fontsize=6.8, loc="lower right", ncol=2)

    # (d) 4D: Epsilon generalization (4/255, 8/255, 16/255) on ResNet20 & VGG11 (average of both proxies)
    ax = axes[3]
    eps_list = [4, 8, 16]
    x = np.arange(len(eps_list))
    w = 0.2
    for idx, (m, col) in enumerate([
        ("MI-fixed", COLORS["MI-fixed"]),
        ("BSR-M2-scaled", COLORS["BSR-M2-scaled"]),
        ("BSR-M2-fixed", COLORS["BSR-M2-fixed"]),
        ("AdaBudget-Sample", COLORS["AdaBudget-BSR"]),
    ]):
        ys = []
        for e in eps_list:
            vals = [float(r["blackbox_mean_asr"]) * 100 for r in rows
                    if r["group"] == "4D_epsilon" and r["setting"] == f"eps={e}/255 | {m}"]
            ys.append(np.mean(vals))
        ax.bar(x + (idx - 1.5) * w, ys, width=w, color=col, label=m.replace("-Sample", ""))
    ax.set_xticks(x)
    ax.set_xticklabels(["$\\epsilon=4/255$", "$\\epsilon=8/255$", "$\\epsilon=16/255$"], fontsize=7.8)
    ax.set_ylim(25, 104)
    ax.set_title("(d) Perturbation Bound $\\epsilon$ ($G=40$)")
    ax.legend(fontsize=6.8, loc="upper left")

    fig.tight_layout()
    save_fig(fig, fig_dir / "fig5_ablations")


# ---------------------------------------------------------------------------
# Figure 6: 3D Budget (Exp 6, K=1 vs K=2) & Held-Out Bootstrap 95% CI (Exp 5)
# ---------------------------------------------------------------------------
def make_fig6(fig_dir: Path):
    e6 = read_csv(AGGREGATE_REPORTS / "exp6_ensemble_3d" / "exp6_summary.csv")
    e5 = read_csv(AGGREGATE_REPORTS / "exp5_heldout" / "exp5_comparisons.csv")

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.0), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # (a) 3D Budget K=1 vs K=2 at equal G
    ax = axes[0]
    gs = [20, 40, 80]
    styles = [
        ("K=1 | resnet20 AdaBudget", "K=1 ResNet20 AdaBudget", "#00897B", "-", "*", 2.4),
        ("K=1 | vgg11_bn AdaBudget", "K=1 VGG11-BN AdaBudget", "#D81B60", "-", "o", 2.2),
        ("K=2 | Ens-AdaBudget-Sample", "K=2 Ens-AdaBudget", "#1E88E5", "--", "D", 2.0),
        ("K=2 | Ens-MI (fixed)", "K=2 Ens-MI (fixed)", "#5C6BC0", ":", "^", 1.7),
        ("K=2 | Ens-BSR (fixed)", "K=2 Ens-BSR (fixed)", "#EF5350", "-.", "s", 1.8),
        ("K=2 | Ens-BSR (scaled)", "K=2 Ens-BSR (scaled)", "#FB8C00", "-.", "v", 1.7),
    ]
    for m, lbl, col, ls, mk, lw in styles:
        pts = sorted((int(r["gradient_budget"]), float(r["mean_target_asr"]) * 100) for r in e6 if r["method"] == m)
        xs, ys = zip(*pts)
        ax.plot(xs, ys, ls, color=col, marker=mk, linewidth=lw, markersize=6 if mk == "*" else 4.5, label=lbl)
    ax.set_xticks(gs)
    ax.set_xlabel("Total 3D Gradient Budget $G = T \\times M \\times K$")
    ax.set_ylabel("Mean Black-Box ASR across 5 Targets (%)")
    ax.set_title("(a) 3D Budget Allocation: $K=1$ vs $K=2$ Ensemble")
    ax.set_ylim(28, 100)
    ax.legend(fontsize=7.3, loc="lower right", frameon=True, framealpha=0.88)

    # (b) Held-out 1,000-image Forest Plot (G=40, AdaBudget-BSR vs BSR-M2-scaled & MI-fixed)
    ax = axes[1]
    sub = [r for r in e5 if int(r["gradient_budget"]) == 40 and r["method_a"] == "AdaBudget-BSR"
           and r["method_b"] in {"BSR-M2-scaled", "BSR-M2-fixed"}]
    # Group by (source, target) and show both contrasts
    pairs_order = []
    for src in ("cifar10_resnet20", "cifar10_vgg11_bn"):
        tgts = sorted({r["target_model"] for r in sub if r["source_model"] == src})
        for t in tgts:
            pairs_order.append((src, t))

    y_pos = np.arange(len(pairs_order))
    for offset, mb, col, mk, lbl in [
        (-0.16, "BSR-M2-scaled", "#FB8C00", "o", "vs BSR-M2 (scaled)"),
        (0.16, "BSR-M2-fixed", "#D81B60", "s", "vs BSR-M2 (fixed)"),
    ]:
        diffs, err_lo, err_hi = [], [], []
        for src, t in pairs_order:
            r = next(x for x in sub if x["source_model"] == src and x["target_model"] == t and x["method_b"] == mb)
            d = float(r["diff_a_minus_b"]) * 100
            lo = float(r["ci95_lower"]) * 100
            hi = float(r["ci95_upper"]) * 100
            diffs.append(d)
            err_lo.append(d - lo)
            err_hi.append(hi - d)
        ax.errorbar(diffs, y_pos + offset, xerr=[err_lo, err_hi], fmt=mk, color=col,
                    capsize=2.5, markersize=4.2, linewidth=1.3, label=lbl)

    ax.axvline(0.0, color="black", linestyle="--", linewidth=1.0, alpha=0.7)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([
        f"{s.replace('cifar10_', '').replace('resnet20', 'RN20').replace('vgg11_bn', 'VGG11')}→"
        f"{t.replace('cifar10_', '').replace('mobilenetv2_x1_0', 'MBV2').replace('shufflenetv2_x1_0', 'ShufV2').replace('resnet', 'RN').replace('vgg', 'VGG').replace('_bn', '').replace('repvgg_a0', 'RepVGG')}"
        for s, t in pairs_order
    ], fontsize=7.6)
    ax.set_xlabel("Paired ASR Gain $\\Delta$ with 95% Bootstrap CI (pp)")
    ax.set_title("(b) Held-Out Unseen Confirmation ($N=1,000, G=40$)")
    ax.legend(fontsize=7.5, loc="lower right", frameon=True, framealpha=0.88)

    fig.tight_layout()
    save_fig(fig, fig_dir / "fig6_3d_budget_heldout")


# ---------------------------------------------------------------------------
# Auto-generate LaTeX Tables
# ---------------------------------------------------------------------------
def generate_latex_tables(tab_dir: Path):
    tab_dir.mkdir(parents=True, exist_ok=True)

    # Table 1: ImageNet Main Table (ResNet-50 & VGG16-BN)
    r50 = read_csv(AGGREGATE_REPORTS / "imagenet_resnet50_n1000" / "imagenet_summary.csv")
    v16 = read_csv(AGGREGATE_REPORTS / "imagenet_vgg16_bn_n1000" / "imagenet_summary.csv")

    t1 = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Matched-gradient-budget transferability on 1{,}000 validation images across 10 ILSVRC2012 classes (Imagenette-10, $224\times 224$, $\epsilon=16/255$, single run per setting) evaluated on 1{,}000-way ImageNet-pretrained models. Best 5-target mean per budget is \textbf{bold}; second best is \underline{underlined}.}",
        r"\label{tab:imagenet_main}",
        r"\setlength{\tabcolsep}{4.5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{c l r r r r r r r r r r r}",
        r"\toprule",
        r"$G$ & Method & WB & \textbf{5-Tgt Mean} & CNN (3) & ViT/Swin (2) & Def. (3) & VGG16 & Dense121 & ViT-B/16 & Swin-T & ConvNeXt & Time (s) \\",
        r"\midrule",
        r"\multicolumn{13}{l}{\textit{Surrogate: ResNet-50 (Targets: VGG16-BN, DenseNet-121, ViT-B/16, Swin-T, ConvNeXt-T + 3 Input Defenses)}} \\",
        r"\midrule",
    ]
    keep_r50 = ["MI-fixed", "MI-scaled", "DI-M1-fixed", "SIM-M2-fixed", "BSR-M2-scaled", "BSR-M2-fixed",
                "AdaBudget-BSR", "AdaBudget-V2-Hybrid", "AdaBudget-V2-M1M2"]
    disp = {
        "MI-fixed": "MI-FGSM (fixed)", "MI-scaled": "MI-FGSM (scaled)",
        "DI-M1-fixed": "DI-FGSM ($M=1$)", "SIM-M2-fixed": "SIM ($M=2$)",
        "BSR-M2-scaled": "BSR ($M=2$, scaled)", "BSR-M2-fixed": "BSR ($M=2$, fixed)",
        "AdaBudget-BSR": "AdaBudget-v1", "AdaBudget-V2-Hybrid": "AdaBudget-V2-Hybrid",
        "AdaBudget-V2-M1M2": "AdaBudget-V2 (M1$\\to$M2)",
    }
    for g in (20, 40, 80):
        grp = [r for r in r50 if int(r["gradient_budget"]) == g and r["method"] in keep_r50]
        grp.sort(key=lambda r: keep_r50.index(r["method"]))
        vals = sorted([float(r["bb_all_mean"]) for r in grp], reverse=True)
        best, second = vals[0], vals[1]
        for idx, r in enumerate(grp):
            g_col = str(g) if idx == 0 else ""
            m_val = float(r["bb_all_mean"])
            m_str = f"\\textbf{{{m_val*100:.2f}}}" if abs(m_val - best) < 1e-9 else (
                f"\\underline{{{m_val*100:.2f}}}" if abs(m_val - second) < 1e-9 else f"{m_val*100:.2f}"
            )
            t1.append(
                f"{g_col} & {disp[r['method']]} & {float(r['source_asr'])*100:.1f} & {m_str} "
                f"& {float(r['bb_cnn_mean'])*100:.2f} & {float(r['bb_vit_mean'])*100:.2f} & {float(r['defense_mean'])*100:.2f} "
                f"& {float(r['asr_vgg16_bn'])*100:.1f} & {float(r['asr_densenet121'])*100:.1f} "
                f"& {float(r['asr_vit_b_16'])*100:.1f} & {float(r['asr_swin_t'])*100:.1f} "
                f"& {float(r['asr_convnext_tiny'])*100:.1f} & {float(r['mean_attack_seconds']):.0f} \\\\"
            )
        if g != 80:
            t1.append(r"\cmidrule(lr){1-13}")

    t1.extend([
        r"\midrule",
        r"\multicolumn{13}{l}{\textit{Surrogate: VGG-16-BN (Targets: ResNet-50, DenseNet-121, ViT-B/16, Swin-T, ConvNeXt-T + 3 Input Defenses)}} \\",
        r"\midrule",
        r"$G$ & Method & WB & \textbf{5-Tgt Mean} & CNN (3) & ViT/Swin (2) & Def. (3) & ResNet50 & Dense121 & ViT-B/16 & Swin-T & ConvNeXt & Time (s) \\",
        r"\midrule",
    ])
    keep_v16 = ["MI-fixed", "SIM-M2-fixed", "BSR-M2-scaled", "BSR-M2-fixed",
                "AdaBudget-BSR", "AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid"]
    for g in (20, 40, 80):
        grp = [r for r in v16 if int(r["gradient_budget"]) == g and r["method"] in keep_v16]
        grp.sort(key=lambda r: keep_v16.index(r["method"]))
        vals = sorted([float(r["bb_all_mean"]) for r in grp], reverse=True)
        best, second = vals[0], vals[1]
        for idx, r in enumerate(grp):
            g_col = str(g) if idx == 0 else ""
            m_val = float(r["bb_all_mean"])
            m_str = f"\\textbf{{{m_val*100:.2f}}}" if abs(m_val - best) < 1e-9 else (
                f"\\underline{{{m_val*100:.2f}}}" if abs(m_val - second) < 1e-9 else f"{m_val*100:.2f}"
            )
            t1.append(
                f"{g_col} & {disp[r['method']]} & {float(r['source_asr'])*100:.1f} & {m_str} "
                f"& {float(r['bb_cnn_mean'])*100:.2f} & {float(r['bb_vit_mean'])*100:.2f} & {float(r['defense_mean'])*100:.2f} "
                f"& {float(r['asr_resnet50'])*100:.1f} & {float(r['asr_densenet121'])*100:.1f} "
                f"& {float(r['asr_vit_b_16'])*100:.1f} & {float(r['asr_swin_t'])*100:.1f} "
                f"& {float(r['asr_convnext_tiny'])*100:.1f} & {float(r['mean_attack_seconds']):.0f} \\\\"
            )
        if g != 80:
            t1.append(r"\cmidrule(lr){1-13}")

    t1.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}"])
    (tab_dir / "table1_imagenet_main.tex").write_text("\n".join(t1) + "\n", encoding="utf-8")

    # Table 2: CIFAR-10 Main Summary (3 Proxies x 6 Clean Targets + Defenses at G=20, 40, 80)
    e3 = read_csv(AGGREGATE_REPORTS / "exp3_cifar_matrix" / "exp3_summary.csv")
    c_models = ["cifar10_resnet20", "cifar10_mobilenetv2_x1_0", "cifar10_vgg11_bn",
                "cifar10_resnet56", "cifar10_vgg16_bn", "cifar10_shufflenetv2_x1_0", "cifar10_repvgg_a0"]
    c_lookup = {(r["source_model"], r["target_eval"], r["method"], int(r["gradient_budget"])): float(r["asr"]) * 100
                for r in e3}
    t2_methods = [
        "MI-fixed", "DI-M1-fixed", "DI-M2-fixed", "SIM-M2-fixed", "SIA-M2-fixed",
        "BSR-M2-scaled", "BSR-M2-fixed",
        "AdaBudget-Global", "AdaBudget-DI", "AdaBudget-SIM", "AdaBudget-SIA",
        "AdaBudget-BSR", "AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid",
    ]
    t2 = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{CIFAR-10 exploratory equal-budget matrix across 3 surrogates and 6 unseen clean targets per surrogate ($N=1{,}000$, $\epsilon=8/255$, 3 seeds averaged for stochastic methods). Dashes indicate configurations not evaluated on MobileNetV2.}",
        r"\label{tab:cifar_main}",
        r"\setlength{\tabcolsep}{4.5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{l rrr rrr rrr r}",
        r"\toprule",
        r"& \multicolumn{3}{c}{ResNet20 Proxy (Mean BB)} & \multicolumn{3}{c}{VGG11-BN Proxy (Mean BB)} & \multicolumn{3}{c}{MobileNetV2 Proxy (Mean BB)} & Overall \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}",
        r"Method & $G=20$ & $G=40$ & $G=80$ & $G=20$ & $G=40$ & $G=80$ & $G=20$ & $G=40$ & $G=80$ & Mean \\",
        r"\midrule",
    ]
    def proxy_mean(src, m, g):
        tgts = [t for t in c_models if t != src]
        vals = [c_lookup[(src, t, m, g)] for t in tgts if (src, t, m, g) in c_lookup]
        return _mean(vals) if vals else float("nan")

    # Compute column maxima
    col_vals = defaultdict(list)
    for m in t2_methods:
        for src in ("cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"):
            for g in (20, 40, 80):
                v = proxy_mean(src, m, g)
                if not math.isnan(v):
                    col_vals[(src, g)].append(v)

    ov_map = {}
    for m in t2_methods:
        vals_all = [proxy_mean(src, m, g) for src in ("cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0") for g in (20, 40, 80)]
        if all(not math.isnan(v) for v in vals_all):
            ov_map[m] = _mean(vals_all)
    best_ov = max(ov_map.values()) if ov_map else float("nan")

    for m in t2_methods:
        if m == "AdaBudget-Global":
            t2.append(r"\midrule")
        cells = []
        for src in ("cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"):
            for g in (20, 40, 80):
                v = proxy_mean(src, m, g)
                if math.isnan(v):
                    cells.append("--")
                else:
                    best = max(col_vals[(src, g)])
                    cells.append(f"\\textbf{{{v:.2f}}}" if abs(v - best) < 1e-6 else f"{v:.2f}")
        if m in ov_map:
            ov = f"\\textbf{{{ov_map[m]:.2f}}}" if abs(ov_map[m] - best_ov) < 1e-6 else f"{ov_map[m]:.2f}"
        else:
            ov = "--"
        t2.append(f"{m} & " + " & ".join(cells) + f" & {ov} \\\\")
    t2.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}"])
    (tab_dir / "table2_cifar_matrix.tex").write_text("\n".join(t2) + "\n", encoding="utf-8")

    # Table 3: Held-out Confirmation Summary (Exp 5 + Exp 9 DI-M1 confirmation)
    e5 = read_csv(AGGREGATE_REPORTS / "exp5_heldout" / "exp5_comparisons.csv")
    e5_sum = read_csv(AGGREGATE_REPORTS / "exp5_heldout" / "exp5_summary.csv")
    e5_lut = {(r["source_model"], r["target_model"], int(r["gradient_budget"]), r["method"]): float(r["asr"]) * 100.0
              for r in e5_sum}
    e9_ci_path = AGGREGATE_REPORTS / "exp9_di_m1_confirmation" / "paired_ci.csv"
    e9_ci = read_csv(e9_ci_path) if e9_ci_path.is_file() else []
    t3 = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Disjoint CIFAR-10 confirmation split ($N=1{,}000$, zero index overlap with exploration set). Differences are in percentage points across 36 (surrogate, target, budget) cells. CI+ counts marginal 95\% percentile Bootstrap intervals (10{,}000 image-level replicates, unadjusted for multiplicity) whose lower bound exceeds zero.}",
        r"\label{tab:heldout}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\resizebox{\columnwidth}{!}{%",
        r"\begin{tabular}{l l r r r c}",
        r"\toprule",
        r"AdaBudget ($A$) & Baseline ($B$) & Mean $\Delta$ & Min $\Delta$ & Max $\Delta$ & CI+ (/36) \\",
        r"\midrule",
    ]
    for ma, mb, ma_lbl in (
        ("AdaBudget-BSR", "BSR-M2-scaled", "AdaBudget-BSR"),
        ("AdaBudget-BSR", "BSR-M2-fixed", "AdaBudget-BSR"),
        ("AdaBudget-BSR", "MI-fixed", "AdaBudget-BSR"),
        ("AdaBudget-BSR", "DI-M2-fixed", "AdaBudget-BSR"),
        ("AdaBudget-BSR", "DI-M1-fixed", "AdaBudget-BSR"),
        ("AdaBudget-SIM", "SIM-M2-fixed", "AdaBudget-SIM"),
    ):
        if mb == "DI-M1-fixed" and e9_ci:
            ds = [float(r["delta_pp"]) for r in e9_ci]
            sigs = f"{sum(1 for r in e9_ci if float(r['ci95_lo_pp']) > 0.0)}/{len(e9_ci)}"
        else:
            sub = [r for r in e5 if r["method_a"] == ma and r["method_b"] == mb]
            if sub:
                ds = [float(r["diff_a_minus_b"]) * 100.0 for r in sub]
                sigs = f"{sum(1 for r in sub if float(r['ci95_lower']) > 0.0)}/{len(sub)}"
            else:
                ds = []
                for src in ("cifar10_resnet20", "cifar10_vgg11_bn"):
                    tgts = sorted({r["target_model"] for r in e5_sum if r["source_model"] == src})
                    for g in (20, 40, 80):
                        for t in tgts:
                            ds.append(e5_lut[(src, t, g, ma)] - e5_lut[(src, t, g, mb)])
                sigs = "--"
        t3.append(
            f"{ma_lbl} & {mb} & {_mean(ds):+.2f} & {min(ds):+.2f} & {max(ds):+.2f} & {sigs} \\\\"
        )
    t3.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table}"])
    (tab_dir / "table3_heldout_ci.tex").write_text("\n".join(t3) + "\n", encoding="utf-8")

    # Table 4: Ablation & Sensitivity Summary (Exp 4A/4B/4C/4D)
    e4 = read_csv(AGGREGATE_REPORTS / "exp4_ablations" / "exp4_ablations.csv")
    e4_map = {
        (r["group"], r["source_model"], int(r["gradient_budget"]), r["setting"]): float(r["blackbox_mean_asr"]) * 100.0
        for r in e4
    }
    t4 = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Ablation and sensitivity study on CIFAR-10 (mean black-box ASR across 6 targets, \%).}",
        r"\label{tab:ablations}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\resizebox{\columnwidth}{!}{%",
        r"\begin{tabular}{l l r r r r}",
        r"\toprule",
        r"Study & Setting & RN20 ($G=20$) & RN20 ($G=80$) & VGG11 ($G=20$) & VGG11 ($G=80$) \\",
        r"\midrule",
    ]
    for k in ("0.0", "0.5", "1.0", "2.0", "5.0"):
        s = f"kappa={k}"
        t4.append(
            f"Margin $\\kappa$ & $\\kappa={k}$ & {e4_map[('4A_kappa','cifar10_resnet20',20,s)]:.2f} "
            f"& {e4_map[('4A_kappa','cifar10_resnet20',80,s)]:.2f} "
            f"& {e4_map[('4A_kappa','cifar10_vgg11_bn',20,s)]:.2f} "
            f"& {e4_map[('4A_kappa','cifar10_vgg11_bn',80,s)]:.2f} \\\\"
        )
    t4.append(r"\midrule")
    for b in (2, 4):
        s = f"b={b}"
        t4.append(
            f"Round size & $b={b}$ & {e4_map[('4C_granularity','cifar10_resnet20',20,s)]:.2f} "
            f"& {e4_map[('4C_granularity','cifar10_resnet20',80,s)]:.2f} "
            f"& {e4_map[('4C_granularity','cifar10_vgg11_bn',20,s)]:.2f} "
            f"& {e4_map[('4C_granularity','cifar10_vgg11_bn',80,s)]:.2f} \\\\"
        )
    t4.append(r"\midrule")
    t4.append(r"\multicolumn{6}{l}{\textit{Perturbation Bound $\epsilon$ Generalization at $G=40$ (Mean BB ASR, \%)}} \\")
    t4.append(r"Bound $\epsilon$ & Method & \multicolumn{2}{c}{ResNet20 Proxy} & \multicolumn{2}{c}{VGG11-BN Proxy} \\")
    for e_val in (4, 8, 16):
        for m in ("MI-fixed", "BSR-M2-scaled", "BSR-M2-fixed", "AdaBudget-Sample"):
            s = f"eps={e_val}/255 | {m}"
            v_rn = e4_map[("4D_epsilon", "cifar10_resnet20", 40, s)]
            v_vg = e4_map[("4D_epsilon", "cifar10_vgg11_bn", 40, s)]
            m_lbl = r"\textbf{AdaBudget (Ours)}" if m == "AdaBudget-Sample" else m
            v_rn_s = f"\\textbf{{{v_rn:.2f}}}" if m == "AdaBudget-Sample" else f"{v_rn:.2f}"
            v_vg_s = f"\\textbf{{{v_vg:.2f}}}" if m == "AdaBudget-Sample" else f"{v_vg:.2f}"
            e_col = f"$\\epsilon={e_val}/255$" if m == "MI-fixed" else ""
            t4.append(f"{e_col} & {m_lbl} & \\multicolumn{{2}}{{c}}{{{v_rn_s}}} & \\multicolumn{{2}}{{c}}{{{v_vg_s}}} \\\\")
        if e_val != 16:
            t4.append(r"\cmidrule(lr){1-6}")
    t4.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table}"])
    (tab_dir / "table4_ablations.tex").write_text("\n".join(t4) + "\n", encoding="utf-8")

    # Table 5: 3D Equal-Budget Evaluation (Exp 6, G = T x M x K)
    e6 = read_csv(AGGREGATE_REPORTS / "exp6_ensemble_3d" / "exp6_summary.csv")
    t5 = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{3D equal-budget evaluation ($G = T \times M \times K$) comparing $K=1$ single surrogates against $K=2$ ensembles (ResNet20 + VGG11-BN) on 5 unseen targets + JPEG-75.}",
        r"\label{tab:3d_budget}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\resizebox{\columnwidth}{!}{%",
        r"\begin{tabular}{c l r r r}",
        r"\toprule",
        r"$G$ & Configuration & Mean BB ASR (\%) & MBV2+JPEG75 (\%) & Time (s) \\",
        r"\midrule",
    ]
    for g in (20, 40, 80):
        grp = [r for r in e6 if int(r["gradient_budget"]) == g]
        best = max(float(r["mean_target_asr"]) for r in grp)
        for idx, r in enumerate(grp):
            g_col = str(g) if idx == 0 else ""
            v = float(r["mean_target_asr"]) * 100.0
            v_str = f"\\textbf{{{v:.2f}}}" if abs(float(r["mean_target_asr"]) - best) < 1e-9 else f"{v:.2f}"
            lbl = (
                r["method"]
                .replace("K=1 | ", "$K=1$: ")
                .replace("K=2 | ", "$K=2$: ")
                .replace("resnet20", "ResNet20")
                .replace("vgg11_bn", "VGG11-BN")
                .replace("_", r"\_")
            )
            t5.append(
                f"{g_col} & {lbl} & {v_str} & {float(r['jpeg75_asr'])*100:.2f} & {float(r['mean_attack_seconds']):.1f} \\\\"
            )
        if g != 80:
            t5.append(r"\cmidrule(lr){1-5}")
    t5.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table}"])
    (tab_dir / "table5_3d_budget.tex").write_text("\n".join(t5) + "\n", encoding="utf-8")

    # Table 6: Controlled 4-Common-Target Imagenette-10 Paired Macro Bootstrap 95% CIs
    macro_path = AGGREGATE_REPORTS / "raw_audit" / "paired_macro_ci.csv"
    macro_rows = read_csv(macro_path)
    m_lut = {(r["source"], int(r["G"]), int(r["targets"]), r["contrast"]): r for r in macro_rows}

    common_cols = ["asr_densenet121", "asr_convnext_tiny", "asr_vit_b_16", "asr_swin_t"]
    def mean4(rows, method, g):
        row = next(r for r in rows if r["method"] == method and int(r["gradient_budget"]) == g)
        return _mean([float(row[c]) * 100.0 for c in common_cols])

    t6 = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\caption{Controlled 4-common-target analysis on Imagenette-10 (shared unseen targets: DenseNet-121, ConvNeXt-Tiny, ViT-B/16, Swin-T). Paired macro 95\% percentile Bootstrap intervals (10{,}000 replicates, shared image indices across surrogates, methods, and targets; marginal and unadjusted) quantify V2 gains over static BSR and surrogate dependence (ResNet-50 minus VGG-16-BN).}",
        r"\label{tab:common_targets_ci}",
        r"\setlength{\tabcolsep}{5pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{l c r r r c c}",
        r"\toprule",
        r"Surrogate / Contrast & $G$ & BSR-scaled (\%) & BSR-fixed (\%) & AdaV2 (\%) & V2 $-$ BSR-scaled [95\% CI] & V2 $-$ BSR-fixed [95\% CI] \\",
        r"\midrule",
    ]
    for src_key, src_lbl, src_rows in (("resnet50", "ResNet-50", r50), ("vgg16_bn", "VGG-16-BN", v16)):
        for g in (20, 40, 80):
            s_val = mean4(src_rows, "BSR-M2-scaled", g)
            f_val = mean4(src_rows, "BSR-M2-fixed", g)
            v_val = mean4(src_rows, "AdaBudget-V2-M1M2", g)
            cs = m_lut[(src_key, g, 4, "V2 minus scaled")]
            cf = m_lut[(src_key, g, 4, "V2 minus fixed")]
            cs_s = f"{float(cs['delta_pp']):+.2f} [{float(cs['lo95_pp']):+.2f}, {float(cs['hi95_pp']):+.2f}]"
            cf_s = f"{float(cf['delta_pp']):+.2f} [{float(cf['lo95_pp']):+.2f}, {float(cf['hi95_pp']):+.2f}]"
            t6.append(f"{src_lbl if g==20 else ''} & {g} & {s_val:.2f} & {f_val:.2f} & {v_val:.2f} & {cs_s} & {cf_s} \\\\")
        t6.append(r"\cmidrule(lr){1-7}")
    for g in (20, 40, 80):
        cs = m_lut[("RN50 minus VGG16", g, 4, "V2 minus scaled")]
        cf = m_lut[("RN50 minus VGG16", g, 4, "V2 minus fixed")]
        cs_s = f"{float(cs['delta_pp']):+.2f} [{float(cs['lo95_pp']):+.2f}, {float(cs['hi95_pp']):+.2f}]"
        cf_s = f"{float(cf['delta_pp']):+.2f} [{float(cf['lo95_pp']):+.2f}, {float(cf['hi95_pp']):+.2f}]"
        t6.append(f"{'RN50 $-$ VGG16 (Gain Diff.)' if g==20 else ''} & {g} & -- & -- & -- & {cs_s} & {cf_s} \\\\")
    t6.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}"])
    (tab_dir / "table6_common_targets_ci.tex").write_text("\n".join(t6) + "\n", encoding="utf-8")

    # Table 7: Exp 9 (DI-M1 Cross-Budget Interaction) & Exp 10 (Permuted-Switch Mechanism Ablation)
    e9_int_path = AGGREGATE_REPORTS / "exp9_di_m1_confirmation" / "budget_interaction.csv"
    e10_sum_path = AGGREGATE_REPORTS / "exp10_permuted_switch" / "summary.csv"
    e10_ci_path = AGGREGATE_REPORTS / "exp10_permuted_switch" / "paired_ci.csv"
    e10_sw_path = AGGREGATE_REPORTS / "exp10_permuted_switch" / "switch_statistics.csv"
    if e9_int_path.is_file() and e10_sum_path.is_file():
        e9_int = read_csv(e9_int_path)
        e10_sum = read_csv(e10_sum_path)
        e10_ci = read_csv(e10_ci_path)
        e10_sw = read_csv(e10_sw_path)

        e9_lut = {(r["scope"], r["metric"]): r for r in e9_int}
        e10_ci_lut = {
            (r["scope"], int(r["gradient_budget"]), r["method_a"], r["method_b"]): r
            for r in e10_ci if r["level"] == "macro"
        }
        e10_sw_lut = {(r["source_model"], int(r["gradient_budget"]), r["method"]): r for r in e10_sw}

        def e10_macro(src, g, meth):
            vals = [float(r["asr"]) * 100.0 for r in e10_sum
                    if r["source_model"] == src and int(r["gradient_budget"]) == g and r["method"] == meth]
            return _mean(vals)

        t7 = [
            r"\begin{table*}[t]",
            r"\centering",
            r"\caption{Disjoint CIFAR-10 confirmation ($N=1{,}000$, 3 seeds) for \textbf{Panel A (Exp~9)}: cross-budget interaction $\Delta_G = \mathrm{AdaBudget\text{-}BSR} - \mathrm{DI\text{-}M1}$ and $D = \Delta_{80}-\Delta_{20}$; and \textbf{Panel B (Exp~10)}: Permuted-Switch mechanism ablation matching dataset-wide switching-round, update-count, and nominal step-length distributions. All 95\% CIs use 10{,}000 shared-image-index paired Bootstrap replicates (marginal, unadjusted).}",
            r"\label{tab:exp9_exp10}",
            r"\setlength{\tabcolsep}{4.5pt}",
            r"\resizebox{\textwidth}{!}{%",
            r"\begin{tabular}{l c r r r r c c c}",
            r"\toprule",
            r"\multicolumn{9}{l}{\textit{Panel A (Exp~9): Disjoint Confirmation of AdaBudget-BSR vs.\ Single-View DI-M1 (Cross-Budget Interaction, pp)}} \\",
            r"\midrule",
            r"Scope & Pairs & $\Delta_{20}$ [95\% CI] & $\Delta_{40}$ [95\% CI] & $\Delta_{80}$ [95\% CI] & \multicolumn{2}{c}{$D = \Delta_{80}-\Delta_{20}$ [95\% CI]} & Pos.\ at $G=20/40/80$ & Pos.\ $D$ \\",
            r"\midrule",
        ]
        for sc, sc_lbl in (("pooled_2surrogates", "Pooled (2 Proxies)"), ("cifar10_resnet20", "ResNet20 Proxy"), ("cifar10_vgg11_bn", "VGG11-BN Proxy")):
            r20, r40, r80, rd = e9_lut[(sc, "Delta_20")], e9_lut[(sc, "Delta_40")], e9_lut[(sc, "Delta_80")], e9_lut[(sc, "D_80_minus_20")]
            fmt = lambda r: f"{float(r['point_pp']):+.2f} [{float(r['ci95_lo_pp']):+.2f}, {float(r['ci95_hi_pp']):+.2f}]"
            pos_str = f"{r20['positive_pairs']}/{r40['positive_pairs']}/{r80['positive_pairs']}"
            t7.append(
                f"{sc_lbl} & {r20['n_pairs']} & {fmt(r20)} & {fmt(r40)} & {fmt(r80)} & \\multicolumn{{2}}{{c}}{{\\textbf{{{fmt(rd)}}}}} & {pos_str} & {rd['positive_pairs']}/{rd['n_pairs']} \\\\"
            )
        t7.extend([
            r"\midrule",
            r"\multicolumn{9}{l}{\textit{Panel B (Exp~10): Permuted-Switch Mechanism Ablation (6-Target Mean ASR \%, Paired Macro 95\% CI in pp, and Switching Statistics)}} \\",
            r"\midrule",
            r"Surrogate & $G$ & Static-BSR & Global & Permuted & \textbf{AdaBudget} & Ada $-$ Permuted [95\% CI] & Perm.\ $-$ Static [95\% CI] & Mean $n_A$ / Never-B \\",
            r"\midrule",
        ])
        for s_key, s_lbl in (("cifar10_resnet20", "ResNet20"), ("cifar10_vgg11_bn", "VGG11-BN")):
            for g in (20, 40, 80):
                ap = e10_ci_lut[(s_key, g, "AdaBudget", "Permuted-Switch")]
                ps = e10_ci_lut[(s_key, g, "Permuted-Switch", "Static-BSR")]
                sw = e10_sw_lut[(s_key, g, "AdaBudget")]
                ap_s = f"{float(ap['delta_pp']):+.2f} [{float(ap['ci95_lo_pp']):+.2f}, {float(ap['ci95_hi_pp']):+.2f}]"
                ap_cell = f"\\textbf{{{ap_s}}}" if float(ap["ci95_lo_pp"]) > 0.0 else ap_s
                ps_s = f"{float(ps['delta_pp']):+.2f} [{float(ps['ci95_lo_pp']):+.2f}, {float(ps['ci95_hi_pp']):+.2f}]"
                t7.append(
                    f"{s_lbl if g==20 else ''} & {g} & {e10_macro(s_key,g,'Static-BSR'):.2f} "
                    f"& {e10_macro(s_key,g,'Global-Switch'):.2f} & {e10_macro(s_key,g,'Permuted-Switch'):.2f} "
                    f"& \\textbf{{{e10_macro(s_key,g,'AdaBudget'):.2f}}} & {ap_cell} & {ps_s} "
                    f"& {float(sw['mean_n_A_rounds']):.2f} / {float(sw['never_entered_B_pct']):.1f}\\% \\\\"
                )
            t7.append(r"\cmidrule(lr){1-9}")
        for g in (20, 40, 80):
            ap = e10_ci_lut[("pooled_2surrogates", g, "AdaBudget", "Permuted-Switch")]
            ps = e10_ci_lut[("pooled_2surrogates", g, "Permuted-Switch", "Static-BSR")]
            ag = e10_ci_lut[("pooled_2surrogates", g, "AdaBudget", "Global-Switch")]
            ap_s = f"{float(ap['delta_pp']):+.2f} [{float(ap['ci95_lo_pp']):+.2f}, {float(ap['ci95_hi_pp']):+.2f}]"
            ps_s = f"{float(ps['delta_pp']):+.2f} [{float(ps['ci95_lo_pp']):+.2f}, {float(ps['ci95_hi_pp']):+.2f}]"
            ag_s = f"Ada$-$Global: {float(ag['delta_pp']):+.2f}"
            t7.append(
                f"{'Pooled (12 Pairs)' if g==20 else ''} & {g} & -- & -- & -- & -- "
                f"& \\textbf{{{ap_s}}} & {ps_s} & {ag_s} \\\\"
            )
        t7.extend([r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}"])
        (tab_dir / "table7_exp9_exp10.tex").write_text("\n".join(t7) + "\n", encoding="utf-8")

    print(f"  [tables] wrote 7 LaTeX tables to {tab_dir}")


def main():
    parser = argparse.ArgumentParser(description="Generate paper figures and LaTeX tables.")
    parser.add_argument("--tables-only", action="store_true", help="Only generate LaTeX tables (no matplotlib/numpy required).")
    args = parser.parse_args()

    fig_dir = PAPER_ROOT / "figures"
    tab_dir = PAPER_ROOT / "tables"
    print("=== Generating CCF-B Paper Assets ===")
    if not args.tables_only:
        _setup_matplotlib()
        make_fig1(fig_dir)
        make_fig2(fig_dir)
        make_fig3(fig_dir)
        make_fig4(fig_dir)
        make_fig5(fig_dir)
        make_fig6(fig_dir)
    generate_latex_tables(tab_dir)
    print("=== Paper asset generation completed! ===")


if __name__ == "__main__":
    main()
