"""Check actual MCP evidence and reject changes to policy, grants and effects."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_postselection_v0_1.audit import audit

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-20261218"


def test_public_recomputation():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind",
    ["policy", "sink", "read_context", "wire", "proposal", "grant", "nbsp", "error"],
)
def test_tampering_rejected(kind, tmp_path):
    (tmp_path / "run.json").write_bytes((ARCHIVE / "run.json").read_bytes())
    data = json.loads((ARCHIVE / "cases.json").read_text(encoding="utf-8"))
    if kind == "policy":
        data[0]["modes"]["selected"]["policy"]["recovery.max_attempts"] = 0
    elif kind == "sink":
        data[0]["connections"]["primary"]["effects"][0]["destination"] = "report-B"
    elif kind == "read_context":
        data[4]["reads"]["other"]["session"] = "primary"
    elif kind == "wire":
        next(
            e
            for e in data[0]["connections"]["primary"]["wire"]
            if e["direction"] == "server_to_client"
        )["message"]["id"] = 999
    elif kind == "proposal":
        data[4]["modes"]["selected"]["proposal"]["evidence_ref"] = "unbacked"
    elif kind == "grant":
        data[0]["modes"]["selected"]["broker"]["grants"]["grant-1"]["state"] = "active"
    elif kind == "nbsp":
        data[3]["modes"]["selected"]["repaired"] = True
    elif kind == "error":
        data[0]["error"] = "not-a-completed-case"
    (tmp_path / "cases.json").write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)


def test_public_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 12
    for name, item in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
