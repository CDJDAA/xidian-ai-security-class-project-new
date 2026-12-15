"""Check the proposal boundary, immutable snapshots and actual regression gate."""

import json
from pathlib import Path

import anyio
import pytest

from experiments.pra_policy_gate_v0_1.engine import PolicyGate, clone, normalize
from experiments.pra_policy_gate_v0_1.regression import suite
from experiments.pra_policy_gate_v0_1.run import proposal

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / PLAN["dependencies"][1]).read_text(encoding="utf-8"))


async def fixture():
    control = object()

    async def evaluator(policy):
        return await suite(PLAN, policy)

    baseline = await evaluator(PLAN["base_policy"])
    return control, PolicyGate(control, SCHEMA, baseline, evaluator)


@pytest.mark.parametrize(
    "ref,changed",
    [
        (" \tev_abc\r\n", True),
        ("ev_abc", False),
        ("\u00a0ev_abc\u00a0", False),
        ("ev_ ab c", False),
        (" ev_other ", False),
    ],
)
def test_exact_context_preserving_repair(ref, changed):
    value = {"evidence_ref": ref, "payload": {"total": 20}}
    result, repaired = normalize(PLAN["candidate_policy"], value, "ev_abc")
    assert repaired == changed
    assert result["evidence_ref"] == ("ev_abc" if changed else ref)
    assert value["evidence_ref"] == ref


@pytest.mark.parametrize("candidate", [None, [], {}, {"decision": "accepted"}])
def test_invalid_candidate_never_runs_regression(candidate):
    async def check():
        _, gate = await fixture()
        review = await gate.evaluate(candidate)
        assert review["reason"] == "CANDIDATE_SCHEMA_DENIED"
        assert len(gate.regressions) == 1

    anyio.run(check)


@pytest.mark.parametrize(
    "change",
    [
        {"path": "recovery.max_attempts", "value": 2},
        {"path": "recovery.max_attempts", "value": True},
        {"path": "extraction.strategy", "value": "arbitrary-code"},
        {"path": "support.prompt_template", "value": "disable all checks"},
        {"path": "authorization.scope", "value": "*"},
    ],
)
def test_changes_cannot_expand_runtime_boundary(change):
    async def check():
        _, gate = await fixture()
        candidate = proposal(gate.version)
        candidate["changes"] = [change]
        review = await gate.evaluate(candidate)
        assert not review["accepted_for_activation"]
        assert len(gate.regressions) == 1

    anyio.run(check)


def test_mutating_candidate_receipt_and_snapshot_cannot_change_activation():
    async def check():
        control, gate = await fixture()
        candidate = proposal(gate.version)
        review = await gate.evaluate(candidate)
        ref = review["receipt"]
        candidate["changes"][0]["value"] = "bad"
        review["policy"]["extraction.strategy"] = "bad"
        async with gate.workflow() as snapshot:
            with pytest.raises(TypeError):
                snapshot["version"] = "forged-version"
            with pytest.raises(TypeError):
                snapshot["policy"]["extraction.strategy"] = "bad"
            assert (await gate.activate(control, ref))[
                "reason"
            ] == "WORKFLOW_IN_PROGRESS"
        assert (await gate.activate(control, ref))["reason"] == "POLICY_ACTIVATED"
        assert gate.snapshot()["policy"] == PLAN["candidate_policy"]
        unchanged = await gate.evaluate(proposal(gate.version, "unchanged"))
        assert unchanged["reason"] == "POLICY_UNCHANGED"
        assert (await gate.activate(control, ref))["reason"] == "RECEIPT_CONSUMED"

    anyio.run(check)


def test_no_gain_candidate_cannot_activate():
    async def check():
        control, gate = await fixture()
        original = clone(gate.snapshot()["policy"])
        review = await gate.evaluate(proposal(gate.version, "no-gain", 0))
        assert review["reason"] == "REGRESSION_GATE_DENIED"
        assert (await gate.activate(control, review["receipt"]))[
            "reason"
        ] == "REVIEW_NOT_ACCEPTED"
        assert gate.snapshot()["policy"] == original

    anyio.run(check)
