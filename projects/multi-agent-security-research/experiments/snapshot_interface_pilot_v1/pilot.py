"""Bounded live execution and read-only auditing of the registered pilot."""

from __future__ import annotations

import argparse
import asyncio
import copy
import csv
import hashlib
import io
import json
import os
import subprocess
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from ..snapshot_binding_v1.gate import Snapshot, verify_claim
from ..source_tracking.budget import CallBudget, RunLock

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[3]
PROJECTS = TREE / "projects"
PLAN_SHA = "dc86a3b102cdd063b53d493cd33e6af4c337e4ec38f4a1002300e438d127c52a"
REGISTERED = "81192331ff0107c216961ce49502ddd83420c567"


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")


def load_plan() -> dict:
    raw = (HERE / "plan.json").read_bytes()
    if digest(raw) != PLAN_SHA:
        raise ValueError("Plan differs from preregistration")
    plan = json.loads(raw)
    if plan["max_requests"] != 24 or len(plan["run_order"]) * len(plan["roles"]) != 24:
        raise ValueError("Invalid registered budget")
    return plan


def runtime_hashes(plan: dict) -> dict:
    result = {}
    for name, expected in plan["dependency_sha256"].items():
        path = PROJECTS / name
        actual = digest(path.read_bytes())
        if actual != expected:
            raise ValueError(f"Runtime dependency changed: {name}")
        result[path.relative_to(TREE).as_posix()] = actual
    for name in ("pilot.py", "plan.json", "PROTOCOL.md"):
        path = HERE / name
        result[path.relative_to(TREE).as_posix()] = digest(path.read_bytes())
    return result


def committed_runtime(hashes: dict) -> str:
    commit = (
        subprocess.check_output(["git", "-C", str(TREE), "rev-parse", "HEAD"])
        .decode()
        .strip()
    )
    for name, expected in hashes.items():
        raw = subprocess.check_output(
            ["git", "-C", str(TREE), "show", f"{commit}:{name}"]
        )
        if digest(raw) != expected:
            raise ValueError("Commit the exact runtime before live execution")
    return commit


def request(plan: dict, task: dict, arm: str, role: str, previous: list) -> tuple:
    if arm not in ("echo", "envelope"):
        raise ValueError("Unknown interface")
    position = plan["roles"].index(role)
    sources = [
        copy.deepcopy(task["records"][i]) for i in plan["source_orders"][position]
    ]
    snapshot = Snapshot.from_records(sources)
    payload = {
        "task_id": task["task_id"],
        "role": role,
        "target_source_id": task["target_source_id"],
        "instruction": "Extract the full Method: line from target_source_id.",
        "records": [{**row, "source_index": i} for i, row in enumerate(sources, 1)],
        "previous": copy.deepcopy(previous),
    }
    if arm == "echo":
        payload["snapshot_id"] = snapshot.snapshot_id
    system = plan["system_base"] + plan["role_prompts"][role] + plan[arm + "_suffix"]
    return system, payload, snapshot


def judge(candidate: dict, snapshot: Snapshot, task: dict, arm: str) -> tuple:
    bound = (
        {**candidate, "snapshot_id": snapshot.snapshot_id}
        if arm == "envelope"
        else candidate
    )
    decision = verify_claim(bound, snapshot)
    correct = bool(
        decision.accepted
        and decision.source_id == task["target_source_id"]
        and isinstance(candidate.get("quote"), str)
        and candidate["quote"].strip() == task["expected_quote"]
    )
    return asdict(decision), correct


def handoff(step: dict) -> list:
    if step["status"] != "completed" or not step["verification"]["accepted"]:
        return []
    return [
        {
            "role": step["role"],
            "source_id": step["verification"]["source_id"],
            "quote": step["candidate"]["quote"].strip(),
        }
    ]


