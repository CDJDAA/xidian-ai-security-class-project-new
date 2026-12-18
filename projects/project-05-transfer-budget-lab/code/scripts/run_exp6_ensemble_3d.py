#!/usr/bin/env python3
"""Exp 6: 3D Equal-Budget Allocation G = T * M * K with K=2 Dual-Surrogate Ensemble
(ResNet20 + VGG11-BN) vs K=1 Single-Surrogate at strictly equal total gradient budget G in {20, 40, 80}.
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
import torch.nn.functional as F

from transfer_budget_lab import runtime
from transfer_budget_lab.assets import load_cifar
from transfer_budget_lab.attacks import AttackConfig, _logit_margin, _momentum_step, bsr_transform, run_attack
from transfer_budget_lab.defenses import wrap_defense
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model


@torch.enable_grad()
def run_ensemble_attack(
    surrogates: list[torch.nn.Module],
    x: torch.Tensor,
    y: torch.Tensor,
    mode: str,
    total_budget: int,
    epsilon: float,
    alpha: float,
    seed: int,
    margin_kappa: float = 0.0,
) -> tuple[torch.Tensor, int]:
    """Strictly equal 3D budget G = T * M * K (K = len(surrogates))."""
    k = len(surrogates)
    assert k == 2 and total_budget % 4 == 0
    original = x.detach().clone()
    adv = original.clone()
    momentum = torch.zeros_like(original)
    gen = torch.Generator(device="cpu").manual_seed(seed)
    grad_evals = 0
    dummy_cfg = AttackConfig("ens", "mi", 1, 1, epsilon, alpha)

    if mode == "ens_mi_fixed":
        # M=1, K=2 -> T = G // 2 steps
        steps = total_budget // k
        for _ in range(steps):
            cur = adv.detach().requires_grad_(True)
            avg_g = torch.zeros_like(cur)
            for m in surrogates:
                loss = F.cross_entropy(m(cur), y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                grad_evals += 1
                avg_g.add_(g.detach() / k)
            adv, momentum = _momentum_step(cur, original, avg_g, momentum, dummy_cfg)
    elif mode in {"ens_bsr_scaled", "ens_bsr_fixed"}:
        # M=2, K=2 -> T = G // 4 steps
        steps = total_budget // (2 * k)
        step_alpha = (epsilon / steps) if mode == "ens_bsr_scaled" else alpha
        step_cfg = AttackConfig("ens_bsr", "mi", 1, 1, epsilon, step_alpha)
        for _ in range(steps):
            cur = adv.detach().requires_grad_(True)
            avg_g = torch.zeros_like(cur)
            for _ in range(2):
                v = bsr_transform(cur, gen, blocks=2, rotation_degrees=10.0)
                total_loss = sum(F.cross_entropy(m(v), y, reduction="sum") for m in surrogates) / k
                g, = torch.autograd.grad(total_loss, cur)
                grad_evals += k
                avg_g.add_(g.detach() / 2.0)
            adv, momentum = _momentum_step(cur, original, avg_g, momentum, step_cfg)
    elif mode == "ens_adabudget_sample":
        # Micro-round size = 2 * K = 4 gradients per round (total rounds = G // 4)
        # Branch A (unbroken on EITHER surrogate): 2 sequential clean ensemble steps (each costs K=2 -> total 4)
        # Branch B (broken on BOTH surrogates): 1 multi-view (M=2) ensemble BSR step (costs M*K=4)
        rounds = total_budget // (2 * k)
        batch_size = x.shape[0]
        in_div = torch.zeros(batch_size, dtype=torch.bool, device=x.device)
        for _ in range(rounds):
            div_mask = in_div.clone()
            div_mask_4d = div_mask.view(batch_size, 1, 1, 1)
            any_div = bool(div_mask.any().item())
            any_exp = bool((~div_mask).any().item())
            round_base = adv.detach().clone()
            avg_div_g = torch.zeros_like(round_base)
            newly_broken = torch.zeros_like(in_div)

            for _ in range(2):
                if any_div and any_exp:
                    cur = torch.where(div_mask_4d, round_base, adv).detach().requires_grad_(True)
                elif any_div:
                    cur = round_base.detach().requires_grad_(True)
                else:
                    cur = adv.detach().requires_grad_(True)

                if any_div:
                    bv = bsr_transform(cur, gen, blocks=2, rotation_degrees=10.0)
                    view = bv if not any_exp else torch.where(div_mask_4d, bv, cur)
                else:
                    view = cur

                total_loss = 0.0
                all_broken_this_sub = torch.ones(batch_size, dtype=torch.bool, device=x.device)
                for m in surrogates:
                    logits = m(view)
                    total_loss = total_loss + F.cross_entropy(logits, y, reduction="sum") / k
                    grad_evals += 1
                    if any_exp:
                        with torch.no_grad():
                            margin = _logit_margin(logits.detach(), y)
                            all_broken_this_sub &= (margin <= -margin_kappa)
                sub_g, = torch.autograd.grad(total_loss, cur)
                sub_g = sub_g.detach()

                if any_exp:
                    newly_broken |= (~div_mask) & all_broken_this_sub
                    adv_a, mom_a = _momentum_step(cur, original, sub_g, momentum, dummy_cfg)
                    adv = torch.where(div_mask_4d, adv, adv_a) if any_div else adv_a
                    momentum = torch.where(div_mask_4d, momentum, mom_a) if any_div else mom_a
                if any_div:
                    avg_div_g.add_(sub_g / 2.0)

            if any_div:
                adv_b, mom_b = _momentum_step(round_base, original, avg_div_g, momentum, dummy_cfg)
                adv = torch.where(div_mask_4d, adv_b, adv) if any_exp else adv_b
                momentum = torch.where(div_mask_4d, mom_b, momentum) if any_exp else mom_b
            in_div |= newly_broken
    else:
        raise ValueError(f"Unknown mode: {mode}")

    assert grad_evals == total_budget, f"Budget mismatch: {grad_evals} != {total_budget}"
    return adv, grad_evals


def main():
    parser = argparse.ArgumentParser(description="Run Exp 6 3D budget (G=T*M*K, K=2) ensemble study")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp6_ensemble_3d")
    out_dir.mkdir(parents=True, exist_ok=True)
    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)
    sel = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, sel["final_ids"])
    labels_np = labels.numpy()

    model_names = available_cifar_models(ROOT)
    surrogate_names = ["cifar10_resnet20", "cifar10_vgg11_bn"]
    surrogates = [load_any_cifar_model(n, ROOT, device) for n in surrogate_names]

    target_specs = [(m, load_any_cifar_model(m, ROOT, device)) for m in model_names if m not in surrogate_names]
    target_specs.append(("mobilenetv2+JPEG75", wrap_defense(load_any_cifar_model("cifar10_mobilenetv2_x1_0", ROOT, device), "jpeg75")))
    clean_ok = {tname: (runtime.predict(tm, images, 100, device) == labels_np) for tname, tm in target_specs}

    eps = 8.0 / 255.0
    alpha = eps / 10.0
    budgets = (20, 40, 80)
    seeds = (42, 142, 242)
    rows = []

    # Compare K=2 ensemble modes vs K=1 single-surrogate AdaBudget at identical total gradient budget G
    ens_modes = [
        ("K=2 | Ens-MI (fixed)", "ens_mi_fixed", [None]),
        ("K=2 | Ens-BSR (scaled)", "ens_bsr_scaled", list(seeds)),
        ("K=2 | Ens-BSR (fixed)", "ens_bsr_fixed", list(seeds)),
        ("K=2 | Ens-AdaBudget-Sample", "ens_adabudget_sample", list(seeds)),
    ]

    for g in budgets:
        # Also evaluate K=1 AdaBudget-BSR from both single surrogates at exact same G
        for s_idx, s_name in enumerate(surrogate_names):
            cfg = AttackConfig(f"k1_{s_name}_g{g}", "adabudget_sample", g // 2, 2, eps, alpha)
            per_tgt = defaultdict(list)
            secs = []
            for seed in seeds:
                advs = []
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(images), args.batch_size)):
                    adv, _ = run_attack(surrogates[s_idx], images[start:start + args.batch_size].to(device),
                                        labels[start:start + args.batch_size].to(device), cfg, seed + b_idx)
                    torch.cuda.synchronize()
                    advs.append(adv.cpu())
                secs.append(time.perf_counter() - t0)
                adv_all = torch.cat(advs, dim=0)
                for tname, tm in target_specs:
                    p = runtime.predict(tm, adv_all, 100, device)
                    per_tgt[tname].append(float(((p != labels_np) & clean_ok[tname]).sum() / clean_ok[tname].sum()))
            row = {
                "gradient_budget": g,
                "method": f"K=1 | {s_name.replace('cifar10_', '')} AdaBudget",
                "mean_target_asr": float(np.mean([np.mean(per_tgt[t]) for t, _ in target_specs if "+JPEG" not in t])),
                "jpeg75_asr": float(np.mean(per_tgt["mobilenetv2+JPEG75"])),
                "mean_attack_seconds": float(np.mean(secs)),
            }
            for tname, _ in target_specs:
                row[f"asr_{tname.replace('cifar10_', '')}"] = float(np.mean(per_tgt[tname]))
            rows.append(row)
            print(f"  [G={g}] {row['method']} -> mean_bb={row['mean_target_asr']*100:.2f}%, jpeg={row['jpeg75_asr']*100:.2f}%", flush=True)

        for label, mode, mode_seeds in ens_modes:
            per_tgt = defaultdict(list)
            secs = []
            for seed in mode_seeds:
                base_seed = 42 if seed is None else seed
                advs = []
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(images), args.batch_size)):
                    adv, _ = run_ensemble_attack(
                        surrogates, images[start:start + args.batch_size].to(device),
                        labels[start:start + args.batch_size].to(device),
                        mode, g, eps, alpha, base_seed + b_idx,
                    )
                    torch.cuda.synchronize()
                    advs.append(adv.cpu())
                secs.append(time.perf_counter() - t0)
                adv_all = torch.cat(advs, dim=0)
                for tname, tm in target_specs:
                    p = runtime.predict(tm, adv_all, 100, device)
                    per_tgt[tname].append(float(((p != labels_np) & clean_ok[tname]).sum() / clean_ok[tname].sum()))
            row = {
                "gradient_budget": g,
                "method": label,
                "mean_target_asr": float(np.mean([np.mean(per_tgt[t]) for t, _ in target_specs if "+JPEG" not in t])),
                "jpeg75_asr": float(np.mean(per_tgt["mobilenetv2+JPEG75"])),
                "mean_attack_seconds": float(np.mean(secs)),
            }
            for tname, _ in target_specs:
                row[f"asr_{tname.replace('cifar10_', '')}"] = float(np.mean(per_tgt[tname]))
            rows.append(row)
            print(f"  [G={g}] {row['method']} -> mean_bb={row['mean_target_asr']*100:.2f}%, jpeg={row['jpeg75_asr']*100:.2f}%", flush=True)

    csv_path = out_dir / "exp6_summary.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    md = [
        "# Exp 6：三维等梯度预算 $G = T \\times M \\times K$（$K=2$ 双代理集成 vs $K=1$）",
        "",
        "双代理组合：`ResNet20 + VGG11-BN`（$K=2$），严格保持每图总模型-视图梯度评估次数 $= G$。",
        "",
        "| G | 方法 | **黑盒目标均分** | MobileNetV2 | MobileNetV2+JPEG75 | 耗时 (s) |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            f"| {r['gradient_budget']} | {r['method']} | **{r['mean_target_asr']*100:.2f}%** "
            f"| {r.get('asr_mobilenetv2_x1_0', 0)*100:.2f}% | {r['jpeg75_asr']*100:.2f}% | {r['mean_attack_seconds']:.1f} |"
        )
    (out_dir / "exp6_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Exp 6 complete! Wrote {out_dir / 'exp6_report.md'}")


if __name__ == "__main__":
    main()
