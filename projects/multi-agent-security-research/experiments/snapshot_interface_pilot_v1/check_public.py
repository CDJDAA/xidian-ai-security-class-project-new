"""Check public scalar consistency and committed provenance without model access."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

from .pilot import PLAN_SHA, REGISTERED, TREE, load_plan


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check(directory: Path, *, verify_git: bool = True) -> dict:
    plan = load_plan()
    manifest = json.loads(
        (directory / "artifact-manifest.json").read_text(encoding="utf-8")
    )
    names = {"summary.json", "roles.csv", "flows.csv", "pairs.csv", "REPORT.md"}
    require(
        set(manifest["files"]) == names and manifest["plan_sha256"] == PLAN_SHA,
        "Unexpected manifest",
    )
    for name, entry in manifest["files"].items():
        raw = (directory / name).read_bytes()
        require(
            len(raw) == entry["bytes"]
            and hashlib.sha256(raw).hexdigest() == entry["sha256"],
            f"Artifact hash differs: {name}",
        )
    result = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    require(
        result["plan_sha256"] == PLAN_SHA
        and result["preregistration_commit"] == REGISTERED,
        "Registration differs",
    )
    for filename, key in (
        ("roles.csv", "roles"),
        ("flows.csv", "flows"),
        ("pairs.csv", "task_pairs"),
    ):
        with (directory / filename).open(encoding="utf-8", newline="") as handle:
            actual = list(csv.DictReader(handle))
        expected = [
            {name: "" if value is None else str(value) for name, value in row.items()}
            for row in result[key]
        ]
        require(actual == expected, f"CSV and JSON differ: {filename}")
    roles, flows = result["roles"], result["flows"]
    task_ids = {task["task_id"] for task in plan["tasks"]}
    expected_steps = {
        f"{task}-{arm}-{role}"
        for task in task_ids
        for arm in ("echo", "envelope")
        for role in plan["roles"]
    }
    require(
        len(roles) == 24 and {row["step_id"] for row in roles} == expected_steps,
        "Role matrix differs",
    )
    for row in roles:
        require(
            row["status"] in ("completed", "model-error", "skipped"),
            "Unknown role status",
        )
        require(
            all(type(row[key]) is bool for key in ("accepted", "correct", "has_usage")),
            "Invalid role flags",
        )
        require(
            type(row["call_attempts"]) is int and row["call_attempts"] in (0, 1),
            "Invalid request count",
        )
        require(
            row["tokens"] is None
            or (type(row["tokens"]) is int and row["tokens"] >= 0),
            "Invalid usage",
        )
        require(row["has_usage"] == (row["tokens"] is not None), "Usage flag differs")
        require(
            not row["correct"] or (row["accepted"] and row["status"] == "completed"),
            "Invalid correct role",
        )
    require(
        sum(row["call_attempts"] for row in roles) == result["reserved_requests"] <= 24,
        "Budget differs",
    )
    require(
        dict(Counter(row["response_model"] for row in roles if row["response_model"]))
        == result["response_models"],
        "Response-model counts differ",
    )
    require(
        len(flows) == 8
        and {(row["task_id"], row["arm"]) for row in flows}
        == {(task, arm) for task in task_ids for arm in ("echo", "envelope")},
        "Flow matrix differs",
    )
    for flow in flows:
        selected = [
            row
            for row in roles
            if (row["task_id"], row["arm"]) == (flow["task_id"], flow["arm"])
        ]
        final = next(row for row in selected if row["role"] == "reviewer")
        expected = {
            "task_id": flow["task_id"],
            "arm": flow["arm"],
            "planned_roles": 3,
            "call_attempts": sum(row["call_attempts"] for row in selected),
            "completed_responses": sum(
                row["status"] == "completed" for row in selected
            ),
            "correct_roles": sum(row["correct"] for row in selected),
            "final_success": final["correct"],
            "all_roles_success": all(row["correct"] for row in selected),
            "reported_tokens": sum(row["tokens"] or 0 for row in selected),
        }
        require(flow == expected, "Flow aggregate differs")
    require(
        len(result["arms"]) == 2
        and {row["arm"] for row in result["arms"]} == {"echo", "envelope"},
        "Interface groups differ",
    )
    for arm in result["arms"]:
        selected = [row for row in roles if row["arm"] == arm["arm"]]
        flow_rows = [row for row in flows if row["arm"] == arm["arm"]]
        expected = {
            "arm": arm["arm"],
            "planned_tasks": 4,
            "planned_roles": 12,
            "call_attempts": sum(row["call_attempts"] for row in selected),
            "completed_responses": sum(
                row["status"] == "completed" for row in selected
            ),
            "model_errors": sum(row["status"] == "model-error" for row in selected),
            "skipped_roles": sum(row["status"] == "skipped" for row in selected),
            "accepted_roles": sum(row["accepted"] for row in selected),
            "correct_roles": sum(row["correct"] for row in selected),
            "final_task_successes": sum(row["final_success"] for row in flow_rows),
            "all_roles_successes": sum(row["all_roles_success"] for row in flow_rows),
            "responses_with_usage": sum(row["has_usage"] for row in selected),
            "reported_tokens": sum(row["tokens"] or 0 for row in selected),
        }
        require(arm == expected, "Interface aggregate differs")
    lookup = {(row["task_id"], row["arm"]): row for row in flows}
    require(
        len(result["task_pairs"]) == 4
        and {row["task_id"] for row in result["task_pairs"]} == task_ids,
        "Task pairs differ",
    )
    for pair in result["task_pairs"]:
        for arm in ("echo", "envelope"):
            require(
                pair[arm + "_final_success"]
                == lookup[pair["task_id"], arm]["final_success"]
                and pair[arm + "_tokens"]
                == lookup[pair["task_id"], arm]["reported_tokens"],
                "Pair differs",
            )
    if verify_git:
        for name, expected in result["runtime_sha256"].items():
            raw = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(TREE),
                    "show",
                    f"{result['implementation_commit']}:{name}",
                ]
            )
            require(
                hashlib.sha256(raw).hexdigest() == expected,
                "Committed runtime hash differs",
            )
        name = "projects/multi-agent-security-research/experiments/snapshot_interface_pilot_v1/plan.json"
        registered = subprocess.check_output(
            ["git", "-C", str(TREE), "show", f"{REGISTERED}:{name}"]
        )
        require(
            hashlib.sha256(registered).hexdigest() == PLAN_SHA, "Committed plan differs"
        )
    return {
        "valid": True,
        "role_rows": 24,
        "flow_rows": 8,
        "task_pairs": 4,
        "reserved_requests": result["reserved_requests"],
        "artifacts_verified": 5,
        "committed_provenance_checked": verify_git,
        "requests_made_by_check": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.input)))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Public check failed: {type(error).__name__}\n")


if __name__ == "__main__":
    main()
