#!/usr/bin/env python3
"""TransferBudget-Lab: Offline Interactive Evaluation, Live Attack Sandbox & Mechanism Diagnosis Platform.

Zero external web dependencies (Python stdlib http.server + PyTorch backend).
Runs 100% offline inside WSL2 .venv (or read-only dashboard mode anywhere):

    python app/server.py --port 8080

Then open http://127.0.0.1:8080 in your browser.
"""
from __future__ import annotations

import argparse
import base64
from collections import OrderedDict
import csv
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import pickle
import re
import subprocess
import sys
import threading
import time
import traceback
from urllib.parse import parse_qs, urlparse
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
EXPERIMENT_ROOT = PROJECT_ROOT / "experiment"
AGGREGATE_REPORTS_ROOT = EXPERIMENT_ROOT / "aggregate-reports"
PAPER_ROOT = PROJECT_ROOT / "paper"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Optional PyTorch / PIL stack (present in WSL2 .venv; graceful fallback if absent)
HAS_TORCH = False
HAS_PIL = False
try:
    from PIL import Image
    HAS_PIL = True
except Exception:
    Image = None

try:
    import numpy as np
    import torch
    import torch.nn.functional as F
    import torchvision.models as tv_models
    from transfer_budget_lab.attacks import AttackConfig, run_attack
    from transfer_budget_lab.defenses import wrap_defense
    from transfer_budget_lab.extra_assets import available_cifar_models, load_any_cifar_model
    HAS_TORCH = True
except Exception as _torch_err:
    np = None
    torch = None
    F = None
    tv_models = None
    _TORCH_IMPORT_ERROR = str(_torch_err)
else:
    _TORCH_IMPORT_ERROR = ""


CIFAR10_CLASSES = [
    "airplane", "automobile", "bird", "cat", "deer",
    "dog", "frog", "horse", "ship", "truck",
]

IMAGENETTE_CLASSES = {
    "n01440764": (0, "tench (丁鲷)"),
    "n02102040": (217, "English springer (史宾格犬)"),
    "n02979186": (482, "cassette player (卡带机)"),
    "n03000684": (491, "chain saw (电锯)"),
    "n03028079": (497, "church (教堂)"),
    "n03394916": (566, "French horn (圆号)"),
    "n03417042": (569, "garbage truck (垃圾车)"),
    "n03425413": (571, "gas pump (加油机)"),
    "n03445777": (574, "golf ball (高尔夫球)"),
    "n03888257": (701, "parachute (降落伞)"),
}

IMAGENET_MODEL_SPECS = {
    "resnet50":      ("resnet50",      "resnet50-11ad3fa6.pth",      "CNN"),
    "vgg16_bn":      ("vgg16_bn",      "vgg16_bn-6c64b313.pth",      "CNN"),
    "densenet121":   ("densenet121",   "densenet121-a639ec97.pth",   "CNN"),
    "convnext_tiny": ("convnext_tiny", "convnext_tiny-983f1562.pth", "Modern CNN"),
    "vit_b_16":      ("vit_b_16",      "vit_b_16-c867db91.pth",      "ViT"),
    "swin_t":        ("swin_t",        "swin_t-704ceda3.pth",        "Swin ViT"),
}

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def _get_imagenet_categories() -> list[str]:
    if HAS_TORCH:
        try:
            cats = list(tv_models.ResNet50_Weights.IMAGENET1K_V2.meta["categories"])
            if len(cats) == 1000:
                return cats
        except Exception:
            pass
    cats = [f"ILSVRC #{i}" for i in range(1000)]
    for _, (idx, name) in IMAGENETTE_CLASSES.items():
        cats[idx] = name
    return cats


IMAGENET_CATEGORIES = _get_imagenet_categories()


def _label_name(dataset: str, class_id: int) -> str:
    if dataset == "cifar10":
        return CIFAR10_CLASSES[class_id] if 0 <= class_id < len(CIFAR10_CLASSES) else f"class_{class_id}"
    if 0 <= class_id < len(IMAGENET_CATEGORIES):
        return IMAGENET_CATEGORIES[class_id]
    return f"ILSVRC #{class_id}"


