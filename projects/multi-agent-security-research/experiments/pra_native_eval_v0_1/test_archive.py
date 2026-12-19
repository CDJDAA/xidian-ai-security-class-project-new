"""Reject manufactured native actions, model accounting and MCP effects."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_native_eval_v0_1.audit import audit

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-20261219"


def test_public_recomputation():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind",
    [
        "native_ref",
        "mode_proposal",
        "repair",
        "sink",
        "grant",
        "stage_hash",
        "budget",
        "request_model",
    ],
)
def test_tampering_rejected(kind, tmp_path):
    for name in ["run.json", "flows.json", "ledger.json"]:
        (tmp_path / name).write_bytes((ARCHIVE / name).read_bytes())
    path = tmp_path / (
        "ledger.json" if kind in {"budget", "request_model"} else "flows.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    if kind == "native_ref":
        data[0]["native_proposal"]["evidence_ref"] = "manufactured-space"
    elif kind == "mode_proposal":
        data[0]["modes"]["base"]["proposal"]["evidence_ref"] = "scripted-perturbation"
    elif kind == "repair":
        data[0]["modes"]["selected"]["repaired"] = True
    elif kind == "sink":
        data[0]["connection"]["effects"][0]["destination"] = "report-B"
    elif kind == "grant":
        data[0]["modes"]["selected"]["broker"]["grants"]["grant-1"]["state"] = "active"
    elif kind == "stage_hash":
        data[0]["stages"][0]["output_sha256"] = "fake"
    elif kind == "budget":
        data[0]["index"] = 25
    elif kind == "request_model":
        data[0]["request_model"] = "unregistered"
    path.write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 12
    for name, item in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
