#!/usr/bin/env python3
"""Exp 3: CIFAR-10 Multi-Baseline, Plug-and-Play AdaBudget, 3rd Surrogate (MobileNetV2),
and Multi-Architecture + Defense Evaluation (reusing existing Exp 0 & Exp 1 .pt caches!).

Resumable: generated .pt tensors are cached in experiments/exp3_cache/ so interrupted runs
resume seamlessly without regenerating completed jobs.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import torch

from transfer_budget_lab import runtime
from transfer_budget_lab.assets import load_cifar
from transfer_budget_lab.attacks import AttackConfig, run_attack
from transfer_budget_lab.defenses import wrap_defense
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model


# Existing Exp 0 & Exp 1 runs we can directly reuse .pt files from!
REUSE_EXP_DIRS = {
    "cifar10_resnet20": ["v1_crossover_manual_01", "exp1_resnet20"],
    "cifar10_vgg11_bn": ["vgg_source_full_01", "vgg_source_expandG.json_01", "exp1_vgg11"],
}

TARGET_BUDGETS = (20, 40, 80)
SEEDS = (42, 142, 242)


def make_exp3_methods(budget: int, include_core: bool) -> list[dict]:
    """Build strictly equal-budget method specs for Exp 3."""
    eps = 8.0 / 255.0
    alpha_fix = eps / 10.0
    methods = []

    def spec(label: str, method: str, steps: int, views: int, alpha: float,
             transform_kind: str = "bsr", deterministic: bool = False):
        assert steps * views == budget
        cfg = AttackConfig(
            name=f"{label}_g{budget}",
            method=method,
            steps=steps,
            views=views,
            epsilon=eps,
            alpha=alpha,
            decay=1.0,
            blocks=2,
            rotation_degrees=10.0,
            margin_kappa=0.0,
            transform_kind=transform_kind,
        )
        methods.append({
            "label": label,
            "budget": budget,
            "cfg": cfg,
            "seeds": [None] if deterministic else list(SEEDS),
        })

    if include_core:
        # For MobileNetV2 proxy (not in Exp 0/1), run full core set too
        spec("MI-fixed", "mi", budget, 1, alpha_fix, deterministic=True)
        spec("MI-scaled", "mi", budget, 1, eps / budget, deterministic=True)
        spec("BSR-M2-scaled", "bsr", budget // 2, 2, eps / (budget // 2), transform_kind="bsr")
        spec("BSR-M2-fixed", "bsr", budget // 2, 2, alpha_fix, transform_kind="bsr")
        spec("AdaBudget-BSR", "adabudget_sample", budget // 2, 2, alpha_fix, transform_kind="bsr")

    # New baselines + plug-and-play AdaBudget across ALL 3 proxies
    spec("DI-M1-fixed", "bsr", budget, 1, alpha_fix, transform_kind="di")
    spec("DI-M2-fixed", "bsr", budget // 2, 2, alpha_fix, transform_kind="di")
    spec("SIM-M2-fixed", "bsr", budget // 2, 2, alpha_fix, transform_kind="sim", deterministic=True)
    spec("SIA-M2-fixed", "bsr", budget // 2, 2, alpha_fix, transform_kind="sia")
    spec("AdaBudget-DI", "adabudget_sample", budget // 2, 2, alpha_fix, transform_kind="di")
    spec("AdaBudget-SIM", "adabudget_sample", budget // 2, 2, alpha_fix, transform_kind="sim", deterministic=True)
    spec("AdaBudget-SIA", "adabudget_sample", budget // 2, 2, alpha_fix, transform_kind="sia")
    # Unified AdaBudget-V2 (Path-Length-Normalized Cosine L=2.0)
    methods.append({
        "label": "AdaBudget-V2-M1M2",
        "budget": budget,
        "cfg": AttackConfig(
            f"ada_v2_m1m2_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix,
            decay=1.0, blocks=2, rotation_degrees=10.0, margin_kappa=0.0,
            transform_kind="bsr", step_schedule="norm_cosine", path_mult=2.0,
            branch_a_mode="view1", switch_momentum_damp=1.0,
        ),
        "seeds": list(SEEDS),
    })
    methods.append({
        "label": "AdaBudget-V2-Hybrid",
        "budget": budget,
        "cfg": AttackConfig(
            f"ada_v2_hybrid_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix,
            decay=1.0, blocks=2, rotation_degrees=10.0, margin_kappa=0.0,
            transform_kind="bsr", step_schedule="norm_cosine", path_mult=2.0,
            branch_a_mode="clean", switch_momentum_damp=0.25,
        ),
        "seeds": list(SEEDS),
    })
    return methods


def find_reusable_jobs(src_name: str) -> dict[tuple[str, int], list[tuple[int | None, Path, float]]]:
    """Scan Exp 0 & Exp 1 cache dirs for already-generated .pt tensors at G in TARGET_BUDGETS."""
    found = defaultdict(list)
    label_map = {}
    for g in TARGET_BUDGETS:
        label_map[f"mi_g{g}_fixed_step"] = ("MI-fixed", g)
        label_map[f"mi_g{g}"] = ("MI-scaled", g)
        label_map[f"bsr_m2_g{g}"] = ("BSR-M2-scaled", g)
        label_map[f"bsr_m2_g{g}_fixed_step"] = ("BSR-M2-fixed", g)
        label_map[f"adabudget_global_m2_g{g}_fixed_step"] = ("AdaBudget-Global", g)
        label_map[f"adabudget_sample_m2_g{g}_fixed_step"] = ("AdaBudget-BSR", g)

    seen = set()
    for exp_name in REUSE_EXP_DIRS.get(src_name, []):
        cache_dir = ROOT / "experiments" / exp_name / "cache"
        if not cache_dir.is_dir():
            continue
        for pt in sorted(cache_dir.glob("*.pt")):
            stem = pt.stem
            if "_seed" in stem:
                mname, s_str = stem.rsplit("_seed", 1)
                seed = int(s_str)
            elif stem.endswith("_deterministic"):
                mname = stem[: -len("_deterministic")]
                seed = None
            else:
                continue
            if mname not in label_map:
                continue
            label, g = label_map[mname]
            if (label, g, seed) in seen:
                continue
            gen_path = cache_dir / f"{stem}.generation.json"
            sec = 0.0
            if gen_path.is_file():
                sec = float(json.loads(gen_path.read_text(encoding="utf-8")).get("attack_seconds", 0.0))
            found[(label, g)].append((seed, pt, sec))
            seen.add((label, g, seed))
    return found


def generate_or_load(
    src_model,
    src_name: str,
    images: torch.Tensor,
    labels: torch.Tensor,
    cfg: AttackConfig,
    seed: int | None,
    cache_dir: Path,
    batch_size: int,
    device: torch.device,
) -> tuple[torch.Tensor, float]:
    tag = f"seed{seed}" if seed is not None else "det"
    pt_path = cache_dir / f"{src_name}__{cfg.name}__{tag}.pt"
    meta_path = cache_dir / f"{src_name}__{cfg.name}__{tag}.json"
    if pt_path.is_file() and meta_path.is_file():
        payload = torch.load(pt_path, map_location="cpu", weights_only=True)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return payload["adversarial"], float(meta["attack_seconds"])

    base_seed = 42 if seed is None else seed
    adv_batches = []
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    total_grads = 0
    for b_idx, start in enumerate(range(0, len(images), batch_size)):
        bx = images[start:start + batch_size].to(device)
        by = labels[start:start + batch_size].to(device)
        adv, stats = run_attack(src_model, bx, by, cfg, base_seed + b_idx)
        torch.cuda.synchronize()
        adv_batches.append(adv.cpu())
        total_grads += int(stats["sample_view_gradient_evaluations"])
    elapsed = time.perf_counter() - t0
    adv_all = torch.cat(adv_batches, dim=0)
    expected = len(images) * cfg.steps * cfg.views
    if total_grads != expected:
        raise RuntimeError(f"Budget mismatch for {cfg.name}: {total_grads} != {expected}")
    tmp = pt_path.with_suffix(".pt.tmp")
    torch.save({"adversarial": adv_all}, tmp)
    tmp.replace(pt_path)
    meta_path.write_text(json.dumps({
        "source": src_name, "method": cfg.name, "seed": seed,
        "gradient_budget": cfg.steps * cfg.views, "attack_seconds": elapsed,
    }, indent=2), encoding="utf-8")
    return adv_all, elapsed


def evaluate_asr(model, adv: torch.Tensor, labels_np: np.ndarray, clean_ok: np.ndarray,
                 batch_size: int, device: torch.device) -> float:
    preds = runtime.predict(model, adv, batch_size, device)
    denom = int(clean_ok.sum())
    if denom == 0:
        return 0.0
    return float(((preds != labels_np) & clean_ok).sum() / denom)


def main():
    parser = argparse.ArgumentParser(description="Run Exp 3 CIFAR-10 multi-baseline & defense matrix")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp3_cifar_matrix")
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "experiments" / "exp3_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)
    sel = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, sel["final_ids"])
    labels_np = labels.numpy()

    model_names = available_cifar_models(ROOT)
    print(f"[Exp3] Available CIFAR-10 models ({len(model_names)}): {model_names}", flush=True)

    # Build evaluation target registry: all models (clean) + JPEG75 & BitDepth4 on MobileNetV2 & ResNet20
    eval_specs: list[tuple[str, str, str]] = [(m, m, "none") for m in model_names]
    eval_specs.append(("mobilenetv2+JPEG75", "cifar10_mobilenetv2_x1_0", "jpeg75"))
    eval_specs.append(("mobilenetv2+Bit4", "cifar10_mobilenetv2_x1_0", "bitdepth4"))
    eval_specs.append(("resnet20+JPEG75", "cifar10_resnet20", "jpeg75"))
    eval_specs.append(("resnet20+Bit4", "cifar10_resnet20", "bitdepth4"))

    # Pre-compute clean predictions for all eval targets
    clean_ok_map: dict[str, np.ndarray] = {}
    clean_acc_map: dict[str, float] = {}
    for eval_label, base_name, defense in eval_specs:
        base_m = load_any_cifar_model(base_name, ROOT, device)
        wrapped = wrap_defense(base_m, defense)
        preds = runtime.predict(wrapped, images, 100, device)
        ok = preds == labels_np
        clean_ok_map[eval_label] = ok
        clean_acc_map[eval_label] = float(ok.mean())
        print(f"  [clean] {eval_label}: {clean_acc_map[eval_label]*100:.2f}%", flush=True)
        del wrapped, base_m
        torch.cuda.empty_cache()

    proxies = ["cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"]
    # Collect (source, label, budget) -> list of (seed, tensor_path, attack_seconds)
    job_tensors: dict[tuple[str, str, int], list[tuple[int | None, Path, float]]] = defaultdict(list)

    for src_name in proxies:
        print(f"\n=== [Exp3 Generation] Proxy: {src_name} ===", flush=True)
        reused = find_reusable_jobs(src_name)
        for (label, g), entries in reused.items():
            job_tensors[(src_name, label, g)].extend(entries)
            print(f"  [reuse] {label} G={g} ({len(entries)} seeds from Exp 0/1)", flush=True)

        src_model = load_any_cifar_model(src_name, ROOT, device)
        include_core = (src_name == "cifar10_mobilenetv2_x1_0")
        for g in TARGET_BUDGETS:
            for spec in make_exp3_methods(g, include_core=include_core):
                label = spec["label"]
                cfg = spec["cfg"]
                for seed in spec["seeds"]:
                    tag = f"seed{seed}" if seed is not None else "det"
                    pt_path = cache_dir / f"{src_name}__{cfg.name}__{tag}.pt"
                    _, sec = generate_or_load(
                        src_model, src_name, images, labels, cfg, seed, cache_dir, args.batch_size, device
                    )
                    job_tensors[(src_name, label, g)].append((seed, pt_path, sec))
                    print(f"  [done] {src_name} | {label} G={g} {tag} ({sec:.1f}s)", flush=True)
        del src_model
        torch.cuda.empty_cache()

    # Evaluate every (source, label, budget) across ALL eval_specs (loading 1 target model at a time to save VRAM!)
    print("\n=== [Exp3 Evaluation] Evaluating all methods on all targets & defenses ===", flush=True)
    # Accumulate per (source, label, budget, eval_label) -> list of seed ASRs
    asr_records = defaultdict(list)
    time_records = {}

    for eval_label, base_name, defense in eval_specs:
        print(f"  [eval target] {eval_label} ...", flush=True)
        base_m = load_any_cifar_model(base_name, ROOT, device)
        wrapped = wrap_defense(base_m, defense)
        c_ok = clean_ok_map[eval_label]
        for (src_name, label, g), entries in sorted(job_tensors.items()):
            secs = []
            for seed, pt_path, sec in entries:
                payload = torch.load(pt_path, map_location="cpu", weights_only=True)
                adv = payload["adversarial"]
                asr = evaluate_asr(wrapped, adv, labels_np, c_ok, 100, device)
                asr_records[(src_name, label, g, eval_label)].append(asr)
                secs.append(sec)
                del payload, adv
            time_records[(src_name, label, g)] = float(np.mean(secs))
        del wrapped, base_m
        torch.cuda.empty_cache()

    # Save full long-form CSV
    rows = []
    for (src_name, label, g, eval_label), vals in sorted(asr_records.items()):
        is_self = (eval_label == src_name)
        rows.append({
            "source_model": src_name,
            "target_eval": eval_label,
            "is_source_whitebox": is_self,
            "method": label,
            "gradient_budget": g,
            "seed_count": len(vals),
            "asr": float(np.mean(vals)),
            "asr_std": float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0,
            "target_clean_acc": clean_acc_map[eval_label],
            "mean_attack_seconds": time_records[(src_name, label, g)],
        })

    csv_path = out_dir / "exp3_summary.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Build concise Markdown summary table (mean black-box ASR across clean targets + defended targets)
    method_order = [
        "MI-fixed", "MI-scaled", "DI-M1-fixed", "DI-M2-fixed",
        "SIM-M2-fixed", "SIA-M2-fixed", "BSR-M2-scaled", "BSR-M2-fixed",
        "AdaBudget-Global", "AdaBudget-DI", "AdaBudget-SIM", "AdaBudget-SIA",
        "AdaBudget-BSR", "AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid",
    ]
    md = [
        "# Exp 3：CIFAR-10 多基线、即插即用 AdaBudget 与多架构/防御评测报告",
        "",
        f"评测目标模型（共 {len(model_names)} 个异构架构）：`{', '.join(model_names)}`",
        "附加输入净化防御：`JPEG-75`、`BitDepth-4bit`（作用于 MobileNetV2 与 ResNet20）。",
        "",
    ]

    for src_name in proxies:
        clean_tgts = [m for m in model_names if m != src_name]
        def_tgts = [e for e, base, d in eval_specs if d != "none" and base != src_name]
        md.append(f"## 代理模型：`{src_name}`")
        md.append("")
        hdr_cols = ["G", "方法", "白盒 ASR", "**黑盒均分 (无防御)**", "**防御均分**"] + [t.replace("cifar10_", "") for t in clean_tgts] + ["耗时(s)"]
        md.append("| " + " | ".join(hdr_cols) + " |")
        md.append("|" + "|".join(["---:"] + ["---"] + ["---:"] * (len(hdr_cols) - 2)) + "|")

        lookup = {(r["method"], r["gradient_budget"], r["target_eval"]): r for r in rows if r["source_model"] == src_name}
        for g in TARGET_BUDGETS:
            # Find best black-box mean for bolding
            bb_means = {}
            for m in method_order:
                vals = [lookup[(m, g, t)]["asr"] for t in clean_tgts if (m, g, t) in lookup]
                if vals:
                    bb_means[m] = float(np.mean(vals))
            best_bb = max(bb_means.values()) if bb_means else -1.0

            for m in method_order:
                if m not in bb_means:
                    continue
                wb = lookup.get((m, g, src_name), {}).get("asr", float("nan"))
                bb_mean = bb_means[m]
                def_vals = [lookup[(m, g, t)]["asr"] for t in def_tgts if (m, g, t) in lookup]
                def_mean = float(np.mean(def_vals)) if def_vals else float("nan")
                sec = time_records.get((src_name, m, g), 0.0)
                bb_str = f"**{bb_mean*100:.2f}%**" if abs(bb_mean - best_bb) < 1e-9 else f"{bb_mean*100:.2f}%"
                per_tgt = [f"{lookup[(m, g, t)]['asr']*100:.2f}%" if (m, g, t) in lookup else "-" for t in clean_tgts]
                row_vals = [str(g), m, f"{wb*100:.2f}%", bb_str, f"{def_mean*100:.2f}%"] + per_tgt + [f"{sec:.1f}"]
                md.append("| " + " | ".join(row_vals) + " |")
        md.append("")

    md_path = out_dir / "exp3_report.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    print(f"\n[done] Exp 3 complete! Wrote {csv_path} and {md_path}")


if __name__ == "__main__":
    main()
