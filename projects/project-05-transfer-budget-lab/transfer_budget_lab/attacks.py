"""Reviewed baseline transfer attacks in raw pixel coordinates.

Includes published baseline methods under unified equal-gradient-budget
accounting:
  - MI-FGSM (Dong et al., CVPR 2018)
  - DI (Xie et al., CVPR 2019)
  - SIM (Lin et al., ICLR 2020)
  - SIA (Wang et al., ICCV 2023)
  - BSR (Wang et al., CVPR 2024)

Inputs and perturbation bounds are always in raw [0, 1] pixel space. The caller
supplies a source model whose wrapper performs the model's normalization. No
target model is accepted by this module.
"""

from dataclasses import dataclass
import math
from typing import Callable

import torch
from torch import Tensor, nn
import torch.nn.functional as F
from torchvision.transforms import InterpolationMode
from torchvision.transforms.functional import rotate


@dataclass(frozen=True)
class AttackConfig:
    name: str
    method: str
    steps: int
    views: int
    epsilon: float
    alpha: float
    decay: float = 1.0
    blocks: int = 2
    rotation_degrees: float = 10.0
    transform_kind: str = "bsr"

    def __post_init__(self):
        if not self.name or self.method not in {"mi", "bsr"}:
            raise ValueError("An attack needs a name and method 'mi' or 'bsr'.")
        if self.transform_kind not in {"bsr", "di", "sim", "sia"}:
            raise ValueError("transform_kind must be one of 'bsr', 'di', 'sim', 'sia'.")
        for key in ("steps", "views", "blocks"):
            value = getattr(self, key)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{key} must be a positive integer.")
        for key in ("epsilon", "alpha", "decay", "rotation_degrees"):
            value = getattr(self, key)
            if not math.isfinite(value):
                raise ValueError(f"{key} must be finite.")
        if not 0 <= self.epsilon <= 1 or self.alpha <= 0 or self.decay < 0:
            raise ValueError("Require epsilon in [0, 1], alpha > 0, and decay >= 0.")
        if not 0 <= self.rotation_degrees <= 180:
            raise ValueError("rotation_degrees must be in [0, 180].")
        if self.method == "mi" and self.views != 1:
            raise ValueError("MI-FGSM uses one untransformed view per step.")


def _positive_lengths(length: int, blocks: int, generator: torch.Generator):
    """Random nonuniform partition, with at least one pixel per strip."""
    if blocks > length:
        raise ValueError("blocks cannot exceed the image's spatial dimensions.")
    weights = torch.rand(blocks, generator=generator, device="cpu", dtype=torch.float64)
    weights = weights + torch.finfo(weights.dtype).eps
    shares = weights / weights.sum() * (length - blocks)
    extras = shares.floor().to(torch.int64)
    remaining = length - blocks - int(extras.sum().item())
    if remaining:
        indices = torch.argsort(shares - extras, descending=True)[:remaining]
        extras[indices] += 1
    return (extras + 1).tolist()


def _shuffled_strips(x: Tensor, axis: int, blocks: int, generator: torch.Generator):
    pieces = x.split(_positive_lengths(x.shape[axis], blocks, generator), dim=axis)
    order = torch.randperm(blocks, generator=generator, device="cpu").tolist()
    return [pieces[index] for index in order]


def bsr_transform(
    x: Tensor,
    generator: torch.Generator,
    blocks: int = 2,
    rotation_degrees: float = 10.0,
) -> Tensor:
    """Shuffle strips, rotate each strip, shuffle its other axis, and rejoin."""
    if x.ndim != 4 or not x.is_floating_point():
        raise ValueError("BSR needs a floating NCHW tensor.")
    if not isinstance(blocks, int) or isinstance(blocks, bool) or blocks < 1:
        raise ValueError("blocks must be a positive integer.")
    if min(x.shape[-2:]) < blocks:
        raise ValueError("blocks cannot exceed the image's spatial dimensions.")
    if not math.isfinite(rotation_degrees) or not 0 <= rotation_degrees <= 180:
        raise ValueError("rotation_degrees must be finite and in [0, 180].")
    if generator.device.type != "cpu":
        raise ValueError("BSR uses an independent CPU random generator.")
    axes = [2 + index for index in torch.randperm(2, generator=generator).tolist()]
    transformed = []
    for strip in _shuffled_strips(x, axes[0], blocks, generator):
        angle = (2 * torch.rand((), generator=generator).item() - 1) * rotation_degrees
        if rotation_degrees:
            strip = rotate(
                strip, angle, interpolation=InterpolationMode.BILINEAR,
                expand=False, fill=0.0,
            )
        transformed.append(torch.cat(_shuffled_strips(strip, axes[1], blocks, generator), dim=axes[1]))
    return torch.cat(transformed, dim=axes[0])


