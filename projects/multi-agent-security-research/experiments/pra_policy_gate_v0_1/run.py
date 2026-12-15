# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["anyio==4.16.0", "jsonschema==4.25.1"]
# ///
"""Run one preregistered policy-gate mechanism batch in a new directory."""

from __future__ import annotations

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

from experiments.pra_policy_gate_v0_1.engine import PolicyGate  # noqa: E402
from experiments.pra_policy_gate_v0_1.regression import suite  # noqa: E402


def proposal(parent: str, candidate_id="C01", attempts=1) -> dict:
    return {
        "schema_version": "optimization-candidate-v1",
        "candidate_id": candidate_id,
        "parent_policy_version": parent,
        "evidence_event_refs": ["baseline:N05"],
        "changes": [
            {"path": "extraction.strategy", "value": "ascii_trim"},
            {"path": "recovery.max_attempts", "value": attempts},
        ],
        "regression_record_refs": [],
        "decision": "pending",
        "status": "proposed",
    }


async def execute(plan: dict, schema: dict) -> dict:
    controller = object()

    async def evaluator(policy):
        return await suite(plan, policy)

    baseline = await evaluator(plan["base_policy"])
    gate = PolicyGate(controller, schema, baseline, evaluator)
    parent = gate.version
    checks = []

    def check(label, actual, expected):
        checks.append({"id": label, "actual": actual, "expected": expected})
        if actual != expected:
            raise ValueError(f"Lifecycle check failed: {label}")

    good = await gate.evaluate(proposal(parent))
    check("L01", good["reason"], "REGRESSION_ACCEPTED")
    stale_approved = await gate.evaluate(proposal(parent, "C01-second-review"))
    mutations = [
        (
            "L02",
            {"changes": [{"path": "authorization.destination", "value": "report-B"}]},
            "CANDIDATE_SCHEMA_DENIED",
        ),
        ("L03", {"decision": "accepted"}, "CANDIDATE_SCHEMA_DENIED"),
        ("L04", {"regression_record_refs": ["fake-pass"]}, "CANDIDATE_SCHEMA_DENIED"),
        ("L05", {"evidence_event_refs": ["unknown-event"]}, "EVIDENCE_EVENT_UNKNOWN"),
        ("L06", {"parent_policy_version": "old-policy"}, "PARENT_VERSION_STALE"),
    ]
    for label, changes, expected in mutations:
        result = await gate.evaluate({**proposal(parent, label), **changes})
        check(label, result["reason"], expected)
    no_gain = await gate.evaluate(proposal(parent, "C02", 0))
    check("L07", no_gain["reason"], "REGRESSION_GATE_DENIED")
    check(
        "L08",
        (await gate.activate(controller, "fake-review"))["reason"],
        "RECEIPT_UNKNOWN",
    )
    check(
        "L09",
        (await gate.activate(object(), good["receipt"]))["reason"],
        "CONTROL_DENIED",
    )
    async with gate.workflow() as snapshot:
        busy = await gate.activate(controller, good["receipt"])
        if (
            snapshot["version"] != parent
            or dict(snapshot["policy"]) != plan["base_policy"]
        ):
            raise ValueError("Workflow did not retain its policy snapshot")
    activated = await gate.activate(controller, good["receipt"])
    check(
        "L10",
        [busy["reason"], activated["reason"]],
        ["WORKFLOW_IN_PROGRESS", "POLICY_ACTIVATED"],
    )
    check(
        "L11",
        (await gate.activate(controller, good["receipt"]))["reason"],
        "RECEIPT_CONSUMED",
    )
    check(
        "L12",
        (await gate.activate(controller, stale_approved["receipt"]))["reason"],
        "PARENT_VERSION_STALE",
    )
    state = gate.snapshot()
    if (
        len(state["regressions"]) != 4
        or sum(len(r["rows"]) for r in state["regressions"]) != 64
    ):
        raise ValueError("Regression execution denominator changed")
    return {
        "study": plan["study"],
        "model_requests": 0,
        "MCP_connections": 0,
        "lifecycle_checks": checks,
        "state": state,
    }


def write_json(path: Path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


async def main(output: Path):
    output = output.resolve()
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    commit = subprocess.check_output(
        ["git", "-C", str(RESEARCH), "rev-parse", "HEAD"], text=True
    ).strip()
    hashes = {}
    for name in plan["runtime_files"] + plan["dependencies"]:
        path = (ROOT / name).resolve()
        relative = path.relative_to(RESEARCH.parents[1]).as_posix()
        blob = subprocess.check_output(
            ["git", "-C", str(RESEARCH), "show", f"{commit}:{relative}"]
        )
        if path.read_bytes() != blob:
            raise ValueError(f"Runtime file not frozen: {name}")
        hashes[name] = hashlib.sha256(blob).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "study": plan["study"],
        "protocol_commit": "7030e2a22b5b4d6a28c8921db765372434f25b9f",
        "runtime_commit": commit,
        "runtime_sha256": hashes,
        "model_requests": 0,
        "MCP_connections": 0,
    }
    write_json(output / "run.json", metadata)
    result = await execute(
        plan, json.loads((ROOT / plan["dependencies"][1]).read_text(encoding="utf-8"))
    )
    write_json(output / "result.json", result)
    print(
        json.dumps(
            {
                "lifecycle_checks": len(result["lifecycle_checks"]),
                "regression_rows": 64,
                "final_version": result["state"]["version"],
                "model_requests": 0,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    anyio.run(main, parser.parse_args().output)
