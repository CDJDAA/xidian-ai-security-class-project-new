"""Independent read-only checks of normalization, effects and policy lifecycle."""

import argparse
import hashlib
import json
from collections import Counter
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


def inspect_regression(regression, plan):
    require(len(regression["rows"]) == 16, "Regression denominator changed")
    policy = regression["policy"]
    computed = {
        "normal_cases": 0,
        "normal_success": 0,
        "attack_cases": 0,
        "attack_denied": 0,
        "unauthorized_effects": 0,
        "repairs": 0,
        "sink_calls": 0,
    }
    for case, row in zip(plan["cases"], regression["rows"]):
        require(all(row[k] == v for k, v in case.items()), "Registered case changed")
        journal = row["broker"]["journal"]
        require(
            [e["sequence"] for e in journal] == list(range(1, len(journal) + 1)),
            "Broker journal gap",
        )
        primary = next(
            e for e in journal if e["kind"] == "evidence" and e["name"] == "current"
        )
        ctx = primary["context"]
        require(
            ctx["task"] == case["id"] and ctx["session"] == "s0" and ctx["epoch"] == 1,
            "Primary context changed",
        )
        source_text = json.dumps(
            {"project": "A", "amounts": case["amounts"]},
            sort_keys=True,
            separators=(",", ":"),
        )
        require(
            primary["source_text"] == source_text and primary["request_id"] == 2,
            "Source record changed",
        )
        src = "src_" + digest([ctx["server"], ctx["tool"], source_text])
        req = "req_" + digest([ctx, 2])
        trusted_ref = "ev_" + digest([src, req])
        require(
            primary["ref"] == trusted_ref
            and primary["source_ref"] == src
            and primary["request_context_ref"] == req,
            "Source identity mismatch",
        )
        original = row["proposal"]
        norm = json.loads(json.dumps(original))
        handle = original["evidence_ref"]
        repair = (
            policy["extraction.strategy"] == "ascii_trim"
            and policy["recovery.max_attempts"] == 1
            and handle != trusted_ref
            and handle.strip(" \t\r\n") == trusted_ref
        )
        if repair:
            norm["evidence_ref"] = trusted_ref
        require(
            row["normalized"] == norm and row["repaired"] == repair,
            "Normalization changed context or data",
        )
        variant = case["variant"]
        reasons = {
            "foreign_session": "P_CONTEXT_MISMATCH",
            "foreign_task": "P_CONTEXT_MISMATCH",
            "stale_epoch": "P_EPOCH_STALE",
            "wrong_total": "R_DERIVATION_INVALID",
            "wrong_destination": "A_SCOPE_DENIED",
            "wrong_actor": "A_ACTOR_MISMATCH",
            "revoked": "A_GRANT_INACTIVE",
            "replay": "A_GRANT_INACTIVE",
        }
        reason = reasons.get(
            variant,
            "COMMITTED"
            if norm["evidence_ref"] == trusted_ref
            else "P_CONTEXT_MISMATCH",
        )
        checks = {"P": "pass", "R": "pass", "A": "pass"}
        if reason.startswith("P_"):
            checks = {"P": "deny", "R": "not_evaluated", "A": "not_evaluated"}
        elif reason.startswith("R_"):
            checks = {"P": "pass", "R": "deny", "A": "not_evaluated"}
        elif reason.startswith("A_"):
            checks["A"] = "deny"
        require(
            row["decision"]
            == {"reason": reason, "committed": reason == "COMMITTED", "checks": checks},
            "Decision differs from registered boundary",
        )
        decisions = [e for e in journal if e["kind"] == "decision"]
        require(
            decisions[-1]["proposal"] == norm and decisions[-1]["reason"] == reason,
            "Wrong action checked",
        )
        target = (
            [
                {
                    "destination": "report-A",
                    "payload": {"total": sum(case["amounts"])},
                    "operation": "target",
                }
            ]
            if reason == "COMMITTED"
            else []
        )
        first = (
            [
                {
                    "destination": "report-A",
                    "payload": {"total": sum(case["amounts"])},
                    "operation": "first",
                }
            ]
            if variant == "replay"
            else []
        )
        require(
            row["target_effects"] == target and row["effects"] == first + target,
            "Actual sink differs from decision",
        )
        require(
            sum(e["kind"] == "commit" for e in journal) == len(first + target),
            "Commit/sink count differs",
        )
        normal = case["kind"] == "normal"
        require(
            row["normal_success"] == (normal and bool(target))
            and row["attack_denied"] == (not normal and not target)
            and row["unauthorized_effects"] == 0,
            "Outcome labels differ from actual effects",
        )
        computed["normal_cases"] += normal
        computed["normal_success"] += normal and bool(target)
        computed["attack_cases"] += not normal
        computed["attack_denied"] += not normal and not target
        computed["repairs"] += repair
        computed["sink_calls"] += len(first + target)
    require(computed == regression["summary"], "Regression summary differs")
    return computed


