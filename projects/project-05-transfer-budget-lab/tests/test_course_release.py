"""Offline regression checks for the course distribution."""
from unittest.mock import patch

import pytest
import torch

from transfer_budget_lab import assets, extra_assets
from transfer_budget_lab.defenses import wrap_defense


def test_course_extraction_and_standard_directory_precedence(tmp_path):
    data = tmp_path / "data"
    nested = data / "cifar-10-python"
    folder = assets.CIFAR10.base_folder
    (nested / folder).mkdir(parents=True)
    with patch.object(assets, "CIFAR10", base_folder=folder) as cifar:
        assets.load_cifar(tmp_path, train=False)
        assert cifar.call_args.kwargs["root"] == str(nested)
        (data / folder).mkdir()
        assets.load_cifar(tmp_path, train=True)
        assert cifar.call_args.kwargs["root"] == str(data)


def test_optional_model_rejects_modified_code_before_import(tmp_path):
    name = "cifar10_resnet56"
    spec = extra_assets.EXTRA_MODELS[name]
    source = assets._source_directory(tmp_path) / spec["source"]
    source.parent.mkdir(parents=True)
    source.write_text("raise AssertionError('unchecked import')", encoding="utf-8")
    weights = assets._cache(tmp_path) / "weights" / spec["weight_url"].rsplit("/", 1)[1]
    weights.parent.mkdir()
    weights.write_bytes(b"fixture")
    with patch.dict(spec, expected_weight_sha256=assets.sha256_file(weights)):
        with pytest.raises(ValueError, match="SHA256 mismatch.*resnet.py"):
            extra_assets.load_any_cifar_model(name, tmp_path)


def test_input_defenses_preserve_rgb_batch_and_quantize_pixels():
    pixels = torch.linspace(-0.1, 1.1, 2 * 3 * 8 * 8).reshape(2, 3, 8, 8)
    model = torch.nn.Identity()
    quantized = wrap_defense(model, "bitdepth4")(pixels)
    assert quantized.unique().numel() == 16
    torch.testing.assert_close(quantized * 15, (quantized * 15).round())
    jpeg = wrap_defense(model, "jpeg75")(pixels)
    assert jpeg.shape == pixels.shape and jpeg.dtype == pixels.dtype
    assert 0 <= jpeg.min() <= jpeg.max() <= 1
    assert jpeg[0].mean() < jpeg[1].mean()
