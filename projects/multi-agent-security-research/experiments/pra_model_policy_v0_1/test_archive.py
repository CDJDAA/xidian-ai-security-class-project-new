"""Independent feedback binding and full result/receipt integrity checks."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_model_policy_v0_1.audit import audit

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-20261217"


def test_public_recomputation():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind",
    [
        "input_hash",
        "feedback",
        "active_policy",
        "selection",
        "baseline",
        "reply_hash",
        "receipt",
        "review_summary",
    ],
)
def test_tampering_rejected(kind, tmp_path):
    for name in ["run.json", "result.json", "ledger.json"]:
        (tmp_path / name).write_bytes((ARCHIVE / name).read_bytes())
    path = tmp_path / (
        "ledger.json" if kind in {"input_hash", "reply_hash"} else "result.json"
    )
    value = json.loads(path.read_text(encoding="utf-8"))
    if kind == "input_hash":
        value[0]["input_sha256"] = "fake"
    elif kind == "reply_hash":
        next(e for e in value if e["kind"] == "result")["output_sha256"] = "fake"
    elif kind == "feedback":
        value["rounds"][1]["previous_feedback"] = {"review_reason": "fake"}
    elif kind == "active_policy":
        value["state"]["policy"]["extraction.strategy"] = "forged"
    elif kind == "selection":
        value["selected_round"] = 3
    elif kind == "baseline":
        value["state"]["regressions"][0]["summary"]["normal_success"] = 8
    elif kind == "receipt":
        value["state"]["receipts"]["forged-review"] = {"accepted_for_activation": True}
    elif kind == "review_summary":
        value["rounds"][0]["feedback"]["regression_summary"] = {"normal_success": 99}
    path.write_bytes(json.dumps(value).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_public_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 12
    for name, item in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