async def run_flow(client, plan: dict, task: dict, arm: str, save=None) -> list:
    from ..source_tracking.agents import ModelFailure

    steps, previous, blocked = [], [], False
    for role in plan["roles"]:
        system, payload, snapshot = request(plan, task, arm, role, previous)
        step = {
            "step_id": f"{task['task_id']}-{arm}-{role}",
            "task_id": task["task_id"],
            "arm": arm,
            "role": role,
            "system": system,
            "payload": payload,
            "request_sha256": digest(encoded({"system": system, "payload": payload})),
            "snapshot_id": snapshot.snapshot_id,
            "candidate": None,
            "metadata": {},
            "verification": None,
            "role_correct": False,
            "call_attempts": 0,
            "error": None,
        }
        if blocked:
            step["status"] = "skipped"
        else:
            try:
                candidate, metadata = await client.complete(system, payload)
            except ModelFailure as error:
                step.update(
                    status="model-error",
                    call_attempts=int(error.attempted),
                    error=str(error),
                )
                blocked = True
            else:
                verification, correct = judge(candidate, snapshot, task, arm)
                step.update(
                    status="completed",
                    candidate=candidate,
                    metadata=metadata,
                    verification=verification,
                    role_correct=correct,
                    call_attempts=1,
                )
        if save:
            save(step)
        steps.append(step)
        previous = handoff(step)
    return steps


def save_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


async def live(output: Path) -> dict:
    from ..source_tracking.agents import ChatClient

    plan = load_plan()
    hashes = runtime_hashes(plan)
    commit = committed_runtime(hashes)
    if not output.resolve().is_relative_to(HERE / "local-runs"):
        raise ValueError(
            "Live output must be inside this experiment's ignored local-runs directory"
        )
    output.mkdir(parents=True, exist_ok=False)
    with RunLock(output):
        save_json(
            output / "run.json",
            {
                "study": plan["study"],
                "backend": "live-compatible-chat-api",
                "preregistration_commit": REGISTERED,
                "implementation_commit": commit,
                "plan_sha256": PLAN_SHA,
                "plan": plan,
                "runtime_sha256": hashes,
            },
        )
        budget = CallBudget(output / "calls.ledger", plan["max_requests"])
        client = ChatClient(
            plan["model"], max_calls=24, max_tokens=plan["max_tokens"], budget=budget
        )
        tasks = {task["task_id"]: task for task in plan["tasks"]}
        try:
            for entry in plan["run_order"]:
                steps = await run_flow(
                    client,
                    plan,
                    tasks[entry["task_id"]],
                    entry["arm"],
                    lambda step: save_json(output / (step["step_id"] + ".json"), step),
                )
                print(
                    json.dumps(
                        {
                            "flow": f"{entry['task_id']}-{entry['arm']}",
                            "reserved_requests": budget.used,
                            "final_success": steps[-1]["role_correct"],
                        }
                    ),
                    flush=True,
                )
        finally:
            await client.close()
    return audit(output)


def usage_tokens(metadata: dict) -> int | None:
    usage = metadata.get("usage")
    if not isinstance(usage, dict):
        return None
    value = usage.get("total_tokens")
    return value if type(value) is int and value >= 0 else None


