#!/usr/bin/env python3
"""Exp 7 & Exp 8: ImageNet-1K (224x224) Cross-Architecture (CNN + ViT + Swin + ConvNeXt)
and Input-Defense Equal-Gradient-Budget Evaluation.

100% offline in WSL2 once scripts/download_imagenet_assets_win.ps1 has been run on Windows!
Memory-safe for GTX 1660 Ti (6GB VRAM) via batch_size=8 and sequential single-model loading.
Disk-safe & resumable: caches per-job predictions in experiments/imagenet_preds/ (~10KB each)
so interrupted runs skip completed jobs without filling gigabytes of disk with .pt tensors.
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
from PIL import Image
import torch
from torch import nn
import torchvision.models as tv_models
import torchvision.transforms as T

from transfer_budget_lab import runtime
from transfer_budget_lab.attacks import AttackConfig, run_attack
from transfer_budget_lab.defenses import wrap_defense
from transfer_budget_lab.metrics import paired_bootstrap, summarise_predictions


IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

# Official ILSVRC2012 1000-class indices for the 10 Imagenette WordNet synsets
IMAGENETTE_TO_ILSVRC = {
    "n01440764": 0,    # tench
    "n02102040": 217,  # English springer
    "n02979186": 482,  # cassette player
    "n03000684": 491,  # chain saw
    "n03028079": 497,  # church
    "n03394916": 566,  # French horn
    "n03417042": 569,  # garbage truck
    "n03425413": 571,  # gas pump
    "n03445777": 574,  # golf ball
    "n03888257": 701,  # parachute
}

IMAGENET_MODELS = {
    "resnet50":      ("resnet50",      "resnet50-11ad3fa6.pth"),
    "vgg16_bn":      ("vgg16_bn",      "vgg16_bn-6c64b313.pth"),
    "densenet121":   ("densenet121",   "densenet121-a639ec97.pth"),
    "vit_b_16":      ("vit_b_16",      "vit_b_16-c867db91.pth"),
    "swin_t":        ("swin_t",        "swin_t-704ceda3.pth"),
    "convnext_tiny": ("convnext_tiny", "convnext_tiny-983f1562.pth"),
}


class ImageNetPixelModel(nn.Module):
    def __init__(self, base: nn.Module):
        super().__init__()
        self.base = base
        self.register_buffer("mean", torch.tensor(IMAGENET_MEAN).reshape(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(IMAGENET_STD).reshape(1, 3, 1, 1))

    def forward(self, pixels: torch.Tensor) -> torch.Tensor:
        return self.base((pixels - self.mean) / self.std)


def load_imagenet_model(name: str, device: torch.device) -> nn.Module:
    ctor_name, weight_file = IMAGENET_MODELS[name]
    w_path = ROOT / "cache" / "imagenet" / "weights" / weight_file
    if not w_path.is_file():
        raise FileNotFoundError(f"Missing ImageNet weight {w_path}. Run scripts/download_imagenet_assets_win.ps1 on Windows first.")
    ctor = getattr(tv_models, ctor_name)
    base = ctor(weights=None)
    state = torch.load(w_path, map_location="cpu", weights_only=True)
    # DenseNet121 torchvision v1 checkpoints occasionally have legacy norm.1/conv.1 keys
    if name == "densenet121" and any("norm.1" in k or "conv.1" in k for k in state.keys()):
        import re
        pattern = re.compile(r"^(.*denselayer\d+\.(?:norm|relu|conv))\.((?:[12])\.(?:weight|bias|running_mean|running_var))$")
        fixed = {}
        for k, v in state.items():
            m = pattern.match(k)
            fixed[m.group(1) + m.group(2) if m else k] = v
        state = fixed
    base.load_state_dict(state, strict=True)
    wrapped = ImageNetPixelModel(base).to(device).eval()
    wrapped.requires_grad_(False)
    return wrapped


def load_imagenette_subset(num_images: int, seed: int = 20261213) -> tuple[torch.Tensor, torch.Tensor, list[str]]:
    val_dir = ROOT / "data" / "imagenette2-320" / "val"
    if not val_dir.is_dir():
        raise FileNotFoundError(f"Missing {val_dir}. Run scripts/download_imagenet_assets_win.ps1 on Windows first.")

    per_class = num_images // 10
    assert per_class * 10 == num_images, "num_images must be divisible by 10"
    sel_file = ROOT / "selections" / f"imagenet_val_{num_images}_v1.json"

    if sel_file.is_file():
        rec = json.loads(sel_file.read_text(encoding="utf-8"))
        items = rec["items"]
    else:
        rng = np.random.default_rng(seed)
        items = []
        for synset, ilsvrc_id in sorted(IMAGENETTE_TO_ILSVRC.items()):
            cls_dir = val_dir / synset
            files = sorted(p for p in cls_dir.iterdir() if p.suffix.lower() in {".jpeg", ".jpg", ".png"})
            picked_idx = rng.choice(len(files), size=per_class, replace=False)
            for idx in sorted(picked_idx.tolist()):
                items.append({"rel_path": files[idx].relative_to(val_dir).as_posix(), "label": ilsvrc_id})
        rng.shuffle(items)
        sel_file.parent.mkdir(parents=True, exist_ok=True)
        sel_file.write_text(json.dumps({
            "dataset": "ImageNet-1K (Imagenette2-320 official ILSVRC2012 val subset)",
            "num_images": num_images,
            "seed": seed,
            "items": items,
        }, indent=2), encoding="utf-8")
        print(f"[ImageNet] Frozen selection saved to {sel_file}", flush=True)

    preprocess = T.Compose([
        T.Resize(256, interpolation=T.InterpolationMode.BILINEAR),
        T.CenterCrop(224),
        T.ToTensor(),
    ])
    imgs, lbls, names = [], [], []
    for it in items:
        img = Image.open(val_dir / it["rel_path"]).convert("RGB")
        imgs.append(preprocess(img))
        lbls.append(int(it["label"]))
        names.append(it["rel_path"])
    return torch.stack(imgs, dim=0), torch.tensor(lbls, dtype=torch.long), names


def build_imagenet_methods(budget: int, seeds: list[int], compact: bool = False) -> list[dict]:
    """Standard ImageNet Linf epsilon = 16/255, equal gradient budget G."""
    eps = 16.0 / 255.0
    alpha_fix = eps / 10.0
    all_methods = [
        {"label": "MI-fixed", "seeds": [None],
         "cfg": AttackConfig(f"mi_fix_g{budget}", "mi", budget, 1, eps, alpha_fix)},
        {"label": "MI-scaled", "seeds": [None],
         "cfg": AttackConfig(f"mi_sca_g{budget}", "mi", budget, 1, eps, eps / budget)},
        {"label": "DI-M1-fixed", "seeds": seeds,
         "cfg": AttackConfig(f"di_m1_g{budget}", "bsr", budget, 1, eps, alpha_fix, transform_kind="di")},
        {"label": "SIM-M2-fixed", "seeds": [None],
         "cfg": AttackConfig(f"sim_m2_g{budget}", "bsr", budget // 2, 2, eps, alpha_fix, transform_kind="sim")},
        {"label": "BSR-M2-scaled", "seeds": seeds,
         "cfg": AttackConfig(f"bsr_sca_g{budget}", "bsr", budget // 2, 2, eps, eps / (budget // 2), transform_kind="bsr")},
        {"label": "BSR-M2-fixed", "seeds": seeds,
         "cfg": AttackConfig(f"bsr_fix_g{budget}", "bsr", budget // 2, 2, eps, alpha_fix, transform_kind="bsr")},
        {"label": "AdaBudget-SIM", "seeds": [None],
         "cfg": AttackConfig(f"ada_sim_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix, transform_kind="sim")},
        {"label": "AdaBudget-BSR", "seeds": seeds,
         "cfg": AttackConfig(f"ada_bsr_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix, transform_kind="bsr")},
        {"label": "AdaBudget-V2-M1M2", "seeds": seeds,
         "cfg": AttackConfig(f"ada_v2_m1m2_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix,
                             transform_kind="bsr", step_schedule="norm_cosine", path_mult=2.0,
                             branch_a_mode="view1", switch_momentum_damp=1.0)},
        {"label": "AdaBudget-V2-Hybrid", "seeds": seeds,
         "cfg": AttackConfig(f"ada_v2_hybrid_g{budget}", "adabudget_sample", budget // 2, 2, eps, alpha_fix,
                             transform_kind="bsr", step_schedule="norm_cosine", path_mult=2.0,
                             branch_a_mode="clean", switch_momentum_damp=0.25)},
    ]
    if compact:
        keep = {"MI-fixed", "SIM-M2-fixed", "BSR-M2-scaled", "BSR-M2-fixed",
                "AdaBudget-BSR", "AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid"}
        return [m for m in all_methods if m["label"] in keep]
    return all_methods


def generate_adversarial_batch(src_model, images, labels, cfg: AttackConfig, base_seed: int,
                               batch_size: int, device: torch.device) -> tuple[torch.Tensor, float]:
    advs = []
    total_grads = 0
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for b_idx, start in enumerate(range(0, len(images), batch_size)):
        bx = images[start:start + batch_size].to(device)
        by = labels[start:start + batch_size].to(device)
        adv, stats = run_attack(src_model, bx, by, cfg, base_seed + b_idx)
        torch.cuda.synchronize()
        advs.append(adv.cpu())
        total_grads += int(stats["sample_view_gradient_evaluations"])
    elapsed = time.perf_counter() - t0
    expected = len(images) * cfg.steps * cfg.views
    if total_grads != expected:
        raise RuntimeError(f"Budget mismatch: {total_grads} != {expected}")
    return torch.cat(advs, dim=0), elapsed


def main():
    parser = argparse.ArgumentParser(description="Run Exp 7/8 ImageNet equal-budget benchmark")
    parser.add_argument("--source", choices=list(IMAGENET_MODELS.keys()), default="resnet50")
    parser.add_argument("--num-images", type=int, default=500, help="500 (fast ~2h) or 1000 (overnight ~4h)")
    parser.add_argument("--budgets", type=str, default="20,40,80")
    parser.add_argument("--seeds", type=str, default="42,142")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--compact", action="store_true", help="Run 5 core methods (for Exp 8 second surrogate)")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    budgets = [int(x) for x in args.budgets.split(",") if x.strip()]
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    run_tag = f"imagenet_{args.source}_n{args.num_images}"
    out_dir = args.output or (ROOT.parent / "experiment" / "runs" / run_tag)
    out_dir.mkdir(parents=True, exist_ok=True)
    pred_cache = ROOT / "experiments" / f"{run_tag}_preds"
    pred_cache.mkdir(parents=True, exist_ok=True)

    device = runtime.setup_runtime()
    images, labels, _ = load_imagenette_subset(args.num_images)
    labels_np = labels.numpy()
    print(f"[ImageNet] Loaded {len(images)} images (224x224), source={args.source}, budgets={budgets}, seeds={seeds}", flush=True)

    # All evaluation targets: 6 architectures + 2 defenses on densenet121 & vit_b_16 (or resnet50 if source!=resnet50)
    model_names = list(IMAGENET_MODELS.keys())
    def_host_cnn = "densenet121" if args.source != "densenet121" else "resnet50"
    def_host_vit = "vit_b_16" if args.source != "vit_b_16" else "swin_t"
    eval_specs: list[tuple[str, str, str]] = [(m, m, "none") for m in model_names]
    eval_specs.append((f"{def_host_cnn}+JPEG75", def_host_cnn, "jpeg75"))
    eval_specs.append((f"{def_host_cnn}+Bit4", def_host_cnn, "bitdepth4"))
    eval_specs.append((f"{def_host_vit}+JPEG75", def_host_vit, "jpeg75"))

    # Compute & cache clean predictions
    clean_cache_file = pred_cache / "clean_predictions.json"
    if clean_cache_file.is_file():
        clean_preds = {k: np.asarray(v, dtype=np.int64) for k, v in json.loads(clean_cache_file.read_text()).items()}
    else:
        clean_preds = {}
        for eval_label, base_name, defense in eval_specs:
            base = load_imagenet_model(base_name, device)
            wrapped = wrap_defense(base, defense)
            p = runtime.predict(wrapped, images, 16, device)
            clean_preds[eval_label] = p
            print(f"  [clean] {eval_label}: {(p == labels_np).mean()*100:.2f}%", flush=True)
            del wrapped, base
            torch.cuda.empty_cache()
        clean_cache_file.write_text(json.dumps({k: v.tolist() for k, v in clean_preds.items()}), encoding="utf-8")

    # Generate & evaluate per budget (keeps peak disk low, 100% resumable per job!)
    all_job_preds: dict[tuple[str, int], list[dict]] = defaultdict(list)

    for g in budgets:
        methods = build_imagenet_methods(g, seeds, compact=args.compact)
        pending_jobs = []
        for sp in methods:
            for s in sp["seeds"]:
                tag = f"s{s}" if s is not None else "det"
                job_id = f"{sp['cfg'].name}__{tag}"
                jfile = pred_cache / f"{job_id}.json"
                if jfile.is_file():
                    rec = json.loads(jfile.read_text(encoding="utf-8"))
                    all_job_preds[(sp["label"], g)].append(rec)
                    print(f"  [cached] {job_id} ({rec['attack_seconds']:.1f}s)", flush=True)
                else:
                    pending_jobs.append((sp["label"], sp["cfg"], s, job_id, jfile))

        if not pending_jobs:
            continue

        # 1. Generate all pending jobs for this budget G on source model (store in temp dir)
        tmp_dir = pred_cache / f"_tmp_g{g}"
        tmp_dir.mkdir(exist_ok=True)
        src_model = load_imagenet_model(args.source, device)
        generated_meta = []
        for label, cfg, s, job_id, jfile in pending_jobs:
            print(f"  [gen] {args.source} | {job_id} ...", flush=True)
            base_seed = 42 if s is None else s
            adv, sec = generate_adversarial_batch(src_model, images, labels, cfg, base_seed, args.batch_size, device)
            tmp_pt = tmp_dir / f"{job_id}.pt"
            torch.save(adv, tmp_pt)
            generated_meta.append((label, cfg, s, job_id, jfile, tmp_pt, sec))
            print(f"  [gen done] {job_id} in {sec:.1f}s", flush=True)
            del adv
        del src_model
        torch.cuda.empty_cache()

        # 2. Evaluate all generated tensors on every target (1 target model on GPU at a time)
        eval_buffer = {job_id: {} for _, _, _, job_id, _, _, _ in generated_meta}
        for eval_label, base_name, defense in eval_specs:
            base = load_imagenet_model(base_name, device)
            wrapped = wrap_defense(base, defense)
            for _, _, _, job_id, _, tmp_pt, _ in generated_meta:
                adv = torch.load(tmp_pt, map_location="cpu", weights_only=True)
                p = runtime.predict(wrapped, adv, 16, device)
                eval_buffer[job_id][eval_label] = p.tolist()
                del adv
            del wrapped, base
            torch.cuda.empty_cache()

        # 3. Persist lightweight prediction JSONs and remove temporary .pt files
        for label, cfg, s, job_id, jfile, tmp_pt, sec in generated_meta:
            rec = {
                "source": args.source,
                "label": label,
                "method_name": cfg.name,
                "budget": g,
                "seed": s,
                "attack_seconds": sec,
                "predictions": eval_buffer[job_id],
            }
            jfile.write_text(json.dumps(rec), encoding="utf-8")
            all_job_preds[(label, g)].append(rec)
            tmp_pt.unlink(missing_ok=True)
        try:
            tmp_dir.rmdir()
        except OSError:
            pass

    # Aggregate results & paired Bootstrap 95% CI
    summary_rows = []
    comp_rows = []
    clean_tgts = [m for m in model_names if m != args.source]
    cnn_tgts = [m for m in clean_tgts if m in {"resnet50", "vgg16_bn", "densenet121", "convnext_tiny"}]
    vit_tgts = [m for m in clean_tgts if m in {"vit_b_16", "swin_t"}]
    def_tgts = [e for e, _, d in eval_specs if d != "none"]

    method_order = [
        "MI-fixed", "MI-scaled", "DI-M1-fixed", "SIM-M2-fixed",
        "BSR-M2-scaled", "BSR-M2-fixed", "AdaBudget-SIM", "AdaBudget-BSR",
        "AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid",
    ]

    for g in budgets:
        preds_by_method = {}
        for mlabel in method_order:
            recs = all_job_preds.get((mlabel, g), [])
            if not recs:
                continue
            preds_by_method[mlabel] = {
                el: np.stack([np.asarray(r["predictions"][el], dtype=np.int64) for r in recs], axis=0)
                for el, _, _ in eval_specs
            }
            mean_sec = float(np.mean([r["attack_seconds"] for r in recs]))
            src_asr = summarise_predictions(labels_np, clean_preds[args.source], preds_by_method[mlabel][args.source])["asr"]
            per_tgt_asr = {
                el: summarise_predictions(labels_np, clean_preds[el], preds_by_method[mlabel][el])["asr"]
                for el, _, _ in eval_specs if el != args.source
            }
            row = {
                "source_model": args.source,
                "gradient_budget": g,
                "method": mlabel,
                "seed_count": len(recs),
                "source_asr": src_asr,
                "bb_all_mean": float(np.mean([per_tgt_asr[t] for t in clean_tgts])),
                "bb_cnn_mean": float(np.mean([per_tgt_asr[t] for t in cnn_tgts])) if cnn_tgts else 0.0,
                "bb_vit_mean": float(np.mean([per_tgt_asr[t] for t in vit_tgts])) if vit_tgts else 0.0,
                "defense_mean": float(np.mean([per_tgt_asr[t] for t in def_tgts])),
                "mean_attack_seconds": mean_sec,
            }
            for el, val in per_tgt_asr.items():
                row[f"asr_{el}"] = val
            summary_rows.append(row)

        # Paired Bootstrap: AdaBudget-V2 (M1M2 & Hybrid) + v1 vs MI-fixed, BSR-M2-scaled, BSR-M2-fixed
        for ma in ("AdaBudget-V2-M1M2", "AdaBudget-V2-Hybrid", "AdaBudget-BSR"):
            for mb in ("MI-fixed", "BSR-M2-scaled", "BSR-M2-fixed"):
                if ma in preds_by_method and mb in preds_by_method:
                    for el in [*clean_tgts, *def_tgts]:
                        res = paired_bootstrap(
                            labels_np, clean_preds[el],
                            preds_by_method[ma][el], preds_by_method[mb][el],
                            seed=20261213, n_bootstrap=10000,
                        )
                        ci_lo, ci_hi = res["ci95"]
                        comp_rows.append({
                            "source_model": args.source,
                            "target_eval": el,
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

    csv_path = out_dir / "imagenet_summary.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    if comp_rows:
        with (out_dir / "imagenet_comparisons.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
            w.writeheader()
            w.writerows(comp_rows)

    # Markdown report
    md = [
        f"# ImageNet-1K（224×224, N={args.num_images}, ε=16/255）主实验报告：代理 `{args.source}`",
        "",
        f"无防御黑盒目标：`{', '.join(clean_tgts)}`",
        f"输入净化防御目标：`{', '.join(def_tgts)}`",
        "",
        "| G | 方法 | 白盒 ASR | **全黑盒均分** | CNN 均分 | **ViT/Swin 均分** | **防御均分** | " + " | ".join(clean_tgts) + " | 耗时(s) |",
        "|---:|---|---:|---:|---:|---:|---:|" + "|".join(["---:"] * len(clean_tgts)) + "|---:|",
    ]
    for g in budgets:
        grp = [r for r in summary_rows if r["gradient_budget"] == g]
        best_all = max(r["bb_all_mean"] for r in grp)
        for r in grp:
            all_s = f"**{r['bb_all_mean']*100:.2f}%**" if abs(r["bb_all_mean"] - best_all) < 1e-9 else f"{r['bb_all_mean']*100:.2f}%"
            per_t = " | ".join(f"{r[f'asr_{t}']*100:.2f}%" for t in clean_tgts)
            md.append(
                f"| {g} | {r['method']} | {r['source_asr']*100:.2f}% | {all_s} "
                f"| {r['bb_cnn_mean']*100:.2f}% | {r['bb_vit_mean']*100:.2f}% | {r['defense_mean']*100:.2f}% "
                f"| {per_t} | {r['mean_attack_seconds']:.1f} |"
            )

    md.append("")
    md.append("## 配对 Bootstrap 95% CI 显著性检验（AdaBudget-BSR vs 核心基线）")
    md.append("")
    md.append("| G | 目标 | 对比 | Δ (pp) | 95% CI (pp) | 显著 |")
    md.append("|---:|---|---|---:|---:|:---:|")
    for r in comp_rows:
        sig = "✅" if r["ci_excludes_zero"] else "—"
        md.append(
            f"| {r['gradient_budget']} | `{r['target_eval']}` | {r['method_a']} vs {r['method_b']} "
            f"| **{r['diff_a_minus_b']*100:+.2f}** | [{r['ci95_lower']*100:+.2f}, {r['ci95_upper']*100:+.2f}] | {sig} |"
        )

    md_path = out_dir / "imagenet_report.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[done] ImageNet experiment complete! Wrote {md_path} and {csv_path}")


if __name__ == "__main__":
    main()
