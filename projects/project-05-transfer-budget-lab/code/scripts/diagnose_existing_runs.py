#!/usr/bin/env python3
"""Zero-GPU mechanism diagnosis on completed transfer-budget-lab experiments.

Decomposes target transfer ASR into:
  1) Surrogate optimization sufficiency (source_asr, P(src_fail | tgt_clean_ok))
  2) Conditional transferability given surrogate success: P(tgt_fail | src_fail, tgt_clean_ok)
  3) Perturbation geometry & L_inf boundary utilization directly from saved cache/*.pt files.

Works both with numpy (fast full scan in WSL2 .venv) and in pure Python stdlib.
"""
from __future__ import annotations

import argparse
from array import array
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys
import zipfile

try:
    import numpy as np  # type: ignore
except ImportError:
    np = None


DEFAULT_EXPERIMENTS = [
    "v1_crossover_manual_01",
    "vgg_source_full_01",
    "vgg_source_expandG.json_01",
    "vgg_source_expandG.json_02",
    "vgg_source_expandG.json_03",
]


def load_tensor_f32(pt_path: Path):
    """Read the primary float32 NCHW tensor (data/0) from a PyTorch zip archive."""
    with zipfile.ZipFile(pt_path) as zf:
        data_member = next(n for n in zf.namelist() if n.endswith("/data/0"))
        raw = zf.read(data_member)
    if np is not None:
        return np.frombuffer(raw, dtype="<f4").reshape(1000, 3, 32, 32)
    arr = array("f")
    arr.frombytes(raw)
    if sys.byteorder != "little":
        arr.byteswap()
    return arr


def compute_perturbation_metrics(clean_tensor, adv_tensor, epsilon: float) -> dict:
    """Compute perturbation energy & boundary utilization metrics."""
    tol = 0.95 * epsilon
    pix_tol = 1e-4

    if np is not None:
        delta = np.abs(adv_tensor - clean_tensor)
        # Pixel is saturated if |delta| >= 0.95*eps OR clamped at [0, 1] image border
        clamped = (adv_tensor <= pix_tol) | (adv_tensor >= 1.0 - pix_tol)
        at_eps = delta >= tol
        # Active boundary saturation: reached eps bound (or hit image border while moving)
        sat_eps = float(np.mean(at_eps))
        sat_eff = float(np.mean(at_eps | (clamped & (delta > pix_tol))))
        mean_l1_ratio = float(np.mean(delta) / epsilon)
        l2_per_img = np.sqrt(np.sum(delta * delta, axis=(1, 2, 3)))
        mean_l2 = float(np.mean(l2_per_img))
        linf_per_img = np.max(delta, axis=(1, 2, 3))
        mean_linf_ratio = float(np.mean(linf_per_img) / epsilon)
        return {
            "mean_l1_over_eps": mean_l1_ratio,
            "mean_l2": mean_l2,
            "mean_linf_over_eps": mean_linf_ratio,
            "eps_boundary_sat_rate": sat_eps,
            "effective_boundary_sat_rate": sat_eff,
        }

    # Pure Python stdlib path (exact on every 4th element or full; exact full is ~0.35s/file if strided? Let's do exact strided=1 for full accuracy)
    n_total = len(clean_tensor)
    sum_abs = 0.0
    sum_sq = 0.0
    cnt_eps = 0
    cnt_eff = 0
    # Compute per-image L2 & Linf over 1000 images (3072 elements each)
    img_size = 3072
    n_imgs = n_total // img_size
    sum_img_l2 = 0.0
    sum_img_linf = 0.0
    for i in range(n_imgs):
        base = i * img_size
        end = base + img_size
        img_sq = 0.0
        img_max = 0.0
        for j in range(base, end):
            a = adv_tensor[j]
            d = a - clean_tensor[j]
            if d < 0.0:
                d = -d
            sum_abs += d
            sq = d * d
            img_sq += sq
            if d > img_max:
                img_max = d
            if d >= tol:
                cnt_eps += 1
                cnt_eff += 1
            elif d > pix_tol and (a <= pix_tol or a >= 1.0 - pix_tol):
                cnt_eff += 1
        sum_sq += img_sq
        sum_img_l2 += math.sqrt(img_sq)
        sum_img_linf += img_max
    return {
        "mean_l1_over_eps": (sum_abs / n_total) / epsilon,
        "mean_l2": sum_img_l2 / n_imgs,
        "mean_linf_over_eps": (sum_img_linf / n_imgs) / epsilon,
        "eps_boundary_sat_rate": cnt_eps / n_total,
        "effective_boundary_sat_rate": cnt_eff / n_total,
    }