def di_transform(
    x: Tensor,
    generator: torch.Generator,
    min_scale: float = 0.85,
    prob: float = 0.7,
) -> Tensor:
    """Diverse Inputs (Xie et al., CVPR 2019): random resize + zero pad back to NCHW."""
    if float(torch.rand((), generator=generator).item()) > prob:
        return x
    _, _, h, w = x.shape
    low_h = max(1, int(round(h * min_scale)))
    low_w = max(1, int(round(w * min_scale)))
    rnd_h = int(torch.randint(low_h, h + 1, (1,), generator=generator).item())
    rnd_w = int(torch.randint(low_w, w + 1, (1,), generator=generator).item())
    resized = F.interpolate(x, size=(rnd_h, rnd_w), mode="bilinear", align_corners=False)
    pad_h = h - rnd_h
    pad_w = w - rnd_w
    pad_top = int(torch.randint(0, pad_h + 1, (1,), generator=generator).item()) if pad_h > 0 else 0
    pad_left = int(torch.randint(0, pad_w + 1, (1,), generator=generator).item()) if pad_w > 0 else 0
    return F.pad(resized, (pad_left, pad_w - pad_left, pad_top, pad_h - pad_top), mode="constant", value=0.0)


def sim_transform(x: Tensor, view_index: int) -> Tensor:
    """Scale-Invariant Method (Lin et al., ICLR 2020): x / 2^view_index."""
    return x / float(2 ** view_index)


def _sia_block_op(block: Tensor, op_id: int, generator: torch.Generator) -> Tensor:
    """Apply one differentiable structure-preserving transform to a spatial block."""
    if op_id == 0:
        return block
    if op_id == 1:
        s = 0.75 + 0.5 * float(torch.rand((), generator=generator).item())
        return (block * s).clamp(0.0, 1.0)
    if op_id == 2:
        shift = int(torch.randint(-2, 3, (1,), generator=generator).item())
        return torch.roll(block, shifts=shift, dims=2)
    if op_id == 3:
        shift = int(torch.randint(-2, 3, (1,), generator=generator).item())
        return torch.roll(block, shifts=shift, dims=3)
    if op_id == 4:
        noise = torch.randn(block.shape, generator=generator, dtype=block.dtype).to(block.device) * 0.05
        return (block + noise).clamp(0.0, 1.0)
    if op_id == 5:
        _, _, bh, bw = block.shape
        if bh >= 4 and bw >= 4:
            nh = max(2, int(round(bh * (0.8 + 0.2 * float(torch.rand((), generator=generator).item())))))
            nw = max(2, int(round(bw * (0.8 + 0.2 * float(torch.rand((), generator=generator).item())))))
            r = F.interpolate(block, size=(nh, nw), mode="bilinear", align_corners=False)
            return F.interpolate(r, size=(bh, bw), mode="bilinear", align_corners=False)
        return block
    angle = (2.0 * float(torch.rand((), generator=generator).item()) - 1.0) * 10.0
    return rotate(block, angle, interpolation=InterpolationMode.BILINEAR, expand=False, fill=0.0)


def sia_transform(
    x: Tensor,
    generator: torch.Generator,
    blocks: int = 3,
) -> Tensor:
    """Structure Invariant Attack (Wang et al., ICCV 2023): block-wise random transforms."""
    _, _, h, w = x.shape
    num_blocks = min(blocks, h, w)
    h_chunks = x.chunk(num_blocks, dim=2)
    rows = []
    for row_chunk in h_chunks:
        col_chunks = row_chunk.chunk(num_blocks, dim=3)
        out_cols = []
        for cell in col_chunks:
            op_id = int(torch.randint(0, 7, (1,), generator=generator).item())
            out_cols.append(_sia_block_op(cell, op_id, generator))
        rows.append(torch.cat(out_cols, dim=3))
    return torch.cat(rows, dim=2)


def _require_finite(value: Tensor, description: str):
    if not torch.isfinite(value).all().item():
        raise FloatingPointError(f"Nonfinite {description} in attack.")


