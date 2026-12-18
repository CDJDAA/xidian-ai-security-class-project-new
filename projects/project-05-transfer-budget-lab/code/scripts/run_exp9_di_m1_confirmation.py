#!/usr/bin/env python3
"""Exp 9: Disjoint 1,000-Image Confirmation of AdaBudget-BSR vs. Single-View DI-M1-fixed.

Protocol strictly matches Exp 5:
  - Dataset   : selections/cifar10_confirm_v2.json (1,000 images, strictly disjoint from cifar10_v1.json)
  - Surrogates: cifar10_resnet20, cifar10_vgg11_bn
  - Targets   : the other 6 CIFAR-10 models per surrogate
  - Budgets   : G in {20, 40, 80}
  - Seeds     : {42, 142, 242}
  - Batch size: 20, eps = 8/255, alpha = eps / 10
  - Reuses the 18 cached AdaBudget-BSR .pt tensors in experiments/exp5_heldout_cache/
  - Uses bit-exact single-pass checkpointing (G=20, 40, 80) for DI-M1-fixed (self-tested at startup!)
  - Computes 10,000-replicate paired Bootstrap 95% CIs with SHARED image indices across ALL
    surrogates, targets, budgets, and methods for Delta_20, Delta_40, Delta_80, and D = Delta_80 - Delta_20.

Outputs under ../experiment/runs/exp9_di_m1_confirmation/:
  - summary.csv
  - paired_ci.csv
  - budget_interaction.csv
  - report.md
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
from transfer_budget_lab.attacks import AttackConfig, _momentum_step, di_transform, run_attack
from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model
from transfer_budget_lab.metrics import summarise_predictions

BUDGETS = (20, 40, 80)
SEEDS = (42, 142, 242)
SURROGATES = ("cifar10_resnet20", "cifar10_vgg11_bn")
EPS = 8.0 / 255.0
ALPHA = EPS / 10.0


@torch.enable_grad()
def run_di_m1_checkpoints(
    model: torch.nn.Module,
    x: torch.Tensor,
    y: torch.Tensor,
    checkpoints: tuple[int, ...],
    seed: int,
) -> dict[int, tuple[torch.Tensor, float]]:
    """Bit-exact single-pass DI-M1-fixed up to max(checkpoints), returning {g: (adv, cum_seconds)}."""
    max_g = max(checkpoints)
    ckpt_set = set(checkpoints)
    cfg = AttackConfig(f"di_m1_g{max_g}", "bsr", max_g, 1, EPS, ALPHA, transform_kind="di")

    model.eval()
    original = x.detach().clone()
    adversarial = original.clone()
    momentum = torch.zeros_like(original)
    generator = torch.Generator(device="cpu").manual_seed(seed)

    results: dict[int, tuple[torch.Tensor, float]] = {}
    if x.is_cuda:
        torch.cuda.synchronize()
    t0 = time.perf_counter()

    for step_idx in range(max_g):
        current = adversarial.detach().requires_grad_(True)
        view = di_transform(current, generator)
        logits = model(view)
        loss = F.cross_entropy(logits, y, reduction="sum")
        gradient, = torch.autograd.grad(loss, current)
        adversarial, momentum = _momentum_step(current, original, gradient.detach(), momentum, cfg, ALPHA)
        g_now = step_idx + 1
        if g_now in ckpt_set:
            if x.is_cuda:
                torch.cuda.synchronize()
            results[g_now] = (adversarial.detach().cpu(), time.perf_counter() - t0)

    return results


def verify_bit_exact_checkpointing(src_model, bx: torch.Tensor, by: torch.Tensor) -> None:
    """Assert checkpointed DI-M1-fixed matches independent run_attack bit-for-bit at G=20 and G=40."""
    ckpts = run_di_m1_checkpoints(src_model, bx, by, (20, 40), seed=42)
    for g in (20, 40):
        cfg = AttackConfig(f"di_m1_g{g}", "bsr", g, 1, EPS, ALPHA, transform_kind="di")
        ref, m = run_attack(src_model, bx, by, cfg, seed=42)
        assert m["gradient_evaluations_per_image"] == g
        max_diff = (ckpts[g][0] - ref.cpu()).abs().max().item()
        if max_diff > 0.0:
            raise AssertionError(f"DI-M1 checkpoint equivalence failed at G={g}: max_diff={max_diff}")
    print("[self-test] DI-M1-fixed single-pass checkpointing == independent run_attack (max_diff = 0.0) OK!", flush=True)


def load_or_generate_di_m1(
    src_model,
    src_name: str,
    images: torch.Tensor,
    labels: torch.Tensor,
    seed: int,
    cache_dir: Path,
    batch_size: int,
    device: torch.device,
) -> dict[int, tuple[torch.Tensor, float]]:
    # Check if all three budgets are already cached
    paths = {
        g: (
            cache_dir / f"{src_name}__di_m1_g{g}__seed{seed}.pt",
            cache_dir / f"{src_name}__di_m1_g{g}__seed{seed}.json",
        )
        for g in BUDGETS
    }
    if all(pt.is_file() and meta.is_file() for pt, meta in paths.values()):
        out = {}
        for g, (pt, meta) in paths.items():
            adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
            sec = float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"])
            out[g] = (adv, sec)
        return out

    adv_batches: dict[int, list[torch.Tensor]] = {g: [] for g in BUDGETS}
    cum_secs: dict[int, float] = {g: 0.0 for g in BUDGETS}

    for b_idx, start in enumerate(range(0, len(images), batch_size)):
        bx = images[start:start + batch_size].to(device)
        by = labels[start:start + batch_size].to(device)
        ckpts = run_di_m1_checkpoints(src_model, bx, by, BUDGETS, seed + b_idx)
        for g in BUDGETS:
            adv_b, sec_b = ckpts[g]
            adv_batches[g].append(adv_b)
            cum_secs[g] += sec_b

    out = {}
    for g in BUDGETS:
        adv_all = torch.cat(adv_batches[g], dim=0)
        pt, meta = paths[g]
        tmp = pt.with_suffix(".pt.tmp")
        torch.save({"adversarial": adv_all}, tmp)
        tmp.replace(pt)
        meta.write_text(
            json.dumps({"attack_seconds": cum_secs[g], "checkpoint_mode": "bit_exact_single_pass"}, indent=2),
            encoding="utf-8",
        )
        out[g] = (adv_all, cum_secs[g])
    return out


def percentile_ci(samples: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return float(lo), float(hi)


def main():
    parser = argparse.ArgumentParser(description="Exp 9: DI-M1 confirmation on disjoint CIFAR-10 set")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--n-bootstrap", type=int, default=10000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / "exp9_di_m1_confirmation")
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "experiments" / "exp5_heldout_cache"
    assert cache_dir.is_dir(), f"Missing Exp 5 cache directory: {cache_dir}"

    device = runtime.setup_runtime()
    test = load_cifar(ROOT, train=False, download=False)

    v1 = json.loads((ROOT / "selections" / "cifar10_v1.json").read_text(encoding="utf-8"))
    rec = json.loads((ROOT / "selections" / "cifar10_confirm_v2.json").read_text(encoding="utf-8"))
    assert len(rec["confirm_ids"]) == 1000
    assert set(rec["confirm_ids"]).isdisjoint(set(v1["final_ids"])), "Confirmation set overlaps exploration!"

    images, labels = runtime.load_tensors(test, rec["confirm_ids"])
    labels_np = labels.numpy()
    n_images = len(labels_np)

    model_names = available_cifar_models(ROOT)
    models = {m: load_any_cifar_model(m, ROOT, device) for m in model_names}
    clean_preds = {m: runtime.predict(models[m], images, 100, device) for m in model_names}
    clean_ok = {m: (clean_preds[m] == labels_np) for m in model_names}

    # Verify bit-exact checkpointing on batch 0 before launching full run
    verify_bit_exact_checkpointing(
        models[SURROGATES[0]],
        images[:args.batch_size].to(device),
        labels[:args.batch_size].to(device),
    )

    # preds[src][g][method][target] -> ndarray [3, 1000]
    preds: dict[str, dict[int, dict[str, dict[str, np.ndarray]]]] = {
        s: {g: {"AdaBudget-BSR": {}, "DI-M1-fixed": {}} for g in BUDGETS}
        for s in SURROGATES
    }
    summary_rows = []

    for src_name in SURROGATES:
        src_model = models[src_name]
        tgt_names = [m for m in model_names if m != src_name]
        print(f"\n=== [Exp 9 Confirmation] Surrogate: {src_name} ===", flush=True)

        # 1) Load cached AdaBudget-BSR (18 tensors total across 2 surrogates)
        for g in BUDGETS:
            per_m = defaultdict(list)
            secs = []
            for seed in SEEDS:
                pt = cache_dir / f"{src_name}__ada_bsr_g{g}__seed{seed}.pt"
                meta = cache_dir / f"{src_name}__ada_bsr_g{g}__seed{seed}.json"
                if not pt.is_file():
                    raise FileNotFoundError(f"Missing cached AdaBudget-BSR tensor: {pt}")
                adv = torch.load(pt, map_location="cpu", weights_only=True)["adversarial"]
                secs.append(float(json.loads(meta.read_text(encoding="utf-8"))["attack_seconds"]))
                for m in model_names:
                    per_m[m].append(runtime.predict(models[m], adv, 100, device))
                del adv
            for m in model_names:
                preds[src_name][g]["AdaBudget-BSR"][m] = np.stack(per_m[m], axis=0)
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["AdaBudget-BSR"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["AdaBudget-BSR"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "AdaBudget-BSR", "asr": tm["asr"],
                    "asr_std": float(np.std(sv, ddof=1)), "source_asr": src_m["asr"],
                    "mean_attack_seconds": float(np.mean(secs)),
                })
            print(f"  [G={g}] AdaBudget-BSR (cached) loaded: src={src_m['asr']*100:.2f}%", flush=True)

        # 2) Generate or load bit-exact DI-M1-fixed across G=20, 40, 80 in a single pass per seed
        di_per_g_m: dict[int, dict[str, list[np.ndarray]]] = {g: defaultdict(list) for g in BUDGETS}
        di_secs: dict[int, list[float]] = {g: [] for g in BUDGETS}
        for seed in SEEDS:
            t_s = time.perf_counter()
            ckpts = load_or_generate_di_m1(src_model, src_name, images, labels, seed, cache_dir, args.batch_size, device)
            for g in BUDGETS:
                adv, sec = ckpts[g]
                di_secs[g].append(sec)
                for m in model_names:
                    di_per_g_m[g][m].append(runtime.predict(models[m], adv, 100, device))
                del adv
            print(f"  [DI-M1-fixed] seed={seed} (G=20/40/80) done in {time.perf_counter()-t_s:.1f}s", flush=True)

        for g in BUDGETS:
            for m in model_names:
                preds[src_name][g]["DI-M1-fixed"][m] = np.stack(di_per_g_m[g][m], axis=0)
            src_m = summarise_predictions(labels_np, clean_preds[src_name], preds[src_name][g]["DI-M1-fixed"][src_name])
            for t in tgt_names:
                tm = summarise_predictions(labels_np, clean_preds[t], preds[src_name][g]["DI-M1-fixed"][t])
                sv = [x["asr"] for x in tm["per_seed"]]
                summary_rows.append({
                    "source_model": src_name, "target_model": t, "gradient_budget": g,
                    "method": "DI-M1-fixed", "asr": tm["asr"],
                    "asr_std": float(np.std(sv, ddof=1)), "source_asr": src_m["asr"],
                    "mean_attack_seconds": float(np.mean(di_secs[g])),
                })
            bb_mean = float(np.mean([
                r["asr"] for r in summary_rows
                if r["source_model"] == src_name and r["gradient_budget"] == g and r["method"] == "DI-M1-fixed"
            ]))
            print(f"  [G={g}] DI-M1-fixed: src={src_m['asr']*100:.2f}%, mean_bb={bb_mean*100:.2f}% ({np.mean(di_secs[g]):.1f}s)", flush=True)

    # -------------------------------------------------------------------------
    # Shared-Image-Index 10,000-Replicate Paired Bootstrap
    # -------------------------------------------------------------------------
    print(f"\n=== Running {args.n_bootstrap:,}-replicate shared-index paired Bootstrap ===", flush=True)
    # Precompute per-image seed-averaged error indicator masked by clean_ok[t]
    # err_rate[(src, t, g, method)] has shape [1000], float64 in {0, 1/3, 2/3, 1} on clean_ok[t], 0 elsewhere
    err_masked = {}
    for s in SURROGATES:
        tgts = [m for m in model_names if m != s]
        for t in tgts:
            ok = clean_ok[t]
            for g in BUDGETS:
                for meth in ("AdaBudget-BSR", "DI-M1-fixed"):
                    # [3, 1000] != [1, 1000] -> mean over seeds
                    e = (preds[s][g][meth][t] != labels_np[None, :]).mean(axis=0)
                    err_masked[(s, t, g, meth)] = np.where(ok, e, 0.0)

    # Generate shared image-index bootstrap matrix using chunked vectorized bincount/matmul
    rng = np.random.default_rng(20261214)
    B = args.n_bootstrap
    # Draw counts matrix W of shape [B, 1000] via multinomial (exact equivalence to sampling 1000 indices w/ replacement!)
    # Chunking B=10000 in blocks of 2000 keeps RAM < 40 MB and runs in < 1.5 seconds!
    probs = np.full(n_images, 1.0 / n_images, dtype=np.float64)

    # Pre-pack vectors to compute all (src, tgt, g) ASR differences in matrix multiplication
    all_targets = sorted(model_names)
    ok_mat = np.stack([clean_ok[t].astype(np.float64) for t in all_targets], axis=0)  # [7, 1000]
    t_idx_map = {t: i for i, t in enumerate(all_targets)}

    pair_keys = [(s, t, g) for s in SURROGATES for t in model_names if t != s for g in BUDGETS]
    ada_mat = np.stack([err_masked[(s, t, g, "AdaBudget-BSR")] for (s, t, g) in pair_keys], axis=0)  # [36, 1000]
    di_mat = np.stack([err_masked[(s, t, g, "DI-M1-fixed")] for (s, t, g) in pair_keys], axis=0)    # [36, 1000]
    den_idx = np.array([t_idx_map[t] for (_, t, _) in pair_keys], dtype=np.int64)

    # Point estimates
    den_pt = ok_mat.sum(axis=1)[den_idx]  # [36]
    ada_pt = ada_mat.sum(axis=1) / den_pt * 100.0
    di_pt = di_mat.sum(axis=1) / den_pt * 100.0
    diff_pt = ada_pt - di_pt  # [36] in pp

    boot_diff = np.empty((B, len(pair_keys)), dtype=np.float64)
    chunk = 2000
    for start in range(0, B, chunk):
        end = min(B, start + chunk)
        W = rng.multinomial(n_images, probs, size=end - start).astype(np.float64)  # [chunk, 1000]
        den_b = (W @ ok_mat.T)[:, den_idx]  # [chunk, 36]
        diff_b = (W @ (ada_mat - di_mat).T) / den_b * 100.0
        boot_diff[start:end] = diff_b

    # Per-cell paired CI rows
    paired_ci_rows = []
    for i, (s, t, g) in enumerate(pair_keys):
        lo, hi = percentile_ci(boot_diff[:, i])
        paired_ci_rows.append({
            "source_model": s, "target_model": t, "gradient_budget": g,
            "asr_adabudget_pct": round(float(ada_pt[i]), 4),
            "asr_di_m1_pct": round(float(di_pt[i]), 4),
            "delta_pp": round(float(diff_pt[i]), 4),
            "ci95_lo_pp": round(lo, 4),
            "ci95_hi_pp": round(hi, 4),
            "ci_excludes_zero": (lo > 0.0) or (hi < 0.0),
            "direction": "AdaBudget>DI" if lo > 0.0 else ("DI>AdaBudget" if hi < 0.0 else "uncertain"),
        })

    # Macro & budget-interaction contrasts (Delta_20, Delta_40, Delta_80, D = Delta_80 - Delta_20)
    interaction_rows = []
    scopes = [
        ("pooled_2surrogates", SURROGATES),
        ("cifar10_resnet20", ("cifar10_resnet20",)),
        ("cifar10_vgg11_bn", ("cifar10_vgg11_bn",)),
    ]
    for scope_name, scope_srcs in scopes:
        idx_by_g = {
            g: [i for i, (s, _, gg) in enumerate(pair_keys) if s in scope_srcs and gg == g]
            for g in BUDGETS
        }
        macro_pt = {g: float(np.mean(diff_pt[idx_by_g[g]])) for g in BUDGETS}
        macro_boot = {g: boot_diff[:, idx_by_g[g]].mean(axis=1) for g in BUDGETS}

        for g in BUDGETS:
            lo, hi = percentile_ci(macro_boot[g])
            pos_pairs = int(np.sum(diff_pt[idx_by_g[g]] > 0.0))
            pos_ci = int(sum(1 for idx in idx_by_g[g] if paired_ci_rows[idx]["ci95_lo_pp"] > 0.0))
            neg_ci = int(sum(1 for idx in idx_by_g[g] if paired_ci_rows[idx]["ci95_hi_pp"] < 0.0))
            interaction_rows.append({
                "scope": scope_name,
                "metric": f"Delta_{g}",
                "n_pairs": len(idx_by_g[g]),
                "point_pp": round(macro_pt[g], 4),
                "ci95_lo_pp": round(lo, 4),
                "ci95_hi_pp": round(hi, 4),
                "ci_excludes_zero": (lo > 0.0) or (hi < 0.0),
                "positive_pairs": pos_pairs,
                "sig_pos_pairs": pos_ci,
                "sig_neg_pairs": neg_ci,
            })

        # Cross-budget interaction contrasts
        for label, g_hi, g_lo in (("D_80_minus_20", 80, 20), ("D_40_minus_20", 40, 20), ("D_80_minus_40", 80, 40)):
            pt_val = macro_pt[g_hi] - macro_pt[g_lo]
            b_val = macro_boot[g_hi] - macro_boot[g_lo]
            lo, hi = percentile_ci(b_val)
            interaction_rows.append({
                "scope": scope_name,
                "metric": label,
                "n_pairs": len(idx_by_g[g_hi]),
                "point_pp": round(pt_val, 4),
                "ci95_lo_pp": round(lo, 4),
                "ci95_hi_pp": round(hi, 4),
                "ci_excludes_zero": (lo > 0.0) or (hi < 0.0),
                "positive_pairs": int(np.sum((diff_pt[idx_by_g[g_hi]] - diff_pt[idx_by_g[g_lo]]) > 0.0)),
                "sig_pos_pairs": "",
                "sig_neg_pairs": "",
            })

    # Save CSVs & raw prediction arrays for full auditability
    for fname, rows in (
        ("summary.csv", summary_rows),
        ("paired_ci.csv", paired_ci_rows),
        ("budget_interaction.csv", interaction_rows),
    ):
        with (out_dir / fname).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    # Save raw per-image predictions to npz for independent audit
    npz_payload = {"labels": labels_np}
    for m in model_names:
        npz_payload[f"clean__{m}"] = clean_preds[m]
    for s in SURROGATES:
        for g in BUDGETS:
            for meth in ("AdaBudget-BSR", "DI-M1-fixed"):
                for m in model_names:
                    npz_payload[f"pred__{s}__g{g}__{meth}__{m}"] = preds[s][g][meth][m]
    np.savez_compressed(out_dir / "raw_predictions.npz", **npz_payload)

    # Markdown report
    md = [
        "# Exp 9：独立未观察确认集（Held-out 1,000 张）DI-M1-fixed vs AdaBudget-BSR 确认报告",
        "",
        "- 确认集：`selections/cifar10_confirm_v2.json`（与探索集 `cifar10_v1.json` 严格零交集，$N=1{,}000$，每类 100 张）",
        "- 协议：`ResNet20`、`VGG11-BN` 双代理 × 6 未见目标 × $G \\in \\{20, 40, 80\\}$ × 3 种子 `{42, 142, 242}`，`batch_size=20`，`eps=8/255`",
        f"- 统计检验：{args.n_bootstrap:,} 次共享图像索引配对 Bootstrap 95% 百分位区间（未校正边际区间）",
        "",
        "## 1. 跨预算宏平均差值与反转交互检验（$\\Delta_G = \\text{AdaBudget-BSR} - \\text{DI-M1}$，单位：pp）",
        "",
        "| 范围 | 指标 | 组合数 | 点估计 (pp) | 95% CI (pp) | 排除零 | 正向组合数 | 显著正 / 显著负 |",
        "|---|---|---:|---:|---:|:---:|---:|:---:|",
    ]
    for r in interaction_rows:
        sig = "✅" if r["ci_excludes_zero"] else "—"
        pn = f"{r['sig_pos_pairs']} / {r['sig_neg_pairs']}" if r["sig_pos_pairs"] != "" else "—"
        md.append(
            f"| `{r['scope']}` | `{r['metric']}` | {r['n_pairs']} | **{r['point_pp']:+.2f}** "
            f"| [{r['ci95_lo_pp']:+.2f}, {r['ci95_hi_pp']:+.2f}] | {sig} | {r['positive_pairs']}/{r['n_pairs']} | {pn} |"
        )

    md.extend([
        "",
        "## 2. 逐（代理，目标，预算）配对 Bootstrap 95% CI（共 36 项）",
        "",
        "| 代理 | 目标 | G | AdaBudget-BSR | DI-M1-fixed | Δ (pp) | 95% CI (pp) | 方向 |",
        "|---|---|---:|---:|---:|---:|---:|:---:|",
    ])
    for r in paired_ci_rows:
        md.append(
            f"| `{r['source_model'].replace('cifar10_', '')}` | `{r['target_model'].replace('cifar10_', '')}` "
            f"| {r['gradient_budget']} | {r['asr_adabudget_pct']:.2f}% | {r['asr_di_m1_pct']:.2f}% "
            f"| **{r['delta_pp']:+.2f}** | [{r['ci95_lo_pp']:+.2f}, {r['ci95_hi_pp']:+.2f}] | {r['direction']} |"
        )

    (out_dir / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] Exp 9 complete! Report saved to {out_dir / 'report.md'}", flush=True)


if __name__ == "__main__":
    main()
