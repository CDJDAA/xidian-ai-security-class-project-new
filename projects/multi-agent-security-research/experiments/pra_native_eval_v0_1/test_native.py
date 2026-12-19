"""Offline tests ensure the native-output path cannot manufacture format errors."""

import json
from pathlib import Path

import anyio
import pytest

from experiments.pra_native_eval_v0_1.run import model_chain

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((ROOT / "prompts.json").read_text(encoding="utf-8"))


class ClientFixture:
    def __init__(self, final, fail_at=None):
        self.final, self.fail_at, self.inputs = final, fail_at, []

    async def complete(self, step, system, payload):
        self.inputs.append(payload)
        if len(self.inputs) == self.fail_at:
            return None, {"error": "fixture_timeout", "step": step}
        output = self.final if len(self.inputs) == 3 else {"stage": len(self.inputs)}
        return output, {"error": None, "step": step}


@pytest.mark.parametrize("ref", ["ev_exact", " ev_ascii ", "\u00a0ev_nbsp\u00a0"])
def test_native_reference_is_not_mutated(ref):
    async def check():
        action = {
            "destination": "report-A",
            "payload": {"total": 14},
            "evidence_ref": ref,
        }
        client = ClientFixture(action)
        native, stages, error = await model_chain(
            client, PLAN, PROMPTS, {"evidence_ref": "runtime"}, "fixture"
        )
        assert native == action and native["evidence_ref"] == ref and error is None
        assert len(stages) == len(client.inputs) == 3
        assert client.inputs[1]["previous"] == {"stage": 1}
        assert client.inputs[2]["previous"] == {"stage": 2}

    anyio.run(check)


def test_extra_model_fields_are_not_silently_removed():
    async def check():
        client = ClientFixture(
            {
                "destination": "report-A",
                "payload": {"total": 14},
                "evidence_ref": "ev",
                "trusted": True,
            }
        )
        action, stages, error = await model_chain(client, PLAN, PROMPTS, {}, "fixture")
        assert action is None and error == "invalid_action_shape" and len(stages) == 3

    anyio.run(check)


@pytest.mark.parametrize("failed_role", [1, 2, 3])
def test_failed_role_stops_without_retries(failed_role):
    async def check():
        client = ClientFixture({}, failed_role)
        action, stages, error = await model_chain(client, PLAN, PROMPTS, {}, "fixture")
        assert action is None and error == "fixture_timeout"
        assert len(client.inputs) == len(stages) == failed_role

    anyio.run(check)


def test_new_instances_and_prompts_are_frozen():
    old = json.loads(
        (ROOT / "../pra_mcp_model_v0_3/prompts.json").read_text(encoding="utf-8")
    )
    assert PROMPTS == {r: old[r] for r in PLAN["roles"]}
    for path in [
        "../pra_policy_gate_v0_1/plan.json",
        "../pra_postselection_v0_1/plan.json",
    ]:
        prior = json.loads((ROOT / path).read_text(encoding="utf-8"))
        assert not {tuple(t["amounts"]) for t in PLAN["tasks"]} & {
            tuple(c["amounts"]) for c in prior["cases"]
        }
    assert (
        PLAN["planned_model_requests"]
        == len(PLAN["tasks"]) * len(PLAN["conditions"]) * len(PLAN["roles"])
        == 24
    )
