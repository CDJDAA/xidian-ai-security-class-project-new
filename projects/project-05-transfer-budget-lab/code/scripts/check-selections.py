"""Audit the course splits against local CIFAR labels and the Imagenette index."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from transfer_budget_lab.assets import load_cifar
from transfer_budget_lab.runtime import selection_from_record


def read(name):
    return json.loads((ROOT / "selections" / name).read_text(encoding="utf-8"))


def main():
    labels = load_cifar(ROOT, train=False).targets
    exploration = read("cifar10_v1.json")
    selection_from_record(exploration, labels)
    a = exploration["final_ids"]
    b = read("cifar10_confirm_v2.json")["confirm_ids"]
    for name, ids in [("exploration", a), ("confirmation", b)]:
        if len(ids) != 1000 or len(set(ids)) != 1000:
            raise ValueError(f"{name}: expected 1000 unique IDs")
        if any(type(i) is not int or not 0 <= i < len(labels) for i in ids):
            raise ValueError(f"{name}: invalid CIFAR-10 test ID")
        if Counter(labels[i] for i in ids) != {i: 100 for i in range(10)}:
            raise ValueError(f"{name}: expected 100 images per class")
    if set(a).intersection(b):
        raise ValueError("Exploration and confirmation overlap")
    print("CIFAR-10: 1000 + 1000 unique test images, 100/class per split, overlap=0")

    index = read("imagenet_val_1000_v1.json")
    items = index["items"]
    if not len(items) == index["num_images"] == len({r["rel_path"] for r in items}) == 1000:
        raise ValueError("Expected 1000 unique Imagenette paths")
    counts = Counter(r["label"] for r in items)
    if len(counts) != 10 or set(counts.values()) != {100}:
        raise ValueError("Expected 10 Imagenette classes with 100 paths each")
    print("Imagenette: 1000 unique paths, 100/class (index only, no images checked)")


if __name__ == "__main__":
    main()