def _momentum_step(
    current: Tensor,
    original: Tensor,
    gradient: Tensor,
    momentum: Tensor,
    config: AttackConfig,
) -> tuple[Tensor, Tensor]:
    _require_finite(gradient, "mean input gradient")
    scale = gradient.abs().mean(dim=(1, 2, 3), keepdim=True)
    _require_finite(scale, "gradient normalization scale")
    normalized = gradient / scale.clamp_min(torch.finfo(current.dtype).tiny)
    next_momentum = config.decay * momentum + normalized
    _require_finite(next_momentum, "momentum")
    candidate = current.detach() + config.alpha * next_momentum.sign()
    delta = (candidate - original).clamp(-config.epsilon, config.epsilon)
    next_adv = (original + delta).clamp(0, 1).detach()
    return next_adv, next_momentum


@torch.enable_grad()
def run_attack(
    model: nn.Module,
    x: Tensor,
    y: Tensor,
    config: AttackConfig,
    seed: int,
    *,
    transform: Callable[[Tensor, torch.Generator], Tensor] | None = None,
):
    """Generate untargeted adversarial examples, returning ``(adversarial_pixels, metrics)``.

    Each view has its own forward/autograd.grad call. Losses sum over images,
    and view gradients are averaged *before* per-image normalization and sign.
    Model parameters are neither updated nor assigned gradients.
    """
    if x.ndim != 4 or x.shape[0] < 1 or not x.is_floating_point():
        raise ValueError("x must be a nonempty floating NCHW batch.")
    if y.shape != (x.shape[0],) or y.dtype != torch.int64 or y.device != x.device:
        raise ValueError("y must contain one int64 label per image on x's device.")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**63:
        raise ValueError("seed must be an integer in [0, 2**63).")
    if transform is not None and config.method == "mi":
        raise ValueError("A custom view transform is not valid for MI-FGSM.")
    _require_finite(x, "input")
    if x.min().item() < 0 or x.max().item() > 1:
        raise ValueError("x must be in raw [0, 1] pixel space.")

    model.eval()
    original = x.detach().clone()
    adversarial = original.clone()
    momentum = torch.zeros_like(original)
    generator = torch.Generator(device="cpu").manual_seed(seed)
    gradient_evaluations = 0
    backward_calls = 0

    def apply_transform(tensor: Tensor, view_idx: int) -> Tensor:
        if transform is not None:
            view = transform(tensor, generator)
        elif config.transform_kind == "bsr":
            view = bsr_transform(tensor, generator, config.blocks, config.rotation_degrees)
        elif config.transform_kind == "di":
            view = di_transform(tensor, generator)
        elif config.transform_kind == "sim":
            view = sim_transform(tensor, view_idx)
        elif config.transform_kind == "sia":
            view = sia_transform(tensor, generator, max(2, config.blocks))
        else:
            raise ValueError(f"Unsupported transform_kind: {config.transform_kind}")
        if view.shape != tensor.shape:
            raise ValueError("The view transform must preserve the NCHW shape.")
        _require_finite(view, "transformed input")
        return view

    for _ in range(config.steps):
        current = adversarial.detach().requires_grad_(True)
        average_gradient = torch.zeros_like(current)
        for view_idx in range(config.views):
            view = current if config.method == "mi" else apply_transform(current, view_idx)
            logits = model(view)
            _require_finite(logits, "model logits")
            loss = F.cross_entropy(logits, y, reduction="sum")
            _require_finite(loss, "loss")
            gradient, = torch.autograd.grad(loss, current)
            backward_calls += 1
            gradient_evaluations += 1
            _require_finite(gradient, "input gradient")
            average_gradient.add_(gradient.detach() / config.views)
        adversarial, momentum = _momentum_step(current, original, average_gradient, momentum, config)

    _require_finite(adversarial, "adversarial pixels")
    per_image_linf = (adversarial - original).abs().flatten(1).amax(1)
    tolerance = 8 * torch.finfo(adversarial.dtype).eps
    if (per_image_linf > config.epsilon + tolerance).any().item():
        raise RuntimeError("Generated pixels exceed the Linf perturbation budget.")
    metrics = {
        "name": config.name,
        "method": config.method,
        "steps": config.steps,
        "views_per_step": config.views,
        "seed": seed,
        "batch_size": x.shape[0],
        "gradient_evaluations_per_image": gradient_evaluations,
        "sample_view_gradient_evaluations": gradient_evaluations * x.shape[0],
        "backward_calls": backward_calls,
        "max_linf": per_image_linf.max().item(),
        "per_image_linf": per_image_linf.cpu().tolist(),
        "pixel_min": adversarial.min().item(),
        "pixel_max": adversarial.max().item(),
        "transform_randomness": "batch_shared_independent_cpu_generator" if config.method != "mi" else "none",
    }
    return adversarial, metrics
