"""Verify optional CIFAR-10 assets locally. Use --download to fetch missing files."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from transfer_budget_lab.extra_assets import prepare_extra_cifar_models


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    for model in prepare_extra_cifar_models(ROOT, download=args.download):
        print("Verified", model)
