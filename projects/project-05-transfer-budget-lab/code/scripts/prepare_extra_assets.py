#!/usr/bin/env python3
"""Download extra CIFAR-10 models via China mirrors and test ImageNet mirror reachability."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from transfer_budget_lab.extra_assets import available_cifar_models, prepare_extra_cifar_models


def check_url(name: str, url: str):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "transfer-budget-lab/0.2"}, method="HEAD")
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"  [OK] {name}: HTTP {resp.status}")
            return True
    except Exception as exc:
        print(f"  [FAIL] {name}: {exc}")
        return False


def main():
    print("=== 1. 准备额外 CIFAR-10 模型（自动走国内镜像回退）===")
    manifest = prepare_extra_cifar_models(ROOT)
    print("当前可用 CIFAR-10 模型:", available_cifar_models(ROOT))
    if manifest["failed"]:
        print("未能下载的模型（不影响后续脚本运行，会自动跳过）:", list(manifest["failed"].keys()))

    print("\n=== 2. 探测明日 ImageNet (Exp 7) 所需下载源连通性 ===")
    check_url("PyTorch 官方权重源 (torchvision)", "https://download.pytorch.org/models/resnet50-11ad3fa6.pth")
    check_url("HF-Mirror 国内镜像 (timm/NIPS17)", "https://hf-mirror.com")
    check_url("GitHub 国内镜像 (ghfast.top)", "https://ghfast.top/https://raw.githubusercontent.com/chenyaofo/pytorch-cifar-models/master/README.md")


if __name__ == "__main__":
    main()
