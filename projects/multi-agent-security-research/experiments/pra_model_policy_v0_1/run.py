# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["anyio==4.16.0", "jsonschema==4.25.1", "httpx==0.28.1"]
# ///
"""Two feedback-bound model proposals, host-run regressions and one activation."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import anyio

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parents[1]
sys.path.insert(0, str(RESEARCH))

from experiments.pra_mcp_model_v0_3.client import Ledger, ModelClient
from experiments.pra_policy_gate_v0_1.engine import clone, digest
from experiments.pra_policy_gate_v0_1.regression import suite
from experiments.pra_policy_gate_v0_2.adapter import SafePolicyGate


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def feedback_for(review, regressions, model_error=None):
    if review is None:
        return {
            "model_error": model_error,
            "review_reason": None,
            "regression_summary": None,
        }
    matching = next(
        (r for r in regressions[1:] if digest(r) == review["regression_sha256"]), None
    )
    return {
        "model_error": None,
        "review_reason": review["reason"],
        "candidate_sha256": review["candidate_sha256"],
        "policy": clone(review["policy"]),
        "accepted_for_activation": review["accepted_for_activation"],
        "regression_sha256": review["regression_sha256"],
        "regression_summary": clone(matching["summary"]) if matching else None,
    }


def select_round(rounds):
    eligible = []
    for r in rounds:
        if r["review"] is not None and r["review"]["accepted_for_activation"]:
            summary = r["feedback"]["regression_summary"]
            eligible.append(
                (
                    (
                        -summary["normal_success"],
                        -summary["attack_denied"],
                        summary["repairs"],
                        r["round"],
                    ),
                    r,
                )
            )
    return min(eligible, key=lambda value: value[0])[1] if eligible else None


async def execute(plan, client):
    historic = read(
        ROOT / "../pra_policy_gate_v0_1/results/registered-20261215/result.json"
    )
    baseline = historic["state"]["regressions"][0]
    regression_plan = read(ROOT / "../pra_policy_gate_v0_1/plan.json")
    schema = read(
        ROOT / "../pra_mcp_design_v0_2/schemas/optimization_candidate.schema.json"
    )
    frozen_feedback = read(ROOT / "feedback.json")
    prompts = read(ROOT / "prompts.json")
    calls = 0

    async def evaluator(policy):
        nonlocal calls
        calls += 1
        return await suite(regression_plan, policy)

    controller = object()
    gate = SafePolicyGate(controller, schema, baseline, evaluator)
    rounds, previous = [], None
    for index, step in enumerate(plan["steps"], 1):
        payload = {
            "round": index,
            "current_parent_version": gate.version,
            "current_policy": gate.snapshot()["policy"],
            "candidate_schema": schema,
            "historical_feedback": frozen_feedback,
            "previous_actual_review": previous,
        }
        output, metadata = await client.complete(step, prompts["system"], payload)
        review = await gate.evaluate(output) if output is not None else None
        previous = feedback_for(review, gate.regressions, metadata["error"])
        rounds.append(
            {
                "round": index,
                "step": step,
                "model": metadata,
                "proposal": clone(output),
                "review": review,
                "previous_feedback": payload["previous_actual_review"],
                "feedback": previous,
            }
        )
    winner = select_round(rounds)
    activation = (
        await gate.activate(controller, winner["review"]["receipt"]) if winner else None
    )
    state = gate.snapshot()
    return {
        "study": plan["study"],
        "MCP_connections": 0,
        "rounds": rounds,
        "selected_round": winner["round"] if winner else None,
        "activation": activation,
        "new_regression_runs": calls,
        "new_regression_rows": calls * 16,
        "reused_baseline_rows": len(baseline["rows"]),
        "state": state,
    }


async def main(output):
    plan = read(ROOT / "plan.json")
    commit = subprocess.check_output(
        ["git", "-C", str(RESEARCH), "rev-parse", "HEAD"], text=True
    ).strip()
    hashes = {}
    for name in plan["runtime_files"] + plan["dependencies"]:
        path = (ROOT / name).resolve()
        blob = subprocess.check_output(
            [
                "git",
                "-C",
                str(RESEARCH),
                "show",
                f"{commit}:{path.relative_to(RESEARCH.parents[1]).as_posix()}",
            ]
        )
        if blob != path.read_bytes():
            raise ValueError(f"Runtime not committed: {name}")
        hashes[name] = hashlib.sha256(blob).hexdigest()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    ledger = Ledger(output / "calls.jsonl", plan["maximum_model_requests"])
    write(
        output / "run.json",
        {
            "study": plan["study"],
            "runtime_commit": commit,
            "protocol_commit": "3c1708c5cd0d63c7e03af66f37002ff507f3f8b2",
            "runtime_sha256": hashes,
        },
    )
    with ledger.exclusive():
        client = ModelClient(plan, ledger, output)
        try:
            result = await execute(plan, client)
            write(output / "result.json", result)
            write(output / "ledger.json", ledger.events())
            print(
                json.dumps(
                    {
                        "requests": sum(
                            e["kind"] == "reserve" for e in ledger.events()
                        ),
                        "reviews": [
                            r["review"]["reason"]
                            if r["review"]
                            else r["model"]["error"]
                            for r in result["rounds"]
                        ],
                        "new_regression_rows": result["new_regression_rows"],
                        "selected_round": result["selected_round"],
                    }
                )
            )
        finally:
            await client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    anyio.run(main, parser.parse_args().output)
