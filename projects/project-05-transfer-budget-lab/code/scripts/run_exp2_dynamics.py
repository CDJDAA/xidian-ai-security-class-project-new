#!/usr/bin/env python3
"""Exp 2: Step-by-step online dynamics probe (source_asr, target_asr, gradient cosine/SNR,
L_inf boundary saturation, and AdaBudget Branch-B switch fraction vs consumed gradients g=2..G).

Run inside WSL2 .venv with CUDA GPU (~3-5 minutes for 200 images, G=80, both proxies).
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch
import torch.nn.functional as F

from transfer_budget_lab import runtime
from transfer_budget_lab.assets import load_cifar, load_model
from transfer_budget_lab.attacks import AttackConfig, _logit_margin, _momentum_step, bsr_transform


def trace_batch(
    source_model,
    target_models: dict,
    x: torch.Tensor,
    y: torch.Tensor,
    method_name: str,
    total_budget: int,
    epsilon: float,
    seed: int,
    blocks: int = 2,
    rotation_degrees: float = 10.0,
    margin_kappa: float = 0.0,
) -> list[dict]:
    """Trace metrics every 2 consumed gradients from g=2..total_budget."""
    assert total_budget % 2 == 0
    rounds = total_budget // 2
    batch_size = x.shape[0]
    original = x.detach().clone()
    adv = original.clone()
    momentum = torch.zeros_like(original)
    gen = torch.Generator(device="cpu").manual_seed(seed)

    if method_name == "mi_fixed":
        alpha = epsilon / 10.0
        cfg = AttackConfig("mi_fixed", "mi", total_budget, 1, epsilon, alpha)
    elif method_name == "bsr_m2_scaled":
        alpha = epsilon / rounds
        cfg = AttackConfig("bsr_m2_scaled", "bsr", rounds, 2, epsilon, alpha, blocks=blocks, rotation_degrees=rotation_degrees)
    elif method_name == "bsr_m2_fixed":
        alpha = epsilon / 10.0
        cfg = AttackConfig("bsr_m2_fixed", "bsr", rounds, 2, epsilon, alpha, blocks=blocks, rotation_degrees=rotation_degrees)
    elif method_name == "adabudget_sample":
        alpha = epsilon / 10.0
        cfg = AttackConfig("adabudget_sample", "adabudget_sample", rounds, 2, epsilon, alpha,
                           blocks=blocks, rotation_degrees=rotation_degrees, margin_kappa=margin_kappa)
    else:
        raise ValueError(f"Unknown method_name: {method_name}")

    in_diversify = torch.zeros(batch_size, dtype=torch.bool, device=x.device)
    records = []

    for r in range(1, rounds + 1):
        view_cos = float("nan")
        grad_snr = float("nan")

        if method_name == "mi_fixed":
            for _ in range(2):
                cur = adv.detach().requires_grad_(True)
                loss = F.cross_entropy(source_model(cur), y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                adv, momentum = _momentum_step(cur, original, g.detach(), momentum, cfg)
            div_frac = 0.0
        elif method_name in {"bsr_m2_scaled", "bsr_m2_fixed"}:
            cur = adv.detach().requires_grad_(True)
            grads = []
            for _ in range(2):
                v = bsr_transform(cur, gen, blocks, rotation_degrees)
                loss = F.cross_entropy(source_model(v), y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                grads.append(g.detach())
            g1, g2 = grads[0].flatten(1), grads[1].flatten(1)
            cos = F.cosine_similarity(g1, g2, dim=1)
            mean_g = 0.5 * (g1 + g2)
            diff_g = 0.5 * (g1 - g2)
            snr = mean_g.norm(dim=1) / diff_g.norm(dim=1).clamp_min(1e-12)
            view_cos = float(cos.mean().item())
            grad_snr = float(snr.mean().item())
            adv, momentum = _momentum_step(cur, original, 0.5 * (grads[0] + grads[1]), momentum, cfg)
            div_frac = 1.0
        else:  # adabudget_sample
            div_mask = in_diversify.clone()
            div_mask_4d = div_mask.view(batch_size, 1, 1, 1)
            any_div = bool(div_mask.any().item())
            any_exp = bool((~div_mask).any().item())
            round_base = adv.detach().clone()
            grads_b = []
            newly_broken = torch.zeros_like(in_diversify)
            for _ in range(2):
                if any_div and any_exp:
                    cur = torch.where(div_mask_4d, round_base, adv).detach().requires_grad_(True)
                elif any_div:
                    cur = round_base.detach().requires_grad_(True)
                else:
                    cur = adv.detach().requires_grad_(True)
                if any_div:
                    bv = bsr_transform(cur, gen, blocks, rotation_degrees)
                    v = bv if not any_exp else torch.where(div_mask_4d, bv, cur)
                else:
                    v = cur
                logits = source_model(v)
                loss = F.cross_entropy(logits, y, reduction="sum")
                g, = torch.autograd.grad(loss, cur)
                gd = g.detach()
                if any_exp:
                    with torch.no_grad():
                        margin = _logit_margin(logits.detach(), y)
                        newly_broken |= (~div_mask) & (margin <= -margin_kappa)
                    adv_a, mom_a = _momentum_step(cur, original, gd, momentum, cfg)
                    adv = torch.where(div_mask_4d, adv, adv_a) if any_div else adv_a
                    momentum = torch.where(div_mask_4d, momentum, mom_a) if any_div else mom_a
                if any_div:
                    grads_b.append(gd)
            if any_div:
                g1, g2 = grads_b[0][div_mask].flatten(1), grads_b[1][div_mask].flatten(1)
                view_cos = float(F.cosine_similarity(g1, g2, dim=1).mean().item())
                mean_g = 0.5 * (g1 + g2)
                diff_g = 0.5 * (g1 - g2)
                grad_snr = float((mean_g.norm(dim=1) / diff_g.norm(dim=1).clamp_min(1e-12)).mean().item())
                adv_b, mom_b = _momentum_step(round_base, original, 0.5 * (grads_b[0] + grads_b[1]), momentum, cfg)
                adv = torch.where(div_mask_4d, adv_b, adv) if any_exp else adv_b
                momentum = torch.where(div_mask_4d, mom_b, momentum) if any_exp else mom_b
            in_diversify |= newly_broken
            div_frac = float(in_diversify.float().mean().item())

        with torch.inference_mode():
            src_logits = source_model(adv)
            src_pred = src_logits.argmax(1)
            src_loss = float(F.cross_entropy(src_logits, y, reduction="mean").item())
            delta = (adv - original).abs()
            eps_sat = float((delta >= 0.95 * epsilon).float().mean().item())
            l1_ratio = float((delta.mean() / epsilon).item())
            tgt_preds = {tname: tmodel(adv).argmax(1).cpu() for tname, tmodel in target_models.items()}

        records.append({
            "g": r * 2,
            "src_pred": src_pred.cpu(),
            "src_loss": src_loss,
            "eps_sat": eps_sat,
            "l1_ratio": l1_ratio,
            "view_cos": view_cos,
            "grad_snr": grad_snr,
            "div_frac": div_frac,
            "tgt_preds": tgt_preds,
        })
    return records


def main():
    parser = argparse.ArgumentParser(description="Run Exp 2 online mechanism dynamics probe")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--budget", type=int, default=80)
    parser.add_argument("--subset", choices=["pilot200", "full1000"], default="pilot200")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = args.output or (root.parent / "experiment" / "runs" / "exp2_dynamics")
    out_dir.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    test = load_cifar(root, train=False, download=False)
    sel_record = json.loads((root / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    ids = sel_record["pilot_ids"] if args.subset == "pilot200" else sel_record["final_ids"]
    images, labels = runtime.load_tensors(test, ids)

    epsilon = 8.0 / 255.0
    all_models = {
        "cifar10_resnet20": load_model("cifar10_resnet20", root, device),
        "cifar10_vgg11_bn": load_model("cifar10_vgg11_bn", root, device),
        "cifar10_mobilenetv2_x1_0": load_model("cifar10_mobilenetv2_x1_0", root, device),
    }
    clean_preds = {
        name: torch.from_numpy(runtime.predict(model, images, args.batch_size, device))
        for name, model in all_models.items()
    }

    methods = ["mi_fixed", "bsr_m2_scaled", "bsr_m2_fixed", "adabudget_sample"]
    rows = []

    for src_name in ("cifar10_resnet20", "cifar10_vgg11_bn"):
        src_model = all_models[src_name]
        tgt_models = {k: v for k, v in all_models.items() if k != src_name}
        src_clean_ok = clean_preds[src_name] == labels
        tgt_clean_ok = {k: (clean_preds[k] == labels) for k in tgt_models}

        for mname in methods:
            print(f"[Exp2] source={src_name} method={mname} subset={args.subset} G={args.budget} ...", flush=True)
            per_g = {}
            for b_idx, start in enumerate(range(0, len(images), args.batch_size)):
                bx = images[start:start + args.batch_size].to(device)
                by = labels[start:start + args.batch_size].to(device)
                recs = trace_batch(
                    src_model, tgt_models, bx, by, mname,
                    args.budget, epsilon, args.seed + b_idx,
                )
                for rec in recs:
                    g = rec["g"]
                    bucket = per_g.setdefault(g, {
                        "src_preds": [], "tgt_preds": {k: [] for k in tgt_models},
                        "src_loss": [], "eps_sat": [], "l1_ratio": [],
                        "view_cos": [], "grad_snr": [], "div_frac": [], "weights": [],
                    })
                    w = len(bx)
                    bucket["weights"].append(w)
                    bucket["src_preds"].append(rec["src_pred"])
                    for k in tgt_models:
                        bucket["tgt_preds"][k].append(rec["tgt_preds"][k])
                    for k in ("src_loss", "eps_sat", "l1_ratio", "div_frac"):
                        bucket[k].append(rec[k] * w)
                    if rec["view_cos"] == rec["view_cos"]:
                        bucket["view_cos"].append(rec["view_cos"])
                    if rec["grad_snr"] == rec["grad_snr"]:
                        bucket["grad_snr"].append(rec["grad_snr"])

            for g in sorted(per_g):
                b = per_g[g]
                total_w = sum(b["weights"])
                src_p = torch.cat(b["src_preds"])
                src_asr = float(((src_p != labels) & src_clean_ok).sum().item() / src_clean_ok.sum().item())
                base_row = {
                    "source_model": src_name,
                    "method": mname,
                    "subset": args.subset,
                    "g": g,
                    "source_asr": src_asr,
                    "source_loss": sum(b["src_loss"]) / total_w,
                    "eps_sat_rate": sum(b["eps_sat"]) / total_w,
                    "mean_l1_over_eps": sum(b["l1_ratio"]) / total_w,
                    "view_grad_cos": sum(b["view_cos"]) / len(b["view_cos"]) if b["view_cos"] else "",
                    "view_grad_snr": sum(b["grad_snr"]) / len(b["grad_snr"]) if b["grad_snr"] else "",
                    "diversify_fraction": sum(b["div_frac"]) / total_w,
                }
                for tname in tgt_models:
                    tp = torch.cat(b["tgt_preds"][tname])
                    t_ok = tgt_clean_ok[tname]
                    t_asr = float(((tp != labels) & t_ok).sum().item() / t_ok.sum().item())
                    rows.append({**base_row, "target_model": tname, "target_asr": t_asr})

    csv_path = out_dir / "dynamics.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Write concise milestone summary at g = 4, 10, 20, 40, 80
    md_lines = [
        f"# Exp 2 在线过程动力学报告（subset={args.subset}, G={args.budget}）",
        "",
        "| 代理 | 目标 | 方法 | g | `source_asr` | `target_asr` | 边界饱和率 | 视图梯度余弦 | 梯度 SNR | 切入分支B占比 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        if r["g"] in {4, 10, 20, 40, 80}:
            cos_s = f"{r['view_grad_cos']:.3f}" if r["view_grad_cos"] != "" else "-"
            snr_s = f"{r['view_grad_snr']:.3f}" if r["view_grad_snr"] != "" else "-"
            md_lines.append(
                f"| {r['source_model']} | {r['target_model']} | {r['method']} | {r['g']} "
                f"| {r['source_asr']*100:.2f}% | {r['target_asr']*100:.2f}% | {r['eps_sat_rate']*100:.2f}% "
                f"| {cos_s} | {snr_s} | {r['diversify_fraction']*100:.1f}% |"
            )
    md_path = out_dir / "dynamics_summary.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[done] wrote {csv_path} and {md_path}")


if __name__ == "__main__":
    main()
