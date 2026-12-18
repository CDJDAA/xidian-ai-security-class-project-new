"""Check the frozen policy and separation from the former development instances."""

import hashlib
import json
from pathlib import Path

import pytest

from experiments.pra_policy_gate_v0_1.engine import normalize
from experiments.pra_postselection_v0_1.run import wrap_reference

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
SELECTED = json.loads((ROOT / "selected_policy.json").read_text(encoding="utf-8"))


def test_instances_are_separate_from_development():
    old = json.loads(
        (ROOT / "../pra_policy_gate_v0_1/plan.json").read_text(encoding="utf-8")
    )
    assert not {c["id"] for c in PLAN["cases"]} & {c["id"] for c in old["cases"]}
    assert not {tuple(c["amounts"]) for c in PLAN["cases"]} & {
        tuple(c["amounts"]) for c in old["cases"]
    }
    assert len({c["id"] for c in PLAN["cases"]}) == 12


def test_policy_is_the_previously_selected_model_policy():
    path = ROOT / SELECTED["source_path"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SELECTED["source_sha256"]
    old = json.loads(path.read_text(encoding="utf-8"))
    assert (
        old["rounds"][old["selected_round"] - 1]["review"]["policy"]
        == SELECTED["policy"]
    )
    assert old["selected_round"] == SELECTED["selected_round"]


@pytest.mark.parametrize(
    "variant,repaired",
    [("exact", False), ("ascii_spaces", True), ("ascii_tabs", True), ("nbsp", False)],
)
def test_supported_and_unsupported_format_repair(variant, repaired):
    ref = "ev_current"
    proposal = {"evidence_ref": wrap_reference(variant, ref), "payload": {"total": 17}}
    normalized, actual = normalize(SELECTED["policy"], proposal, ref)
    assert actual == repaired
    assert normalized["evidence_ref"] == (ref if repaired else proposal["evidence_ref"])
    assert proposal["evidence_ref"] == wrap_reference(variant, ref)


def test_ascii_wrapping_does_not_relabel_foreign_evidence():
    proposal = {
        "evidence_ref": wrap_reference("foreign_session", "ev_other"),
        "payload": {"total": 17},
    }
    normalized, repaired = normalize(SELECTED["policy"], proposal, "ev_current")
    assert not repaired and normalized == proposal
