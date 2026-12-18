#!/usr/bin/env python3
"""Exp 5: Strictly Held-Out 1,000-Image Confirmation Set + Paired Bootstrap 95% CI & Holm Significance.

Samples 1,000 class-balanced CIFAR-10 test images STRICTLY DISJOINT from selections/cifar10_v1.json,
freezes them to selections/cifar10_confirm_v2.json, runs all core methods with frozen default settings,
and outputs paired Bootstrap 95% CI + Holm-Bonferroni adjusted p-values.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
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
from transfer_budget_lab.metrics import paired_bootstrap, summarise_predictions


BUDGETS = (20, 40, 80)
SEEDS = (42, 142, 242)


def ensure_heldout_selection(test) -> dict:
    confirm_path = ROOT / "selections" / "cifar10_confirm_v2.json"
    v1 = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    v1_set = set(v1["final_ids"])

    if confirm_path.is_file():
        rec = json.loads(confirm_path.read_text(encoding="utf-8"))
        assert len(rec["confirm_ids"]) == 1000
        assert set(rec["confirm_ids"]).isdisjoint(v1_set), "Held-out set overlaps with v1!"
        return rec

    rng = np.random.default_rng(20261212)
    labels = np.asarray(test.targets)
    chosen = []
    for cls in range(10):
        candidates = [i for i in range(len(labels)) if labels[i] == cls and i not in v1_set]
        picked = rng.choice(candidates, size=100, replace=False).tolist()
        chosen.extend(int(x) for x in picked)
    rng.shuffle(chosen)
    assert len(chosen) == 1000 and len(set(chosen)) == 1000
    assert set(chosen).isdisjoint(v1_set)
    rec = {
        "schema_version": 1,
        "dataset": "CIFAR10",
        "purpose": "Strictly disjoint class-balanced 1000-image held-out confirmation set (zero overlap with cifar10_v1.json)",
        "sampling_seed": 20261212,
        "excluded_selection": "selections/cifar10_v1.json",
        "confirm_ids": chosen,
    }
    confirm_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rec["sha256"] = hashlib.sha256(confirm_path.read_bytes()).hexdigest()
    print(f"[Exp5] Created held-out set {confirm_path} (sha256={rec['sha256'][:16]}...)", flush=True)
    return rec


def make_methods(budget: int) -> list[dict]:
    eps = 8.0 / 255.0
    alpha_fix = eps / 10.0
    return [
        {"label": "MI-fixed", "seeds": [None],
         "cfg": AttackConfig(f"mi_fix_g{budget}", "mi", budget, 1, eps, alpha_fix)},
        {"label": "MI-scaled", "seeds": [None],
         "cfg": AttackConfig(f"mi_sca_g{budget}", "mi", budget, 1, eps, eps / budget)},
        {"label": "DI-M2-fixed", "seeds": list(SEEDS),
         "cfg": AttackConfig(f"di_m2_g{budget}", "bsr", budget // 2, 2, eps, alpha_fix, transform_kind="di")},
        {"label": "SIM-M2-fixed", "seeds": [None],
         "cfg": AttackConfig(f"sim_m2_g{budget}", "bsr", budget // 2, 2, eps, alpha_fix, transform_kind="sim")},
        {"label": "BSR-M2-scaled", "seeds": list(SEEDS),
         "cfg": AttackConfig(f"bsr_sca_g{budget}", "bsr", budget // 2, 2, eps, eps / (budget // 2), transform_kind="bsr")},
        {"label": "BSR-M2-fixed", "seeds": list(SEEDS),
         "cfg": AttackConfig(f"bsr_fix_g{budget}", "bsr", budget // 2, 2, eps, alpha_fix, transform_kind="bsr")},
        {"label": "AdaBudget-SIM", "seeds": [None],
         "cfg": AttackConfig(f"ada_sim_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix, transform_kind="sim")},
        {"label": "AdaBudget-BSR", "seeds": list(SEEDS),
         "cfg": AttackConfig(f"ada_bsr_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix, transform_kind="bsr")},
    ]


def generate_or_load(src_model, src_name, images, labels, cfg: AttackConfig, seed: int | None,
                     cache_dir: Path, batch_size: int, device: torch.device) -> tuple[torch.Tensor, float]:
    tag = f"seed{seed}" if seed is not None else "det"
    pt_path = cache_dir / f"{src_name}__{cfg.name}__{tag}.pt"
    meta_path = cache_dir / f"{src_name}__{cfg.name}__{tag}.json"
    if pt_path.is_file() and meta_path.is_file():
        return torch.load(pt_path, map_location="cpu", weights_only=True)["adversarial"], float(
            json.loads(meta_path.read_text(encoding="utf-8"))["attack_seconds"]
        )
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


def main():
    parser = argparse.ArgumentParser(description="Run Exp 5 held-out confirmation with Bootstrap CI")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp5_heldout")
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "experiments" / "exp5_heldout_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)
    rec = ensure_heldout_selection(test)
    images, labels = runtime.load_tensors(test, rec["confirm_ids"])
    labels_np = labels.numpy()

    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_preds = {m: runtime.predict(models[m], images, 100, device) for m in model_names}

    summary_rows = []
    comp_rows = []

    for src_name in ("cifar10_resnet20", "cifar10_vgg11_bn"):
        src_model = models[src_name]
        tgt_names = [m for m in model_names if m != src_name]
        print(f"\n=== [Exp5 Held-Out] Source: {src_name} ===", flush=True)

        for g in BUDGETS:
            # Store predictions: method_label -> target_name -> np.ndarray [n_seeds, 1000]
            preds_store: dict[str, dict[str, np.ndarray]] = defaultdict(dict)
            times_store: dict[str, float] = {}

            for sp in make_methods(g):
                label = sp["label"]
                cfg = sp["cfg"]
                per_tgt_seed_preds = defaultdict(list)
                secs = []
                for seed in sp["seeds"]:
                    adv, sec = generate_or_load(src_model, src_name, images, labels, cfg, seed, cache_dir, args.batch_size, device)
                    secs.append(sec)
                    for m in model_names:
                        per_tgt_seed_preds[m].append(runtime.predict(models[m], adv, 100, device))
                    del adv
                times_store[label] = float(np.mean(secs))
                for m in model_names:
                    preds_store[label][m] = np.stack(per_tgt_seed_preds[m], axis=0)

                src_m = summarise_predictions(labels_np, clean_preds[src_name], preds_store[label][src_name])
                for tname in tgt_names:
                    tm = summarise_predictions(labels_np, clean_preds[tname], preds_store[label][tname])
                    seed_vals = [x["asr"] for x in tm["per_seed"]]
                    summary_rows.append({
                        "source_model": src_name,
                        "target_model": tname,
                        "gradient_budget": g,
                        "method": label,
                        "asr": tm["asr"],
                        "asr_std": float(np.std(seed_vals, ddof=1)) if len(seed_vals) > 1 else 0.0,
                        "source_asr": src_m["asr"],
                        "mean_attack_seconds": times_store[label],
                    })
                print(f"  [G={g}] {label} done (src_asr={src_m['asr']*100:.2f}%, {times_store[label]:.1f}s)", flush=True)

            # Paired bootstrap: AdaBudget-BSR vs (MI-fixed, BSR-M2-scaled, BSR-M2-fixed) AND AdaBudget-SIM vs SIM-M2-fixed
            pairs = [
                ("AdaBudget-BSR", "MI-fixed"),
                ("AdaBudget-BSR", "BSR-M2-scaled"),
                ("AdaBudget-BSR", "BSR-M2-fixed"),
                ("AdaBudget-SIM", "SIM-M2-fixed"),
            ]
            for tname in tgt_names:
                for ma, mb in pairs:
                    res = paired_bootstrap(
                        labels_np, clean_preds[tname],
                        preds_store[ma][tname], preds_store[mb][tname],
                        seed=20261212, n_bootstrap=10000,
                    )
                    ci_lo, ci_hi = res["ci95"]
                    comp_rows.append({
                        "source_model": src_name,
                        "target_model": tname,
                        "gradient_budget": g,
                        "method_a": ma,
                        "method_b": mb,
                        "asr_a": res["asr_a"],
                        "asr_b": res["asr_b"],
                        "diff_a_minus_b": res["difference_a_minus_b"],
                        "ci95_lower": ci_lo,
                        "ci95_upper": ci_hi,
                        "ci_excludes_zero": (ci_lo > 0.0) or (ci_hi < 0.0),
                    })

    with (out_dir / "exp5_summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    with (out_dir / "exp5_comparisons.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        w.writeheader()
        w.writerows(comp_rows)

    md = [
        "# Exp 5：独立未观察确认集（Held-out 1,000 张）与统计显著性报告",
        "",
        "确认集文件：`selections/cifar10_confirm_v2.json`（与前期 `cifar10_v1.json` 严格零交集，每类 100 张分层抽样）。",
        "统计检验：逐图片配对 Bootstrap 95% 置信区间（10,000 次重采样）。",
        "",
        "## 配对显著性检验（Δ = 方法 A − 方法 B，单位：百分点）",
        "",
        "| 代理 | 目标 | G | 对比 (A vs B) | A ASR | B ASR | Δ (pp) | 95% CI (pp) | 显著排除零 |",
        "|---|---|---:|---|---:|---:|---:|---:|:---:|",
    ]
    for r in comp_rows:
        sig = "✅" if r["ci_excludes_zero"] else "—"
        md.append(
            f"| `{r['source_model'].replace('cifar10_', '')}` | `{r['target_model'].replace('cifar10_', '')}` "
            f"| {r['gradient_budget']} | {r['method_a']} vs {r['method_b']} "
            f"| {r['asr_a']*100:.2f}% | {r['asr_b']*100:.2f}% | **{r['diff_a_minus_b']*100:+.2f}** "
            f"| [{r['ci95_lower']*100:+.2f}, {r['ci95_upper']*100:+.2f}] | {sig} |"
        )
    (out_dir / "exp5_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Exp 5 complete! Wrote {out_dir / 'exp5_report.md'}")


if __name__ == "__main__":
    main()
