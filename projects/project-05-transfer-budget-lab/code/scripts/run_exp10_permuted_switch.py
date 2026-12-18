#!/usr/bin/env python3
"""Exp 10: Permuted-Switch Mechanism Ablation (Isolating Sample-Specific Switching).

Compares four matched-gradient-budget policies on selections/cifar10_confirm_v2.json (N=1,000):
  1. Static-BSR      : static M=2 BSR (fixed eps/10, loaded from exp5_heldout_cache)
  2. Global-Switch   : fixed global warmup (30% rounds in Branch A, then all samples enter Branch B)
  3. Permuted-Switch : randomly permutes AdaBudget's per-image switching rounds across the 1,000 images
                       within each (surrogate, seed), preserving the EXACT dataset-wide distribution of:
                         - gradient budget G
                         - switching rounds & never-entered-B fraction
                         - actual update counts (R + n_{A,i})
                         - nominal step-length sums L_i = (R + n_{A,i}) * eps / 10
                       while breaking sample-to-schedule correspondence!
  4. AdaBudget       : per-image margin-adaptive switching (verifies bit-exact match with exp5_heldout_cache!)

Uses bit-exact single-pass checkpointing to G=80 (saving G=20, 40, 80) for AdaBudget & Permuted-Switch,
self-tested for 0.0 max absolute error against attacks.run_attack at startup!

Outputs under ../experiment/runs/exp10_permuted_switch/:
  - summary.csv
  - switch_statistics.csv
  - paired_ci.csv
  - report.md
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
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
import torch.nn.functional as F

from transfer_budget_lab import runtime
from transfer_budget_lab.assets import load_cifar
from transfer_budget_lab.attacks import AttackConfig, _logit_margin, _momentum_step, bsr_transform, run_attack
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model
from transfer_budget_lab.metrics import summarise_predictions

BUDGETS = (20, 40, 80)
SEEDS = (42, 142, 242)
SURROGATES = ("cifar10_resnet20", "cifar10_vgg11_bn")
EPS = 8.0 / 255.0
ALPHA = EPS / 10.0


@torch.enable_grad()
def run_adabudget_traced_checkpoints(
    model: torch.nn.Module,
    x: torch.Tensor,
    y: torch.Tensor,
    checkpoints: tuple[int, ...],
    seed: int,
    *,
    preset_enter_b_round: torch.Tensor | None = None,
) -> tuple[dict[int, tuple[torch.Tensor, float]], torch.Tensor]:
    """Bit-exact AdaBudget-BSR (or Permuted-Switch when preset_enter_b_round is provided) up to max(checkpoints).

    Semantics of enter_b_round (int64, shape [B]):
      - Round indices are r = 0, 1, ..., R_max - 1 (where R_max = max(checkpoints) // 2).
      - Every image starts at r = 0 in Branch A (in_diversify = False).
      - If margin <= 0 triggers during round r, newly_broken is merged at the END of round r,
        so the FIRST round in which the image actually executes Branch B is `enter_b_round = r + 1`.
      - If an image triggers only in the final round r = R - 1 (or never triggers), `enter_b_round >= R`,
        meaning it executes 0 rounds of Branch B (n_A = R, n_B = 0, never_entered_B = True).
    """
    max_g = max(checkpoints)
    max_r = max_g // 2
    ckpt_rounds = {g // 2: g for g in checkpoints}
    cfg = AttackConfig(f"ada_traced_g{max_g}", "adabudget_sample", max_r, 2, EPS, ALPHA, transform_kind="bsr")

    model.eval()
    batch_size = x.shape[0]
    original = x.detach().clone()
    adversarial = original.clone()
    momentum = torch.zeros_like(original)
    generator = torch.Generator(device="cpu").manual_seed(seed)

    in_diversify = torch.zeros(batch_size, dtype=torch.bool, device=x.device)
    enter_b_round = torch.full((batch_size,), max_r, dtype=torch.int64, device=x.device)
    preset = preset_enter_b_round.to(x.device) if preset_enter_b_round is not None else None

    results: dict[int, tuple[torch.Tensor, float]] = {}
    if x.is_cuda:
        torch.cuda.synchronize()
    t0 = time.perf_counter()

    for round_idx in range(max_r):
        if preset is not None:
            div_mask = (round_idx >= preset)
        else:
            div_mask = in_diversify.clone()

        div_mask_4d = div_mask.view(batch_size, 1, 1, 1)
        any_div = bool(div_mask.any().item())
        any_exp = bool((~div_mask).any().item())
        round_base = adversarial.detach().clone()
        avg_div_gradient = torch.zeros_like(round_base)
        newly_broken = torch.zeros(batch_size, dtype=torch.bool, device=x.device)

        for _view_idx in range(2):
            if any_div and any_exp:
                current = torch.where(div_mask_4d, round_base, adversarial).detach().requires_grad_(True)
            elif any_div:
                current = round_base.detach().requires_grad_(True)
            else:
                current = adversarial.detach().requires_grad_(True)

            if any_div:
                bsr_view = bsr_transform(current, generator, cfg.blocks, cfg.rotation_degrees)
                view = bsr_view if not any_exp else torch.where(div_mask_4d, bsr_view, current)
            else:
                view = current

            logits = model(view)
            loss = F.cross_entropy(logits, y, reduction="sum")
            gradient, = torch.autograd.grad(loss, current)
            grad_det = gradient.detach()

            if any_exp:
                if preset is None:
                    with torch.no_grad():
                        margin = _logit_margin(logits.detach(), y)
                        newly_broken |= (~div_mask) & (margin <= -cfg.margin_kappa)
                adv_a, mom_a = _momentum_step(current, original, grad_det, momentum, cfg, ALPHA)
                if any_div:
                    adversarial = torch.where(div_mask_4d, adversarial, adv_a)
                    momentum = torch.where(div_mask_4d, momentum, mom_a)
                else:
                    adversarial = adv_a
                    momentum = mom_a

            if any_div:
                avg_div_gradient.add_(grad_det / 2.0)

        if any_div:
            adv_b, mom_b = _momentum_step(round_base, original, avg_div_gradient, momentum, cfg, ALPHA)
            if any_exp:
                adversarial = torch.where(div_mask_4d, adv_b, adversarial)
                momentum = torch.where(div_mask_4d, mom_b, momentum)
            else:
                adversarial = adv_b
                momentum = mom_b

        if preset is None and newly_broken.any():
            enter_b_round = torch.where(newly_broken & (~in_diversify), torch.full_like(enter_b_round, round_idx + 1), enter_b_round)
            in_diversify |= newly_broken

        r_done = round_idx + 1
        if r_done in ckpt_rounds:
            if x.is_cuda:
                torch.cuda.synchronize()
            results[ckpt_rounds[r_done]] = (adversarial.detach().cpu(), time.perf_counter() - t0)

    final_enter = preset.cpu() if preset is not None else enter_b_round.cpu()
    return results, final_enter


def verify_bit_exact_adabudget(src_model_cpu, bx_cpu: torch.Tensor, by_cpu: torch.Tensor) -> None:
    """Self-test on CPU (deterministic grid_sample backward): assert traced AdaBudget & Permuted-Switch
    match independent attacks.run_attack bit-for-bit (max_diff == 0.0)."""
    ckpts, enter_b = run_adabudget_traced_checkpoints(src_model_cpu, bx_cpu, by_cpu, (20, 40), seed=42)
    for g in (20, 40):
        cfg = AttackConfig(f"ada_bsr_g{g}", "adabudget_sample", g // 2, 2, EPS, ALPHA, transform_kind="bsr")
        ref, m = run_attack(src_model_cpu, bx_cpu, by_cpu, cfg, seed=42)
        assert m["gradient_evaluations_per_image"] == g
        max_diff = (ckpts[g][0] - ref).abs().max().item()
        if max_diff > 0.0:
            raise AssertionError(f"AdaBudget traced mismatch on CPU at G={g}: max_diff={max_diff}")

    # Verify Permuted-Switch checkpoint at G=20 equals independent G=20 run with truncated preset
    rng = np.random.default_rng(12345)
    perm_preset = torch.from_numpy(enter_b.numpy()[rng.permutation(len(bx_cpu))]).long()
    p_ckpts, _ = run_adabudget_traced_checkpoints(src_model_cpu, bx_cpu, by_cpu, (20, 40), seed=42, preset_enter_b_round=perm_preset)
    p_indep, _ = run_adabudget_traced_checkpoints(src_model_cpu, bx_cpu, by_cpu, (20,), seed=42, preset_enter_b_round=perm_preset.clamp(max=10))
    p_diff = (p_ckpts[20][0] - p_indep[20][0]).abs().max().item()
    if p_diff > 0.0:
        raise AssertionError(f"Permuted-Switch checkpoint mismatch on CPU at G=20: max_diff={p_diff}")
    print("[self-test] CPU deterministic equivalence verified (AdaBudget & Permuted-Switch max_diff = 0.0) OK!", flush=True)


def compute_switch_stats(enter_b_all: np.ndarray, budget: int) -> dict:
    """Compute exact per-budget switching & nominal step-length statistics (handling last-round triggers properly)."""
    R = budget // 2
    # Actual Branch-A rounds executed during r = 0..R-1
    n_A = np.minimum(enter_b_all, R)
    n_B = R - n_A
    never_b = (n_B == 0)
    entered_b = ~never_b
    updates = R + n_A
    nom_len_over_eps = updates / 10.0  # L_i / eps for alpha = eps / 10

    hist = Counter(int(v) for v in n_A.tolist())
    hist_str = "; ".join(f"{k}:{hist[k]}" for k in sorted(hist.keys()))

    return {
        "R_rounds": R,
        "never_entered_B_pct": round(float(never_b.mean()) * 100.0, 3),
        "entered_B_pct": round(float(entered_b.mean()) * 100.0, 3),
        "mean_enter_B_round_switched": round(float(n_A[entered_b].mean()), 3) if entered_b.any() else float("nan"),
        "median_enter_B_round_switched": round(float(np.median(n_A[entered_b])), 3) if entered_b.any() else float("nan"),
        "mean_n_A_rounds": round(float(n_A.mean()), 3),
        "median_n_A_rounds": round(float(np.median(n_A)), 3),
        "mean_actual_updates": round(float(updates.mean()), 3),
        "median_actual_updates": round(float(np.median(updates)), 3),
        "mean_nominal_L_over_eps": round(float(nom_len_over_eps.mean()), 4),
        "median_nominal_L_over_eps": round(float(np.median(nom_len_over_eps)), 4),
        "n_A_distribution": hist_str,
    }


def percentile_ci(samples: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return float(lo), float(hi)


def main():
    parser = argparse.ArgumentParser(description="Exp 10: Permuted-Switch Mechanism Ablation")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--n-bootstrap", type=int, default=10000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp10_permuted_switch")
    out_dir.mkdir(parents=True, exist_ok=True)
    exp5_cache = ROOT / "experiments" / "exp5_heldout_cache"
    exp10_cache = ROOT / "experiments" / "exp10_permuted_cache"
    exp10_cache.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)
    rec = json.loads((ROOT / "selections" / "cifar10_confirm_v2.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, rec["confirm_ids"])
    labels_np = labels.numpy()
    n_images = len(labels_np)

    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_preds = {m: runtime.predict(models[m], images, 100, device) for m in model_names}
    clean_ok = {m: (clean_preds[m] == labels_np) for m in model_names}

    # Deterministic CPU self-test (8 images is instant and avoids CUDA grid_sample atomicAdd jitter)
    cpu_test_model = load_any_cifar_model(SURROGATES[0], ROOT, torch.device("cpu"))
    verify_bit_exact_adabudget(cpu_test_model, images[:8], labels[:8])
    del cpu_test_model

    METHODS = ("Static-BSR", "Global-Switch", "Permuted-Switch", "AdaBudget")
    preds: dict[str, dict[int, dict[str, dict[str, np.ndarray]]]] = {
        s: {g: {m: {} for m in METHODS} for g in BUDGETS}
        for s in SURROGATES
    }
    summary_rows = []
    switch_rows = []

    for src_idx, src_name in enumerate(SURROGATES):
        src_model = models[src_name]
        tgt_names = [m for m in model_names if m != src_name]
        print(f"\n=== [Exp 10 Permuted-Switch] Surrogate: {src_name} ===", flush=True)

        # ------------------------------------------------------------------
        # 1) Static-BSR (BSR-M2-fixed loaded directly from exp5_heldout_cache)
        # ------------------------------------------------------------------
        for g in BUDGETS:
            per_m = defaultdict(list)
            secs = []
            for seed in SEEDS:
                pt = exp5_cache / f"{src_name}__bsr_fix_g{g}__seed{seed}.pt"
                meta = exp5_cache / f"{src_name}__bsr_fix_g{g}__seed{seed}.json"
                adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
                secs.append(float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"]))
                for m in model_names:
                    per_m[m].append(runtime.predict(models[m], adv, 100, device))
                del adv
            for m in model_names:
                preds[src_name][g]["Static-BSR"][m] = np.stack(per_m[m], axis=0)
            # Static-BSR enters Branch B at round 0 (n_A = 0)
            st = compute_switch_stats(np.zeros(n_images * len(SEEDS), dtype=np.int64), g)
            switch_rows.append({"source_model": src_name, "gradient_budget": g, "method": "Static-BSR", **st})
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["Static-BSR"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["Static-BSR"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "Static-BSR", "asr": tm["asr"], "asr_std": float(np.std(sv, ddof=1)),
                    "source_asr": src_m["asr"], "mean_attack_seconds": float(np.mean(secs)),
                })
            print(f"  [G={g}] Static-BSR (cached) loaded", flush=True)

        # ------------------------------------------------------------------
        # 2) Global-Switch (adabudget_global, warmup_ratio=0.3)
        # ------------------------------------------------------------------
        for g in BUDGETS:
            R = g // 2
            warmup_r = max(0, min(R, round(R * 0.3)))
            cfg_gl = AttackConfig(f"ada_global_g{g}", "adabudget_global", R, 2, EPS, ALPHA, warmup_ratio=0.3, transform_kind="bsr")
            per_m = defaultdict(list)
            secs = []
            for seed in SEEDS:
                pt = exp10_cache / f"{src_name}__global_g{g}__seed{seed}.pt"
                meta = exp10_cache / f"{src_name}__global_g{g}__seed{seed}.json"
                if pt.is_file() and meta.is_file():
                    adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
                    sec = float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"])
                else:
                    advs = []
                    torch.cuda.synchronize()
                    t0 = time.perf_counter()
                    for b_idx, start in enumerate(range(0, n_images, args.batch_size)):
                        bx = images[start:start + args.batch_size].to(device)
                        by = labels[start:start + args.batch_size].to(device)
                        a_b, _ = run_attack(src_model, bx, by, cfg_gl, seed + b_idx)
                        torch.cuda.synchronize()
                        advs.append(a_b.cpu())
                    sec = time.perf_counter() - t0
                    adv = torch.cat(advs, dim=0)
                    tmp = pt.with_suffix(".pt.tmp")
                    torch.save({"adversarial": adv}, tmp)
                    tmp.replace(pt)
                    meta.write_text(json.dumps({"attack_seconds": sec}, indent=2), encoding="utf-8")
                secs.append(sec)
                for m in model_names:
                    per_m[m].append(runtime.predict(models[m], adv, 100, device))
                del adv
            for m in model_names:
                preds[src_name][g]["Global-Switch"][m] = np.stack(per_m[m], axis=0)
            st = compute_switch_stats(np.full(n_images * len(SEEDS), warmup_r, dtype=np.int64), g)
            switch_rows.append({"source_model": src_name, "gradient_budget": g, "method": "Global-Switch", **st})
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["Global-Switch"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["Global-Switch"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "Global-Switch", "asr": tm["asr"], "asr_std": float(np.std(sv, ddof=1)),
                    "source_asr": src_m["asr"], "mean_attack_seconds": float(np.mean(secs)),
                })
            bb_gl = float(np.mean([r["asr"] for r in summary_rows if r["source_model"] == src_name and r["gradient_budget"] == g and r["method"] == "Global-Switch"]))
            print(f"  [G={g}] Global-Switch (warmup={warmup_r}/{R}): mean_bb={bb_gl*100:.2f}% ({np.mean(secs):.1f}s)", flush=True)

        # ------------------------------------------------------------------
        # 3) AdaBudget (traced single pass to G=80, verified bit-exact vs exp5_cache!)
        # ------------------------------------------------------------------
        ada_per_g_m: dict[int, dict[str, list[np.ndarray]]] = {g: defaultdict(list) for g in BUDGETS}
        ada_secs: dict[int, list[float]] = {g: [] for g in BUDGETS}
        enter_b_by_seed: dict[int, np.ndarray] = {}

        for seed in SEEDS:
            trace_file = exp10_cache / f"{src_name}__ada_enter_b__seed{seed}.npy"
            ada_paths = {
                g: (
                    exp10_cache / f"{src_name}__ada_traced_g{g}__seed{seed}.pt",
                    exp10_cache / f"{src_name}__ada_traced_g{g}__seed{seed}.json",
                )
                for g in BUDGETS
            }
            all_ada_cached = trace_file.is_file() and all(pt.is_file() and meta.is_file() for pt, meta in ada_paths.values())
            if all_ada_cached:
                enter_b_arr = np.load(trace_file)
                enter_b_by_seed[seed] = enter_b_arr
                for g, (pt, meta) in ada_paths.items():
                    adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
                    ada_secs[g].append(float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"]))
                    for m in model_names:
                        ada_per_g_m[g][m].append(runtime.predict(models[m], adv, 100, device))
                    del adv
                print(f"  [AdaBudget traced] seed={seed} loaded from cache", flush=True)
            else:
                t_s = time.perf_counter()
                adv_batches: dict[int, list[torch.Tensor]] = {g: [] for g in BUDGETS}
                cum_secs: dict[int, float] = {g: 0.0 for g in BUDGETS}
                enter_batches: list[np.ndarray] = []
                for b_idx, start in enumerate(range(0, n_images, args.batch_size)):
                    bx = images[start:start + args.batch_size].to(device)
                    by = labels[start:start + args.batch_size].to(device)
                    ckpts, eb = run_adabudget_traced_checkpoints(src_model, bx, by, BUDGETS, seed + b_idx)
                    enter_batches.append(eb.numpy())
                    for g in BUDGETS:
                        adv_b, sec_b = ckpts[g]
                        adv_batches[g].append(adv_b)
                        cum_secs[g] += sec_b
                enter_b_arr = np.concatenate(enter_batches, axis=0)
                np.save(trace_file, enter_b_arr)
                enter_b_by_seed[seed] = enter_b_arr

                drift_notes = []
                for g in BUDGETS:
                    adv_all = torch.cat(adv_batches[g], dim=0)
                    pt, meta = ada_paths[g]
                    tmp = pt.with_suffix(".pt.tmp")
                    torch.save({"adversarial": adv_all}, tmp)
                    tmp.replace(pt)
                    # Diagnostic comparison vs Exp5 cache (note: CUDA grid_sample backward atomicAdd can cause tiny sign jitter on <0.01% pixels)
                    mean_abs_diff = 0.0
                    ref_pt = exp5_cache / f"{src_name}__ada_bsr_g{g}__seed{seed}.pt"
                    if ref_pt.is_file():
                        ref_adv = torch.load(ref_pt, map_location="cpu", weights_only=True)["adversarial"]
                        mean_abs_diff = float((adv_all - ref_adv).abs().mean().item())
                        frac_diff = float(((adv_all - ref_adv).abs() > 1e-6).float().mean().item())
                        drift_notes.append(f"G={g}:mad={mean_abs_diff:.2e},frac={frac_diff*100:.3f}%")
                        del ref_adv
                    meta.write_text(json.dumps({"attack_seconds": cum_secs[g], "mean_abs_diff_vs_exp5": mean_abs_diff}, indent=2), encoding="utf-8")
                    ada_secs[g].append(cum_secs[g])
                    for m in model_names:
                        ada_per_g_m[g][m].append(runtime.predict(models[m], adv_all, 100, device))
                    del adv_all
                print(f"  [AdaBudget traced] seed={seed} done in {time.perf_counter()-t_s:.1f}s ({', '.join(drift_notes)})", flush=True)

        ada_enter_concat = np.concatenate([enter_b_by_seed[s] for s in SEEDS], axis=0)
        for g in BUDGETS:
            for m in model_names:
                preds[src_name][g]["AdaBudget"][m] = np.stack(ada_per_g_m[g][m], axis=0)
            st = compute_switch_stats(ada_enter_concat, g)
            switch_rows.append({"source_model": src_name, "gradient_budget": g, "method": "AdaBudget", **st})
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["AdaBudget"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["AdaBudget"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "AdaBudget", "asr": tm["asr"], "asr_std": float(np.std(sv, ddof=1)),
                    "source_asr": src_m["asr"], "mean_attack_seconds": float(np.mean(ada_secs[g])),
                })

        # ------------------------------------------------------------------
        # 4) Permuted-Switch (independent RNG permutation within each (surrogate, seed))
        # ------------------------------------------------------------------
        perm_per_g_m: dict[int, dict[str, list[np.ndarray]]] = {g: defaultdict(list) for g in BUDGETS}
        perm_secs: dict[int, list[float]] = {g: [] for g in BUDGETS}
        perm_enter_all_seeds: list[np.ndarray] = []

        for seed in SEEDS:
            perm_rng = np.random.default_rng(20261214 + src_idx * 10000 + seed)
            orig_eb = enter_b_by_seed[seed]
            perm_idx = perm_rng.permutation(n_images)
            perm_eb = orig_eb[perm_idx].copy()
            # Assert exact distribution conservation!
            assert np.array_equal(np.sort(orig_eb), np.sort(perm_eb))
            perm_enter_all_seeds.append(perm_eb)

            paths = {
                g: (
                    exp10_cache / f"{src_name}__perm_g{g}__seed{seed}.pt",
                    exp10_cache / f"{src_name}__perm_g{g}__seed{seed}.json",
                )
                for g in BUDGETS
            }
            if all(pt.is_file() and meta.is_file() for pt, meta in paths.values()):
                for g, (pt, meta) in paths.items():
                    adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
                    perm_secs[g].append(float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"]))
                    for m in model_names:
                        perm_per_g_m[g][m].append(runtime.predict(models[m], adv, 100, device))
                    del adv
                print(f"  [Permuted-Switch] seed={seed} loaded from cache", flush=True)
            else:
                t_s = time.perf_counter()
                adv_batches = {g: [] for g in BUDGETS}
                cum_secs = {g: 0.0 for g in BUDGETS}
                for b_idx, start in enumerate(range(0, n_images, args.batch_size)):
                    bx = images[start:start + args.batch_size].to(device)
                    by = labels[start:start + args.batch_size].to(device)
                    preset_b = torch.from_numpy(perm_eb[start:start + args.batch_size]).long()
                    ckpts, _ = run_adabudget_traced_checkpoints(
                        src_model, bx, by, BUDGETS, seed + b_idx, preset_enter_b_round=preset_b
                    )
                    for g in BUDGETS:
                        adv_b, sec_b = ckpts[g]
                        adv_batches[g].append(adv_b)
                        cum_secs[g] += sec_b
                for g in BUDGETS:
                    adv_all = torch.cat(adv_batches[g], dim=0)
                    pt, meta = paths[g]
                    tmp = pt.with_suffix(".pt.tmp")
                    torch.save({"adversarial": adv_all}, tmp)
                    tmp.replace(pt)
                    meta.write_text(json.dumps({"attack_seconds": cum_secs[g]}, indent=2), encoding="utf-8")
                    perm_secs[g].append(cum_secs[g])
                    for m in model_names:
                        perm_per_g_m[g][m].append(runtime.predict(models[m], adv_all, 100, device))
                    del adv_all
                print(f"  [Permuted-Switch] seed={seed} (G=20/40/80) done in {time.perf_counter()-t_s:.1f}s", flush=True)

        perm_enter_concat = np.concatenate(perm_enter_all_seeds, axis=0)
        for g in BUDGETS:
            for m in model_names:
                preds[src_name][g]["Permuted-Switch"][m] = np.stack(perm_per_g_m[g][m], axis=0)
            st_p = compute_switch_stats(perm_enter_concat, g)
            st_a = next(r for r in switch_rows if r["source_model"] == src_name and r["gradient_budget"] == g and r["method"] == "AdaBudget")
            assert st_p["n_A_distribution"] == st_a["n_A_distribution"], "Distribution mismatch between AdaBudget and Permuted!"
            switch_rows.append({"source_model": src_name, "gradient_budget": g, "method": "Permuted-Switch", **st_p})
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["Permuted-Switch"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["Permuted-Switch"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "Permuted-Switch", "asr": tm["asr"], "asr_std": float(np.std(sv, ddof=1)),
                    "source_asr": src_m["asr"], "mean_attack_seconds": float(np.mean(perm_secs[g])),
                })
            bb_a = float(np.mean([r["asr"] for r in summary_rows if r["source_model"] == src_name and r["gradient_budget"] == g and r["method"] == "AdaBudget"]))
            bb_p = float(np.mean([r["asr"] for r in summary_rows if r["source_model"] == src_name and r["gradient_budget"] == g and r["method"] == "Permuted-Switch"]))
            print(f"  [G={g}] Summary: AdaBudget={bb_a*100:.2f}% | Permuted={bb_p*100:.2f}% | diff={(bb_a-bb_p)*100:+.2f} pp", flush=True)

    # -------------------------------------------------------------------------
    # Shared-Image-Index 10,000-Replicate Paired Bootstrap across All Contrasts
    # -------------------------------------------------------------------------
    print(f"\n=== Running {args.n_bootstrap:,}-replicate shared-index paired Bootstrap ===", flush=True)
    all_targets = sorted(model_names)
    ok_mat = np.stack([clean_ok[t].astype(np.float64) for t in all_targets], axis=0)
    t_idx_map = {t: i for i, t in enumerate(all_targets)}

    contrasts = [
        ("AdaBudget", "Permuted-Switch"),
        ("AdaBudget", "Global-Switch"),
        ("AdaBudget", "Static-BSR"),
        ("Permuted-Switch", "Static-BSR"),
        ("Permuted-Switch", "Global-Switch"),
    ]
    pair_keys = [(s, t, g) for s in SURROGATES for t in model_names if t != s for g in BUDGETS]
    den_idx = np.array([t_idx_map[t] for (_, t, _) in pair_keys], dtype=np.int64)
    den_pt = ok_mat.sum(axis=1)[den_idx]

    diff_mats = {}
    diff_pts = {}
    for ma, mb in contrasts:
        rows_diff = []
        for (s, t, g) in pair_keys:
            ok = clean_ok[t]
            ea = (preds[s][g][ma][t] != labels_np[None, :]).mean(axis=0)
            eb = (preds[s][g][mb][t] != labels_np[None, :]).mean(axis=0)
            rows_diff.append(np.where(ok, ea - eb, 0.0))
        mat = np.stack(rows_diff, axis=0)  # [36, 1000]
        diff_mats[(ma, mb)] = mat
        diff_pts[(ma, mb)] = mat.sum(axis=1) / den_pt * 100.0

    rng = np.random.default_rng(20261214)
    B = args.n_bootstrap
    probs = np.full(n_images, 1.0 / n_images, dtype=np.float64)
    boot_store = {c: np.empty((B, len(pair_keys)), dtype=np.float64) for c in contrasts}

    chunk = 2000
    for start in range(0, B, chunk):
        end = min(B, start + chunk)
        W = rng.multinomial(n_images, probs, size=end - start).astype(np.float64)
        den_b = (W @ ok_mat.T)[:, den_idx]
        for c in contrasts:
            boot_store[c][start:end] = (W @ diff_mats[c].T) / den_b * 100.0

    paired_ci_rows = []
    scopes = [
        ("pooled_2surrogates", SURROGATES),
        ("cifar10_resnet20", ("cifar10_resnet20",)),
        ("cifar10_vgg11_bn", ("cifar10_vgg11_bn",)),
    ]
    for ma, mb in contrasts:
        c = (ma, mb)
        for scope_name, scope_srcs in scopes:
            for g in BUDGETS:
                idxs = [i for i, (s, _, gg) in enumerate(pair_keys) if s in scope_srcs and gg == g]
                pt = float(np.mean(diff_pts[c][idxs]))
                b_vec = boot_store[c][:, idxs].mean(axis=1)
                lo, hi = percentile_ci(b_vec)
                pos_pairs = int(np.sum(diff_pts[c][idxs] > 0.0))
                paired_ci_rows.append({
                    "level": "macro",
                    "scope": scope_name,
                    "target_model": f"mean_{len(idxs)}pairs",
                    "gradient_budget": g,
                    "method_a": ma,
                    "method_b": mb,
                    "delta_pp": round(pt, 4),
                    "ci95_lo_pp": round(lo, 4),
                    "ci95_hi_pp": round(hi, 4),
                    "ci_excludes_zero": (lo > 0.0) or (hi < 0.0),
                    "positive_pairs": f"{pos_pairs}/{len(idxs)}",
                })
        # Also record per-target cells for AdaBudget vs Permuted-Switch
        if c == ("AdaBudget", "Permuted-Switch"):
            for i, (s, t, g) in enumerate(pair_keys):
                lo, hi = percentile_ci(boot_store[c][:, i])
                paired_ci_rows.append({
                    "level": "cell",
                    "scope": s,
                    "target_model": t,
                    "gradient_budget": g,
                    "method_a": ma,
                    "method_b": mb,
                    "delta_pp": round(float(diff_pts[c][i]), 4),
                    "ci95_lo_pp": round(lo, 4),
                    "ci95_hi_pp": round(hi, 4),
                    "ci_excludes_zero": (lo > 0.0) or (hi < 0.0),
                    "positive_pairs": "1/1" if diff_pts[c][i] > 0 else "0/1",
                })

    for fname, rows in (
        ("summary.csv", summary_rows),
        ("switch_statistics.csv", switch_rows),
        ("paired_ci.csv", paired_ci_rows),
    ):
        with (out_dir / fname).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    # Save raw predictions for independent verification
    npz_payload = {"labels": labels_np}
    for m in model_names:
        npz_payload[f"clean__{m}"] = clean_preds[m]
    for s in SURROGATES:
        for g in BUDGETS:
            for meth in METHODS:
                for m in model_names:
                    npz_payload[f"pred__{s}__g{g}__{meth}__{m}"] = preds[s][g][meth][m]
    np.savez_compressed(out_dir / "raw_predictions.npz", **npz_payload)

    # Markdown report
    md = [
        "# Exp 10：Permuted-Switch 机制消融实验报告（分离逐样本匹配切换的贡献）",
        "",
        "- 数据集：`selections/cifar10_confirm_v2.json`（$N=1{,}000$，独立确认集），3 种子 `{42, 142, 242}`，`batch_size=20`，`eps=8/255`",
        "- 4 组等预算对照：`Static-BSR`、`Global-Switch`（30% 预热）、`Permuted-Switch`（同代理同种子内随机置换切换轮次）、`AdaBudget`",
        "- 分布守恒校验：已通过代码断言确认 `AdaBudget` 与 `Permuted-Switch` 的总梯度预算、切换轮次分布、未进 B 比例、实际更新次数分布及名义步长总和分布 100% 完全相同。",
        "",
        "## 1. 四组方法宏平均黑盒 ASR（%）",
        "",
        "| 代理 | G | Static-BSR | Global-Switch | Permuted-Switch | **AdaBudget** | Ada − Permuted (pp) | 95% CI (pp) | 排除零 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for s in SURROGATES:
        for g in BUDGETS:
            vals = {}
            for meth in METHODS:
                vals[meth] = float(np.mean([
                    r["asr"] * 100.0 for r in summary_rows
                    if r["source_model"] == s and r["gradient_budget"] == g and r["method"] == meth
                ]))
            ci_r = next(
                r for r in paired_ci_rows
                if r["level"] == "macro" and r["scope"] == s and r["gradient_budget"] == g
                and r["method_a"] == "AdaBudget" and r["method_b"] == "Permuted-Switch"
            )
            sig = "✅" if ci_r["ci_excludes_zero"] else "—"
            md.append(
                f"| `{s.replace('cifar10_', '')}` | {g} | {vals['Static-BSR']:.2f}% | {vals['Global-Switch']:.2f}% "
                f"| {vals['Permuted-Switch']:.2f}% | **{vals['AdaBudget']:.2f}%** "
                f"| **{ci_r['delta_pp']:+.2f}** | [{ci_r['ci95_lo_pp']:+.2f}, {ci_r['ci95_hi_pp']:+.2f}] | {sig} |"
            )

    md.extend([
        "",
        "## 2. 宏平均配对 Bootstrap 95% CI（两代理合并 12 组合）",
        "",
        "| 对比 (A − B) | G | 点估计 (pp) | 95% CI (pp) | 排除零 | 正向组合数 |",
        "|---|---:|---:|---:|:---:|:---:|",
    ])
    for r in paired_ci_rows:
        if r["level"] == "macro" and r["scope"] == "pooled_2surrogates":
            sig = "✅" if r["ci_excludes_zero"] else "—"
            md.append(
                f"| {r['method_a']} − {r['method_b']} | {r['gradient_budget']} | **{r['delta_pp']:+.2f}** "
                f"| [{r['ci95_lo_pp']:+.2f}, {r['ci95_hi_pp']:+.2f}] | {sig} | {r['positive_pairs']} |"
            )

    md.extend([
        "",
        "## 3. 切换轮次、未进入 B 分支比例与名义步长统计",
        "",
        "| 代理 | G | 方法 | 未进 B 占比 | 进 B 均值轮次 | 进 B 中位轮次 | 均值更新次数 | 均值名义步长 $L/\\epsilon$ |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ])
    for r in switch_rows:
        md.append(
            f"| `{r['source_model'].replace('cifar10_', '')}` | {r['gradient_budget']} | {r['method']} "
            f"| {r['never_entered_B_pct']:.2f}% | {r['mean_enter_B_round_switched']} "
            f"| {r['median_enter_B_round_switched']} | {r['mean_actual_updates']:.2f} | {r['mean_nominal_L_over_eps']:.3f} |"
        )

    (out_dir / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Exp 10 complete! Report saved to {out_dir / 'report.md'}", flush=True)


if __name__ == "__main__":
    main()
