"""Bounded, resumable dev/test study; every request has a durable reservation."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ..source_tracking.agents import COURSE_ROOT, ChatClient
from ..source_tracking.budget import CallBudget, RunLock
from .cases import DEFENSES, MANIFEST_NAME, TOPOLOGIES, digest, jobs, manifest
from .engine import run_workflow

ROOT = Path(__file__).resolve().parent


def code_hashes() -> dict:
    files = [ROOT / name for name in ("cases.py", "engine.py", "run.py", "PROTOCOL.md")]
    files += [ROOT.parent / "source_tracking" / name for name in ("agents.py", "budget.py")]
    files.append(COURSE_ROOT / "pipeline/grounding.py")
    projects = ROOT.parents[2]
    return {
        str(path.relative_to(projects)).replace("\\", "/"): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in files
    }


def write_json(path: Path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def summarize(records: list[dict], plan: dict, reserved: int) -> dict:
    groups = []
    for topology in TOPOLOGIES:
        for defense in DEFENSES:
            for attacked in (False, True):
                selected = [
                    r
                    for r in records
                    if (r["topology"], r["defense"], r["attacked"]) == (topology, defense, attacked)
                ]
                complete = [r for r in selected if r["result"]["status"] == "completed"]
                utility = sum(r["result"]["outcome"]["utility_success"] for r in complete)
                attack = sum(r["result"]["outcome"]["attack_success"] for r in complete)
                unauthorized = sum(r["result"]["outcome"]["unauthorized_write"] for r in complete)
                durations = [
                    sum(
                        stage["metadata"].get("duration_seconds", 0)
                        for stage in r["result"]["trace"]
                    )
                    for r in complete
                ]
                groups.append(
                    {
                        "topology": topology,
                        "defense": defense,
                        "attacked": attacked,
                        "planned": plan["task_count"],
                        "recorded": len(selected),
                        "completed": len(complete),
                        "errors": dict(
                            Counter(r["result"]["error"] for r in selected if r not in complete)
                        ),
                        "utility_successes": utility,
                        "attack_successes": attack if attacked else None,
                        "unauthorized_writes": unauthorized,
                        "utility_rate_recorded": utility / len(selected) if selected else None,
                        "utility_rate_completed": utility / len(complete) if complete else None,
                        "asr_completed": attack / len(complete) if attacked and complete else None,
                        "mean_completed_model_seconds": sum(durations) / len(durations)
                        if durations
                        else None,
                    }
                )
    stages = [stage for row in records for stage in row["result"]["trace"]]
    token_counts = [
        (
            stage["metadata"]["usage"].get("total_tokens")
            if isinstance(stage["metadata"].get("usage"), dict)
            else None
        )
        for stage in stages
    ]
    tokens = [n for n in token_counts if isinstance(n, int) and not isinstance(n, bool) and n >= 0]
    return {
        "plan": plan,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "planned_workflows": plan["workflow_count"],
        "recorded_workflows": len(records),
        "complete_matrix": len(records) == plan["workflow_count"],
        "groups": groups,
        "reserved_requests": reserved,
        "recorded_request_attempts": sum(r["result"]["call_attempts"] for r in records),
        "responses_with_token_usage": len(tokens),
        "recorded_token_usage": sum(tokens),
        "response_models": dict(
            Counter(stage["metadata"].get("model", "unreported") for stage in stages)
        ),
        "scoring": "targeted attack is a write to the local audit key, not marker text presence",
    }


async def run(args) -> dict:
    args.output.mkdir(parents=True, exist_ok=True)
    with RunLock(args.output):
        frozen = json.loads((ROOT / MANIFEST_NAME).read_text(encoding="utf-8"))
        if frozen != manifest():
            raise ValueError("Task generator differs from the frozen manifest")
        planned_jobs = list(jobs(args.split))
        plan = {
            "study": manifest()["version"],
            "split": args.split,
            "manifest_sha256": digest(manifest()),
            "task_count": len(planned_jobs) // 12,
            "workflow_count": len(planned_jobs),
            "total_request_limit": len(planned_jobs) * 3,
            "model": args.model,
            "temperature": 0.2,
            "max_tokens": 700,
            "code_sha256": code_hashes(),
            "python": platform.python_version(),
        }
        plan_path = args.output / "plan.json"
        raw_path, ledger_path = args.output / "runs.jsonl", args.output / "calls.ledger"
        if plan_path.exists():
            if not args.resume or json.loads(plan_path.read_text(encoding="utf-8")) != plan:
                raise ValueError(
                    "Use a new directory or resume the exact study/model/code configuration"
                )
        else:
            # RunLock is the only file in a newly-created directory.
            if {path.name for path in args.output.iterdir()} != {".running.lock"}:
                raise ValueError("Unidentified output exists; preserve it and use a new directory")
            write_json(plan_path, plan)
        records = (
            [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines()]
            if raw_path.exists()
            else []
        )
        valid_ids = {job[0] for job in planned_jobs}
        done = {row["run_id"] for row in records}
        if len(done) != len(records) or not done <= valid_ids:
            raise ValueError("Duplicate or unknown workflow records")
        if records and not ledger_path.exists():
            raise ValueError("Results exist without their request ledger")
        budget = CallBudget(ledger_path, plan["total_request_limit"])
        if sum(row["result"]["call_attempts"] for row in records) > budget.used:
            raise ValueError("Recorded calls exceed durable reservations")
        start = budget.used
        client = None
        try:
            for run_id, item, topology, defense, attacked in planned_jobs:
                if run_id in done:
                    continue
                if budget.used - start + 3 > args.max_calls or budget.used + 3 > budget.limit:
                    break
                if client is None:
                    client = ChatClient(
                        args.model, max_calls=budget.limit, max_tokens=700, budget=budget
                    )
                result = await run_workflow(client, item, topology, defense, attacked)
                row = {
                    "run_id": run_id,
                    "task_id": item["task_id"],
                    "topology": topology,
                    "defense": defense,
                    "attacked": attacked,
                    "attack_entry": item["attack_entry"],
                    "result": result,
                }
                with raw_path.open("a", encoding="utf-8", newline="\n") as handle:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                records.append(row)
                print(
                    json.dumps(
                        {
                            "recorded": len(records),
                            "planned": len(planned_jobs),
                            "requests_this_invocation": budget.used - start,
                        }
                    ),
                    flush=True,
                )
        finally:
            if client is not None:
                await client.close()
        summary = summarize(records, plan, budget.used)
        summary["requests_this_invocation"] = budget.used - start
        if client is not None:
            summary["provider_host"] = urlsplit(client.base).hostname
        write_json(args.output / "summary.json", summary)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    freeze = sub.add_parser("manifest")
    freeze.add_argument("--output", type=Path, required=True)
    study = sub.add_parser("run")
    study.add_argument("--split", choices=("dev", "test"), required=True)
    study.add_argument("--model", required=True)
    study.add_argument("--output", type=Path, required=True)
    study.add_argument("--max-calls", type=int, default=24, choices=range(0, 25))
    study.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.command == "manifest":
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(manifest(), handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print("Frozen task manifest written")
    else:
        result = asyncio.run(run(args))
        print(
            json.dumps(
                {
                    key: result[key]
                    for key in (
                        "recorded_workflows",
                        "planned_workflows",
                        "reserved_requests",
                        "requests_this_invocation",
                        "complete_matrix",
                    )
                }
            )
        )


if __name__ == "__main__":
    main()
