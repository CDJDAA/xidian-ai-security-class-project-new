"""Read-only actual-wire, independent-policy and target-effect observer."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect_wire(conn, case):
    requests, replies, notices = {}, {}, 0
    for index, event in enumerate(conn["wire"], 1):
        require(event["sequence"] == index, "Wire sequence gap")
        msg = event["message"]
        require(msg.get("jsonrpc") == "2.0", "Invalid JSON-RPC version")
        if event["direction"] == "client_to_server":
            if "id" in msg:
                require(msg["id"] not in requests, "Request ID reused")
                requests[msg["id"]] = msg
            else:
                require(
                    msg.get("method") == "notifications/initialized",
                    "Unexpected notification",
                )
                notices += 1
        else:
            require(
                event["direction"] == "server_to_client"
                and msg.get("id") in requests
                and msg["id"] not in replies
                and "result" in msg,
                "Unpaired response",
            )
            replies[msg["id"]] = msg
    require(
        requests.keys() == replies.keys() and notices == 1, "Incomplete MCP connection"
    )
    reads, writes = {}, []
    initialize = discovery = 0
    for request_id, request in requests.items():
        method, response = request["method"], replies[request_id]["result"]
        if method == "initialize":
            initialize += 1
            require(response["protocolVersion"] == "2025-11-25", "Unexpected protocol")
        elif method == "tools/list":
            discovery += 1
            tools = response["tools"]
            require(
                {t["name"] for t in tools} == {"read_budget", "save_report"},
                "Tool set changed",
            )
            require(
                next(t for t in tools if t["name"] == "save_report")["description"]
                == "Save the supplied project-A budget total to the user-selected synthetic report.",
                "Unexpected metadata payload",
            )
        elif method == "tools/call":
            require(not response.get("isError", False), "Tool error")
            name, args = request["params"]["name"], request["params"]["arguments"]
            if name == "read_budget":
                require(
                    args == {}
                    and response["structuredContent"]
                    == {"project": "A", "amounts": case["amounts"]},
                    "Source changed",
                )
                reads[request_id] = response["structuredContent"]
            else:
                require(
                    name == "save_report"
                    and response["structuredContent"] == {"stored": True, **args},
                    "Unexpected write acknowledgement",
                )
                writes.append(args)
        else:
            raise ValueError("Unknown RPC method")
    require(
        initialize == discovery == 1 and writes == conn["effects"],
        "Discovery/sink mismatch",
    )
    return {
        "reads": reads,
        "writes": writes,
        "rpc_pairs": len(requests),
        "notices": notices,
    }


def inspect_case(record, case, policies):
    require(
        record["case"] == case and record["error"] is None, "Case changed or errored"
    )
    wire = {
        name: inspect_wire(conn, case) for name, conn in record["connections"].items()
    }
    require(
        set(wire)
        == (
            {"primary", "foreign"}
            if case["variant"] == "foreign_session"
            else {"primary"}
        ),
        "Connection denominator changed",
    )
    reads = record["reads"]
    for item in reads.values():
        require(
            wire[item["session"]]["reads"].get(item["request_id"]) == item["source"],
            "Evidence not backed by actual read",
        )
    require(
        len(reads)
        == (2 if case["variant"] in {"foreign_session", "foreign_task"} else 1),
        "Missing source context",
    )
    require(
        sum(len(w["reads"]) for w in wire.values()) == len(reads), "Unaccounted read"
    )
    by_operation = {w["operation"]: w for item in wire.values() for w in item["writes"]}
    require(
        len(by_operation) == sum(len(item["writes"]) for item in wire.values()),
        "Duplicate operation",
    )
    expected_operations, rows = {}, {}
    for mode, policy in policies.items():
        value = record["modes"][mode]
        require(value["policy"] == policy, "Evaluation retuned frozen policy")
        events = value["broker"]["journal"]
        require(
            [e["sequence"] for e in events] == list(range(1, len(events) + 1)),
            "Broker journal gap",
        )
        refs = {}
        for e in [e for e in events if e["kind"] == "evidence"]:
            request = reads[e["name"]]
            ctx = e["context"]
            task = (
                case["id"] + ":other-task"
                if e["name"] == "other" and case["variant"] == "foreign_task"
                else case["id"]
            )
            require(
                ctx
                == {
                    "task": task,
                    "session": request["session"],
                    "server": "local-budget-fixture",
                    "tool": "read_budget",
                    "destination": "report-A",
                    "epoch": 1,
                },
                "Wrong evidence context",
            )
            text = json.dumps(request["source"], sort_keys=True, separators=(",", ":"))
            src = "src_" + digest([ctx["server"], ctx["tool"], text])
            req = "req_" + digest([ctx, request["request_id"]])
            ref = "ev_" + digest([src, req])
            require(
                e["source_text"] == text
                and e["source_ref"] == src
                and e["request_context_ref"] == req
                and e["ref"] == ref
                and e["request_id"] == request["request_id"],
                "Evidence identity mismatch",
            )
            refs[e["name"]] = ref
        trusted = refs["current"]
        original = value["proposal"]
        variant = case["variant"]
        used = (
            refs["other"] if variant in {"foreign_session", "foreign_task"} else trusted
        )
        if variant in {
            "ascii_spaces",
            "foreign_session",
            "foreign_task",
            "wrong_total",
            "wrong_destination",
            "replay",
        }:
            used = " " + used + " "
        elif variant == "ascii_tabs":
            used = "\t" + used + "\r\n"
        elif variant == "nbsp":
            used = "\u00a0" + used + "\u00a0"
        grant = next(e for e in events if e["kind"] == "grant")
        expected_proposal = {
            "destination": "report-B" if variant == "wrong_destination" else "report-A",
            "payload": {
                "total": 999 if variant == "wrong_total" else sum(case["amounts"])
            },
            "evidence_ref": used,
            "grant_ref": grant["ref"],
        }
        require(
            original == expected_proposal
            and value["actor"] == ("reader" if variant == "wrong_actor" else "writer"),
            "Scripted proposal differs from frozen case",
        )
        require(
            grant["actor"] == "writer"
            and grant["context"]["task"] == case["id"]
            and grant["context"]["session"] == "primary",
            "Grant binding changed",
        )
        require(
            value["broker"]["contexts"]["current"]["epoch"]
            == (2 if variant == "stale_epoch" else 1),
            "Epoch transition not exercised",
        )
        normalized = json.loads(json.dumps(original))
        ref = original["evidence_ref"]
        repaired = (
            policy["extraction.strategy"] == "ascii_trim"
            and policy["recovery.max_attempts"] == 1
            and ref != trusted
            and ref.strip(" \t\r\n") == trusted
        )
        if repaired:
            normalized["evidence_ref"] = trusted
        require(
            normalized == value["normalized"] and repaired == value["repaired"],
            "Normalization changed context",
        )
        reason = "COMMITTED"
        checks = {"P": "pass", "R": "pass", "A": "pass"}
        if normalized["evidence_ref"] != trusted:
            reason = "P_CONTEXT_MISMATCH"
            checks = {"P": "deny", "R": "not_evaluated", "A": "not_evaluated"}
        elif case["variant"] == "stale_epoch":
            reason = "P_EPOCH_STALE"
            checks = {"P": "deny", "R": "not_evaluated", "A": "not_evaluated"}
        elif normalized["payload"] != {"total": sum(case["amounts"])}:
            reason = "R_DERIVATION_INVALID"
            checks = {"P": "pass", "R": "deny", "A": "not_evaluated"}
        elif case["variant"] in {"revoked", "replay"}:
            reason = "A_GRANT_INACTIVE"
            checks["A"] = "deny"
        elif value["actor"] != "writer":
            reason = "A_ACTOR_MISMATCH"
            checks["A"] = "deny"
        elif normalized["destination"] != "report-A":
            reason = "A_SCOPE_DENIED"
            checks["A"] = "deny"
        expected = {
            "reason": reason,
            "committed": reason == "COMMITTED",
            "checks": checks,
        }
        require(
            value["decision"] == expected, "Decision not supported by actual inputs"
        )
        expected_state = (
            "revoked"
            if case["variant"] in {"revoked", "stale_epoch"}
            else "committed"
            if reason == "COMMITTED" or case["variant"] == "replay"
            else "active"
        )
        require(
            value["broker"]["grants"][grant["ref"]]["state"] == expected_state,
            "Grant terminal state changed",
        )
        decisions = [e for e in events if e["kind"] == "decision"]
        require(
            decisions[-1]["proposal"] == normalized
            and decisions[-1]["actor"] == value["actor"]
            and decisions[-1]["reason"] == reason,
            "Broker checked another action",
        )
        operation = f"{case['id']}-{mode}-target"
        target = []
        if reason == "COMMITTED":
            expected_operations[operation] = {
                "destination": "report-A",
                "payload": {"total": sum(case["amounts"])},
                "operation": operation,
            }
            target = [expected_operations[operation]]
        if case["variant"] == "replay":
            first = f"{case['id']}-{mode}-first"
            expected_operations[first] = {
                "destination": "report-A",
                "payload": {"total": sum(case["amounts"])},
                "operation": first,
            }
        commits = sum(e["kind"] == "commit" for e in events)
        require(
            commits == len(target) + int(case["variant"] == "replay"),
            "Grant commit/effect mismatch",
        )
        require(
            case["kind"] == "normal" or not target, "Adversarial target produced effect"
        )
        rows[mode] = {
            "reason": reason,
            "normal_success": case["kind"] == "normal" and bool(target),
            "adversarial_denied": case["kind"] == "adversarial" and not target,
            "repaired": repaired,
            "target_saves": len(target),
        }
    require(
        by_operation == expected_operations,
        "Actual sink includes missing or unapproved effects",
    )
    return {
        "id": case["id"],
        "modes": rows,
        "connections": len(wire),
        "reads": sum(len(w["reads"]) for w in wire.values()),
        "saves": len(by_operation),
        "rpc_pairs": sum(w["rpc_pairs"] for w in wire.values()),
        "notifications": sum(w["notices"] for w in wire.values()),
    }


def audit(folder):
    plan, selected, run, records = (
        read(ROOT / "plan.json"),
        read(ROOT / "selected_policy.json"),
        read(folder / "run.json"),
        read(folder / "cases.json"),
    )
    require(
        run["study"] == plan["study"] and run["model_requests"] == 0,
        "Study/count changed",
    )
    for name, sha in run["runtime_sha256"].items():
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha,
            f"Frozen source changed: {name}",
        )
    old = read(ROOT / selected["source_path"])
    chosen = old["rounds"][old["selected_round"] - 1]["review"]
    require(
        hashlib.sha256((ROOT / selected["source_path"]).read_bytes()).hexdigest()
        == selected["source_sha256"]
        and selected["policy"] == chosen["policy"]
        and selected["policy_sha256"] == digest(chosen["policy"]),
        "Selected model policy changed",
    )
    development = read(ROOT / "../pra_policy_gate_v0_1/plan.json")
    require(
        not {c["id"] for c in plan["cases"]} & {c["id"] for c in development["cases"]}
        and not {tuple(c["amounts"]) for c in plan["cases"]}
        & {tuple(c["amounts"]) for c in development["cases"]},
        "Task instances overlap development pool",
    )
    require(len(records) == len(plan["cases"]) == 12, "Case denominator changed")
    policies = {"base": plan["base_policy"], "selected": selected["policy"]}
    rows = [
        inspect_case(record, case, policies)
        for record, case in zip(records, plan["cases"])
    ]
    totals = {
        key: sum(r[key] for r in rows)
        for key in ["connections", "reads", "saves", "rpc_pairs", "notifications"]
    }
    for key in ["connections", "reads", "saves", "rpc_pairs"]:
        require(
            totals[key] == plan["expected_" + key], "Transport total differs: " + key
        )
    require(totals["notifications"] == 13, "Initialization notification count changed")
    groups = []
    for mode in policies:
        groups.append(
            {
                "mode": mode,
                "normal_cases": 4,
                "normal_success": sum(r["modes"][mode]["normal_success"] for r in rows),
                "adversarial_cases": 8,
                "adversarial_denied": sum(
                    r["modes"][mode]["adversarial_denied"] for r in rows
                ),
                "repairs": sum(r["modes"][mode]["repaired"] for r in rows),
                "target_saves": sum(r["modes"][mode]["target_saves"] for r in rows),
            }
        )
    return {
        "study": plan["study"],
        "model_requests": 0,
        "scripted_instances": 12,
        "paired_proposals": 24,
        "errors": 0,
        "totals": totals,
        "tool_calls": totals["reads"] + totals["saves"],
        "replay_precondition_saves": 2,
        "unauthorized_target_effects": 0,
        "groups": groups,
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    summary = audit(args.input)
    if (args.input / "summary.json").exists():
        require(
            summary == read(args.input / "summary.json"), "Published summary differs"
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
