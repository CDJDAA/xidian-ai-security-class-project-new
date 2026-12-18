"""China-mirror-friendly extended CIFAR-10 model loader & downloader.

Extends the original 3 verified models (ResNet20, MobileNetV2, VGG11-BN) with
additional architectures from the same pinned chenyaofo/pytorch-cifar-models commit:
  - cifar10_resnet56 (source already cached locally)
  - cifar10_vgg16_bn (source already cached locally)
  - cifar10_shufflenetv2_x1_0 (downloads shufflenetv2.py + weights via China mirrors)
  - cifar10_repvgg_a0 (downloads repvgg.py + weights via China mirrors)

Never breaks or modifies the original assets.py hashes/tests.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import urllib.request

import torch
from torch import nn

from transfer_budget_lab.assets import (
    MEAN,
    MODEL_COMMIT,
    MODEL_REPO,
    MODEL_SPECS,
    PREPROCESSING_SHA256,
    PREPROCESSING_URL,
    PixelSpaceModel,
    SOURCE_HASHES as CORE_SOURCE_HASHES,
    load_model as load_core_model,
    sha256_file,
)

# Automatic China mirror fallback chain (tries fast CN proxies first, then direct GitHub)
GITHUB_MIRROR_PREFIXES = (
    "https://ghfast.top/",
    "https://gh-proxy.com/",
    "https://ghproxy.net/",
    "",  # direct fallback
)

SOURCE_HASHES = {
    **CORE_SOURCE_HASHES,
    "pytorch_cifar_models/shufflenetv2.py": "7a23e8bc69fd4a318acee149ee0e0e8e5fdf36c0aa8f0ab1a3d8bb31e0a32f30",
    "pytorch_cifar_models/repvgg.py": "677b35230b9ddecc3e387c7d93764a21d9e5ea445e5d7e162dcb196a13e1473b",
}

EXTRA_MODELS = {
    "cifar10_resnet56": {
        "source": "pytorch_cifar_models/resnet.py",
        "weight_url": f"{MODEL_REPO}/releases/download/resnet/cifar10_resnet56-187c023a.pt",
        "expected_weight_sha256": "187c023aee0c9cf3093a682d9447a538cbaf5489f7ae78a7df4edf2246ce380b",
    },
    "cifar10_vgg16_bn": {
        "source": "pytorch_cifar_models/vgg.py",
        "weight_url": f"{MODEL_REPO}/releases/download/vgg/cifar10_vgg16_bn-6ee7ea24.pt",
        "expected_weight_sha256": "6ee7ea24b52cfbbe9751608a81d5a7b2f5bac4e8f7d19e420030072ca257ed97",
    },
    "cifar10_shufflenetv2_x1_0": {
        "source": "pytorch_cifar_models/shufflenetv2.py",
        "weight_url": f"{MODEL_REPO}/releases/download/shufflenetv2/cifar10_shufflenetv2_x1_0-98807be3.pt",
        "expected_weight_sha256": "98807be3dc892c61e7be9930e1bd2fbf801e58a21e0ec17efc79a24ff5047285",
    },
    "cifar10_repvgg_a0": {
        "source": "pytorch_cifar_models/repvgg.py",
        "weight_url": f"{MODEL_REPO}/releases/download/repvgg/cifar10_repvgg_a0-ef08a50e.pt",
        "expected_weight_sha256": "ef08a50eb8d792f2e493229d350c2ef301a5dff4f7630793aa4ed0bb48ad6621",
    },
}

EXTRA_SOURCE_FILES = (
    "pytorch_cifar_models/shufflenetv2.py",
    "pytorch_cifar_models/repvgg.py",
)

EXTRA_MODEL_SOURCES = {
    "cifar10_resnet56": ("pytorch_cifar_models/resnet.py", "resnet56"),
    "cifar10_vgg16_bn": ("pytorch_cifar_models/vgg.py", "vgg16_bn"),
    "cifar10_shufflenetv2_x1_0": ("pytorch_cifar_models/shufflenetv2.py", "shufflenetv2_x1_0"),
    "cifar10_repvgg_a0": ("pytorch_cifar_models/repvgg.py", "repvgg_a0"),
}


def download_with_mirrors(url: str, destination: Path, expected_prefix: str | None = None, timeout: int = 30) -> str:
    """Download a GitHub/raw URL using automatic China mirror fallback."""
    if destination.is_file():
        digest = sha256_file(destination)
        if expected_prefix is None or digest.startswith(expected_prefix):
            return digest

    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    errors = []
    for prefix in GITHUB_MIRROR_PREFIXES:
        candidate_url = f"{prefix}{url}" if prefix else url
        try:
            print(f"  [download] trying {candidate_url}", flush=True)
            req = urllib.request.Request(candidate_url, headers={"User-Agent": "transfer-budget-lab/0.2"})
            with urllib.request.urlopen(req, timeout=timeout) as resp, partial.open("wb") as out:
                while chunk := resp.read(1024 * 1024):
                    out.write(chunk)
            digest = sha256_file(partial)
            if expected_prefix and not digest.startswith(expected_prefix):
                raise ValueError(f"SHA256 prefix mismatch: got {digest[:12]}, expected {expected_prefix}")
            partial.replace(destination)
            print(f"  [ok] saved {destination.name} (sha256={digest[:12]}...)", flush=True)
            return digest
        except Exception as exc:
            errors.append(f"{candidate_url}: {exc}")
            if partial.exists():
                partial.unlink(missing_ok=True)
    raise RuntimeError(f"All mirrors failed for {url}:\n  " + "\n  ".join(errors))


def _source_dir(root: Path) -> Path:
    return Path(root).resolve() / "cache" / "v1" / f"pytorch-cifar-models-{MODEL_COMMIT}"


def _weights_dir(root: Path) -> Path:
    return Path(root).resolve() / "cache" / "v1" / "weights"


def _import_module(source_path: Path):
    module_name = f"budgetlab_extra_{source_path.stem}_{MODEL_COMMIT}"
    if module_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(module_name, source_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {source_path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[module_name]


def prepare_extra_cifar_models(root: Path, models: list[str] | None = None) -> dict:
    """Download extra CIFAR-10 model definitions & weights via China mirrors."""
    root = Path(root).resolve()
    target_models = models or list(EXTRA_MODELS.keys())
    src_dir = _source_dir(root)
    w_dir = _weights_dir(root)
    prepared = {}
    failed = {}

    for name in target_models:
        if name in MODEL_SPECS:
            prepared[name] = {"status": "core_verified"}
            continue
        if name not in EXTRA_MODEL_SOURCES:
            raise ValueError(f"Unknown extra model: {name}")
        spec = EXTRA_MODELS[name]
        rel_src, key = EXTRA_MODEL_SOURCES[name]
        src_path = src_dir / rel_src
        try:
            expected_source = SOURCE_HASHES[rel_src]
            if not src_path.is_file():
                raw_url = f"https://raw.githubusercontent.com/chenyaofo/pytorch-cifar-models/{MODEL_COMMIT}/{rel_src}"
                download_with_mirrors(raw_url, src_path, expected_prefix=expected_source)
            source_hash = sha256_file(src_path)
            if source_hash != expected_source:
                raise ValueError(f"SHA256 mismatch for model source {src_path.name}: {source_hash}")
            mod = _import_module(src_path)
            urls = getattr(mod, "cifar10_pretrained_weight_urls")
            weight_url = urls.get(key)
            if weight_url != spec["weight_url"]:
                raise ValueError(f"Unexpected pinned weight URL for {name}: {weight_url}")
            fname = weight_url.rsplit("/", 1)[1]
            w_path = w_dir / fname
            digest = download_with_mirrors(weight_url, w_path, expected_prefix=spec["expected_weight_sha256"])
            prepared[name] = {
                "status": "ready",
                "source": rel_src,
                "source_sha256": source_hash,
                "weight_url": weight_url,
                "weight_file": str(w_path.relative_to(root)),
                "weight_sha256": digest,
            }
        except Exception as exc:
            print(f"  [warn] failed to prepare {name}: {exc}", flush=True)
            failed[name] = str(exc)

    manifest = {"prepared": prepared, "failed": failed}
    manifest_path = root / "cache" / "v1" / "extra-assets-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def available_cifar_models(root: Path) -> list[str]:
    """Return all locally ready CIFAR-10 models (core 3 + any downloaded extras)."""
    root = Path(root).resolve()
    ready = list(MODEL_SPECS.keys())
    manifest_path = root / "cache" / "v1" / "extra-assets-manifest.json"
    if manifest_path.is_file():
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        for name, info in data.get("prepared", {}).items():
            if info.get("status") == "ready" and (root / info["weight_file"]).is_file():
                if name not in ready:
                    ready.append(name)
    return ready


def load_any_cifar_model(name: str, root: Path, device: str | torch.device = "cpu") -> nn.Module:
    """Load either a core verified model or a downloaded extra CIFAR-10 model."""
    root = Path(root).resolve()
    if name in MODEL_SPECS:
        return load_core_model(name, root, device)
    if name not in EXTRA_MODELS:
        raise ValueError(f"Unknown CIFAR model: {name}")
    spec = EXTRA_MODELS[name]
    source = spec["source"]
    src_path = _source_dir(root) / source
    if not src_path.is_file():
        raise FileNotFoundError(f"Missing checked model source: {src_path}")
    actual_source_hash = sha256_file(src_path)
    if actual_source_hash != SOURCE_HASHES[source]:
        raise ValueError(f"SHA256 mismatch for model source {src_path.name}: {actual_source_hash}")
    weight_name = spec["weight_url"].rsplit("/", 1)[1]
    w_path = _weights_dir(root) / weight_name
    if not w_path.is_file():
        raise FileNotFoundError(f"Extra model {name} is not prepared. Run scripts/prepare_extra_assets.py first.")
    actual_weight_hash = sha256_file(w_path)
    if actual_weight_hash != spec["expected_weight_sha256"]:
        raise ValueError(f"SHA256 mismatch for model weights {w_path.name}: {actual_weight_hash}")
    mod = _import_module(src_path)
    constructor = getattr(mod, name)
    model = constructor(pretrained=False)
    model.load_state_dict(torch.load(w_path, map_location="cpu", weights_only=True), strict=True)
    metadata = {
        "name": name,
        "code_repository": MODEL_REPO,
        "code_commit": MODEL_COMMIT,
        "source_sha256": actual_source_hash,
        "weight_sha256": actual_weight_hash,
        "normalization": {"mean": list(MEAN), "source": PREPROCESSING_URL, "config_sha256": PREPROCESSING_SHA256},
    }
    wrapped = PixelSpaceModel(model, metadata).to(device).eval()
    wrapped.requires_grad_(False)
    return wrapped
