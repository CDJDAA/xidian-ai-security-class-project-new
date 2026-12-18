#!/usr/bin/env python3
"""5-minute verification of Path-Length-Normalized Cosine Step Schedule (Lambda = 2.0 / 2.5)
paired with AdaBudget-v2 (M1->M2 pure-BSR & CleanDamp->M2), directly comparable against
../experiment/runs/pilot_v2/pilot_v2_report.md on identical 200 CIFAR-10 and 150 ImageNet images.
"""
from __future__ import annotations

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
from transfer_budget_lab.attacks import AttackConfig, _logit_margin, _momentum_step, bsr_transform
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model


def normalized_cosine_schedule(num_rounds: int, epsilon: float, path_mult: float, min_ratio: float = 0.2) -> list[float]:
    """Return per-round step sizes whose exact sum equals path_mult * epsilon."""
    if num_rounds == 1:
        return [path_mult * epsilon]
    weights = [
        min_ratio + (1.0 - min_ratio) * 0.5 * (1.0 + math.cos(math.pi * r / float(num_rounds - 1)))
        for r in range(num_rounds)
    ]
    w_sum = sum(weights)
    return [path_mult * epsilon * (w / w_sum) for w in weights]


@torch.enable_grad()
def run_adabudget_v2(
    model: torch.nn.Module,
    x: torch.Tensor,
    y: torch.Tensor,
    mode: str,
    budget: int,
    epsilon: float,
    path_mult: float,
    seed: int,
    blocks: int = 2,
    rotation_degrees: float = 10.0,
) -> torch.Tensor:
    """Path-length-normalized AdaBudget-v2. Strictly G gradient evaluations per image."""
    model.eval()
    original = x.detach().clone()
    adv = original.clone()
    momentum = torch.zeros_like(original)
    gen = torch.Generator(device="cpu").manual_seed(seed)
    grad_evals = 0
    rounds = budget // 2
    bs = x.shape[0]
    alphas = normalized_cosine_schedule(rounds, epsilon, path_mult=path_mult, min_ratio=0.2)
    base_cfg = AttackConfig("v2", "mi", 1, 1, epsilon, epsilon / 10.0)

    if mode == "bsr_m1_normcos":
        # Pure 1-view BSR (T=G) with exact path_mult * eps cosine schedule
        alphas_m1 = normalized_cosine_schedule(budget, epsilon, path_mult=path_mult, min_ratio=0.2)
        for t in range(budget):
            cur = adv.detach().requires_grad_(True)
            v = bsr_transform(cur, gen, blocks, rotation_degrees)
            loss = F.cross_entropy(model(v), y, reduction="sum")
            g, = torch.autograd.grad(loss, cur)
            grad_evals += 1
            adv, momentum = _momentum_step(cur, original, g.detach(), momentum, base_cfg, alphas_m1[t])
        assert grad_evals == budget
        return adv

    in_div = torch.zeros(bs, dtype=torch.bool, device=x.device)
    for r in range(rounds):
        a_b = alphas[r]
        # Branch A does 2 sub-steps in this round, so each sub-step uses a_b / 2 (or 0.65 * a_b for fast breakout)
        a_a = a_b * 0.6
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

            if mode == "v2_m1m2_normcos":
                # Both branches use BSR (zero pure-MI overfitting!), Branch A gets 2x update steps!
                view = bsr_transform(cur, gen, blocks, rotation_degrees)
            elif mode == "v2_hybrid_normcos":
                # Branch A uses clean on round 0 only? No: pure clean when unbroken, damp momentum on switch
                if any_div:
                    bv = bsr_transform(cur, gen, blocks, rotation_degrees)
                    view = bv if not any_exp else torch.where(div_4d, bv, cur)
                else:
                    view = cur
            else:
                raise ValueError(mode)

            logits = model(view)
            loss = F.cross_entropy(logits, y, reduction="sum")
            g, = torch.autograd.grad(loss, cur)
            grad_evals += 1
            gd = g.detach()

            if any_exp:
                with torch.no_grad():
                    newly_broken |= (~div_mask) & (_logit_margin(logits.detach(), y) <= 0.0)
                adv_a, mom_a = _momentum_step(cur, original, gd, momentum, base_cfg, a_a)
                adv = torch.where(div_4d, adv, adv_a) if any_div else adv_a
                momentum = torch.where(div_4d, momentum, mom_a) if any_div else mom_a
            if any_div:
                avg_b.add_(gd / 2.0)

        if any_div:
            adv_b, mom_b = _momentum_step(round_base, original, avg_b, momentum, base_cfg, a_b)
            adv = torch.where(div_4d, adv_b, adv) if any_exp else adv_b
            momentum = torch.where(div_4d, mom_b, momentum) if any_exp else mom_b

        if newly_broken.any():
            if mode == "v2_hybrid_normcos":
                momentum = torch.where(newly_broken.view(bs, 1, 1, 1), momentum * 0.25, momentum)
            in_div |= newly_broken

    assert grad_evals == budget
    return adv


