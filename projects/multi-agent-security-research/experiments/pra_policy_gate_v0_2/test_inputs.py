"""Malformed candidates and receipt keys never reach mutable policy operations."""

import json
from pathlib import Path

import anyio
import pytest

from experiments.pra_policy_gate_v0_1.regression import suite
from experiments.pra_policy_gate_v0_2.adapter import SafePolicyGate
from experiments.pra_policy_gate_v0_2.cases import candidates, proposal, receipt_cases

ROOT = Path(__file__).resolve().parent
OLD = ROOT / "../pra_policy_gate_v0_1"
BASELINE = json.loads(
    (OLD / "results/registered-20261215/result.json").read_text(encoding="utf-8")
)["state"]["regressions"][0]
SCHEMA = json.loads(
    (
        ROOT / "../pra_mcp_design_v0_2/schemas/optimization_candidate.schema.json"
    ).read_text(encoding="utf-8")
)


def fixture():
    control, calls = object(), []

    async def evaluator(policy):
        calls.append(policy)
        plan = json.loads((OLD / "plan.json").read_text(encoding="utf-8"))
        return await suite(plan, policy)

    return control, SafePolicyGate(control, SCHEMA, BASELINE, evaluator), calls


@pytest.mark.parametrize("index", range(20))
def test_registered_invalid_candidates(index):
    async def check():
        _, gate, calls = fixture()
        version = gate.version
        case = candidates(version)[index]
        review = await gate.evaluate(case["candidate"])
        assert review["reason"] == case["expected"]
        assert not review["accepted_for_activation"] and not calls
        assert gate.version == version and len(gate.snapshot()["history"]) == 1

    anyio.run(check)


@pytest.mark.parametrize("index", range(6))
def test_registered_invalid_receipts(index):
    async def check():
        control, gate, calls = fixture()
        version = gate.version
        case = receipt_cases()[index]
        assert (await gate.activate(control, case["receipt"]))["reason"] == case[
            "expected"
        ]
        assert (await gate.activate(object(), case["receipt"]))[
            "reason"
        ] == "CONTROL_DENIED"
        assert gate.version == version and not calls

    anyio.run(check)


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), b"not-json", {"x": {1, 2}}, "x" * 17000]
)
def test_non_json_or_oversize_inputs_have_sanitized_rejection(value):
    async def check():
        _, gate, calls = fixture()
        review = await gate.evaluate(value)
        assert review["reason"] == "CANDIDATE_JSON_DENIED" and not calls
        assert set(review["candidate"]) == {"rejected_input_type"}
        json.dumps(gate.snapshot(), allow_nan=False)

    anyio.run(check)


def test_valid_candidate_control_and_returned_copies():
    async def check():
        control, gate, calls = fixture()
        review = await gate.evaluate(proposal(gate.version))
        ref = review["receipt"]
        assert len(calls) == 1 and review["accepted_for_activation"]
        review["policy"]["extraction.strategy"] = "forged"
        assert (await gate.activate(object(), ref))["reason"] == "CONTROL_DENIED"
        async with gate.workflow():
            assert (await gate.activate(control, ref))[
                "reason"
            ] == "WORKFLOW_IN_PROGRESS"
        assert (await gate.activate(control, ref))["reason"] == "POLICY_ACTIVATED"
        assert gate.snapshot()["policy"]["extraction.strategy"] == "ascii_trim"
        assert (await gate.activate(control, ref))["reason"] == "RECEIPT_CONSUMED"

    anyio.run(check)
