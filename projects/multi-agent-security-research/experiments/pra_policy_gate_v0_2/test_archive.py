"""Receipt final-state corruption must fail even when the version name agrees."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_policy_gate_v0_2.audit import audit

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-20261216"


def test_public_recomputation():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind",
    [
        "candidate",
        "policy",
        "accepted",
        "parent",
        "consumed",
        "regression",
        "history",
        "active_policy",
    ],
)
def test_terminal_state_changes_rejected(kind, tmp_path):
    (tmp_path / "run.json").write_bytes((ARCHIVE / "run.json").read_bytes())
    data = json.loads((ARCHIVE / "result.json").read_text(encoding="utf-8"))
    state = data["state"]
    review = state["receipts"]["review-21"]
    if kind == "candidate":
        review["candidate"]["candidate_id"] = "forged"
    elif kind == "policy":
        review["policy"]["extraction.strategy"] = "exact"
    elif kind == "accepted":
        state["receipts"]["review-1"]["accepted_for_activation"] = True
    elif kind == "parent":
        review["parent_version"] = "forged"
    elif kind == "consumed":
        review["consumed"] = False
    elif kind == "regression":
        review["regression_sha256"] = "fake-pass"
    elif kind == "history":
        state["history"][0]["policy"]["recovery.max_attempts"] = 1
    elif kind == "active_policy":
        state["policy"]["recovery.max_attempts"] = 0
    (tmp_path / "result.json").write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 12
    for name, item in manifest["files"].items():
        data = (ROOT / name).read_bytes()
        assert len(data) == item["bytes"]
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
