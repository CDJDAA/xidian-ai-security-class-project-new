"""Optional course models. Keep the default experiment registry limited to three."""
import json
from pathlib import Path

from . import assets

SOURCE_HASHES = {
    **assets.SOURCE_HASHES,
    "pytorch_cifar_models/shufflenetv2.py": "7a23e8bc69fd4a318acee149ee0e0e8e5fdf36c0aa8f0ab1a3d8bb31e0a32f30",
    "pytorch_cifar_models/repvgg.py": "677b35230b9ddecc3e387c7d93764a21d9e5ea445e5d7e162dcb196a13e1473b",
}


def _spec(family, name, digest):
    return {
        "source": f"pytorch_cifar_models/{family}.py",
        "weight_url": f"{assets.MODEL_REPO}/releases/download/{family}/{name}-{digest[:8]}.pt",
        "expected_weight_sha256": digest,
    }


EXTRA_MODELS = {
    name: _spec(family, name, digest)
    for family, name, digest in [
        ("resnet", "cifar10_resnet56", "187c023aee0c9cf3093a682d9447a538cbaf5489f7ae78a7df4edf2246ce380b"),
        ("vgg", "cifar10_vgg16_bn", "6ee7ea24b52cfbbe9751608a81d5a7b2f5bac4e8f7d19e420030072ca257ed97"),
        ("shufflenetv2", "cifar10_shufflenetv2_x1_0", "98807be3dc892c61e7be9930e1bd2fbf801e58a21e0ec17efc79a24ff5047285"),
        ("repvgg", "cifar10_repvgg_a0", "ef08a50eb8d792f2e493229d350c2ef301a5dff4f7630793aa4ed0bb48ad6621"),
    ]
}


def _verified(name, root):
    return assets._asset_metadata(name, root, specs=EXTRA_MODELS, hashes=SOURCE_HASHES)


def prepare_extra_cifar_models(root, *, download=False):
    """Check or fetch optional models without downloading a dataset."""
    root = Path(root).resolve()
    prepared = {}
    for name, spec in EXTRA_MODELS.items():
        source = spec["source"]
        url = f"https://raw.githubusercontent.com/chenyaofo/pytorch-cifar-models/{assets.MODEL_COMMIT}/{source}"
        assets._fetch_checked(url, assets._source_directory(root) / source, SOURCE_HASHES[source], download)
        weights = spec["weight_url"]
        path = assets._cache(root) / "weights" / weights.rsplit("/", 1)[1]
        assets._fetch_checked(weights, path, spec["expected_weight_sha256"], download)
        prepared[name] = _verified(name, root)
    manifest = assets._cache(root) / "extra-assets-manifest.json"
    manifest.write_text(json.dumps(prepared, indent=2) + "\n", encoding="utf-8")
    return prepared


def load_any_cifar_model(name, root, device="cpu"):
    if name in assets.MODEL_SPECS:
        return assets.load_model(name, root, device)
    if name not in EXTRA_MODELS:
        raise ValueError(f"Unknown CIFAR model: {name}")
    root = Path(root).resolve()
    return assets._load_verified_model(name, root, device, _verified(name, root))
