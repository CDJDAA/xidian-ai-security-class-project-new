#!/usr/bin/env python3
"""Zero-dependency Windows downloader for extra CIFAR-10 models.

Runs directly in Windows PowerShell (automatically uses Windows system proxy,
no PyTorch required) and writes straight into cache/v1/ so WSL2 picks them up
immediately with zero copying.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODEL_COMMIT = "786c16252c0fc58ee9adac063f8337cc4a7a497a"

# Try direct (uses Windows system proxy automatically) first, then China mirrors
PREFIXES = (
    "",
    "https://ghfast.top/",
    "https://gh-proxy.com/",
    "https://ghproxy.net/",
)

EXTRA_MODELS = {
    "cifar10_resnet56": ("pytorch_cifar_models/resnet.py", "resnet56", "885b8fd2ccfb8ee27c02d3a382e2951622fdcbc2af2bbca375aaf71d40f5f246", "187c023aee0c9cf3093a682d9447a538cbaf5489f7ae78a7df4edf2246ce380b"),
    "cifar10_vgg16_bn": ("pytorch_cifar_models/vgg.py", "vgg16_bn", "5562540e312da9184ff2e4ebc290dc68a9aec1e2a3f5b1e395b9cab4d7e8c3e5", "6ee7ea24b52cfbbe9751608a81d5a7b2f5bac4e8f7d19e420030072ca257ed97"),
    "cifar10_shufflenetv2_x1_0": ("pytorch_cifar_models/shufflenetv2.py", "shufflenetv2_x1_0", "7a23e8bc69fd4a318acee149ee0e0e8e5fdf36c0aa8f0ab1a3d8bb31e0a32f30", "98807be3dc892c61e7be9930e1bd2fbf801e58a21e0ec17efc79a24ff5047285"),
    "cifar10_repvgg_a0": ("pytorch_cifar_models/repvgg.py", "repvgg_a0", "677b35230b9ddecc3e387c7d93764a21d9e5ea445e5d7e162dcb196a13e1473b", "ef08a50eb8d792f2e493229d350c2ef301a5dff4f7630793aa4ed0bb48ad6621"),
}

PINNED_WEIGHT_URLS = {
    "cifar10_resnet56": f"https://github.com/chenyaofo/pytorch-cifar-models/releases/download/resnet/cifar10_resnet56-187c023a.pt",
    "cifar10_vgg16_bn": f"https://github.com/chenyaofo/pytorch-cifar-models/releases/download/vgg/cifar10_vgg16_bn-6ee7ea24.pt",
    "cifar10_shufflenetv2_x1_0": f"https://github.com/chenyaofo/pytorch-cifar-models/releases/download/shufflenetv2/cifar10_shufflenetv2_x1_0-98807be3.pt",
    "cifar10_repvgg_a0": f"https://github.com/chenyaofo/pytorch-cifar-models/releases/download/repvgg/cifar10_repvgg_a0-ef08a50e.pt",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, expected_prefix: str | None = None, timeout: int = 30) -> str:
    if dest.is_file():
        digest = sha256_file(dest)
        if expected_prefix is None or digest.startswith(expected_prefix):
            print(f"  [cached] {dest.name} (sha256={digest[:12]}...)")
            return digest

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    errors = []
    for prefix in PREFIXES:
        cand = f"{prefix}{url}" if prefix else url
        try:
            print(f"  [download] {cand}", flush=True)
            req = urllib.request.Request(cand, headers={"User-Agent": "transfer-budget-lab/0.2"})
            with urllib.request.urlopen(req, timeout=timeout) as resp, part.open("wb") as out:
                while chunk := resp.read(1024 * 1024):
                    out.write(chunk)
            digest = sha256_file(part)
            if expected_prefix and not digest.startswith(expected_prefix):
                raise ValueError(f"SHA256 mismatch: got {digest[:12]}, expected {expected_prefix}")
            part.replace(dest)
            print(f"  [OK] {dest.name} (sha256={digest[:12]}...)")
            return digest
        except Exception as exc:
            errors.append(f"{cand}: {exc}")
            if part.exists():
                part.unlink(missing_ok=True)
    raise RuntimeError("All download routes failed:\n  " + "\n  ".join(errors))


def extract_cifar10_weight_url(py_text: str, key: str) -> str:
    # Match cifar10_pretrained_weight_urls = { ... }
    m = re.search(r"cifar10_pretrained_weight_urls\s*=\s*\{(.*?)\}", py_text, flags=re.S)
    if not m:
        raise ValueError("Could not find cifar10_pretrained_weight_urls in source file")
    block = m.group(1)
    pairs = re.findall(r"""['"]([^'"]+)['"]\s*:\s*['"](https?://[^'"]+)['"]""", block)
    mapping = dict(pairs)
    if key in mapping:
        return mapping[key]
    for k, v in mapping.items():
        if key.endswith(k) or k in key:
            return v
    raise KeyError(f"Key {key!r} not in {list(mapping.keys())}")


def check_url(name: str, url: str):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "transfer-budget-lab/0.2"}, method="HEAD")
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"  [OK] {name}: HTTP {resp.status}")
    except Exception as exc:
        print(f"  [FAIL] {name}: {exc}")


def main():
    src_root = ROOT / "cache" / "v1" / f"pytorch-cifar-models-{MODEL_COMMIT}"
    weights_dir = ROOT / "cache" / "v1" / "weights"
    prepared = {}
    failed = {}

    print("=== 1. Windows 端下载额外 CIFAR-10 模型（自动走系统代理/镜像）===")
    for name, (rel_src, key, expected_source, expected_weight) in EXTRA_MODELS.items():
        print(f"\n-> {name}")
        src_path = src_root / rel_src
        try:
            if not src_path.is_file():
                raw_url = f"https://raw.githubusercontent.com/chenyaofo/pytorch-cifar-models/{MODEL_COMMIT}/{rel_src}"
                download_file(raw_url, src_path, expected_prefix=expected_source)
            source_hash = sha256_file(src_path)
            if source_hash != expected_source:
                raise ValueError(f"SHA256 mismatch for model source {src_path.name}: {source_hash}")
            py_text = src_path.read_text(encoding="utf-8")
            weight_url = extract_cifar10_weight_url(py_text, key)
            if weight_url != PINNED_WEIGHT_URLS[name]:
                raise ValueError(f"Unexpected pinned weight URL for {name}: {weight_url}")
            fname = weight_url.rsplit("/", 1)[1]
            w_path = weights_dir / fname
            digest = download_file(weight_url, w_path, expected_prefix=expected_weight)
            prepared[name] = {
                "status": "ready",
                "source": rel_src,
                "source_sha256": source_hash,
                "weight_url": weight_url,
                "weight_file": w_path.relative_to(ROOT).as_posix(),
                "weight_sha256": digest,
            }
        except Exception as exc:
            print(f"  [WARN] {name} 失败: {exc}")
            failed[name] = str(exc)

    manifest_path = ROOT / "cache" / "v1" / "extra-assets-manifest.json"
    manifest_path.write_text(
        json.dumps({"prepared": prepared, "failed": failed}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"\n已写入 {manifest_path}")
    print("已就绪扩展模型:", list(prepared.keys()))
    if failed:
        print("失败列表:", list(failed.keys()))

    print("\n=== 2. 探测 ImageNet (Exp 7) 下载源连通性 ===")
    check_url("PyTorch 官方权重源", "https://download.pytorch.org/models/resnet50-11ad3fa6.pth")
    check_url("HF-Mirror 国内镜像", "https://hf-mirror.com")


if __name__ == "__main__":
    main()