CANDIDATES = [
    ("bsr_m1_normcos_L2.0", "bsr_m1_normcos", 2.0),
    ("v2_m1m2_normcos_L2.0", "v2_m1m2_normcos", 2.0),
    ("v2_m1m2_normcos_L2.5", "v2_m1m2_normcos", 2.5),
    ("v2_hybrid_normcos_L2.0", "v2_hybrid_normcos", 2.0),
]


def main():
    out_dir = ROOT.parent / "experiment" / "runs" / "pilot_v2"
    out_dir.mkdir(parents=True, exist_ok=True)
    device = runtime.setup_runtime()

    # Load previous pilot baselines for direct comparison
    prev_rows = []
    prev_csv = out_dir / "pilot_v2.csv"
    if prev_csv.is_file():
        with prev_csv.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["variant"] in {"bsr_m2_scaled", "bsr_m2_fixed", "bsr_m1_fixed"}:
                    prev_rows.append({
                        "dataset": r["dataset"], "source": r["source"], "G": int(r["G"]),
                        "variant": r["variant"], "source_asr": float(r["source_asr"]),
                        "bb_all_mean": float(r["bb_all_mean"]), "cnn_mean": float(r["cnn_mean"]),
                        "vit_mean": float(r["vit_mean"]) if r["vit_mean"] != "nan" else float("nan"),
                        "seconds": float(r["seconds"]),
                    })

    rows = list(prev_rows)

    # 1. CIFAR-10 (200 images)
    test = load_cifar(ROOT, train=False, download=False)
    sel = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, sel["pilot_ids"])
    labels_np = labels.numpy()
    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_ok = {m: (runtime.predict(models[m], images, 100, device) == labels_np) for m in model_names}

    for src in ("cifar10_resnet20", "cifar10_vgg11_bn", "cifar10_mobilenetv2_x1_0"):
        tgts = [m for m in model_names if m != src]
        for g in (20, 80):
            for cname, mode, lam in CANDIDATES:
                advs = []
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(images), 20)):
                    adv = run_adabudget_v2(
                        models[src], images[start:start + 20].to(device), labels[start:start + 20].to(device),
                        mode, g, 8.0 / 255.0, lam, 42 + b_idx,
                    )
                    advs.append(adv.cpu())
                torch.cuda.synchronize()
                sec = time.perf_counter() - t0
                adv_all = torch.cat(advs, dim=0)
                sp = runtime.predict(models[src], adv_all, 100, device)
                src_asr = float(((sp != labels_np) & clean_ok[src]).sum() / clean_ok[src].sum())
                bb = float(np.mean([
                    float(((runtime.predict(models[t], adv_all, 100, device) != labels_np) & clean_ok[t]).sum() / clean_ok[t].sum())
                    for t in tgts
                ]))
                rows.append({
                    "dataset": "CIFAR-10 (200)", "source": src.replace("cifar10_", ""), "G": g,
                    "variant": cname, "source_asr": src_asr, "bb_all_mean": bb,
                    "cnn_mean": bb, "vit_mean": float("nan"), "seconds": sec,
                })
                print(f"[CIFAR {src.replace('cifar10_', '')} G={g}] {cname:24s} | src={src_asr*100:6.2f}% | bb={bb*100:6.2f}%", flush=True)
    del models
    torch.cuda.empty_cache()

    # 2. ImageNet (150 images)
    from scripts.run_exp7_8_imagenet import IMAGENET_MODELS, load_imagenet_model, load_imagenette_subset
    in_images, in_labels, _ = load_imagenette_subset(1000)
    in_images, in_labels = in_images[:150], in_labels[:150]
    in_labels_np = in_labels.numpy()
    in_names = list(IMAGENET_MODELS.keys())
    in_clean = {}
    for m in in_names:
        mod = load_imagenet_model(m, device)
        in_clean[m] = (runtime.predict(mod, in_images, 16, device) == in_labels_np)
        del mod
        torch.cuda.empty_cache()

    for src in ("resnet50", "vgg16_bn"):
        tgts = [m for m in in_names if m != src]
        cnn_tgts = [m for m in tgts if m in {"resnet50", "vgg16_bn", "densenet121", "convnext_tiny"}]
        vit_tgts = [m for m in tgts if m in {"vit_b_16", "swin_t"}]
        for g in (20, 80):
            src_mod = load_imagenet_model(src, device)
            gen_advs, gen_secs, src_asrs = {}, {}, {}
            for cname, mode, lam in CANDIDATES:
                advs = []
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                for b_idx, start in enumerate(range(0, len(in_images), 8)):
                    adv = run_adabudget_v2(
                        src_mod, in_images[start:start + 8].to(device), in_labels[start:start + 8].to(device),
                        mode, g, 16.0 / 255.0, lam, 42 + b_idx,
                    )
                    torch.cuda.synchronize()
                    advs.append(adv.cpu())
                sec = time.perf_counter() - t0
                adv_all = torch.cat(advs, dim=0)
                sp = runtime.predict(src_mod, adv_all, 16, device)
                src_asrs[cname] = float(((sp != in_labels_np) & in_clean[src]).sum() / in_clean[src].sum())
                gen_advs[cname], gen_secs[cname] = adv_all, sec
            del src_mod
            torch.cuda.empty_cache()

            per_t = defaultdict(dict)
            for t in tgts:
                tmod = load_imagenet_model(t, device)
                for cname, _, _ in CANDIDATES:
                    tp = runtime.predict(tmod, gen_advs[cname], 16, device)
                    per_t[cname][t] = float(((tp != in_labels_np) & in_clean[t]).sum() / in_clean[t].sum())
                del tmod
                torch.cuda.empty_cache()

            for cname, _, _ in CANDIDATES:
                bb_all = float(np.mean([per_t[cname][t] for t in tgts]))
                bb_cnn = float(np.mean([per_t[cname][t] for t in cnn_tgts]))
                bb_vit = float(np.mean([per_t[cname][t] for t in vit_tgts]))
                rows.append({
                    "dataset": "ImageNet (150)", "source": src, "G": g,
                    "variant": cname, "source_asr": src_asrs[cname], "bb_all_mean": bb_all,
                    "cnn_mean": bb_cnn, "vit_mean": bb_vit, "seconds": gen_secs[cname],
                })
                print(f"[IN1K {src} G={g}] {cname:24s} | ALL={bb_all*100:6.2f}% | CNN={bb_cnn*100:6.2f}% | ViT={bb_vit*100:6.2f}%", flush=True)
            del gen_advs

    md = ["# 归一化路径长度余弦步长 + AdaBudget-v2 极速验证报告", ""]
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

    out_md = out_dir / "pilot_v2_normcos_report.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Wrote {out_md}")


if __name__ == "__main__":
    main()
