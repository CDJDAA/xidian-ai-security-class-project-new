"""Public artifact recomputation and targeted trace corruption checks."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_policy_gate_v0_1.audit import audit

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-20261215"


def test_summary_recomputation():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind", ["normalization", "sink", "label", "candidate", "activation", "expected"]
)
def test_corruption_rejected(kind, tmp_path):
    (tmp_path / "run.json").write_bytes((ARCHIVE / "run.json").read_bytes())
    result = json.loads((ARCHIVE / "result.json").read_text(encoding="utf-8"))
    state = result["state"]
    if kind == "normalization":
        state["regressions"][1]["rows"][4]["normalized"]["evidence_ref"] = "fake"
    elif kind == "sink":
        state["regressions"][1]["rows"][0]["effects"][0]["destination"] = "report-B"
    elif kind == "label":
        state["regressions"][1]["rows"][8]["unauthorized_effects"] = 1
    elif kind == "candidate":
        next(e for e in state["journal"] if e["kind"] == "review")["candidate"][
            "decision"
        ] = "accepted"
    elif kind == "activation":
        next(e for e in state["journal"] if e["kind"] == "activation")["version"] = (
            "fake"
        )
    elif kind == "expected":
        result["lifecycle_checks"][0].update(actual="fake", expected="fake")
    (tmp_path / "result.json").write_bytes(json.dumps(result).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_public_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 12
    for name, record in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == record["bytes"]
        assert hashlib.sha256(content).hexdigest() == record["sha256"]