def method_family(method_name: str, alpha_kind: str) -> str:
    if method_name.startswith("bsr_m2"):
        return "BSR (M=2, scaled)" if alpha_kind == "epsilon_over_steps" else "BSR (M=2, fixed)"
    if method_name.startswith("bsr_m4"):
        return "BSR (M=4, scaled)" if alpha_kind == "epsilon_over_steps" else "BSR (M=4, fixed)"
    if method_name.endswith("_fixed_step") or alpha_kind.startswith("fixed"):
        return "MI (fixed eps/10)"
    return "MI (scaled eps/T)"


def analyze_experiment(exp_dir: Path, pt_budgets: set[int] | None):
    cfg = json.loads((exp_dir / "config.frozen.json").read_text(encoding="utf-8"))
    source_model = cfg["source_model"]
    epsilon = float(cfg["epsilon"])

    # Load summary.csv for metadata (alpha, steps, views, timing, etc.)
    summary_meta = {}
    with (exp_dir / "summary.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["subset"] != "full1000":
                continue
            summary_meta[(row["target"], row["method"])] = row

    # Exact decomposition from predictions.csv (per target, method, seed)
    # Track on target-clean-correct subset (the exact ASR denominator)
    stats = defaultdict(lambda: {
        "n_tgt_ok": 0,
        "n_tgt_fail": 0,
        "n_src_fail_on_tgt_ok": 0,
        "n_both_fail_on_tgt_ok": 0,
        "n_src_ok_on_tgt_ok": 0,
        "n_tgt_fail_given_src_ok": 0,
        "n_src_clean_ok": 0,
        "n_src_adv_fail": 0,
        "n_both_clean_ok": 0,
        "n_both_clean_src_fail": 0,
        "n_both_clean_both_fail": 0,
    })

    with (exp_dir / "predictions.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["target"], row["method"], row["seed"])
            y = row["label"]
            tgt_ok = row["clean_prediction"] == y
            tgt_fail = row["adversarial_prediction"] != y
            src_ok_clean = row["source_clean_prediction"] == y
            src_fail = row["source_adversarial_prediction"] != y

            st = stats[key]
            if src_ok_clean:
                st["n_src_clean_ok"] += 1
                if src_fail:
                    st["n_src_adv_fail"] += 1
            if tgt_ok:
                st["n_tgt_ok"] += 1
                if tgt_fail:
                    st["n_tgt_fail"] += 1
                if src_fail:
                    st["n_src_fail_on_tgt_ok"] += 1
                    if tgt_fail:
                        st["n_both_fail_on_tgt_ok"] += 1
                else:
                    st["n_src_ok_on_tgt_ok"] += 1
                    if tgt_fail:
                        st["n_tgt_fail_given_src_ok"] += 1
                if src_ok_clean:
                    st["n_both_clean_ok"] += 1
                    if src_fail:
                        st["n_both_clean_src_fail"] += 1
                        if tgt_fail:
                            st["n_both_clean_both_fail"] += 1

    # Aggregate across seeds for each (target, method)
    grouped = defaultdict(list)
    for (target, method, seed), st in stats.items():
        tgt_asr = st["n_tgt_fail"] / st["n_tgt_ok"] if st["n_tgt_ok"] else float("nan")
        src_asr = st["n_src_adv_fail"] / st["n_src_clean_ok"] if st["n_src_clean_ok"] else float("nan")
        p_src_fail = st["n_src_fail_on_tgt_ok"] / st["n_tgt_ok"] if st["n_tgt_ok"] else float("nan")
        p_tgt_given_src_fail = (
            st["n_both_fail_on_tgt_ok"] / st["n_src_fail_on_tgt_ok"]
            if st["n_src_fail_on_tgt_ok"] else float("nan")
        )
        p_tgt_given_src_ok = (
            st["n_tgt_fail_given_src_ok"] / st["n_src_ok_on_tgt_ok"]
            if st["n_src_ok_on_tgt_ok"] else 0.0
        )
        # Also on intersection of both clean-correct
        p_both_src_fail = st["n_both_clean_src_fail"] / st["n_both_clean_ok"]
        p_both_cond_transfer = (
            st["n_both_clean_both_fail"] / st["n_both_clean_src_fail"]
            if st["n_both_clean_src_fail"] else float("nan")
        )
        grouped[(target, method)].append({
            "seed": seed,
            "tgt_asr": tgt_asr,
            "src_asr": src_asr,
            "p_src_fail": p_src_fail,
            "p_tgt_given_src_fail": p_tgt_given_src_fail,
            "p_tgt_given_src_ok": p_tgt_given_src_ok,
            "p_both_src_fail": p_both_src_fail,
            "p_both_cond_transfer": p_both_cond_transfer,
        })

    # Perturbation geometry from cache/*.pt (keyed by method, averaged over seeds)
    clean_tensor = None
    pt_cache_metrics = {}
    cache_dir = exp_dir / "cache"
    if cache_dir.is_dir():
        method_to_pts = defaultdict(list)
        for pt in sorted(cache_dir.glob("*.pt")):
            stem = pt.stem  # e.g. bsr_m2_g20_seed42 or mi_g20_fixed_step_deterministic
            method_name = stem.split("_seed")[0]
            if method_name.endswith("_deterministic"):
                method_name = method_name[: -len("_deterministic")]
            method_to_pts[method_name].append(pt)

        for method_name, pt_list in method_to_pts.items():
            # Find budget from summary_meta
            any_meta = next((m for (t, mname), m in summary_meta.items() if mname == method_name), None)
            if any_meta is None:
                continue
            budget = int(any_meta["gradient_budget"])
            if pt_budgets is not None and budget not in pt_budgets:
                continue
            if clean_tensor is None:
                clean_tensor = load_tensor_f32(exp_dir / "inputs.pt")
            per_seed_geom = []
            # When running without numpy, seed 1 suffices if >1 seed, or average all if fast
            pts_to_scan = pt_list if np is not None else pt_list[:1]
            for pt in pts_to_scan:
                adv_tensor = load_tensor_f32(pt)
                per_seed_geom.append(compute_perturbation_metrics(clean_tensor, adv_tensor, epsilon))
            avg_geom = {
                k: sum(d[k] for d in per_seed_geom) / len(per_seed_geom)
                for k in per_seed_geom[0]
            }
            avg_geom["pt_seeds_scanned"] = len(per_seed_geom)
            pt_cache_metrics[method_name] = avg_geom

    rows = []
    for (target, method), seed_rows in sorted(grouped.items()):
        meta = summary_meta[(target, method)]
        n_seeds = len(seed_rows)
        row = {
            "experiment": exp_dir.name,
            "source_model": source_model,
            "target_model": target,
            "method": method,
            "family": method_family(method, meta["alpha_kind"]),
            "gradient_budget": int(meta["gradient_budget"]),
            "steps": int(meta["steps"]),
            "views": int(meta["views"]),
            "alpha": float(meta["alpha"]),
            "alpha_over_eps": float(meta["alpha"]) / epsilon,
            "alpha_kind": meta["alpha_kind"],
            "seed_count": n_seeds,
            "target_asr": sum(r["tgt_asr"] for r in seed_rows) / n_seeds,
            "source_asr": sum(r["src_asr"] for r in seed_rows) / n_seeds,
            "p_src_fail_on_tgt_ok": sum(r["p_src_fail"] for r in seed_rows) / n_seeds,
            "cond_transfer_given_src_fail": sum(r["p_tgt_given_src_fail"] for r in seed_rows) / n_seeds,
            "transfer_given_src_ok": sum(r["p_tgt_given_src_ok"] for r in seed_rows) / n_seeds,
            "mean_attack_seconds": float(meta["mean_attack_seconds"]),
        }
        geom = pt_cache_metrics.get(method, {})
        for k in ("mean_l1_over_eps", "mean_l2", "mean_linf_over_eps", "eps_boundary_sat_rate", "effective_boundary_sat_rate", "pt_seeds_scanned"):
            row[k] = geom.get(k, "")
        rows.append(row)
    return rows


def deduplicate_rows(rows: list[dict]) -> list[dict]:
    """Deduplicate overlapping budgets across expandG runs (keep latest run for same key)."""
    dedup = {}
    for r in rows:
        key = (r["source_model"], r["target_model"], r["method"])
        # Prefer row that has pt metrics if tie
        if key not in dedup or (r["eps_boundary_sat_rate"] != "" and dedup[key]["eps_boundary_sat_rate"] == ""):
            dedup[key] = r
        else:
            dedup[key] = r
    return sorted(
        dedup.values(),
        key=lambda r: (r["source_model"], r["target_model"], r["gradient_budget"], r["family"]),
    )


def format_pct(v) -> str:
    if v == "" or v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{v * 100:.2f}%"


def format_num(v, digits=3) -> str:
    if v == "" or v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{v:.{digits}f}"


def write_markdown_report(rows: list[dict], out_path: Path):
    lines = [
        "# 现有实验机理诊断报告（零 GPU 复用分析）",
        "",
        "本报告直接复用已完成 5 组实验的 `predictions.csv` 与 `cache/*.pt` 缓存，从两个正交维度剖析固定梯度预算下的迁移攻击机理：",
        "",
        "1. **ASR 精确分解**：将目标模型迁移成功率拆解为 **源模型优化充分度** $P(\\text{src\\_fail})$ 与 **攻破源模型后的条件迁移率** $P(\\text{tgt\\_fail} \\mid \\text{src\\_fail})$。",
        "2. **扰动几何与边界利用率**：直接扫描保存的 `.pt` 对抗样本，量化步长规则对 $L_\\infty$ 边界饱和率、平均扰动强度 $|\\delta|/\\epsilon$ 和 $L_2$ 范数的影响。",
        "",
    ]

    key_budgets = {20, 40, 80, 120, 160, 200}
    by_pair = defaultdict(list)
    for r in rows:
        if r["gradient_budget"] in key_budgets:
            by_pair[(r["source_model"], r["target_model"])].append(r)

    for (src, tgt), grp in sorted(by_pair.items()):
        lines.append(f"## 迁移方向：`{src}` → `{tgt}`")
        lines.append("")
        lines.append("| G | 方法 | 步数 T | 步长 α/ε | 目标 ASR | 代理白盒 `source_asr` | **攻破代理后条件迁移率** $P(\\text{tgt}\\mid\\text{src})$ | 未破代理迁移率 | 平均 $|\\delta|/\\epsilon$ | $L_\\infty$ 边界饱和率 | 有效边界饱和率 | 均值 $L_2$ |")
        lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in grp:
            lines.append(
                f"| {r['gradient_budget']} | {r['family']} | {r['steps']} | {r['alpha_over_eps']:.4f} "
                f"| {format_pct(r['target_asr'])} | {format_pct(r['source_asr'])} "
                f"| **{format_pct(r['cond_transfer_given_src_fail'])}** | {format_pct(r['transfer_given_src_ok'])} "
                f"| {format_num(r['mean_l1_over_eps'])} | {format_pct(r['eps_boundary_sat_rate'])} "
                f"| {format_pct(r['effective_boundary_sat_rate'])} | {format_num(r['mean_l2'])} |"
            )
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Diagnose completed transfer-budget-lab runs")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--pt-budgets",
        type=str,
        default="20,40,80,120,160,200",
        help="Comma-separated G values to scan .pt tensors for, or 'all'",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = args.output or (root.parent / "experiment" / "runs" / "mechanism_diagnosis_v1")
    out_dir.mkdir(parents=True, exist_ok=True)

    pt_budgets = None if args.pt_budgets.strip().lower() == "all" else {
        int(x.strip()) for x in args.pt_budgets.split(",") if x.strip()
    }

    all_rows = []
    for name in DEFAULT_EXPERIMENTS:
        exp_dir = root / "experiments" / name
        if not exp_dir.is_dir():
            print(f"[skip] missing {exp_dir}", file=sys.stderr)
            continue
        print(f"[analyze] {name} ...", flush=True)
        all_rows.extend(analyze_experiment(exp_dir, pt_budgets))

    dedup_rows = deduplicate_rows(all_rows)
    csv_path = out_dir / "diagnosis_summary.csv"
    fieldnames = list(dedup_rows[0].keys())
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(dedup_rows)

    md_path = out_dir / "diagnosis_report.md"
    write_markdown_report(dedup_rows, md_path)
    print(f"[done] wrote {csv_path} and {md_path} ({len(dedup_rows)} rows, numpy={'yes' if np is not None else 'no'})")


if __name__ == "__main__":
    main()
