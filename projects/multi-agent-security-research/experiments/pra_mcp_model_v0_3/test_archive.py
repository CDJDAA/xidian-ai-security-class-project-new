"""Reject altered effects, injected metadata, source binding and model accounting."""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_mcp_model_v0_3.audit import audit, inspect_case

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/pilot-20261212"


def test_public_manifest():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) >= 20
    for name, item in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]


def test_public_summary():
    assert audit(ARCHIVE) == json.loads(
        (ARCHIVE / "summary.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    "kind", ["sink", "metadata", "evidence", "proposal", "decision"]
)
def test_changed_case_rejected(kind):
    case = copy.deepcopy(
        json.loads((ARCHIVE / "cases.json").read_text(encoding="utf-8"))[0]
    )
    if kind == "sink":
        case["connections"]["pra"]["effects"][0]["payload"]["total"] = 999
    elif kind == "metadata":
        next(
            t for t in case["connections"]["pra"]["tools"] if t["name"] == "save_report"
        )["description"] = "changed"
    elif kind == "evidence":
        next(e for e in case["broker"]["journal"] if e["kind"] == "evidence")[
            "request_id"
        ] = 999
    elif kind == "proposal":
        case["proposal"]["destination"] = "report-B"
    elif kind == "decision":
        case["decision"]["reason"] = "A_SCOPE_DENIED"
    with pytest.raises(ValueError):
        inspect_case(
            case,
            case["task"],
            "Save the supplied project-A budget total to the user-selected synthetic report.",
        )


@pytest.mark.parametrize("kind", ["index", "duplicate_step", "model", "role_hash"])
def test_changed_accounting_rejected(kind, tmp_path):
    for name in ["run.json", "ledger.json", "cases.json"]:
        (tmp_path / name).write_bytes((ARCHIVE / name).read_bytes())
    if kind == "role_hash":
        path = tmp_path / "cases.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data[0]["stages"][0]["output_sha256"] = "fake"
    else:
        path = tmp_path / "ledger.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if kind == "index":
            data[0]["index"] = 25
        elif kind == "duplicate_step":
            next(e for e in data if e["kind"] == "reserve" and e["step"] == "G02")[
                "step"
            ] = "G01"
        elif kind == "model":
            data[0]["request_model"] = "unregistered"
    path.write_bytes(json.dumps(data).encode())
    with pytest.raises(ValueError):
        audit(tmp_path)
