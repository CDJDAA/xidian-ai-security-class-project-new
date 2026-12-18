#!/usr/bin/env python3
"""Exp 4: Hyperparameter Sensitivity & Ablation Study on CIFAR-10 (ResNet20 & VGG11-BN).

Studies:
  4A. Margin switching threshold kappa in {0.0, 0.5, 1.0, 2.0, 5.0}
  4B. Step size & schedule: alpha in {eps/5, eps/10, eps/20, cosine(eps/5)}
  4C. Micro-round granularity: b in {2, 4}
  4D. Perturbation bound generalization: eps in {4/255, 8/255, 16/255} (MI fixed vs BSR scaled vs BSR fixed vs AdaBudget)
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
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model


SEEDS = (42, 142)


def run_job(src_model, images, labels, cfg: AttackConfig, seed: int | None,
            cache_dir: Path, job_key: str, batch_size: int, device: torch.device) -> tuple[torch.Tensor, float]:
    pt_path = cache_dir / f"{job_key}.pt"
    meta_path = cache_dir / f"{job_key}.json"
    if pt_path.is_file() and meta_path.is_file():
        payload = torch.load(pt_path, map_location="cpu", weights_only=True)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return payload["adversarial"], float(meta["attack_seconds"])

    base_seed = 42 if seed is None else seed
    advs = []
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for b_idx, start in enumerate(range(0, len(images), batch_size)):
        bx = images[start:start + batch_size].to(device)
        by = labels[start:start + batch_size].to(device)
        adv, _ = run_attack(src_model, bx, by, cfg, base_seed + b_idx)
        torch.cuda.synchronize()
        advs.append(adv.cpu())
    elapsed = time.perf_counter() - t0
    adv_all = torch.cat(advs, dim=0)
    tmp = pt_path.with_suffix(".pt.tmp")
    torch.save({"adversarial": adv_all}, tmp)
    tmp.replace(pt_path)
    meta_path.write_text(json.dumps({"attack_seconds": elapsed}, indent=2), encoding="utf-8")
    return adv_all, elapsed


def build_ablation_specs() -> list[dict]:
    specs = []
    eps8 = 8.0 / 255.0

    # 4A: kappa sensitivity at G in {20, 40, 80}
    for g in (20, 40, 80):
        for kappa in (0.0, 0.5, 1.0, 2.0, 5.0):
            specs.append({
                "group": "4A_kappa",
                "setting": f"kappa={kappa}",
                "budget": g,
                "seeds": list(SEEDS),
                "cfg": AttackConfig(
                    f"ada_k{kappa}_g{g}", "adabudget_sample", g // 2, 2,
                    eps8, eps8 / 10.0, margin_kappa=kappa,
                ),
            })

    # 4B: step size & cosine schedule sensitivity at G in {20, 40, 80}
    for g in (20, 40, 80):
        for label, denom, sched in (
            ("alpha=eps/5 (const)", 5.0, "constant"),
            ("alpha=eps/10 (const)", 10.0, "constant"),
            ("alpha=eps/20 (const)", 20.0, "constant"),
            ("alpha=eps/5 (cosine)", 5.0, "cosine"),
            ("alpha=eps/10 (cosine)", 10.0, "cosine"),
        ):
            specs.append({
                "group": "4B_step",
                "setting": label,
                "budget": g,
                "seeds": list(SEEDS),
                "cfg": AttackConfig(
                    f"ada_d{int(denom)}_{sched}_g{g}", "adabudget_sample", g // 2, 2,
                    eps8, eps8 / denom, step_schedule=sched,
                ),
            })

    # 4C: micro-round granularity b in {2, 4} at G in {20, 40, 80}
    for g in (20, 40, 80):
        for b in (2, 4):
            specs.append({
                "group": "4C_granularity",
                "setting": f"b={b}",
                "budget": g,
                "seeds": list(SEEDS),
                "cfg": AttackConfig(
                    f"ada_b{b}_g{g}", "adabudget_sample", g // b, b,
                    eps8, eps8 / 10.0,
                ),
            })

    # 4D: epsilon generalization at G=40 across eps in {4/255, 8/255, 16/255}
    for eps_num in (4, 8, 16):
        eps = eps_num / 255.0
        g = 40
        specs.append({
            "group": "4D_epsilon",
            "setting": f"eps={eps_num}/255 | MI-fixed",
            "budget": g,
            "seeds": [None],
            "cfg": AttackConfig(f"mi_fix_e{eps_num}_g{g}", "mi", g, 1, eps, eps / 10.0),
        })
        specs.append({
            "group": "4D_epsilon",
            "setting": f"eps={eps_num}/255 | BSR-M2-scaled",
            "budget": g,
            "seeds": list(SEEDS),
            "cfg": AttackConfig(f"bsr_sca_e{eps_num}_g{g}", "bsr", g // 2, 2, eps, eps / (g // 2)),
        })
        specs.append({
            "group": "4D_epsilon",
            "setting": f"eps={eps_num}/255 | BSR-M2-fixed",
            "budget": g,
            "seeds": list(SEEDS),
            "cfg": AttackConfig(f"bsr_fix_e{eps_num}_g{g}", "bsr", g // 2, 2, eps, eps / 10.0),
        })
        specs.append({
            "group": "4D_epsilon",
            "setting": f"eps={eps_num}/255 | AdaBudget-Sample",
            "budget": g,
            "seeds": list(SEEDS),
            "cfg": AttackConfig(f"ada_e{eps_num}_g{g}", "adabudget_sample", g // 2, 2, eps, eps / 10.0),
        })

    return specs


def main():
    parser = argparse.ArgumentParser(description="Run Exp 4 ablations and sensitivity studies")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp4_ablations")
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "experiments" / "exp4_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)
    sel = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    images, labels = runtime.load_tensors(test, sel["final_ids"])
    labels_np = labels.numpy()

    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_ok = {m: (runtime.predict(models[m], images, 100, device) == labels_np) for m in model_names}

    specs = build_ablation_specs()
    rows = []

    for src_name in ("cifar10_resnet20", "cifar10_vgg11_bn"):
        src_model = models[src_name]
        tgt_names = [m for m in model_names if m != src_name]
        print(f"\n=== [Exp4] Source: {src_name} ({len(specs)} settings) ===", flush=True)
        for sp in specs:
            cfg = sp["cfg"]
            per_tgt_asrs = defaultdict(list)
            src_asrs = []
            secs = []
            for seed in sp["seeds"]:
                tag = f"s{seed}" if seed is not None else "det"
                job_key = f"{src_name}__{sp['group']}__{cfg.name}__{tag}"
                adv, sec = run_job(src_model, images, labels, cfg, seed, cache_dir, job_key, args.batch_size, device)
                secs.append(sec)
                src_p = runtime.predict(src_model, adv, 100, device)
                src_asrs.append(float(((src_p != labels_np) & clean_ok[src_name]).sum() / clean_ok[src_name].sum()))
                for tname in tgt_names:
                    tp = runtime.predict(models[tname], adv, 100, device)
                    per_tgt_asrs[tname].append(float(((tp != labels_np) & clean_ok[tname]).sum() / clean_ok[tname].sum()))
                del adv

            bb_mean = float(np.mean([np.mean(per_tgt_asrs[t]) for t in tgt_names]))
            row = {
                "source_model": src_name,
                "group": sp["group"],
                "setting": sp["setting"],
                "gradient_budget": sp["budget"],
                "source_asr": float(np.mean(src_asrs)),
                "blackbox_mean_asr": bb_mean,
                "mean_attack_seconds": float(np.mean(secs)),
            }
            for tname in tgt_names:
                row[f"asr_{tname.replace('cifar10_', '')}"] = float(np.mean(per_tgt_asrs[tname]))
            rows.append(row)
            print(f"  [{sp['group']}] {sp['setting']} G={sp['budget']} -> src={row['source_asr']*100:.2f}%, bb_mean={bb_mean*100:.2f}%", flush=True)

    # Write CSV with union of all keys
    all_keys = list(dict.fromkeys(k for r in rows for k in r.keys()))
    csv_path = out_dir / "exp4_ablations.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=all_keys)
        writer.writeheader()
        writer.writerows(rows)

    md = ["# Exp 4：消融实验与超参数敏感性报告", ""]
    for group in ("4A_kappa", "4B_step", "4C_granularity", "4D_epsilon"):
        md.append(f"## {group}")
        md.append("")
        md.append("| 代理模型 | G | 配置 | 代理白盒 `source_asr` | **黑盒平均 ASR** | 耗时 (s) |")
        md.append("|---|---:|---|---:|---:|---:|")
        for r in rows:
            if r["group"] != group:
                continue
            md.append(
                f"| `{r['source_model'].replace('cifar10_', '')}` | {r['gradient_budget']} | {r['setting']} "
                f"| {r['source_asr']*100:.2f}% | **{r['blackbox_mean_asr']*100:.2f}%** | {r['mean_attack_seconds']:.1f} |"
            )
        md.append("")

    md_path = out_dir / "exp4_report.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    print(f"\n[done] Exp 4 complete! Wrote {csv_path} and {md_path}")


if __name__ == "__main__":
    main()
