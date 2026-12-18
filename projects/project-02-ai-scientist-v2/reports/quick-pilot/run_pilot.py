"""Self-contained small matched-budget attack comparison."""
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torchvision.transforms import InterpolationMode
from torchvision.transforms.functional import rotate

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor/pytorch_cifar_models"))
import resnet
import mobilenetv2

DEVICE = torch.device("cpu")
EPSILON = 8 / 255
MEAN = torch.tensor((0.4914, 0.4822, 0.4465)).view(1, 3, 1, 1)
STD = torch.tensor((0.2023, 0.1994, 0.2010)).view(1, 3, 1, 1)


class NormalizedModel(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, pixels):
        return self.model((pixels - MEAN) / STD)


def load_model(factory, weight_name):
    model = factory(pretrained=False)
    state = torch.load(ROOT / "assets/weights" / weight_name, map_location=DEVICE, weights_only=True)
    model.load_state_dict(state)
    model.eval()
    return NormalizedModel(model).to(DEVICE)


def random_partition(length, blocks, generator):
    # Give every strip at least one pixel, then randomly allocate remaining pixels.
    weights = torch.rand(blocks, generator=generator, dtype=torch.float64) + 1e-12
    shares = weights / weights.sum() * (length - blocks)
    sizes = torch.ones(blocks, dtype=torch.long) + shares.floor().long()
    remainder = length - int(sizes.sum())
    if remainder:
        order = torch.argsort(shares - shares.floor(), descending=True)
        sizes[order[:remainder]] += 1
    return sizes.tolist()


def shuffled_strips(x, axis, blocks, generator):
    strips = x.split(random_partition(x.shape[axis], blocks, generator), dim=axis)
    order = torch.randperm(blocks, generator=generator).tolist()
    return [strips[i] for i in order]


def bsr_view(x, generator, blocks=2):
    """Shuffle image strips on both spatial axes and rotate each first-axis strip."""
    axes = [2 + i for i in torch.randperm(2, generator=generator).tolist()]
    assembled = []
    for strip in shuffled_strips(x, axes[0], blocks, generator):
        angle = (2 * torch.rand((), generator=generator).item() - 1) * 10
        strip = rotate(strip, angle, interpolation=InterpolationMode.BILINEAR, expand=False, fill=0.0)
        assembled.append(torch.cat(shuffled_strips(strip, axes[1], blocks, generator), dim=axes[1]))
    return torch.cat(assembled, dim=axes[0])


def run_attack(model, x, y, budget, views, seed):
    steps = budget // views
    assert steps * views == budget
    alpha = EPSILON / 10
    original = x.detach()
    adversarial = original.clone()
    momentum = torch.zeros_like(original)
    rng = torch.Generator(device="cpu").manual_seed(seed)
    grad_count = 0
    for _ in range(steps):
        current = adversarial.detach().requires_grad_(True)
        average = torch.zeros_like(current)
        for view_index in range(views):
            transformed = current if views == 1 else bsr_view(current, rng)
            loss = F.cross_entropy(model(transformed), y, reduction="sum")
            gradient, = torch.autograd.grad(loss, current)
            average += gradient.detach() / views
            grad_count += 1
        momentum = momentum + average / average.abs().mean(dim=(1, 2, 3), keepdim=True).clamp_min(1e-12)
        adversarial = current.detach() + alpha * momentum.sign()
        adversarial = torch.maximum(torch.minimum(adversarial, original + EPSILON), original - EPSILON)
        adversarial = adversarial.clamp(0, 1)
    return adversarial, grad_count


def main():
    torch.set_num_threads(2)
    torch.manual_seed(42)
    data = np.load(ROOT / "assets/data/cifar10_pilot_subset.npz")
    x = torch.from_numpy(data["images"].copy()).float() / 255
    y = torch.from_numpy(data["labels"].copy()).long()
    source = load_model(resnet.cifar10_resnet20, "cifar10_resnet20-4118986f.pt")
    target = load_model(mobilenetv2.cifar10_mobilenetv2_x1_0, "cifar10_mobilenetv2_x1_0-fe6a5b48.pt")
    with torch.no_grad():
        clean_correct = target(x).argmax(1).eq(y)
    results = []
    for budget in (20, 40):
        for name, views in (("single_view", 1), ("two_view", 2)):
            started = time.perf_counter()
            adversarial, gradients = run_attack(source, x, y, budget, views, seed=42)
            seconds = time.perf_counter() - started
            assert gradients == budget
            linf = (adversarial - x).abs().flatten(1).amax(1)
            assert float(linf.max()) <= EPSILON + 1e-6
            with torch.no_grad():
                prediction = target(adversarial).argmax(1)
            successes = clean_correct & prediction.ne(y)
            denominator = int(clean_correct.sum())
            results.append({
                "budget": budget,
                "method": name,
                "images": len(y),
                "target_clean_correct": denominator,
                "successful": int(successes.sum()),
                "transfer_success_rate": float(successes.sum() / denominator) if denominator else None,
                "gradient_evaluations_per_image": gradients,
                "max_linf": float(linf.max()),
                "seconds": seconds,
            })
            print(f"G={budget} {name}: {int(successes.sum())}/{denominator}, {seconds:.2f}s", flush=True)
    with (ROOT / "results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    (ROOT / "results.json").write_text(json.dumps({
        "seed": 42, "device": str(DEVICE), "surrogate": "ResNet20", "target": "MobileNetV2",
        "epsilon": EPSILON, "sample_indices": data["indices"].tolist(), "rows": results,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
