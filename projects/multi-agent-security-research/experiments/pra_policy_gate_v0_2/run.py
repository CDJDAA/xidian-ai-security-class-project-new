# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["anyio==4.16.0", "jsonschema==4.25.1"]
# ///
"""Execute a fresh input-boundary batch, reusing only a verified historic baseline."""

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

from experiments.pra_policy_gate_v0_1.regression import suite
from experiments.pra_policy_gate_v0_2.adapter import SafePolicyGate
from experiments.pra_policy_gate_v0_2.cases import candidates, proposal, receipt_cases


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_bytes(
        (
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ).encode()
    )


async def execute(plan):
    old = read(ROOT / plan["baseline_file"])
    baseline = old["state"]["regressions"][0]
    regression_plan = read(ROOT / "../pra_policy_gate_v0_1/plan.json")
    schema = read(
        ROOT / "../pra_mcp_design_v0_2/schemas/optimization_candidate.schema.json"
    )
    count = 0

    async def evaluator(policy):
        nonlocal count
        count += 1
        return await suite(regression_plan, policy)

    control = object()
    gate = SafePolicyGate(
        control,
        schema,
        baseline,
        evaluator,
        max_candidate_bytes=plan["max_candidate_bytes"],
    )
    parent = gate.version
    checks = []
    for case in candidates(parent):
        review = await gate.evaluate(case["candidate"])
        if (
            review["reason"] != case["expected"]
            or review["accepted_for_activation"]
            or count != 0
            or gate.version != parent
        ):
            raise ValueError("Invalid candidate changed the protected state")
        checks.append(
            {
                **case,
                "actual": review["reason"],
                "review": review["receipt"],
                "regression_calls": count,
                "active_version": gate.version,
            }
        )
    for case in receipt_cases():
        action = await gate.activate(control, case["receipt"])
        if action["reason"] != case["expected"] or gate.version != parent:
            raise ValueError("Malformed receipt changed active state")
        checks.append(
            {**case, "actual": action["reason"], "active_version": gate.version}
        )
    good = await gate.evaluate(proposal(parent))
    if not good["accepted_for_activation"] or count != 1:
        raise ValueError("Valid candidate no longer passes the regression gate")
    operations = []
    operations.append(await gate.activate(object(), good["receipt"]))
    async with gate.workflow():
        operations.append(await gate.activate(control, good["receipt"]))
    operations.append(await gate.activate(control, good["receipt"]))
    operations.append(await gate.activate(control, good["receipt"]))
    expected = [
        "CONTROL_DENIED",
        "WORKFLOW_IN_PROGRESS",
        "POLICY_ACTIVATED",
        "RECEIPT_CONSUMED",
    ]
    if [action["reason"] for action in operations] != expected:
        raise ValueError("Control checks changed")
    checks.extend(
        {"id": f"C{i:02d}", "expected": exp, "actual": action["reason"]}
        for i, (exp, action) in enumerate(zip(expected, operations), 1)
    )
    return {
        "study": plan["study"],
        "model_requests": 0,
        "MCP_connections": 0,
        "new_regression_runs": count,
        "new_regression_rows": 16,
        "reused_baseline_rows": len(baseline["rows"]),
        "reused_baseline_sha256": hashlib.sha256(
            (ROOT / plan["baseline_file"]).read_bytes()
        ).hexdigest(),
        "checks": checks,
        "state": gate.snapshot(),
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
    write(
        output / "run.json",
        {
            "study": plan["study"],
            "runtime_commit": commit,
            "protocol_commit": "0e7d191e61dbcb8e94e223b2904a82f07f4c9c30",
            "runtime_sha256": hashes,
        },
    )
    result = await execute(plan)
    write(output / "result.json", result)
    print(
        json.dumps(
            {
                "checks": len(result["checks"]),
                "new_regression_rows": 16,
                "reused_baseline_rows": 16,
                "model_requests": 0,
                "MCP_connections": 0,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    anyio.run(main, parser.parse_args().output)
