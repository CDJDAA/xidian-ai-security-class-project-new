"""Lightweight input-transformation defense wrappers operating in [0, 1] pixel space."""
from __future__ import annotations

import io
import numpy as np
from PIL import Image
import torch
from torch import Tensor, nn


class BitDepthDefense(nn.Module):
    """Bit-depth reduction defense (Xu et al., NDSS 2018)."""

    def __init__(self, base_model: nn.Module, bits: int = 4):
        super().__init__()
        self.base_model = base_model
        self.bits = bits
        self.levels = float((1 << bits) - 1)

    def forward(self, pixels: Tensor) -> Tensor:
        quantized = torch.round(pixels.clamp(0.0, 1.0) * self.levels) / self.levels
        return self.base_model(quantized)


class JPEGDefense(nn.Module):
    """JPEG compression input purification defense (Guo et al., ICLR 2018)."""

    def __init__(self, base_model: nn.Module, quality: int = 75):
        super().__init__()
        self.base_model = base_model
        self.quality = quality

    @torch.inference_mode()
    def _compress_batch(self, pixels: Tensor) -> Tensor:
        arr = (pixels.detach().clamp(0.0, 1.0).cpu().numpy() * 255.0).round().astype(np.uint8)
        # NCHW -> NHWC
        arr = np.transpose(arr, (0, 2, 3, 1))
        out = np.empty_like(arr)
        for i in range(arr.shape[0]):
            buf = io.BytesIO()
            Image.fromarray(arr[i], mode="RGB").save(buf, format="JPEG", quality=self.quality)
            buf.seek(0)
            out[i] = np.asarray(Image.open(buf).convert("RGB"), dtype=np.uint8)
        out_t = torch.from_numpy(np.transpose(out, (0, 3, 1, 2))).to(dtype=pixels.dtype) / 255.0
        return out_t.to(device=pixels.device)

    def forward(self, pixels: Tensor) -> Tensor:
        return self.base_model(self._compress_batch(pixels))


def wrap_defense(base_model: nn.Module, defense: str) -> nn.Module:
    if defense == "none":
        return base_model
    if defense == "jpeg75":
        return JPEGDefense(base_model, quality=75).eval()
    if defense == "bitdepth4":
        return BitDepthDefense(base_model, bits=4).eval()
    raise ValueError(f"Unsupported defense: {defense}")
