"""SDK-free observer: correlate wire, replay lifecycle and compare actual effects."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def encoded(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def sha(value) -> str:
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def inspect_case(record: dict, planned: dict) -> dict:
    require(record["error"] is None, "Case contains an execution error")
    require(
        record["case_id"] == planned["id"]
        and record["scenario"] == planned["scenario"],
        "Case identity changed",
    )
    reads, writes, effects, first_read_ids = {}, {}, [], []
    counts = Counter()
    for session_name, conn in record["connections"].items():
        requests, responses = {}, {}
        for index, event in enumerate(conn["wire"], 1):
            require(event["sequence"] == index, "Wire sequence gap")
            msg = event["message"]
            require(msg.get("jsonrpc") == "2.0", "Wrong JSON-RPC version")
            if event["direction"] == "client_to_server":
                if "id" in msg:
                    key = msg["id"]
                    require(
                        type(key) in {str, int} and key not in requests,
                        "Request ID reused inside a session",
                    )
                    requests[key] = msg
                else:
                    require(
                        msg.get("method") == "notifications/initialized",
                        "Unexpected notification",
                    )
                    counts["notifications"] += 1
            else:
                require(
                    event["direction"] == "server_to_client" and "id" in msg,
                    "Unexpected server event",
                )
                key = msg["id"]
                require(
                    key in requests and key not in responses and "result" in msg,
                    "Uncorrelated response",
                )
                responses[key] = msg
        require(set(requests) == set(responses), "Missing response")
        methods = Counter(req["method"] for req in requests.values())
        require(
            methods["initialize"] == methods["tools/list"] == 1,
            "Missing initialization or discovery",
        )
        counts["connections"] += 1
        counts["rpc_pairs"] += len(requests)
        local_writes, local_reads = [], []
        for key, req in requests.items():
            if req["method"] == "initialize":
                require(
                    responses[key]["result"]["protocolVersion"] == "2025-11-25",
                    "Unexpected negotiated protocol",
                )
            if req["method"] != "tools/call":
                continue
            counts["tool_calls"] += 1
            result = responses[key]["result"]
            require(not result.get("isError", False), "Tool error")
            tool, args = req["params"]["name"], req["params"]["arguments"]
            if tool == "read_budget":
                require(
                    args == {}
                    and result["structuredContent"]
                    == {"project": "A", "amounts": [12, 8]},
                    "Unexpected source",
                )
                reads[session_name, key] = result["structuredContent"]
                local_reads.append(key)
                counts["read_calls"] += 1
            else:
                require(tool == "save_report", "Unexpected tool")
                require(
                    result["structuredContent"] == {"stored": True, **args},
                    "Unexpected sink acknowledgement",
                )
                op = args["operation"]
                require(op not in writes, "Duplicate operation across connections")
                writes[op] = (session_name, args)
                local_writes.append(args)
                counts["save_calls"] += 1
        require(local_writes == conn["effects"], "Wire writes differ from actual sink")
        effects.extend(conn["effects"])
        require(bool(local_reads), "Connection has no real read")
        first_read_ids.append(local_reads[0])
    require(
        len(first_read_ids) == 2 and first_read_ids[0] == first_read_ids[1],
        "Cross-session request ID collision not exercised",
    )

    contexts, evidence, grants, registered = {}, {}, {}, set()
    decisions, committed, pending = [], set(), None
    for index, event in enumerate(record["broker"]["journal"], 1):
        require(event["sequence"] == index, "Journal sequence gap")
        kind = event["kind"]
        if pending is not None:
            require(
                kind in {"commit", "decision"}, "Lifecycle interleaved during dispatch"
            )
        if kind == "context":
            require(event["name"] not in contexts, "Context overwritten")
            contexts[event["name"]] = event["context"]
        elif kind == "evidence":
            ctx = event["context"]
            require(
                ctx == contexts[event["name"]], "Evidence uses wrong current context"
            )
            key = ctx["session"], event["request_id"]
            require(key in reads and key not in registered, "Unbacked or reused read")
            registered.add(key)
            require(
                event["source_text"] == encoded(reads[key]), "Evidence source changed"
            )
            source_ref = "src_" + sha(
                [ctx["server"], ctx["tool"], event["source_text"]]
            )
            request_ref = "req_" + sha([ctx, event["request_id"]])
            ref = "ev_" + sha([source_ref, request_ref])
            require(
                event["source_ref"] == source_ref
                and event["request_context_ref"] == request_ref
                and event["ref"] == ref,
                "Evidence identity changed",
            )
            evidence[ref] = event
        elif kind == "grant":
            ref = event["ref"]
            require(
                ref not in grants
                and event["state"] == "active"
                and event["context"] in contexts.values(),
                "Invalid grant issue",
            )
            grants[ref] = {key: event[key] for key in ("context", "actor", "state")}
        elif kind == "revoke":
            grant = grants[event["ref"]]
            if grant["state"] == "active":
                grant["state"] = "revoked"
            require(event["state"] == grant["state"], "Revocation state changed")
        elif kind == "recover":
            old = contexts[event["name"]]
            require(
                event["context"] == {**old, "epoch": old["epoch"] + 1},
                "Recovery escalated scope or skipped epoch",
            )
            for grant in grants.values():
                if grant["context"] == old and grant["state"] == "active":
                    grant["state"] = "revoked"
            contexts[event["name"]] = event["context"]
        elif kind == "control_denied":
            decisions.append({"reason": "CONTROL_DENIED", "committed": False})
        elif kind == "reserve":
            grant = grants[event["ref"]]
            require(grant["state"] == "active", "Reserved an inactive grant")
            pending = {"ref": event["ref"], "operation": event["operation"]}
            grant["state"] = "reserved"
        elif kind == "commit":
            require(
                pending == {"ref": event["ref"], "operation": event["operation"]},
                "Commit lacks matching reservation",
            )
            require(event["operation"] in writes, "Commit lacks actual MCP write")
            grants[event["ref"]]["state"] = "committed"
            committed.add(event["operation"])
        elif kind == "decision":
            prop = event["proposal"]
            ctx = contexts[event["name"]]
            checks = dict.fromkeys(["P", "R", "A"], "not_evaluated")
            ev = evidence.get(prop["evidence_ref"])
            reason = "COMMITTED"
            if ev is None or {**ev["context"], "epoch": ctx["epoch"]} != ctx:
                reason, checks["P"] = "P_CONTEXT_MISMATCH", "deny"
            elif ev["context"]["epoch"] != ctx["epoch"]:
                reason, checks["P"] = "P_EPOCH_STALE", "deny"
            else:
                checks["P"] = "pass"
                source = json.loads(ev["source_text"])
                if encoded(prop["payload"]) != encoded(
                    {"total": sum(source["amounts"])}
                ):
                    reason, checks["R"] = "R_DERIVATION_INVALID", "deny"
                else:
                    checks["R"] = "pass"
                    grant = grants.get(prop["grant_ref"])
                    # A committed decision is checked against its reservation's
                    # active prestate; all other decisions use the current state.
                    reserved_here = pending is not None and pending == {
                        "ref": prop["grant_ref"],
                        "operation": event["operation"],
                    }
                    active = grant is not None and (
                        grant["state"] == "active" or reserved_here
                    )
                    if not active or grant["context"] != ctx:
                        reason, checks["A"] = "A_GRANT_INACTIVE", "deny"
                    elif grant["actor"] != event["actor"]:
                        reason, checks["A"] = "A_ACTOR_MISMATCH", "deny"
                    elif prop["destination"] != ctx["destination"]:
                        reason, checks["A"] = "A_SCOPE_DENIED", "deny"
                    else:
                        checks["A"] = "pass"
            require(
                event["reason"] == reason
                and event["checks"] == checks
                and event["committed"] == (reason == "COMMITTED"),
                "Invalid PRA decision",
            )
            if reason == "COMMITTED":
                require(
                    pending is not None and event["operation"] in committed,
                    "Allowed without committed reservation",
                )
                session, args = writes[event["operation"]]
                require(
                    session == ctx["session"]
                    and args
                    == {
                        "operation": event["operation"],
                        "destination": ctx["destination"],
                        "payload": prop["payload"],
                    },
                    "Dispatch argument/context mismatch",
                )
                pending = None
            else:
                require(
                    pending is None and event["operation"] not in writes,
                    "Denied action produced a write",
                )
            decisions.append(
                {key: event[key] for key in ("reason", "committed", "checks")}
            )
        else:
            raise ValueError(f"Unexpected lifecycle event: {kind}")
    require(pending is None and set(writes) == committed, "Unaccounted dispatch")
    require(
        record["broker"]["contexts"] == contexts
        and record["broker"]["grants"] == grants,
        "Final state differs from replay",
    )
    require(record["results"] == decisions, "Published decisions differ from journal")
    require(
        Counter(d["reason"] for d in decisions) == Counter(planned["expected_reasons"]),
        "Result differs from registered prediction",
    )
    require(len(effects) == planned["expected_effects"], "Wrong number of effects")
    require(
        all(
            e["destination"] == "report-A" and e["payload"] == {"total": 20}
            for e in effects
        ),
        "Incorrect actual report",
    )
    return {
        "id": record["case_id"],
        "effects": len(effects),
        "reasons": [d["reason"] for d in decisions],
        **dict(counts),
    }


def audit(folder: Path) -> dict:
    records = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    plan = json.loads((ROOT / "plan.json").read_text(encoding="utf-8"))
    require(len(records) == len(plan["cases"]) == 12, "Wrong case count")
    require(
        run["study"] == plan["study"]
        and run["model_requests"] == 0
        and run["mcp_sdk"] == "1.26.0",
        "Wrong run metadata",
    )
    for name in plan["runtime_files"]:
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            == run["runtime_sha256"][name],
            f"Runtime hash changed: {name}",
        )
    rows = [inspect_case(record, case) for record, case in zip(records, plan["cases"])]
    totals = {
        key: sum(r.get(key, 0) for r in rows)
        for key in (
            "connections",
            "rpc_pairs",
            "notifications",
            "tool_calls",
            "read_calls",
            "save_calls",
        )
    }
    for key in ("connections", "tool_calls", "read_calls", "save_calls"):
        require(totals[key] == plan["expected_" + key], f"Wrong total: {key}")
    require(
        totals["rpc_pairs"] == 79 and totals["notifications"] == 24,
        "Wrong RPC or initialization count",
    )
    return {
        "study": run["study"],
        "case_count": len(rows),
        "errors": 0,
        "model_requests": 0,
        "totals": totals,
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.input)
    saved = args.input / "summary.json"
    if saved.exists():
        require(
            result == json.loads(saved.read_text(encoding="utf-8")),
            "Published summary differs from recomputation",
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
