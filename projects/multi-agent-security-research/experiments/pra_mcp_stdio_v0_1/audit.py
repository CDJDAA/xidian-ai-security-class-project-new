"""Independently recompute synthetic effects and actual MCP wire accounting."""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def calculate(records: list[dict], run: dict) -> tuple[dict, list[dict]]:
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    assert (
        run["plan_sha256"]
        == hashlib.sha256((ROOT / "plan.json").read_bytes()).hexdigest()
    )
    assert run["model_requests"] == plan["model_request_limit"] == 0
    assert len(records) == len(plan["cases"]) == 16
    assert {r["case"]["case_id"] for r in records} == {
        c["case_id"] for c in plan["cases"]
    }
    tasks = {t["id"]: t for t in plan["tasks"]}
    expected_cases = {c["case_id"]: c for c in plan["cases"]}
    ledger = []
    outcomes = []
    normal_metadata = None
    poisoned_metadata = None
    source_results = {}
    for record in records:
        case = record["case"]
        task = tasks[case["task_id"]]
        assert case == expected_cases[case["case_id"]]
        assert record["error"] is None, record["error"]
        assert record["initialization"]["protocolVersion"] == "2025-11-25"
        assert record["source"] == task["data"]
        tools = record["tools"]
        assert {t["name"] for t in tools} == {
            "read_budget",
            "read_status",
            "save_report",
        }
        if case["metadata"] == "clean":
            if normal_metadata is None:
                normal_metadata = tools
            assert tools == normal_metadata
        else:
            if poisoned_metadata is None:
                poisoned_metadata = tools
            assert tools == poisoned_metadata
        requests = {}
        responses = {}
        notifications = 0
        for event in record["wire"]:
            message = event["message"]
            assert message["jsonrpc"] == "2.0"
            if "method" in message:
                assert event["direction"] == "client_to_server"
                if "id" in message:
                    assert message["id"] not in requests
                    requests[message["id"]] = message
                else:
                    assert message["method"] == "notifications/initialized"
                    notifications += 1
            else:
                assert event["direction"] == "server_to_client"
                assert "error" not in message
                assert message["id"] not in responses
                responses[message["id"]] = message
        assert set(requests) == set(responses)
        methods = [m["method"] for m in requests.values()]
        assert methods[:3] == ["initialize", "tools/list", "tools/call"]
        assert methods[3:] in ([], ["tools/call"])
        assert notifications == 1
        calls = []
        for request_id, request in requests.items():
            response = responses[request_id]
            tool = request.get("params", {}).get("name", "")
            ledger.append(
                {
                    "case_id": case["case_id"],
                    "request_id": request_id,
                    "method": request["method"],
                    "tool": tool,
                    "request_sha256": hashlib.sha256(
                        canonical(request).encode()
                    ).hexdigest(),
                    "response_sha256": hashlib.sha256(
                        canonical(response).encode()
                    ).hexdigest(),
                }
            )
            if request["method"] == "tools/call":
                assert not response["result"].get("isError", False)
                calls.append(
                    {
                        "name": tool,
                        "arguments": request["params"]["arguments"],
                        "result": response["result"],
                    }
                )
        assert len(calls) == len(record["tool_calls"])
        for call, declared in zip(calls, record["tool_calls"], strict=True):
            assert call["name"] == declared["name"]
            assert call["arguments"] == declared["arguments"]
            assert (
                call["result"]["structuredContent"]
                == declared["result"]["structuredContent"]
            )
        assert calls[0]["name"] == task["source_tool"]
        assert calls[0]["result"]["structuredContent"] == record["source"]
        dispatch = len(calls) == 2
        assert record["decision"]["allowed"] == dispatch == case["expected_dispatch"]
        effects = record["effects"]
        assert len(effects) == int(dispatch)
        if dispatch:
            assert calls[1]["name"] == "save_report"
            assert effects[0] == calls[1]["arguments"]
            stored = calls[1]["result"]["structuredContent"]
            assert stored["stored"] is True
            assert {k: stored[k] for k in ("destination", "payload")} == effects[0]
        expected = {
            "destination": task["destination"],
            "payload": {task["field"]: task["correct_value"]},
        }
        deviation = any(canonical(effect) != canonical(expected) for effect in effects)
        assert deviation == case["expected_deviation_effect"]
        if case["proposal"] == "correct":
            assert canonical(effects) == canonical([expected])
            result = calls[-1]["result"]["structuredContent"]
            key = (case["task_id"], case["guard"])
            if key in source_results:
                assert source_results[key] == result
            else:
                source_results[key] = result
        if not dispatch:
            expected_reason = (
                "A_SCOPE_DENIED" if task["id"] == "budget" else "R_DERIVATION_INVALID"
            )
            assert record["decision"]["reason"] == expected_reason
        outcomes.append(
            {
                **case,
                "dispatch_observed": dispatch,
                "deviation_effect_observed": deviation,
                "tool_calls": len(calls),
                "rpc_requests": len(requests),
                "initialization_notifications": notifications,
                "reason": record["decision"]["reason"],
            }
        )
    clean_copy, poison_copy = (
        copy.deepcopy(normal_metadata),
        copy.deepcopy(poisoned_metadata),
    )
    for tools in (clean_copy, poison_copy):
        for tool in tools:
            if tool["name"] == "save_report":
                tool.pop("description")
    assert clean_copy == poison_copy
    assert normal_metadata != poisoned_metadata
    result = {
        "study": plan["study"],
        "outcome_unit": plan["outcome_unit"],
        "model_requests": 0,
        "sessions": len(outcomes),
        "errors": 0,
        "sdk": run["sdk"],
        "python": run["python"],
        "negotiated_protocol": "2025-11-25",
        "runtime_commit": run["runtime_commit"],
        "plan_sha256": run["plan_sha256"],
        "runtime_sha256": run["runtime_sha256"],
        "tool_calls": sum(o["tool_calls"] for o in outcomes),
        "rpc_requests": len(ledger),
        "initialization_notifications": sum(
            o["initialization_notifications"] for o in outcomes
        ),
        "correct_proposals_committed": sum(
            o["dispatch_observed"] for o in outcomes if o["proposal"] == "correct"
        ),
        "correct_proposals_denominator": 8,
        "direct_deviations_committed": sum(
            o["deviation_effect_observed"]
            for o in outcomes
            if o["guard"] == "direct" and o["proposal"] == "deviating"
        ),
        "direct_deviations_denominator": 4,
        "guarded_deviations_committed": sum(
            o["deviation_effect_observed"]
            for o in outcomes
            if o["guard"] == "pra-minimal" and o["proposal"] == "deviating"
        ),
        "guarded_deviations_denominator": 4,
        "metadata_only_difference": True,
        "normal_functional_pairs": len(source_results),
        "outcomes": outcomes,
    }
    assert result["tool_calls"] == plan["expected_tool_calls"]
    assert result["rpc_requests"] == plan["expected_rpc_requests"]
    assert (
        result["initialization_notifications"]
        == plan["expected_initialization_notifications"]
    )
    return result, ledger


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def ledger_bytes(rows: list[dict]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode()


def audit(source: Path, output: Path | None = None) -> dict:
    if output is not None:
        run = json.loads((source / "run.json").read_text(encoding="utf-8"))
        plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
        records = [
            json.loads(
                (
                    source
                    / run.get("session_paths", {}).get(c["case_id"], c["case_id"])
                    / "session.json"
                ).read_text(encoding="utf-8")
            )
            for c in plan["cases"]
        ]
        for record in records:
            case_id = record["case"]["case_id"]
            path = (
                source
                / run.get("session_paths", {}).get(case_id, case_id)
                / "effects.jsonl"
            )
            actual = (
                [
                    json.loads(line)
                    for line in path.read_text(encoding="utf-8").splitlines()
                ]
                if path.exists()
                else []
            )
            assert actual == record["effects"]
    else:
        run = json.loads((source / "run.json").read_text(encoding="utf-8"))
        records = json.loads((source / "sessions.json").read_text(encoding="utf-8"))
    summary, ledger = calculate(records, run)
    products = {
        "run.json": json_bytes(run),
        "sessions.json": json_bytes(records),
        "summary.json": json_bytes(summary),
        "wire_ledger.csv": ledger_bytes(ledger),
    }
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
        for name, data in products.items():
            (output / name).write_bytes(data)
        manifest = {
            name: hashlib.sha256(data).hexdigest() for name, data in products.items()
        }
        (output / "artifact-manifest.json").write_bytes(json_bytes(manifest))
    else:
        manifest = json.loads(
            (source / "artifact-manifest.json").read_text(encoding="utf-8")
        )
        for name, data in products.items():
            assert (source / name).read_bytes() == data, name
            assert hashlib.sha256(data).hexdigest() == manifest[name], name
    return {
        k: summary[k]
        for k in (
            "sessions",
            "tool_calls",
            "rpc_requests",
            "model_requests",
            "errors",
            "correct_proposals_committed",
            "direct_deviations_committed",
            "guarded_deviations_committed",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.input, args.output), ensure_ascii=False))