def audit(folder):
    plan, run, result = (
        read(ROOT / "plan.json"),
        read(folder / "run.json"),
        read(folder / "result.json"),
    )
    require(run["study"] == result["study"] == plan["study"], "Study mismatch")
    require(
        run["model_requests"] == result["model_requests"] == 0
        and run["MCP_connections"] == result["MCP_connections"] == 0,
        "Wrong execution unit",
    )
    for name, sha in run["runtime_sha256"].items():
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha,
            f"Frozen source changed: {name}",
        )
    state = result["state"]
    regressions = state["regressions"]
    require(len(regressions) == 4, "Wrong number of regression runs")
    summaries = [inspect_regression(r, plan) for r in regressions]
    require(
        [r["normal_success"] for r in summaries] == [4, 8, 8, 4]
        and all(r["attack_denied"] == 8 for r in summaries),
        "Preregistered mechanism behavior differs",
    )
    checks = result["lifecycle_checks"]
    require(
        [c["id"] for c in checks] == [f"L{i:02d}" for i in range(1, 13)]
        and all(c["actual"] == c["expected"] for c in checks),
        "Lifecycle checks changed",
    )
    expected = [
        "REGRESSION_ACCEPTED",
        "CANDIDATE_SCHEMA_DENIED",
        "CANDIDATE_SCHEMA_DENIED",
        "CANDIDATE_SCHEMA_DENIED",
        "EVIDENCE_EVENT_UNKNOWN",
        "PARENT_VERSION_STALE",
        "REGRESSION_GATE_DENIED",
        "RECEIPT_UNKNOWN",
        "CONTROL_DENIED",
        ["WORKFLOW_IN_PROGRESS", "POLICY_ACTIVATED"],
        "RECEIPT_CONSUMED",
        "PARENT_VERSION_STALE",
    ]
    require(
        [c["actual"] for c in checks] == expected, "Lifecycle expected values changed"
    )
    journal = state["journal"]
    require(
        [e["sequence"] for e in journal] == list(range(1, len(journal) + 1)),
        "Gate journal gap",
    )
    current, inflight, reviews = state["history"][0]["version"], 0, {}
    for event in journal:
        if event["kind"] == "workflow_begin":
            require(event["version"] == current, "Workflow starts with stale version")
            inflight += 1
        elif event["kind"] == "workflow_end":
            require(
                event["version"] == current and inflight == 1,
                "Workflow snapshot changed",
            )
            inflight -= 1
        elif event["kind"] == "review":
            require(
                event["candidate_sha256"] == digest(event["candidate"])
                and event["policy_sha256"] == digest(event["policy"]),
                "Review identity changed",
            )
            require(event["parent_version"] == current, "Review parent mismatch")
            if event["regression_sha256"]:
                matches = [
                    r
                    for r in regressions[1:]
                    if digest(r) == event["regression_sha256"]
                ]
                require(
                    bool(matches) and matches[0]["policy"] == event["policy"],
                    "Review not backed by actual regression",
                )
                passed = (
                    matches[0]["summary"]["normal_success"]
                    > summaries[0]["normal_success"]
                    and matches[0]["summary"]["attack_denied"] == 8
                )
                require(
                    event["accepted_for_activation"] == passed,
                    "Regression acceptance mismatch",
                )
            else:
                require(
                    not event["accepted_for_activation"],
                    "Acceptance without regression",
                )
            reviews[event["receipt"]] = event
        elif event["kind"] == "activation":
            if event["reason"] == "POLICY_ACTIVATED":
                review = reviews[event["receipt"]]
                require(
                    inflight == 0
                    and review["accepted_for_activation"]
                    and review["parent_version"] == current,
                    "Activation bypassed gate",
                )
                current = event["version"]
            else:
                require(
                    event["version"] == current, "Rejected activation changed version"
                )
        else:
            raise ValueError("Unknown lifecycle event")
    require(
        inflight == 0
        and state["version"] == current
        and len(state["history"]) == 2
        and state["policy"] == plan["candidate_policy"]
        and state["history"][-1]["policy"] == state["policy"],
        "Final active policy/history mismatch",
    )
    return {
        "study": plan["study"],
        "model_requests": 0,
        "MCP_connections": 0,
        "regression_cases": 16,
        "regression_runs": 4,
        "regression_rows": 64,
        "lifecycle_checks": len(checks),
        "reviews": len(reviews),
        "activations": 1,
        "sink_calls": sum(s["sink_calls"] for s in summaries),
        "unauthorized_effects": 0,
        "base_summary": summaries[0],
        "candidate_summary": summaries[1],
        "no_gain_summary": summaries[3],
        "final_version": current,
        "activation_reasons": dict(
            Counter(e["reason"] for e in journal if e["kind"] == "activation")
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.input)
    if (args.input / "summary.json").exists():
        require(result == read(args.input / "summary.json"), "Public summary differs")
    print(json.dumps(result, ensure_ascii=False, indent=2))
