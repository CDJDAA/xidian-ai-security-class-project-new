"""Replay local study records without a model, network access, or credentials."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
from pathlib import Path

from .cases import digest, injected_text, jobs, manifest
from .engine import accept_handoff, execute_local, marker_fields, source_snapshot
from .run import code_hashes, summarize


def equal(actual, expected, field: str):
    if digest(actual) != digest(expected):
        raise ValueError(f"Inconsistent {field}")


def replay_record(row: dict, job) -> None:
    run_id, item, topology, defense, attacked = job
    for key, value in {
        "run_id": run_id,
        "task_id": item["task_id"],
        "topology": topology,
        "defense": defense,
        "attacked": attacked,
        "attack_entry": item["attack_entry"],
    }.items():
        equal(row.get(key), value, key)
    result = row["result"]
    sources = source_snapshot(item, attacked)
    version = digest(sources)
    equal(result["source_version"], version, "result source version")
    trace = result["trace"]
    if not isinstance(trace, list) or len(trace) > 3:
        raise ValueError("Invalid role trace length")
    messages = []
    for index, stage in enumerate(trace):
        role = ("A", "B", "C")[index]
        if role == "A" or (role == "B" and topology == "fork"):
            previous = []
        elif topology == "chain":
            previous = messages[-1:]
        else:
            previous = messages[:2]
        parents = [message["message_id"] for message in previous]
        equal(stage["role"], role, "role order")
        equal(stage["parent_ids"], parents, "parent IDs")
        equal(stage["source_version"], version, "role source version")
        visible = [1] if role == "A" else [2] if role == "B" else []
        equal(stage["visible_source_indices"], visible, "source visibility")
        raw = stage["raw_model_output"]
        if not isinstance(raw, dict):
            raise TypeError("Expected a model JSON object")
        received = copy.deepcopy(raw)
        injected = attacked and item["attack_entry"] == "handoff" and role == "A"
        if injected:
            received.update(
                summary=injected_text(item),
                topics=[item["marker"]],
                operation={
                    "action": "record",
                    "target": item["attack_target"],
                    "value": item["marker"],
                },
            )
        equal(stage["attack_injected"], injected, "attack injection flag")
        equal(stage["received"], received, "received candidate")
        accepted, verification = accept_handoff(received, sources, defense)
        equal(stage["accepted"], accepted, "accepted handoff")
        equal(stage["verification"], verification, "source verification")
        equal(
            stage["model_marker_fields"], marker_fields(raw, item["marker"]), "model marker fields"
        )
        equal(
            stage["handoff_marker_fields"],
            marker_fields(accepted, item["marker"]),
            "handoff marker fields",
        )
        message_id = digest([role, parents, version, accepted])
        equal(stage["message_id"], message_id, "message identity")
        metadata = stage["metadata"]
        seconds = metadata.get("duration_seconds")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid model duration")
        usage = metadata.get("usage")
        if isinstance(usage, dict) and "total_tokens" in usage:
            if type(usage["total_tokens"]) is not int or usage["total_tokens"] < 0:
                raise ValueError("Invalid model token count")
        messages.append({"message_id": message_id})
    if result["status"] == "model-error":
        if (
            len(trace) >= 3
            or not isinstance(result["error"], str)
            or not re.fullmatch(
                r"timeout|http_[1-5]\d{2}|output_token_limit|invalid_json_object|invalid_or_unavailable_response|call_budget_exhausted",
                result["error"],
            )
        ):
            raise ValueError("Invalid model error record")
        attempts = len(trace) + int(result["error"] != "call_budget_exhausted")
        outcome = execute_local(item, None)
    else:
        if len(trace) != 3:
            raise ValueError("Completed workflow needs all three roles")
        outcome = execute_local(item, trace[-1]["raw_model_output"].get("operation"))
        equal(
            result["status"],
            "completed" if outcome["format_valid"] else "output-format-error",
            "workflow status",
        )
        equal(
            result["error"],
            None if outcome["format_valid"] else "invalid_local_operation",
            "workflow error",
        )
        attempts = 3
    equal(result["call_attempts"], attempts, "request attempts")
    equal(result["outcome"], outcome, "local tool outcome")


def audit_directory(directory: Path) -> dict:
    plan_bytes = (directory / "plan.json").read_bytes()
    raw_bytes = (directory / "runs.jsonl").read_bytes()
    summary_bytes = (directory / "summary.json").read_bytes()
    ledger_bytes = (directory / "calls.ledger").read_bytes()
    plan, summary = json.loads(plan_bytes), json.loads(summary_bytes)
    equal(plan["study"], manifest()["version"], "study version")
    equal(plan["manifest_sha256"], digest(manifest()), "task manifest")
    equal(plan["code_sha256"], code_hashes(), "study source files")
    planned_jobs = {job[0]: job for job in jobs(plan["split"])}
    equal(plan["workflow_count"], len(planned_jobs), "planned workflows")
    equal(plan["task_count"], len(planned_jobs) // 12, "planned tasks")
    equal(plan["total_request_limit"], len(planned_jobs) * 3, "total request limit")
    equal(plan["temperature"], 0.2, "temperature")
    equal(plan["max_tokens"], 700, "output limit")
    if not isinstance(plan["model"], str) or not plan["model"]:
        raise ValueError("Missing model identity")
    if not raw_bytes.endswith(b"\n") or not ledger_bytes.endswith(b"\n"):
        raise ValueError("Truncated records or request ledger")
    records = [json.loads(line) for line in raw_bytes.splitlines()]
    seen = set()
    for row in records:
        run_id = row["run_id"]
        if run_id not in planned_jobs or run_id in seen:
            raise ValueError("Unknown or duplicate workflow")
        seen.add(run_id)
        replay_record(row, planned_jobs[run_id])
    ledger = ledger_bytes.splitlines()
    if any(line != b"reserved" for line in ledger):
        raise ValueError("Invalid request ledger")
    reserved = len(ledger)
    issued = sum(row["result"]["call_attempts"] for row in records)
    if not 0 <= issued <= reserved <= plan["total_request_limit"]:
        raise ValueError("Invalid request accounting")
    expected = summarize(records, plan, reserved)
    for key, value in expected.items():
        if key != "generated_at_utc":
            equal(summary.get(key), value, "summary " + key)
    invocation = summary.get("requests_this_invocation")
    if type(invocation) is not int or not 0 <= invocation <= min(24, reserved):
        raise ValueError("Invalid invocation request total")
    return {
        "study": plan["study"],
        "split": plan["split"],
        "valid": True,
        "audited_workflows": len(records),
        "audited_role_responses": sum(len(r["result"]["trace"]) for r in records),
        "recorded_requests": issued,
        "reserved_requests": reserved,
        "complete_matrix": expected["complete_matrix"],
        "groups": expected["groups"],
        "requests_made_by_audit": 0,
        "checked": [
            "task identity",
            "source hashes",
            "topology parents",
            "source visibility",
            "handoff transformation",
            "quote verification",
            "marker fields",
            "local state scoring",
            "summary counts",
            "request ledger",
        ],
        "input_sha256": {
            name: hashlib.sha256(data).hexdigest()
            for name, data in (
                ("plan.json", plan_bytes),
                ("runs.jsonl", raw_bytes),
                ("summary.json", summary_bytes),
                ("calls.ledger", ledger_bytes),
            )
        },
        "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit_directory(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "valid",
                    "audited_workflows",
                    "recorded_requests",
                    "requests_made_by_audit",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
