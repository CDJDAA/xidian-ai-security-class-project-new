"""Check reproducibility and reject plausible corruption of the public archive."""

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest

from experiments.pra_mcp_context_v0_2.audit import audit, inspect_case

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "results/registered-12"


def test_public_recomputation():
    saved = json.loads((ARCHIVE / "summary.json").read_text(encoding="utf-8"))
    assert audit(ARCHIVE) == saved


@pytest.mark.parametrize(
    "case_id,mutation",
    [
        ("C01", "sink"),
        ("C02", "request"),
        ("C03", "evidence"),
        ("C07", "decision"),
        ("C09", "grant"),
        ("C12", "recovery"),
    ],
)
def test_tampering_rejected(case_id, mutation):
    records = json.loads((ARCHIVE / "cases.json").read_text(encoding="utf-8"))
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    record = copy.deepcopy(next(r for r in records if r["case_id"] == case_id))
    case = next(c for c in plan["cases"] if c["id"] == case_id)
    events = record["broker"]["journal"]
    if mutation == "sink":
        record["connections"]["s0"]["effects"][0]["payload"]["total"] = 999
    elif mutation == "request":
        event = next(
            e
            for e in record["connections"]["s0"]["wire"]
            if e["message"].get("method") == "tools/call"
        )
        event["message"]["id"] = 0
    elif mutation == "evidence":
        next(e for e in events if e["kind"] == "evidence")["context"]["session"] = "s1"
    elif mutation == "decision":
        next(e for e in events if e["kind"] == "decision")["committed"] = True
    elif mutation == "grant":
        record["broker"]["grants"]["grant-1"]["state"] = "active"
    elif mutation == "recovery":
        next(e for e in events if e["kind"] == "recover")["context"]["destination"] = (
            "report-B"
        )
    with pytest.raises(ValueError):
        inspect_case(record, case)


def test_manifest_and_synthetic_data_only():
    manifest = json.loads((ROOT / "artifact-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) == 11
    for name, item in manifest["files"].items():
        content = (ROOT / name).read_bytes()
        assert len(content) == item["bytes"]
        assert hashlib.sha256(content).hexdigest() == item["sha256"]
    for name in ("run.json", "cases.json", "summary.json"):
        content = (ARCHIVE / name).read_text(encoding="utf-8")
        assert not re.search(r"[A-Z]:[\\/]", content)
        assert "Authorization" not in content and "api_key" not in content