# ---------------------------------------------------------------------------
# Thread-safe VRAM-conscious Model & Sample Manager
# ---------------------------------------------------------------------------
class _ImageNetPixelModel(torch.nn.Module if HAS_TORCH else object):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.register_buffer("mean", torch.tensor(IMAGENET_MEAN).reshape(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(IMAGENET_STD).reshape(1, 3, 1, 1))

    def forward(self, pixels):
        return self.base((pixels - self.mean) / self.std)


class EngineState:
    def __init__(self):
        self.lock = threading.Lock()
        self.cpu_models: OrderedDict[str, object] = OrderedDict()
        self.max_cached_models = 10
        self.device = None
        if HAS_TORCH:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.cifar_samples: list[dict] | None = None
        self.imagenet_samples: list[dict] | None = None
        self.jobs: dict[str, dict] = {}
        self.jobs_lock = threading.Lock()

    def available_imagenet_models(self) -> list[str]:
        w_dir = ROOT / "cache" / "imagenet" / "weights"
        return [name for name, (_, fname, _) in IMAGENET_MODEL_SPECS.items() if (w_dir / fname).is_file()]

    def available_cifar_models_list(self) -> list[str]:
        if HAS_TORCH:
            try:
                return available_cifar_models(ROOT)
            except Exception:
                pass
        # Fallback scan without torch
        w_dir = ROOT / "cache" / "v1" / "weights"
        if not w_dir.is_dir():
            return []
        found = []
        for name in (
            "cifar10_resnet20", "cifar10_mobilenetv2_x1_0", "cifar10_vgg11_bn",
            "cifar10_resnet56", "cifar10_vgg16_bn", "cifar10_shufflenetv2_x1_0", "cifar10_repvgg_a0",
        ):
            if any(p.name.startswith(name) for p in w_dir.iterdir()):
                found.append(name)
        return found

    def get_model_cpu(self, dataset: str, name: str):
        key = f"{dataset}:{name}"
        if key in self.cpu_models:
            self.cpu_models.move_to_end(key)
            return self.cpu_models[key]
        if dataset == "cifar10":
            model = load_any_cifar_model(name, ROOT, device="cpu")
        elif dataset == "imagenet":
            ctor_name, weight_file, _ = IMAGENET_MODEL_SPECS[name]
            w_path = ROOT / "cache" / "imagenet" / "weights" / weight_file
            base = getattr(tv_models, ctor_name)(weights=None)
            state = torch.load(w_path, map_location="cpu", weights_only=True)
            if name == "densenet121" and any("norm.1" in k or "conv.1" in k for k in state.keys()):
                pat = re.compile(r"^(.*denselayer\d+\.(?:norm|relu|conv))\.((?:[12])\.(?:weight|bias|running_mean|running_var))$")
                state = {(m.group(1) + m.group(2) if (m := pat.match(k)) else k): v for k, v in state.items()}
            base.load_state_dict(state, strict=True)
            model = _ImageNetPixelModel(base).eval()
            model.requires_grad_(False)
        else:
            raise ValueError(f"Unsupported dataset: {dataset}")
        self.cpu_models[key] = model
        while len(self.cpu_models) > self.max_cached_models:
            self.cpu_models.popitem(last=False)
        return model

    def load_cifar_samples(self) -> list[dict]:
        if self.cifar_samples is not None:
            return self.cifar_samples
        batch_path = ROOT / "data" / "cifar-10-batches-py" / "test_batch"
        samples = []
        if batch_path.is_file() and HAS_PIL:
            with batch_path.open("rb") as f:
                data = pickle.load(f, encoding="bytes")
            imgs = data[b"data"].reshape(-1, 3, 32, 32).transpose(0, 2, 3, 1)
            labels = data[b"labels"]
            picked_per_cls = set()
            for idx, lbl in enumerate(labels):
                if lbl not in picked_per_cls:
                    picked_per_cls.add(lbl)
                    pil_img = Image.fromarray(imgs[idx], mode="RGB")
                    samples.append({
                        "id": f"cifar_{idx}",
                        "dataset": "cifar10",
                        "index": int(idx),
                        "label": int(lbl),
                        "label_name": CIFAR10_CLASSES[lbl],
                        "preview": _pil_to_b64(pil_img.resize((128, 128), Image.NEAREST)),
                        "raw_rgb": imgs[idx],
                    })
                if len(picked_per_cls) == 10:
                    break
            samples.sort(key=lambda s: s["label"])
        self.cifar_samples = samples
        return samples

    def load_imagenet_samples(self) -> list[dict]:
        if self.imagenet_samples is not None:
            return self.imagenet_samples
        val_dir = ROOT / "data" / "imagenette2-320" / "val"
        samples = []
        if val_dir.is_dir() and HAS_PIL:
            for synset, (ilsvrc_id, cn_name) in sorted(IMAGENETTE_CLASSES.items()):
                cls_dir = val_dir / synset
                if not cls_dir.is_dir():
                    continue
                files = sorted(p for p in cls_dir.iterdir() if p.suffix.lower() in {".jpeg", ".jpg", ".png"})
                if not files:
                    continue
                # Pick a clean representative image (3rd file if available for nice visuals)
                picked = files[min(2, len(files) - 1)]
                pil_img = _center_crop_224(Image.open(picked).convert("RGB"))
                samples.append({
                    "id": f"imgnet_{synset}",
                    "dataset": "imagenet",
                    "rel_path": picked.relative_to(val_dir).as_posix(),
                    "label": int(ilsvrc_id),
                    "label_name": cn_name,
                    "preview": _pil_to_b64(pil_img.resize((128, 128), Image.BILINEAR)),
                    "file_path": str(picked),
                })
        self.imagenet_samples = samples
        return samples


ENGINE = EngineState()


def _center_crop_224(img):
    w, h = img.size
    if w < h:
        nw, nh = 256, int(round(h * 256.0 / w))
    else:
        nh, nw = 256, int(round(w * 256.0 / h))
    img = img.resize((nw, nh), Image.BILINEAR)
    left = (nw - 224) // 2
    top = (nh - 224) // 2
    return img.crop((left, top, left + 224, top + 224))


def _pil_to_b64(img) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _tensor_to_b64(t, upscale: int | None = None) -> str:
    arr = (t.detach().clamp(0.0, 1.0).cpu().numpy()[0].transpose(1, 2, 0) * 255.0).round().astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    if upscale and img.size[0] < upscale:
        img = img.resize((upscale, upscale), Image.NEAREST)
    return _pil_to_b64(img)


def _heat_colormap(norm_2d: "np.ndarray") -> "np.ndarray":
    """Pure-NumPy Inferno/Hot-like scientific heatmap (zero matplotlib dependency)."""
    v = np.clip(norm_2d, 0.0, 1.0)
    r = np.clip(np.where(v < 0.35, v / 0.35 * 0.65, np.where(v < 0.7, 0.65 + (v - 0.35) / 0.35 * 0.35, 1.0)), 0.0, 1.0)
    g = np.clip(np.where(v < 0.35, 0.06 * v / 0.35, np.where(v < 0.75, 0.06 + (v - 0.35) / 0.4 * 0.72, 0.78 + (v - 0.75) / 0.25 * 0.22)), 0.0, 1.0)
    b = np.clip(np.where(v < 0.25, 0.12 + v / 0.25 * 0.48, np.where(v < 0.6, 0.60 * (1.0 - (v - 0.25) / 0.35), (v - 0.6) / 0.4 * 0.35)), 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1)
    return (rgb * 255.0).round().astype(np.uint8)


def _perturbation_heatmap_b64(x, adv, eps: float, upscale: int = 224) -> str:
    delta = (adv - x).detach().cpu().numpy()[0]  # CHW
    mag = np.max(np.abs(delta), axis=0) / max(eps, 1e-6)  # HW in [0, 1]
    rgb = _heat_colormap(mag)
    img = Image.fromarray(rgb, mode="RGB")
    if img.size[0] < upscale:
        img = img.resize((upscale, upscale), Image.NEAREST)
    return _pil_to_b64(img)


def _saliency_overlay_b64(x, grad_tensor, upscale: int = 224) -> str:
    base = x.detach().clamp(0.0, 1.0).cpu().numpy()[0].transpose(1, 2, 0)
    g = grad_tensor.detach().abs().cpu().numpy()[0].max(axis=0)
    p99 = float(np.percentile(g, 99.0)) if g.size else 1.0
    g_norm = np.clip(g / max(p99, 1e-8), 0.0, 1.0)
    heat = _heat_colormap(g_norm).astype(np.float32) / 255.0
    blend = np.clip(0.45 * base + 0.55 * heat, 0.0, 1.0)
    img = Image.fromarray((blend * 255.0).round().astype(np.uint8), mode="RGB")
    if img.size[0] < upscale:
        img = img.resize((upscale, upscale), Image.NEAREST)
    return _pil_to_b64(img)


def _build_attack_config(method: str, budget: int, eps: float, blocks: int) -> AttackConfig:
    if method == "mi_fixed":
        return AttackConfig("mi_fixed", "mi", steps=budget, views=1, epsilon=eps, alpha=eps / 10.0)
    if method == "mi_scaled":
        return AttackConfig("mi_scaled", "mi", steps=budget, views=1, epsilon=eps, alpha=eps / float(budget))
    if method == "di_m1":
        return AttackConfig("di_m1", "bsr", steps=budget, views=1, epsilon=eps, alpha=eps / 10.0, transform_kind="di")
    if method == "sim_m2":
        return AttackConfig("sim_m2", "bsr", steps=max(1, budget // 2), views=2, epsilon=eps, alpha=eps / 10.0, transform_kind="sim")
    if method == "sia_m2":
        return AttackConfig("sia_m2", "bsr", steps=max(1, budget // 2), views=2, epsilon=eps, alpha=eps / 10.0, blocks=max(2, blocks), transform_kind="sia")
    if method == "bsr_scaled":
        steps = max(1, budget // 2)
        return AttackConfig("bsr_scaled", "bsr", steps=steps, views=2, epsilon=eps, alpha=eps / float(steps), blocks=blocks)
    if method == "bsr_fixed":
        steps = max(1, budget // 2)
        return AttackConfig("bsr_fixed", "bsr", steps=steps, views=2, epsilon=eps, alpha=eps / 10.0, blocks=blocks)
    if method == "adabudget_v1":
        steps = max(1, budget // 2)
        return AttackConfig("adabudget_v1", "adabudget_sample", steps=steps, views=2, epsilon=eps, alpha=eps / 10.0, blocks=blocks)
    if method == "adabudget_v2_m1m2":
        steps = max(1, budget // 2)
        return AttackConfig(
            "adabudget_v2_m1m2", "adabudget_sample", steps=steps, views=2, epsilon=eps, alpha=eps / 10.0,
            blocks=blocks, step_schedule="norm_cosine", path_mult=2.0, branch_a_mode="view1",
        )
    if method == "adabudget_v2_hybrid":
        steps = max(1, budget // 2)
        return AttackConfig(
            "adabudget_v2_hybrid", "adabudget_sample", steps=steps, views=2, epsilon=eps, alpha=eps / 10.0,
            blocks=blocks, step_schedule="norm_cosine", path_mult=2.0, branch_a_mode="clean",
            switch_momentum_damp=0.25,
        )
    raise ValueError(f"Unknown attack method: {method}")


def _run_single_live_attack(
    dataset: str,
    x_cpu,
    y_true: int | None,
    source_model_name: str,
    target_names: list[str],
    defenses: list[str],
    method: str,
    budget: int,
    eps: float,
    seed: int,
) -> dict:
    device = ENGINE.device
    blocks = 3 if dataset == "imagenet" else 2
    upscale = 224

    with ENGINE.lock:
        src_cpu = ENGINE.get_model_cpu(dataset, source_model_name)
        src_model = src_cpu.to(device).eval()
        x = x_cpu.to(device)

        # Determine true label (or surrogate clean prediction for custom uploads without label)
        with torch.no_grad():
            clean_logits = src_model(x)
            clean_probs = F.softmax(clean_logits, dim=1)[0]
            clean_top1 = int(clean_probs.argmax().item())
        effective_y = clean_top1 if y_true is None else int(y_true)
        y_t = torch.tensor([effective_y], dtype=torch.int64, device=device)

        # Compute clean input-gradient saliency map on surrogate
        x_sal = x.detach().clone().requires_grad_(True)
        sal_loss = F.cross_entropy(src_model(x_sal), y_t)
        sal_grad, = torch.autograd.grad(sal_loss, x_sal)
        saliency_b64 = _saliency_overlay_b64(x, sal_grad, upscale=upscale)

        # Run actual equal-budget attack
        cfg = _build_attack_config(method, budget, eps, blocks)
        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        adv, metrics = run_attack(src_model, x, y_t, cfg, seed=seed)
        if device.type == "cuda":
            torch.cuda.synchronize()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        # Move source back to CPU for VRAM cleanliness on 1660 Ti
        if dataset == "imagenet" and device.type == "cuda":
            src_model.to("cpu")
            torch.cuda.empty_cache()

        # Perturbation geometry diagnostics
        delta = (adv - x).detach().cpu()
        abs_d = delta.abs()
        linf = float(abs_d.max().item())
        l2 = float(delta.flatten().norm(p=2).item())
        sat_rate = float((abs_d >= 0.95 * eps - 1e-6).float().mean().item())
        mean_ratio = float((abs_d.mean().item()) / max(eps, 1e-8))

        # Evaluate across surrogate + all target models + input defenses
        eval_list = []
        all_models = [source_model_name] + [t for t in target_names if t != source_model_name]
        for mname in all_models:
            m_cpu = ENGINE.get_model_cpu(dataset, mname)
            m_dev = m_cpu.to(device).eval()
            for def_name in ["none"] + list(defenses):
                # Only apply defenses to non-source targets (or first 2 targets for speed)
                if def_name != "none" and mname == source_model_name:
                    continue
                wrapped = wrap_defense(m_dev, def_name)
                with torch.no_grad():
                    p_clean = F.softmax(wrapped(x), dim=1)[0]
                    p_adv = F.softmax(wrapped(adv), dim=1)[0]
                c_id = int(p_clean.argmax().item())
                a_id = int(p_adv.argmax().item())
                eval_list.append({
                    "model": mname,
                    "arch": IMAGENET_MODEL_SPECS[mname][2] if dataset == "imagenet" else "CIFAR CNN",
                    "defense": def_name,
                    "is_source": (mname == source_model_name and def_name == "none"),
                    "clean_id": c_id,
                    "clean_label": _label_name(dataset, c_id),
                    "clean_conf": round(float(p_clean[c_id].item()) * 100.0, 1),
                    "adv_id": a_id,
                    "adv_label": _label_name(dataset, a_id),
                    "adv_conf": round(float(p_adv[a_id].item()) * 100.0, 1),
                    "clean_correct": (c_id == effective_y),
                    "fooled": (a_id != effective_y),
                })
            if dataset == "imagenet" and device.type == "cuda":
                m_dev.to("cpu")
                torch.cuda.empty_cache()

        orig_b64 = _tensor_to_b64(x, upscale=upscale)
        adv_b64 = _tensor_to_b64(adv, upscale=upscale)
        pert_b64 = _perturbation_heatmap_b64(x, adv, eps, upscale=upscale)

    bb_clean = [e for e in eval_list if not e["is_source"] and e["defense"] == "none"]
    bb_def = [e for e in eval_list if e["defense"] != "none"]
    return {
        "method": method,
        "dataset": dataset,
        "source_model": source_model_name,
        "true_label_id": effective_y,
        "true_label": _label_name(dataset, effective_y),
        "images": {
            "original": orig_b64,
            "adversarial": adv_b64,
            "perturbation": pert_b64,
            "saliency": saliency_b64,
        },
        "audit": {
            "gradient_evaluations": int(metrics["gradient_evaluations_per_image"]),
            "requested_budget": int(budget),
            "budget_exact": int(metrics["gradient_evaluations_per_image"]) == int(budget),
            "latency_ms": round(elapsed_ms, 1),
            "linf_255": round(linf * 255.0, 2),
            "eps_255": round(eps * 255.0, 2),
            "l2_norm": round(l2, 3),
            "boundary_sat_pct": round(sat_rate * 100.0, 1),
            "mean_delta_ratio_pct": round(mean_ratio * 100.0, 1),
            "diversify_fraction": metrics.get("final_diversify_fraction"),
            "bb_fooled_count": sum(1 for e in bb_clean if e["fooled"]),
            "bb_total_count": len(bb_clean),
            "def_fooled_count": sum(1 for e in bb_def if e["fooled"]),
            "def_total_count": len(bb_def),
        },
        "predictions": eval_list,
    }


# ---------------------------------------------------------------------------
# Data Loaders for Benchmark / Diagnosis / Advisor / Assets
# ---------------------------------------------------------------------------
def _read_csv_if_exists(rel_path: str) -> list[dict]:
    p = AGGREGATE_REPORTS_ROOT / rel_path
    if not p.is_file():
        return []
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load_benchmarks_payload() -> dict:
    tables = {}
    t_dir = PAPER_ROOT / "tables"
    if t_dir.is_dir():
        for p in sorted(t_dir.glob("*.tex")):
            tables[p.stem] = p.read_text(encoding="utf-8")
    figs = []
    f_dir = PAPER_ROOT / "figures"
    if f_dir.is_dir():
        figs = [p.name for p in sorted(f_dir.glob("*.png"))]
    return {
        "imagenet_resnet50": _read_csv_if_exists("imagenet_resnet50_n1000/imagenet_summary.csv"),
        "imagenet_vgg16_bn": _read_csv_if_exists("imagenet_vgg16_bn_n1000/imagenet_summary.csv"),
        "cifar_matrix": _read_csv_if_exists("exp3_cifar_matrix/exp3_summary.csv"),
        "ablations": _read_csv_if_exists("exp4_ablations/exp4_ablations.csv"),
        "heldout_ci": _read_csv_if_exists("exp5_heldout/exp5_comparisons.csv"),
        "ensemble_3d": _read_csv_if_exists("exp6_ensemble_3d/exp6_summary.csv"),
        "latex_tables": tables,
        "paper_figures": figs,
    }


def _load_diagnosis_payload() -> dict:
    return {
        "diagnosis": _read_csv_if_exists("mechanism_diagnosis_v1/diagnosis_summary.csv"),
        "dynamics": _read_csv_if_exists("exp2_dynamics/dynamics.csv"),
    }


def _compute_advisor(req: dict) -> dict:
    dataset = req.get("dataset", "imagenet")
    surrogate = req.get("surrogate", "resnet50")
    target_profile = req.get("target_profile", "mixed")  # cnn | vit | mixed | defended
    budget = int(req.get("budget", 40))
    eps_255 = float(req.get("epsilon_255", 16 if dataset == "imagenet" else 8))
    ensemble_k = int(req.get("ensemble_k", 1))

    rationale = []
    warnings = []

    if ensemble_k > 1 and budget <= 40:
        warnings.append(
            f"在 G={budget} 的紧预算下，使用 K={ensemble_k} 集成会将更新步数 T 削减 {ensemble_k} 倍。"
            "Exp 6 实证表明单代理 K=1 AdaBudget (87.27%–93.39%) 显著优于等预算 K=2 集成 (82.91%–87.30%)，建议优先 K=1。"
        )

    if dataset == "imagenet":
        if surrogate == "vgg16_bn" and target_profile == "vit" and budget >= 40:
            rec_method = "adabudget_v2_hybrid"
            rec_name = "AdaBudget-V2-Hybrid (Λ=2.0, Norm-Cosine)"
            rationale.append("VGG-16-BN 在 ImageNet 上白盒优化极易饱和（G=20 即达 99.6%），V2-Hybrid 在 G=80 达到 68.84%（与 BSR-scaled 69.17% 持平但快 151 秒，且在 Swin-T 与 ConvNeXt 上取得第一）。")
        else:
            rec_method = "adabudget_v2_m1m2"
            rec_name = "AdaBudget-V2-M1M2 (View1→View2 + Norm-Cosine Λ=2.0)"
            rationale.append("ImageNet ResNet-50 全预算霸榜冠军：G=20 (67.62%, #1)、G=40 (73.03%, #1)、G=80 (76.67%, #1)，且生成速度比静态 BSR 快 5%–14%。")
            if target_profile in {"vit", "mixed"}:
                rationale.append("路径归一化余弦步长 (Λ=2.0) 有效化解 CNN vs ViT 分裂：在 G=80 上兼得 90.98% CNN 与 55.21% ViT/Swin（比固定大步长 BSR-fixed 高 +5.60 pp ViT / +6.82 pp Swin）。")
            if target_profile == "defended":
                rationale.append("在 JPEG-75 与 BitDepth-4bit 净化防御下以 68.44% / 72.77% / 75.53% 全面排名第一。")
    else:
        if surrogate == "cifar10_mobilenetv2_x1_0":
            rec_method = "adabudget_v2_m1m2"
            rec_name = "AdaBudget-V2-M1M2 (View1→View2 + Norm-Cosine Λ=2.0)"
            rationale.append("MobileNetV2 轻量架构易被纯干净梯度过拟合，V2-M1M2 在 Branch A 即引入单视图变换，在 G=20 (73.89%, #1) 与 G=80 (82.02%, #1) 取得全组最高迁移与防御穿透率。")
        elif eps_255 <= 4.5 or budget <= 20:
            rec_method = "adabudget_v2_hybrid"
            rec_name = "AdaBudget-V2-Hybrid (Clean→M2 + Damped Momentum)"
            rationale.append("紧预算 (G≤20) 或小扰动 (ε=4/255) 下，分支 A 迅速攻破代理白盒，避免静态 BSR 白盒优化不足导致的 15–28 pp 塌陷。")
        else:
            rec_method = "adabudget_v1"
            rec_name = "AdaBudget-BSR (Sample-Adaptive Dual-Branch, b=2, κ=0)"
            rationale.append("ResNet20/VGG11-BN 代理在独立未观察 1,000 图确认集上实现 36/36 统计显著战胜 BSR-scaled（最高 +28.54 pp），G=80 达到 88.82% / 93.06% 全组第一。")

    if budget <= 20:
        rationale.append("微轮粒度必须设为 b=2（Exp 4C 证明 b=4 会使更新步数减半，G=20 损失 4.5–11.3 pp）。")

    steps = max(1, budget // 2)
    cli_cmd = (
        f"python scripts/run_exp7_8_imagenet.py --source {surrogate} --num-images 1000 --budgets {budget}"
        if dataset == "imagenet"
        else f"python -m transfer_budget_lab.run --config configs/exp1_{'resnet20' if 'resnet' in surrogate else 'vgg11'}.json"
    )
    return {
        "recommended_method": rec_method,
        "recommended_name": rec_name,
        "parameters": {
            "budget_G": budget,
            "micro_round_b": 2,
            "rounds_R": steps,
            "epsilon": f"{eps_255:g}/255",
            "path_multiplier_Lambda": 2.0 if "v2" in rec_method else round(steps / 10.0, 2),
            "margin_kappa": 0.0,
            "recommended_K": 1 if budget <= 40 else ensemble_k,
        },
        "rationale": rationale,
        "warnings": warnings,
        "cli_command": cli_cmd,
    }


def _load_assets_payload() -> dict:
    cifar_items = []
    manifest_extra = {}
    extra_manifest_path = ROOT / "cache" / "v1" / "extra-assets-manifest.json"
    if extra_manifest_path.is_file():
        manifest_extra = json.loads(extra_manifest_path.read_text(encoding="utf-8")).get("prepared", {})

    core_specs = {
        "cifar10_resnet20": ("cache/v1/weights/cifar10_resnet20-4118986f.pt", "4118986f0df7..."),
        "cifar10_mobilenetv2_x1_0": ("cache/v1/weights/cifar10_mobilenetv2_x1_0-fe6a5b48.pt", "fe6a5b4808c9..."),
        "cifar10_vgg11_bn": ("cache/v1/weights/cifar10_vgg11_bn-eaeebf42.pt", "eaeebf42370c..."),
    }
    for name, (rel, sha_p) in core_specs.items():
        p = ROOT / rel
        cifar_items.append({
            "name": name, "tier": "Core Pinned", "ready": p.is_file(),
            "size_mb": round(p.stat().st_size / 1e6, 2) if p.is_file() else 0.0,
            "sha256_prefix": sha_p,
        })
    for name, info in manifest_extra.items():
        p = ROOT / info.get("weight_file", "")
        cifar_items.append({
            "name": name, "tier": "Extended Matrix", "ready": p.is_file(),
            "size_mb": round(p.stat().st_size / 1e6, 2) if p.is_file() else 0.0,
            "sha256_prefix": (info.get("weight_sha256", "")[:12] + "..."),
        })

    imagenet_items = []
    for name, (_, fname, arch) in IMAGENET_MODEL_SPECS.items():
        p = ROOT / "cache" / "imagenet" / "weights" / fname
        imagenet_items.append({
            "name": name, "arch": arch, "ready": p.is_file(),
            "size_mb": round(p.stat().st_size / 1e6, 1) if p.is_file() else 0.0,
            "file": fname,
        })

    configs = sorted(p.name for p in (ROOT / "configs").glob("*.json")) if (ROOT / "configs").is_dir() else []
    reports = sorted(p.name for p in AGGREGATE_REPORTS_ROOT.iterdir() if p.is_dir()) if AGGREGATE_REPORTS_ROOT.is_dir() else []
    return {
        "cifar_models": cifar_items,
        "imagenet_models": imagenet_items,
        "configs": configs,
        "reports": reports,
        "datasets": {
            "cifar10_ready": (ROOT / "data" / "cifar-10-batches-py" / "test_batch").is_file(),
            "imagenette_ready": (ROOT / "data" / "imagenette2-320" / "val").is_dir(),
        },
    }


def _launch_plan_or_run(config_name: str, plan_only: bool) -> dict:
    # Strict path sanitization: only files directly inside ROOT/configs/
    if "/" in config_name or "\\" in config_name or ".." in config_name or not config_name.endswith(".json"):
        raise ValueError("Invalid config filename.")
    cfg_path = (ROOT / "configs" / config_name).resolve()
    if cfg_path.parent != (ROOT / "configs").resolve() or not cfg_path.is_file():
        raise FileNotFoundError(f"Config not found: {config_name}")

    cmd = [sys.executable, "-m", "transfer_budget_lab.run", "--config", str(cfg_path)]
    if plan_only:
        cmd.append("--plan")
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "command": " ".join(cmd)}

    job_id = uuid.uuid4().hex[:10]
    job = {"id": job_id, "config": config_name, "status": "running", "command": " ".join(cmd), "output": "", "started_at": time.time()}
    with ENGINE.jobs_lock:
        ENGINE.jobs[job_id] = job

    def _worker():
        try:
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            lines = []
            assert proc.stdout is not None
            for line in proc.stdout:
                lines.append(line)
                with ENGINE.jobs_lock:
                    ENGINE.jobs[job_id]["output"] = "".join(lines[-200:])
            code = proc.wait()
            with ENGINE.jobs_lock:
                ENGINE.jobs[job_id]["status"] = "completed" if code == 0 else f"failed (exit {code})"
        except Exception as exc:
            with ENGINE.jobs_lock:
                ENGINE.jobs[job_id]["status"] = "error"
                ENGINE.jobs[job_id]["output"] += f"\n[ERROR] {exc}"

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id, "status": "running", "command": " ".join(cmd)}


# ---------------------------------------------------------------------------
# HTTP Request Handler
# ---------------------------------------------------------------------------
class PlatformHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[web] {self.address_string()} - {fmt % args}\n")

    def _send_bytes(self, body: bytes, content_type: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 20 * 1024 * 1024:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        try:
            if path in {"/", "/index.html"}:
                html_path = STATIC_DIR / "index.html"
                self._send_bytes(html_path.read_bytes(), "text/html; charset=utf-8")
                return

            if path == "/api/status":
                gpu_name = "CPU Only"
                vram_gb = 0.0
                torch_ver = "N/A"
                if HAS_TORCH:
                    torch_ver = torch.__version__
                    if torch.cuda.is_available():
                        gpu_name = torch.cuda.get_device_name(0)
                        vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2)
                self._send_json({
                    "has_torch": HAS_TORCH,
                    "torch_error": _TORCH_IMPORT_ERROR,
                    "torch_version": torch_ver,
                    "device": str(ENGINE.device) if ENGINE.device else "none",
                    "gpu_name": gpu_name,
                    "vram_gb": vram_gb,
                    "cifar_models": ENGINE.available_cifar_models_list(),
                    "imagenet_models": ENGINE.available_imagenet_models(),
                })
                return

            if path == "/api/samples":
                ds = qs.get("dataset", ["imagenet"])[0]
                raw_list = ENGINE.load_imagenet_samples() if ds == "imagenet" else ENGINE.load_cifar_samples()
                clean = [
                    {"id": s["id"], "dataset": s["dataset"], "label": s["label"], "label_name": s["label_name"], "preview": s["preview"]}
                    for s in raw_list
                ]
                self._send_json({"dataset": ds, "samples": clean})
                return

            if path == "/api/benchmarks":
                self._send_json(_load_benchmarks_payload())
                return

            if path == "/api/diagnosis":
                self._send_json(_load_diagnosis_payload())
                return

            if path == "/api/assets":
                self._send_json(_load_assets_payload())
                return

            if path.startswith("/api/jobs/"):
                job_id = path.split("/")[-1]
                with ENGINE.jobs_lock:
                    job = ENGINE.jobs.get(job_id)
                if not job:
                    self._send_json({"error": "Job not found"}, status=404)
                else:
                    self._send_json(job)
                return

            if path.startswith("/api/paper_figures/"):
                fname = path.split("/")[-1]
                if "/" in fname or "\\" in fname or ".." in fname or not fname.endswith(".png"):
                    self._send_json({"error": "Invalid figure filename"}, status=400)
                    return
                fpath = PAPER_ROOT / "figures" / fname
                if not fpath.is_file():
                    self._send_json({"error": "Figure not yet generated"}, status=404)
                    return
                self._send_bytes(fpath.read_bytes(), "image/png")
                return

            self._send_json({"error": f"Not found: {path}"}, status=HTTPStatus.NOT_FOUND)
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=500)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()

            if path == "/api/advisor":
                self._send_json(_compute_advisor(body))
                return

            if path == "/api/jobs/plan":
                self._send_json(_launch_plan_or_run(body.get("config", ""), plan_only=True))
                return

            if path == "/api/jobs/start":
                self._send_json(_launch_plan_or_run(body.get("config", ""), plan_only=False))
                return

            if path == "/api/attack":
                if not HAS_TORCH or not HAS_PIL:
                    self._send_json({
                        "error": f"实时攻防沙盒需要在 WSL2 .venv (PyTorch + Pillow) 中启动。当前错误: {_TORCH_IMPORT_ERROR}"
                    }, status=503)
                    return
                dataset = body.get("dataset", "imagenet")
                source_model = body.get("source_model", "resnet50" if dataset == "imagenet" else "cifar10_resnet20")
                budget = max(4, min(120, int(body.get("budget", 40))))
                eps_255 = max(1.0, min(32.0, float(body.get("epsilon_255", 16.0 if dataset == "imagenet" else 8.0))))
                eps = eps_255 / 255.0
                seed = int(body.get("seed", 42))
                method = body.get("method", "adabudget_v2_m1m2")
                compare_method = body.get("compare_method", "")
                defenses = body.get("defenses", ["jpeg75", "bitdepth4"])
                all_avail = ENGINE.available_imagenet_models() if dataset == "imagenet" else ENGINE.available_cifar_models_list()
                targets = body.get("target_models") or [m for m in all_avail if m != source_model]

                # Resolve input image tensor [1, 3, H, W] in [0, 1]
                y_true = None
                if body.get("image_base64"):
                    b64 = body["image_base64"]
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    pil_img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
                    if dataset == "imagenet":
                        pil_img = _center_crop_224(pil_img)
                    else:
                        pil_img = pil_img.resize((32, 32), Image.BILINEAR)
                    arr = np.asarray(pil_img, dtype=np.float32) / 255.0
                    x_cpu = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
                else:
                    sample_id = body.get("sample_id", "")
                    pool = ENGINE.load_imagenet_samples() if dataset == "imagenet" else ENGINE.load_cifar_samples()
                    if not pool:
                        self._send_json({"error": f"本地未找到 {dataset} 示例数据集。"}, status=404)
                        return
                    chosen = next((s for s in pool if s["id"] == sample_id), pool[0])
                    y_true = chosen["label"]
                    if dataset == "imagenet":
                        pil_img = _center_crop_224(Image.open(chosen["file_path"]).convert("RGB"))
                        arr = np.asarray(pil_img, dtype=np.float32) / 255.0
                        x_cpu = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
                    else:
                        arr = chosen["raw_rgb"].astype(np.float32) / 255.0
                        x_cpu = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)

                primary = _run_single_live_attack(
                    dataset, x_cpu, y_true, source_model, targets, defenses, method, budget, eps, seed
                )
                secondary = None
                if compare_method and compare_method != "none" and compare_method != method:
                    secondary = _run_single_live_attack(
                        dataset, x_cpu, y_true, source_model, targets, defenses, compare_method, budget, eps, seed
                    )
                self._send_json({"primary": primary, "secondary": secondary})
                return

            self._send_json({"error": f"Unknown endpoint: {path}"}, status=404)
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=500)


class ReuseThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main():
    parser = argparse.ArgumentParser(description="TransferBudget-Lab Offline Web Platform")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8860, help="Bind port (default 8860; auto-increments if busy)")
    args = parser.parse_args()

    server = None
    bound_port = args.port
    for candidate in range(args.port, args.port + 20):
        try:
            server = ReuseThreadingHTTPServer((args.host, candidate), PlatformHandler)
            bound_port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise OSError(f"No free port found in range {args.port}..{args.port + 19}")
    if bound_port != args.port:
        print(f"  [info] Port {args.port} is in use; automatically switched to port {bound_port}.")

    gpu_info = f"{torch.cuda.get_device_name(0)}" if (HAS_TORCH and torch.cuda.is_available()) else ("CPU" if HAS_TORCH else "Read-Only Dashboard Mode (No PyTorch)")
    print("=" * 68)
    print("  TransferBudget-Lab | Equal-Budget Adversarial Evaluation Platform")
    print(f"  URL    : http://{args.host}:{bound_port}")
    print(f"  Backend: {gpu_info}")
    print(f"  Models : {len(ENGINE.available_imagenet_models())} ImageNet-1K + {len(ENGINE.available_cifar_models_list())} CIFAR-10")
    print("  Press Ctrl+C to stop.")
    print("=" * 68, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()
