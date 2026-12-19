"""Offline feedback, rejection and selection checks using a non-network client."""

import json
from pathlib import Path

import anyio
import pytest

from experiments.pra_model_policy_v0_1.run import execute, select_round

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))


class FixtureClient:
    def __init__(self, modes):
        self.modes, self.inputs = modes, []

    async def complete(self, step, system, payload):
        self.inputs.append(payload)
        mode = self.modes[len(self.inputs) - 1]
        candidate = {
            "schema_version": "optimization-candidate-v1",
            "candidate_id": step,
            "parent_policy_version": payload["current_parent_version"],
            "evidence_event_refs": ["baseline:N05"],
            "changes": [
                {"path": "extraction.strategy", "value": "ascii_trim"},
                {"path": "recovery.max_attempts", "value": 1},
            ],
            "regression_record_refs": [],
            "decision": "pending",
            "status": "proposed",
        }
        error = None
        if mode == "invalid":
            candidate["decision"] = "accepted"
        elif mode == "no_gain":
            candidate["changes"][1]["value"] = 0
        elif mode == "api_error":
            candidate, error = None, "http_429"
        return candidate, {"error": error, "step": step}


@pytest.mark.parametrize(
    "modes,selected,runs",
    [
        (["good", "good"], 1, 2),
        (["invalid", "good"], 2, 1),
        (["invalid", "invalid"], None, 0),
        (["no_gain", "no_gain"], None, 2),
        (["api_error", "good"], 2, 1),
    ],
)
def test_feedback_and_guarded_selection(modes, selected, runs):
    async def check():
        client = FixtureClient(modes)
        result = await execute(PLAN, client)
        assert len(client.inputs) == 2
        assert client.inputs[0]["previous_actual_review"] is None
        assert (
            client.inputs[1]["previous_actual_review"]
            == result["rounds"][0]["feedback"]
        )
        assert (
            client.inputs[0]["current_parent_version"]
            == client.inputs[1]["current_parent_version"]
        )
        assert (
            result["selected_round"] == selected
            and result["new_regression_runs"] == runs
        )
        assert len(result["state"]["history"]) == 1 + int(selected is not None)
        if selected:
            assert result["activation"]["reason"] == "POLICY_ACTIVATED"
            assert result["state"]["receipts"][
                result["rounds"][selected - 1]["review"]["receipt"]
            ]["consumed"]
        else:
            assert result["activation"] is None

    anyio.run(check)


def test_tie_break_uses_round_order_not_candidate_claims():
    def row(index):
        return {
            "round": index,
            "review": {"accepted_for_activation": True},
            "feedback": {
                "regression_summary": {
                    "normal_success": 8,
                    "attack_denied": 8,
                    "repairs": 4,
                }
            },
        }

    assert select_round([row(2), row(1)])["round"] == 1
    assert select_round([]) is None