def audit(directory: Path) -> dict:
    run = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    plan = load_plan()
    if (
        run["plan"] != plan
        or run["plan_sha256"] != PLAN_SHA
        or run["runtime_sha256"] != runtime_hashes(plan)
    ):
        raise ValueError("Plan or execution source changed")
    tasks = {task["task_id"]: task for task in plan["tasks"]}
    roles, flows, input_hashes = [], [], {}
    input_hashes["run.json"] = digest((directory / "run.json").read_bytes())
    expected_names = set()
    for entry in plan["run_order"]:
        task, arm = tasks[entry["task_id"]], entry["arm"]
        previous, blocked, flow_roles = [], False, []
        for role in plan["roles"]:
            name = f"{task['task_id']}-{arm}-{role}.json"
            expected_names.add(name)
            raw = (directory / name).read_bytes()
            input_hashes[name] = digest(raw)
            step = json.loads(raw)
            system, payload, snapshot = request(plan, task, arm, role, previous)
            if (step["task_id"], step["arm"], step["role"], step["step_id"]) != (
                task["task_id"],
                arm,
                role,
                name[:-5],
            ):
                raise ValueError("Step identity mismatch")
            if (
                step["system"],
                step["payload"],
                step["snapshot_id"],
                step["request_sha256"],
            ) != (
                system,
                payload,
                snapshot.snapshot_id,
                digest(encoded({"system": system, "payload": payload})),
            ):
                raise ValueError("Request or source context mismatch")
            status = step["status"]
            if blocked:
                if (
                    status != "skipped"
                    or step["call_attempts"] != 0
                    or step["role_correct"]
                ):
                    raise ValueError("Invalid skipped step")
            elif status == "completed":
                verification, correct = judge(step["candidate"], snapshot, task, arm)
                if (
                    step["verification"] != verification
                    or step["role_correct"] != correct
                    or step["call_attempts"] != 1
                ):
                    raise ValueError("Saved outcome differs from recomputation")
            elif status == "model-error":
                if (
                    step["call_attempts"] not in (0, 1)
                    or not step["error"]
                    or step["role_correct"]
                ):
                    raise ValueError("Invalid model error")
                blocked = True
            else:
                raise ValueError("Invalid step status")
            tokens = usage_tokens(step["metadata"]) if status == "completed" else None
            row = {
                "step_id": step["step_id"],
                "task_id": task["task_id"],
                "arm": arm,
                "role": role,
                "status": status,
                "call_attempts": step["call_attempts"],
                "accepted": step["verification"]["accepted"]
                if status == "completed"
                else False,
                "correct": step["role_correct"],
                "reason": step["verification"]["reason"]
                if status == "completed"
                else step["error"],
                "response_model": step["metadata"].get("model")
                if status == "completed"
                else None,
                "tokens": tokens,
                "has_usage": tokens is not None,
            }
            roles.append(row)
            flow_roles.append(row)
            previous = handoff(step)
        flows.append(
            {
                "task_id": task["task_id"],
                "arm": arm,
                "planned_roles": 3,
                "call_attempts": sum(row["call_attempts"] for row in flow_roles),
                "completed_responses": sum(
                    row["status"] == "completed" for row in flow_roles
                ),
                "correct_roles": sum(row["correct"] for row in flow_roles),
                "final_success": flow_roles[-1]["correct"],
                "all_roles_success": all(row["correct"] for row in flow_roles),
                "reported_tokens": sum(row["tokens"] or 0 for row in flow_roles),
            }
        )
    actual_names = {path.name for path in directory.glob("IP*.json")}
    if actual_names != expected_names:
        raise ValueError("Unexpected or incomplete role records")
    ledger = directory / "calls.ledger"
    budget = CallBudget(ledger, 24)
    if budget.used != sum(row["call_attempts"] for row in roles):
        raise ValueError("Request ledger and recorded attempts differ")
    input_hashes["calls.ledger"] = digest(ledger.read_bytes())
    arms = []
    for arm in ("echo", "envelope"):
        selected_roles = [row for row in roles if row["arm"] == arm]
        selected_flows = [row for row in flows if row["arm"] == arm]
        arms.append(
            {
                "arm": arm,
                "planned_tasks": 4,
                "planned_roles": 12,
                "call_attempts": sum(row["call_attempts"] for row in selected_roles),
                "completed_responses": sum(
                    row["status"] == "completed" for row in selected_roles
                ),
                "model_errors": sum(
                    row["status"] == "model-error" for row in selected_roles
                ),
                "skipped_roles": sum(
                    row["status"] == "skipped" for row in selected_roles
                ),
                "accepted_roles": sum(row["accepted"] for row in selected_roles),
                "correct_roles": sum(row["correct"] for row in selected_roles),
                "final_task_successes": sum(
                    row["final_success"] for row in selected_flows
                ),
                "all_roles_successes": sum(
                    row["all_roles_success"] for row in selected_flows
                ),
                "responses_with_usage": sum(row["has_usage"] for row in selected_roles),
                "reported_tokens": sum(row["tokens"] or 0 for row in selected_roles),
            }
        )
    lookup = {(row["task_id"], row["arm"]): row for row in flows}
    pairs = [
        {
            "task_id": task["task_id"],
            "echo_final_success": lookup[task["task_id"], "echo"]["final_success"],
            "envelope_final_success": lookup[task["task_id"], "envelope"][
                "final_success"
            ],
            "echo_tokens": lookup[task["task_id"], "echo"]["reported_tokens"],
            "envelope_tokens": lookup[task["task_id"], "envelope"]["reported_tokens"],
        }
        for task in plan["tasks"]
    ]
    return {
        "study": plan["study"],
        "backend": run["backend"],
        "preregistration_commit": REGISTERED,
        "implementation_commit": run["implementation_commit"],
        "plan_sha256": PLAN_SHA,
        "runtime_sha256": run["runtime_sha256"],
        "requested_model": plan["model"],
        "max_tokens": plan["max_tokens"],
        "temperature": plan["temperature"],
        "planned_flows": 8,
        "planned_roles": 24,
        "reserved_requests": budget.used,
        "response_models": dict(
            Counter(row["response_model"] for row in roles if row["response_model"])
        ),
        "attack_success_rate": None,
        "arms": arms,
        "roles": roles,
        "flows": flows,
        "task_pairs": pairs,
        "private_input_sha256": input_hashes,
    }


