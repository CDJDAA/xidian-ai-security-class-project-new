#!/usr/bin/env python3
"""Fast (~12 min) head-to-head pilot for AdaBudget-v2 candidates across BOTH:
  - CIFAR-10 (200 imgs, proxies: resnet20, vgg11_bn, mobilenetv2_x1_0; G=20, 80)
  - ImageNet-1K (150 imgs, proxies: resnet50, vgg16_bn; targets: CNN + ViT/Swin; G=20, 80)

All methods strictly consume EXACTLY G gradient evaluations per image and use ONLY
BSR as the input transformation (100% fair against BSR).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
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


def cosine_alpha(alpha0: float, idx: int, total: int, min_ratio: float = 0.2) -> float:
    if total <= 1:
        return alpha0
    p = min(1.0, max(0.0, idx / float(total - 1)))
    return alpha0 * (min_ratio + (1.0 - min_ratio) * 0.5 * (1.0 + math.cos(math.pi * p)))


@torch.enable_grad()
def run_v2_candidate(
    model: torch.nn.Module,
    x: torch.Tensor,
    y: torch.Tensor,
    variant: str,
    budget: int,
    epsilon: float,
    seed: int,
    blocks: int = 2,
    rotation_degrees: float = 10.0,
) -> torch.Tensor:
    """Strictly G gradient evaluations per image."""
    model.eval()
    original = x.detach().clone()
    adv = original.clone()
    momentum = torch.zeros_like(original)
    gen = torch.Generator(device="cpu").manual_seed(seed)
    grad_evals = 0
    alpha_fix = epsilon / 10.0
    base_cfg = AttackConfig("v2", "mi", 1, 1, epsilon, alpha_fix)

    if variant == "bsr_m2_scaled":
        cfg = AttackConfig("bsr_m2_sca", "bsr", budget // 2, 2, epsilon, epsilon / (budget // 2),
                           blocks=blocks, rotation_degrees=rotation_degrees)
        out, st = run_attack(model, x, y, cfg, seed)
        assert st["gradient_evaluations_per_image"] == budget
        return out

    if variant == "bsr_m2_fixed":
        cfg = AttackConfig("bsr_m2_fix", "bsr", budget // 2, 2, epsilon, alpha_fix,
                           blocks=blocks, rotation_degrees=rotation_degrees)
        out, st = run_attack(model, x, y, cfg, seed)
        assert st["gradient_evaluations_per_image"] == budget
        return out

    if variant == "bsr_m1_scaled":
        # Pure 1-view BSR, T=G, alpha=eps/G
        cfg = AttackConfig("bsr_m1_sca", "bsr", budget, 1, epsilon, epsilon / budget,
                           blocks=blocks, rotation_degrees=rotation_degrees)
        out, st = run_attack(model, x, y, cfg, seed)
        assert st["gradient_evaluations_per_image"] == budget
        return out

    if variant == "bsr_m1_fixed":
        # Pure 1-view BSR, T=G, alpha=eps/10
        cfg = AttackConfig("bsr_m1_fix", "bsr", budget, 1, epsilon, alpha_fix,
                           blocks=blocks, rotation_degrees=rotation_degrees)
        out, st = run_attack(model, x, y, cfg, seed)
        assert st["gradient_evaluations_per_image"] == budget
        return out

    if variant == "bsr_m1_cosine":
        # Pure 1-view BSR, T=G, cosine decay from eps/10 -> 0.2*eps/10
        cfg = AttackConfig("bsr_m1_cos", "bsr", budget, 1, epsilon, alpha_fix,
                           blocks=blocks, rotation_degrees=rotation_degrees, step_schedule="cosine")
        out, st = run_attack(model, x, y, cfg, seed)
        assert st["gradient_evaluations_per_image"] == budget
        return out

    if variant == "v2a_m1_to_m2_cos":
        # Branch A: 2 sequential 1-view BSR steps (zero pure-MI overfitting, 2x step frequency!)
        # Branch B: 1 step of 2-view BSR (low-variance multi-view averaging once broken)
        # Step size: cosine decay alpha0=eps/10 -> 0.2*eps/10
        rounds = budget // 2
        bs = x.shape[0]
        in_div = torch.zeros(bs, dtype=torch.bool, device=x.device)
        for r in range(rounds):
            a_r = cosine_alpha(alpha_fix, r, rounds, min_ratio=0.2)
            div_mask = in_div.clone()
            div_4d = div_mask.view(bs, 1, 1, 1)
            any_div = bool(div_mask.any().item())
            any_exp = bool((~div_mask).any().item())
            round_base = adv.detach().clone()
            avg_b = torch.zeros_like(round_base)
            newly_broken = torch.zeros_like(in_div)

            for _ in range(2):
                cur = (torch.where(div_4d, round_base, adv) if (any_div and any_exp)
                       else (round_base if any_div else adv)).detach().requires_grad_(True)
                view = bsr_transform(cur, gen, blocks, rotation_degrees)
                logits = model(view)
                loss = F.cross_entropy(logits, y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                grad_evals += 1
                gd = g.detach()
                if any_exp:
                    with torch.no_grad():
                        margin = _logit_margin(logits.detach(), y)
                        newly_broken |= (~div_mask) & (margin <= 0.0)
                    adv_a, mom_a = _momentum_step(cur, original, gd, momentum, base_cfg, a_r)
                    adv = torch.where(div_4d, adv, adv_a) if any_div else adv_a
                    momentum = torch.where(div_4d, momentum, mom_a) if any_div else mom_a
                if any_div:
                    avg_b.add_(gd / 2.0)

            if any_div:
                adv_b, mom_b = _momentum_step(round_base, original, avg_b, momentum, base_cfg, a_r)
                adv = torch.where(div_4d, adv_b, adv) if any_exp else adv_b
                momentum = torch.where(div_4d, mom_b, momentum) if any_exp else mom_b
            in_div |= newly_broken
        assert grad_evals == budget
        return adv

    if variant == "v2b_bsr_first_rescue":
        # Diversity-First with On-Demand Clean Rescue:
        # Round 0: ALL images run 2 sequential 1-view BSR steps (zero clean-MI pollution for easy/ImageNet!)
        #          Track whether each sample broke under BSR logits (margin <= 0).
        # Rounds 1..R-1:
        #   - Samples broken under BSR -> Branch B (1 step x 2-view BSR, cosine step decay)
        #   - Samples STILL unbroken (under-optimized, e.g. CIFAR VGG!) -> Branch A (2 clean steps,
        #     damped momentum 0.25 upon re-entering Branch B once broken!)
        rounds = budget // 2
        bs = x.shape[0]
        # Mode: True = Branch B (BSR), False = Branch A (Clean rescue)
        # Round 0 starts with BSR-M1 probe for all samples
        in_bsr = torch.ones(bs, dtype=torch.bool, device=x.device)
        ever_rescued = torch.zeros(bs, dtype=torch.bool, device=x.device)

        for r in range(rounds):
            a_r = cosine_alpha(alpha_fix, r, rounds, min_ratio=0.2)
            if r == 0:
                # Probe round: 2 sequential 1-view BSR steps for everyone
                broken_r0 = torch.zeros(bs, dtype=torch.bool, device=x.device)
                for _ in range(2):
                    cur = adv.detach().requires_grad_(True)
                    view = bsr_transform(cur, gen, blocks, rotation_degrees)
                    logits = model(view)
                    loss = F.cross_entropy(logits, y, reduction="sum")
                    g, = torch.autograd.grad(loss, cur)
                    grad_evals += 1
                    with torch.no_grad():
                        broken_r0 |= (_logit_margin(logits.detach(), y) <= 0.0)
                    adv, momentum = _momentum_step(cur, original, g.detach(), momentum, base_cfg, a_r)
                # Only samples still unbroken after Round 0 BSR drop into clean rescue!
                in_bsr = broken_r0
                ever_rescued = ~broken_r0
                continue

            div_mask = in_bsr.clone()
            div_4d = div_mask.view(bs, 1, 1, 1)
            any_div = bool(div_mask.any().item())
            any_exp = bool((~div_mask).any().item())
            round_base = adv.detach().clone()
            avg_b = torch.zeros_like(round_base)
            newly_broken = torch.zeros(bs, dtype=torch.bool, device=x.device)

            for _ in range(2):
                cur = (torch.where(div_4d, round_base, adv) if (any_div and any_exp)
                       else (round_base if any_div else adv)).detach().requires_grad_(True)
                if any_div:
                    bv = bsr_transform(cur, gen, blocks, rotation_degrees)
                    view = bv if not any_exp else torch.where(div_4d, bv, cur)
                else:
                    view = cur
                logits = model(view)
                loss = F.cross_entropy(logits, y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                grad_evals += 1
                gd = g.detach()
                if any_exp:
                    with torch.no_grad():
                        newly_broken |= (~div_mask) & (_logit_margin(logits.detach(), y) <= 0.0)
                    adv_a, mom_a = _momentum_step(cur, original, gd, momentum, base_cfg, a_r)
                    adv = torch.where(div_4d, adv, adv_a) if any_div else adv_a
                    momentum = torch.where(div_4d, momentum, mom_a) if any_div else mom_a
                if any_div:
                    avg_b.add_(gd / 2.0)

            if any_div:
                adv_b, mom_b = _momentum_step(round_base, original, avg_b, momentum, base_cfg, a_r)
                adv = torch.where(div_4d, adv_b, adv) if any_exp else adv_b
                momentum = torch.where(div_4d, mom_b, momentum) if any_exp else mom_b

            # Damp clean momentum when rescued samples transition back to BSR
            if newly_broken.any():
                damp_mask = newly_broken.view(bs, 1, 1, 1)
                momentum = torch.where(damp_mask, momentum * 0.25, momentum)
                in_bsr |= newly_broken

        assert grad_evals == budget
        return adv

    if variant == "v2c_clean_damp_cos":
        # v1 (Clean Branch A -> BSR-M2 Branch B) + momentum damping (0.25) on switch + cosine step
        rounds = budget // 2
        bs = x.shape[0]
        in_div = torch.zeros(bs, dtype=torch.bool, device=x.device)
        for r in range(rounds):
            a_r = cosine_alpha(alpha_fix, r, rounds, min_ratio=0.2)
            div_mask = in_div.clone()
            div_4d = div_mask.view(bs, 1, 1, 1)
            any_div = bool(div_mask.any().item())
            any_exp = bool((~div_mask).any().item())
            round_base = adv.detach().clone()
            avg_b = torch.zeros_like(round_base)
            newly_broken = torch.zeros(bs, dtype=torch.bool, device=x.device)

            for _ in range(2):
                cur = (torch.where(div_4d, round_base, adv) if (any_div and any_exp)
                       else (round_base if any_div else adv)).detach().requires_grad_(True)
                if any_div:
                    bv = bsr_transform(cur, gen, blocks, rotation_degrees)
                    view = bv if not any_exp else torch.where(div_4d, bv, cur)
                else:
                    view = cur
                logits = model(view)
                loss = F.cross_entropy(logits, y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                grad_evals += 1
                gd = g.detach()
                if any_exp:
                    with torch.no_grad():
                        newly_broken |= (~div_mask) & (_logit_margin(logits.detach(), y) <= 0.0)
                    adv_a, mom_a = _momentum_step(cur, original, gd, momentum, base_cfg, a_r)
                    adv = torch.where(div_4d, adv, adv_a) if any_div else adv_a
                    momentum = torch.where(div_4d, momentum, mom_a) if any_div else mom_a
                if any_div:
                    avg_b.add_(gd / 2.0)

            if any_div:
                adv_b, mom_b = _momentum_step(round_base, original, avg_b, momentum, base_cfg, a_r)
                adv = torch.where(div_4d, adv_b, adv) if any_exp else adv_b
                momentum = torch.where(div_4d, mom_b, momentum) if any_exp else mom_b

            if newly_broken.any():
                momentum = torch.where(newly_broken.view(bs, 1, 1, 1), momentum * 0.25, momentum)
                in_div |= newly_broken
        assert grad_evals == budget
        return adv

    raise ValueError(f"Unknown variant: {variant}")


VARIANTS = [
    "bsr_m2_scaled",
    "bsr_m2_fixed",
    "bsr_m1_scaled",
    "bsr_m1_fixed",
    "bsr_m1_cosine",
    "v2a_m1_to_m2_cos",
    "v2b_bsr_first_rescue",
    "v2c_clean_damp_cos",
]


def eval_cifar(device: torch.device) -> list[dict]:
    test = load_cifar(ROOT, train=False, download=False)
    sel = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, sel["pilot_ids"])  # 200 images
    labels_np = labels.numpy()
    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_ok = {m: (runtime.predict(models[m], images, 100, device) == labels_np) for m in model_names}

    rows = []
    eps = 8.0 / 255.0
    for src in ("cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"):
        tgts = [m for m in model_names if m != src]
        for g in (20, 80):
            for var in VARIANTS:
                advs = []
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(images), 20)):
                    adv = run_v2_candidate(
                        models[src], images[start:start + 20].to(device), labels[start:start + 20].to(device),
                        var, g, eps, 42 + b_idx,
                    )
                    advs.append(adv.cpu())
                torch.cuda.synchronize()
                sec = time.perf_counter() - t0
                adv_all = torch.cat(advs, dim=0)
                src_p = runtime.predict(models[src], adv_all, 100, device)
                src_asr = float(((src_p != labels_np) & clean_ok[src]).sum() / clean_ok[src].sum())
                tgt_asrs = []
                for t in tgts:
                    tp = runtime.predict(models[t], adv_all, 100, device)
                    tgt_asrs.append(float(((tp != labels_np) & clean_ok[t]).sum() / clean_ok[t].sum()))
                bb_mean = float(np.mean(tgt_asrs))
                rows.append({
                    "dataset": "CIFAR-10 (200)",
                    "source": src.replace("cifar10_", ""),
                    "G": g,
                    "variant": var,
                    "source_asr": src_asr,
                    "bb_all_mean": bb_mean,
                    "cnn_mean": bb_mean,
                    "vit_mean": float("nan"),
                    "seconds": sec,
                })
                print(f"[CIFAR {src.replace('cifar10_', '')} G={g}] {var:22s} | src={src_asr*100:6.2f}% | bb={bb_mean*100:6.2f}% | {sec:.1f}s", flush=True)
    del models
    torch.cuda.empty_cache()
    return rows


def eval_imagenet(device: torch.device, num_images: int = 150) -> list[dict]:
    from scripts.run_exp7_8_imagenet import IMAGENET_MODELS, load_imagenet_model, load_imagenette_subset
    images, labels, _ = load_imagenette_subset(1000)
    images, labels = images[:num_images], labels[:num_images]
    labels_np = labels.numpy()
    model_names = list(IMAGENET_MODELS.keys())

    # Precompute clean_ok
    clean_ok = {}
    for m in model_names:
        mod = load_imagenet_model(m, device)
        clean_ok[m] = (runtime.predict(mod, images, 16, device) == labels_np)
        del mod
        torch.cuda.empty_cache()

    rows = []
    eps = 16.0 / 255.0
    for src in ("resnet50", "vgg16_bn"):
        tgts = [m for m in model_names if m != src]
        cnn_tgts = [m for m in tgts if m in {"resnet50", "vgg16_bn", "densenet121", "convnext_tiny"}]
        vit_tgts = [m for m in tgts if m in {"vit_b_16", "swin_t"}]

        for g in (20, 80):
            # Generate all variants for (src, g) while src is on GPU
            src_mod = load_imagenet_model(src, device)
            gen_advs = {}
            gen_secs = {}
            src_asrs = {}
            for var in VARIANTS:
                advs = []
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(images), 8)):
                    adv = run_v2_candidate(
                        src_mod, images[start:start + 8].to(device), labels[start:start + 8].to(device),
                        var, g, eps, 42 + b_idx,
                    )
                    torch.cuda.synchronize()
                    advs.append(adv.cpu())
                sec = time.perf_counter() - t0
                adv_all = torch.cat(advs, dim=0)
                sp = runtime.predict(src_mod, adv_all, 16, device)
                src_asrs[var] = float(((sp != labels_np) & clean_ok[src]).sum() / clean_ok[src].sum())
                gen_advs[var] = adv_all
                gen_secs[var] = sec
                print(f"[IN1K gen {src} G={g}] {var:22s} | src={src_asrs[var]*100:6.2f}% | {sec:.1f}s", flush=True)
            del src_mod
            torch.cuda.empty_cache()

            # Evaluate all targets sequentially (low VRAM)
            per_var_tgt = defaultdict(dict)
            for t in tgts:
                tmod = load_imagenet_model(t, device)
                for var in VARIANTS:
                    tp = runtime.predict(tmod, gen_advs[var], 16, device)
                    per_var_tgt[var][t] = float(((tp != labels_np) & clean_ok[t]).sum() / clean_ok[t].sum())
                del tmod
                torch.cuda.empty_cache()

            for var in VARIANTS:
                bb_all = float(np.mean([per_var_tgt[var][t] for t in tgts]))
                bb_cnn = float(np.mean([per_var_tgt[var][t] for t in cnn_tgts]))
                bb_vit = float(np.mean([per_var_tgt[var][t] for t in vit_tgts]))
                rows.append({
                    "dataset": f"ImageNet ({num_images})",
                    "source": src,
                    "G": g,
                    "variant": var,
                    "source_asr": src_asrs[var],
                    "bb_all_mean": bb_all,
                    "cnn_mean": bb_cnn,
                    "vit_mean": bb_vit,
                    "seconds": gen_secs[var],
                })
                print(f"  => [IN1K {src} G={g}] {var:22s} | ALL={bb_all*100:6.2f}% | CNN={bb_cnn*100:6.2f}% | ViT={bb_vit*100:6.2f}%", flush=True)
            del gen_advs
    return rows


def main():
    parser = argparse.ArgumentParser(description="Fast AdaBudget-v2 pilot across CIFAR-10 and ImageNet")
    parser.add_argument("--imagenet-n", type=int, default=150)
    args = parser.parse_args()

    out_dir = ROOT.parent / "experiment" / "runs" / "pilot_v2"
    out_dir.mkdir(parents=True, exist_ok=True)
    device = runtime.setup_runtime()

    rows = []
    rows.extend(eval_cifar(device))
    rows.extend(eval_imagenet(device, num_images=args.imagenet_n))

    csv_path = out_dir / "pilot_v2.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    md = ["# AdaBudget-v2 跨数据集先导对决报告（CIFAR-10 + ImageNet）", ""]
    by_grp = defaultdict(list)
    for r in rows:
        by_grp[(r["dataset"], r["source"], r["G"])].append(r)

    for (ds, src, g), grp in by_grp.items():
        md.append(f"## {ds} | 代理 `{src}` | G={g}")
        md.append("")
        md.append("| 方法 | 白盒 ASR | **全黑盒均分** | CNN 均分 | ViT/Swin 均分 | 耗时(s) |")
        md.append("|---|---:|---:|---:|---:|---:|")
        best = max(r["bb_all_mean"] for r in grp)
        for r in grp:
            bstr = f"**{r['bb_all_mean']*100:.2f}%**" if abs(r["bb_all_mean"] - best) < 1e-9 else f"{r['bb_all_mean']*100:.2f}%"
            vstr = f"{r['vit_mean']*100:.2f}%" if r["vit_mean"] == r["vit_mean"] else "-"
            md.append(f"| `{r['variant']}` | {r['source_asr']*100:.2f}% | {bstr} | {r['cnn_mean']*100:.2f}% | {vstr} | {r['seconds']:.1f} |")
        md.append("")

    md_path = out_dir / "pilot_v2_report.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Pilot v2 finished! Wrote {md_path}")


if __name__ == "__main__":
    main()
