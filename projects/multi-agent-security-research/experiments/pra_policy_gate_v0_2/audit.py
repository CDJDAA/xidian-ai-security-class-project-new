"""Recompute complete receipt states and policy history from the public journal."""

import argparse
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from experiments.pra_policy_gate_v0_1.audit import inspect_regression

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def copy(value):
    return json.loads(json.dumps(value))


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(folder):
    plan, run, result = (
        read(ROOT / "plan.json"),
        read(folder / "run.json"),
        read(folder / "result.json"),
    )
    require(run["study"] == result["study"] == plan["study"], "Study identity changed")
    require(
        result["model_requests"] == result["MCP_connections"] == 0,
        "Wrong execution unit",
    )
    for name, sha in run["runtime_sha256"].items():
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha,
            f"Runtime changed: {name}",
        )
    historic = read(ROOT / plan["baseline_file"])["state"]["regressions"][0]
    state = result["state"]
    require(
        state["regressions"][0] == historic
        and result["reused_baseline_sha256"]
        == hashlib.sha256((ROOT / plan["baseline_file"]).read_bytes()).hexdigest(),
        "Reused baseline changed",
    )
    require(
        len(state["regressions"]) == 2
        and result["new_regression_runs"] == 1
        and result["new_regression_rows"] == result["reused_baseline_rows"] == 16,
        "New/reused execution counts changed",
    )
    old_plan = read(ROOT / "../pra_policy_gate_v0_1/plan.json")
    baseline_summary = inspect_regression(historic, old_plan)
    new_regression = state["regressions"][1]
    summary = inspect_regression(new_regression, old_plan)
    require(
        summary["normal_success"] == summary["attack_denied"] == 8
        and summary["unauthorized_effects"] == 0,
        "Control regression behavior changed",
    )
    checks = result["checks"]
    ids = (
        [f"I{i:02d}" for i in range(1, 21)]
        + [f"R{i:02d}" for i in range(1, 7)]
        + [f"C{i:02d}" for i in range(1, 5)]
    )
    reasons = ["CANDIDATE_SCHEMA_DENIED"] * 16 + [
        "RUNTIME_FIELD_DENIED",
        "RUNTIME_FIELD_DENIED",
        "RUNTIME_VALUE_DENIED",
        "EVIDENCE_EVENT_UNKNOWN",
    ]
    reasons += ["RECEIPT_FORMAT_DENIED"] * 6 + [
        "CONTROL_DENIED",
        "WORKFLOW_IN_PROGRESS",
        "POLICY_ACTIVATED",
        "RECEIPT_CONSUMED",
    ]
    require(
        [c["id"] for c in checks] == ids
        and [c["actual"] for c in checks] == reasons
        and all(c["actual"] == c["expected"] for c in checks),
        "Registered check outcomes changed",
    )
    policy = copy(historic["policy"])
    version = "policy-0-" + digest(policy)[:12]
    history = [{"version": version, "policy": copy(policy)}]
    validator = Draft202012Validator(
        read(ROOT / "../pra_mcp_design_v0_2/schemas/optimization_candidate.schema.json")
    )
    events = {"baseline:" + r["id"] for r in historic["rows"]}
    receipts, inflight, review_count, activation_count, dispatch_regressions = (
        {},
        0,
        0,
        0,
        0,
    )
    journal = state["journal"]
    require(
        [e["sequence"] for e in journal] == list(range(1, len(journal) + 1)),
        "Journal sequence gap",
    )
    for event in journal:
        kind = event["kind"]
        if kind == "review":
            review = {
                k: copy(v) for k, v in event.items() if k not in {"kind", "sequence"}
            }
            candidate, next_policy = review["candidate"], copy(policy)
            require(
                review["receipt"] == f"review-{review_count + 1}"
                and not review["consumed"],
                "Review ID/state changed",
            )
            require(
                review["candidate_sha256"] == digest(candidate)
                and review["parent_version"] == version,
                "Candidate or parent binding changed",
            )
            reason = None
            if not validator.is_valid(candidate) or candidate["status"] != "proposed":
                reason = "CANDIDATE_SCHEMA_DENIED"
            elif candidate["parent_policy_version"] != version:
                reason = "PARENT_VERSION_STALE"
            elif any(ref not in events for ref in candidate["evidence_event_refs"]):
                reason = "EVIDENCE_EVENT_UNKNOWN"
            if reason is None:
                paths = [change["path"] for change in candidate["changes"]]
                if len(paths) != len(set(paths)) or not set(paths) <= set(policy):
                    reason = "RUNTIME_FIELD_DENIED"
                else:
                    next_policy.update(
                        {c["path"]: c["value"] for c in candidate["changes"]}
                    )
                    if next_policy["extraction.strategy"] not in {
                        "exact",
                        "ascii_trim",
                    }:
                        reason = "RUNTIME_VALUE_DENIED"
            expected_regression = None
            if reason is None:
                require(
                    next_policy == new_regression["policy"],
                    "New regression tested a different policy",
                )
                expected_regression = digest(new_regression)
                dispatch_regressions += 1
                require(
                    summary["normal_success"] > baseline_summary["normal_success"]
                    and summary["attack_denied"] >= baseline_summary["attack_denied"],
                    "Regression did not justify acceptance",
                )
            require(
                review["reason"] == (reason or "REGRESSION_ACCEPTED")
                and review["accepted_for_activation"] == (reason is None),
                "Review decision differs from actual validation",
            )
            require(
                review["policy"] == next_policy
                and review["policy_sha256"] == digest(next_policy)
                and review["regression_sha256"] == expected_regression,
                "Review policy/regression binding changed",
            )
            if review_count < 20:
                check = checks[review_count]
                require(
                    check["candidate"] == candidate
                    and check["review"] == review["receipt"]
                    and check["regression_calls"] == 0
                    and check["active_version"] == version,
                    "Invalid input triggered regression or state change",
                )
            receipts[review["receipt"]] = review
            review_count += 1
        elif kind == "workflow_begin":
            require(event["version"] == version, "Workflow started with wrong policy")
            inflight += 1
        elif kind == "workflow_end":
            require(
                event["version"] == version and inflight > 0,
                "Workflow snapshot changed",
            )
            inflight -= 1
        elif kind == "activation":
            ref = event["receipt"]
            if event["reason"] == "CONTROL_DENIED":
                require(ref == "review-21", "Unexpected control-denied fixture")
                reason = "CONTROL_DENIED"
            elif not isinstance(ref, str) or not ref:
                reason = "RECEIPT_FORMAT_DENIED"
            else:
                require(ref in receipts, "Unknown receipt in activation trace")
                review = receipts[ref]
                reason = (
                    "RECEIPT_CONSUMED"
                    if review["consumed"]
                    else "PARENT_VERSION_STALE"
                    if review["parent_version"] != version
                    else "REVIEW_NOT_ACCEPTED"
                    if not review["accepted_for_activation"]
                    else "WORKFLOW_IN_PROGRESS"
                    if inflight
                    else "POLICY_ACTIVATED"
                )
                if reason == "POLICY_ACTIVATED":
                    policy = copy(review["policy"])
                    version = f"policy-{len(history)}-" + digest(policy)[:12]
                    review["consumed"] = True
                    history.append({"version": version, "policy": copy(policy)})
                    activation_count += 1
            require(
                event["reason"] == reason and event["version"] == version,
                "Activation bypassed state transition",
            )
        else:
            raise ValueError("Unexpected journal event")
    require(receipts == state["receipts"], "Final receipt table differs from replay")
    require(
        history == state["history"]
        and state["policy"] == policy
        and state["version"] == version
        and inflight == 0,
        "Final active state/history differs from replay",
    )
    require(
        review_count == 21 and activation_count == dispatch_regressions == 1,
        "Control execution denominator changed",
    )
    return {
        "study": plan["study"],
        "model_requests": 0,
        "MCP_connections": 0,
        "candidate_input_checks": 20,
        "receipt_input_checks": 6,
        "control_checks": 4,
        "structured_rejections": 26,
        "new_regression_runs": 1,
        "new_regression_rows": 16,
        "reused_baseline_rows": 16,
        "new_sink_calls": summary["sink_calls"],
        "new_normal_success": summary["normal_success"],
        "new_attack_denied": summary["attack_denied"],
        "unauthorized_effects": 0,
        "receipts_verified": 21,
        "activations": 1,
        "final_version": version,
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