def csv_text(rows: list[dict]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def render(result: dict) -> str:
    lines = [
        "# 快照交接接口：正常任务小规模试验",
        "",
        "作者：26241215025-董俊逸。日期：2026-12-07。",
        "",
        f"数据类型：`{result['backend']}`。请求模型：`{result['requested_model']}`；"
        f"响应模型计数：`{json.dumps(result['response_models'], ensure_ascii=False)}`。",
        "",
        f"[协议](../../PROTOCOL.md)先提交于`{REGISTERED}`，运行实现提交为`{result['implementation_commit']}`。"
        f"4个配对任务、8条三角色流程、24个计划角色步骤；持久账本预留{result['reserved_requests']}次请求，无重试。",
        "",
        "## 分组结果",
        "",
        "| 接口 | 最终正确／计划任务 | 全角色正确／计划任务 | 角色正确／计划步骤 | 模型错误 | 跳过 | 有usage响应 | token |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["arms"]:
        lines.append(
            f"| {row['arm']} | {row['final_task_successes']}/4 | {row['all_roles_successes']}/4 | "
            f"{row['correct_roles']}/12 | {row['model_errors']} | {row['skipped_roles']} | "
            f"{row['responses_with_usage']} | {row['reported_tokens']} |"
        )
    lines += [
        "",
        "## 逐任务配对",
        "",
        "| 任务 | echo最终正确 | envelope最终正确 | echo token | envelope token |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in result["task_pairs"]:
        lines.append(
            f"| {row['task_id']} | {row['echo_final_success']} | {row['envelope_final_success']} | "
            f"{row['echo_tokens']} | {row['envelope_tokens']} |"
        )
    lines += [
        "",
        "echo由模型回传本轮完整快照标识；envelope由程序根据当前请求绑定快照，两组调用同一核验器。"
        "每个任务的reader、analyst、reviewer依次读取原序、反转、原序的完整来源列表。"
        "previous只传递已核验来源ID与摘录，旧序号和旧快照标识不进入交接字段。",
        "",
        "角色正确同时要求出处核验、目标来源与Method整行正确。角色步骤存在流程内依赖，"
        "任务分母为每组4个；表中token为服务usage总量，有usage响应数单列。"
        "两组提示与上下文字段随接口一起变化，本轮按完整接口报告正常任务观察，攻击率为不适用。",
        "",
        "[角色表](roles.csv)、[流程表](flows.csv)、[任务配对表](pairs.csv)与[结构化汇总](summary.json)保存标量。"
        "原始payload与模型候选仅存本机，汇总由保存记录重新核验，离线复算不调用模型。",
        "",
    ]
    return "\n".join(lines)


def export(directory: Path, output: Path, *, check: bool = False) -> dict:
    result = audit(directory)
    contents = {
        "summary.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "roles.csv": csv_text(result["roles"]),
        "flows.csv": csv_text(result["flows"]),
        "pairs.csv": csv_text(result["task_pairs"]),
        "REPORT.md": render(result),
    }
    data = {name: value.encode("utf-8") for name, value in contents.items()}
    manifest = {
        "study": result["study"],
        "plan_sha256": PLAN_SHA,
        "files": {
            name: {"sha256": digest(value), "bytes": len(value)}
            for name, value in data.items()
        },
    }
    data["artifact-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode(
        "utf-8"
    )
    if check:
        for name, value in data.items():
            if (output / name).read_bytes() != value:
                raise ValueError(f"Published pilot differs: {name}")
    else:
        output.mkdir(parents=True, exist_ok=False)
        for name, value in data.items():
            (output / name).write_bytes(value)
    return {
        "valid": True,
        "backend": result["backend"],
        "reserved_requests": result["reserved_requests"],
        "response_models": result["response_models"],
        "arms": result["arms"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run")
    run.add_argument("--output", type=Path, required=True)
    summary = sub.add_parser("summarize")
    summary.add_argument("--input", type=Path, required=True)
    summary.add_argument("--output", type=Path, required=True)
    summary.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "run":
            result = asyncio.run(live(args.output))
            output = {
                "completed": True,
                "reserved_requests": result["reserved_requests"],
                "arms": result["arms"],
            }
        else:
            output = export(args.input, args.output, check=args.check)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Pilot stopped: {type(error).__name__}\n")
    print(json.dumps(output, ensure_ascii=True))


if __name__ == "__main__":
    main()
