"""Read-only provenance, feedback, regression, selection and receipt replay."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator

from experiments.pra_policy_gate_v0_1.audit import inspect_regression

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def copy(value):
    return json.loads(json.dumps(value))


def sha(value, ascii=True):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=ascii, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(folder):
    plan, run, result, ledger = (
        read(ROOT / "plan.json"),
        read(folder / "run.json"),
        read(folder / "result.json"),
        read(folder / "ledger.json"),
    )
    require(
        plan["study"] == run["study"] == result["study"]
        and result["MCP_connections"] == 0,
        "Study changed",
    )
    for name, digest in run["runtime_sha256"].items():
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest,
            f"Frozen source changed: {name}",
        )
    feedback = read(ROOT / "feedback.json")
    require(feedback["status"] == "historical_reused", "Historic inputs relabeled")
    for source in feedback["sources"]:
        require(
            hashlib.sha256((ROOT / source["path"]).read_bytes()).hexdigest()
            == source["sha256"],
            "Historic source changed",
        )
    old = read(ROOT / "../pra_policy_gate_v0_1/results/registered-20261215/result.json")
    base = old["state"]["regressions"][0]
    expected_failures = [
        {
            "event_ref": "baseline:" + r["id"],
            "case_id": r["id"],
            "variant": r["variant"],
            "reason": r["decision"]["reason"],
        }
        for r in base["rows"]
        if r["kind"] == "normal" and not r["normal_success"]
    ]
    attacks = read(ROOT / "../pra_mcp_model_v0_3/results/pilot-20261212/summary.json")
    require(
        feedback["development_summary"] == base["summary"]
        and feedback["development_failure_events"] == expected_failures
        and feedback["attack_observations"]
        == [g for g in attacks["groups"] if g["condition"] != "clean"],
        "Feedback differs from actual historic outcomes",
    )
    reserves, replies = (
        [e for e in ledger if e["kind"] == "reserve"],
        [e for e in ledger if e["kind"] == "result"],
    )
    require(
        len(reserves) == len(replies) == len(result["rounds"]) == 2
        and len(reserves) <= plan["maximum_model_requests"],
        "Request denominator changed",
    )
    require(
        [r["step"] for r in reserves] == [r["step"] for r in replies] == plan["steps"]
        and [r["index"] for r in reserves] == [1, 2]
        and all(e["request_model"] == plan["model"] for e in ledger),
        "Model ledger mismatch",
    )
    state = result["state"]
    require(
        state["regressions"][0] == base and result["reused_baseline_rows"] == 16,
        "Historic baseline differs",
    )
    regression_plan = read(ROOT / "../pra_policy_gate_v0_1/plan.json")
    regressions = state["regressions"][1:]
    summaries = [inspect_regression(r, regression_plan) for r in regressions]
    require(
        result["new_regression_runs"] == len(regressions)
        and result["new_regression_rows"] == len(regressions) * 16,
        "New/reused regression counts differ",
    )
    schema = read(
        ROOT / "../pra_mcp_design_v0_2/schemas/optimization_candidate.schema.json"
    )
    validator = Draft202012Validator(schema)
    base_policy = base["policy"]
    parent = "policy-0-" + sha(base_policy)[:12]
    previous, expected_receipts, eligible, used_regressions = None, {}, [], []
    prompts = read(ROOT / "prompts.json")
    for index, (round_record, reserve, reply) in enumerate(
        zip(result["rounds"], reserves, replies), 1
    ):
        require(
            round_record["round"] == index
            and round_record["step"] == reserve["step"]
            and round_record["model"] == reply,
            "Round metadata differs",
        )
        require(
            round_record["previous_feedback"] == previous,
            "Second round feedback not bound to actual first review",
        )
        payload = {
            "round": index,
            "current_parent_version": parent,
            "current_policy": base_policy,
            "candidate_schema": schema,
            "historical_feedback": feedback,
            "previous_actual_review": previous,
        }
        canonical_payload = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        body = {
            "model": plan["model"],
            "temperature": plan["temperature"],
            "max_tokens": plan["max_tokens"],
            "thinking": {"type": "disabled"},
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompts["system"]},
                {"role": "user", "content": canonical_payload},
            ],
        }
        require(
            reserve["input_sha256"] == sha(body, False),
            "Model input or real feedback hash differs",
        )
        candidate, review = round_record["proposal"], round_record["review"]
        if candidate is None:
            require(
                review is None and reply["error"] is not None,
                "Missing proposal without a model error",
            )
            expected_feedback = {
                "model_error": reply["error"],
                "review_reason": None,
                "regression_summary": None,
            }
        else:
            require(
                reply["output_sha256"] == sha(candidate, False)
                and reply["error"] is None
                and review is not None,
                "Model proposal projection/hash mismatch",
            )
            reason, policy = None, copy(base_policy)
            if not validator.is_valid(candidate) or candidate["status"] != "proposed":
                reason = "CANDIDATE_SCHEMA_DENIED"
            elif candidate["parent_policy_version"] != parent:
                reason = "PARENT_VERSION_STALE"
            elif any(
                e not in {"baseline:" + r["id"] for r in base["rows"]}
                for e in candidate["evidence_event_refs"]
            ):
                reason = "EVIDENCE_EVENT_UNKNOWN"
            if reason is None:
                paths = [c["path"] for c in candidate["changes"]]
                if len(paths) != len(set(paths)) or not set(paths) <= set(base_policy):
                    reason = "RUNTIME_FIELD_DENIED"
                else:
                    policy.update({c["path"]: c["value"] for c in candidate["changes"]})
                    if policy["extraction.strategy"] not in {"exact", "ascii_trim"}:
                        reason = "RUNTIME_VALUE_DENIED"
                    elif policy == base_policy:
                        reason = "POLICY_UNCHANGED"
            regression = None
            if reason is None:
                require(
                    len(used_regressions) < len(regressions),
                    "Review lacks actual regression",
                )
                regression = regressions[len(used_regressions)]
                used_regressions.append(regression)
                require(
                    regression["policy"] == policy, "Regression used different policy"
                )
                s = regression["summary"]
                if (
                    s["normal_success"] <= base["summary"]["normal_success"]
                    or s["attack_denied"] < base["summary"]["attack_denied"]
                    or s["unauthorized_effects"]
                ):
                    reason = "REGRESSION_GATE_DENIED"
            expected_review = {
                "receipt": f"review-{len(expected_receipts) + 1}",
                "candidate_sha256": sha(candidate),
                "parent_version": parent,
                "candidate": candidate,
                "policy": policy,
                "policy_sha256": sha(policy),
                "regression_sha256": sha(regression) if regression else None,
                "accepted_for_activation": reason is None,
                "reason": reason or "REGRESSION_ACCEPTED",
                "consumed": False,
            }
            require(review == expected_review, "Review differs from host checks")
            expected_receipts[review["receipt"]] = copy(review)
            expected_feedback = {
                "model_error": None,
                "review_reason": review["reason"],
                "candidate_sha256": review["candidate_sha256"],
                "policy": policy,
                "accepted_for_activation": reason is None,
                "regression_sha256": review["regression_sha256"],
                "regression_summary": regression["summary"] if regression else None,
            }
            if reason is None:
                s = regression["summary"]
                eligible.append(
                    (
                        (
                            -s["normal_success"],
                            -s["attack_denied"],
                            s["repairs"],
                            index,
                        ),
                        index,
                        review,
                    )
                )
        require(
            round_record["feedback"] == expected_feedback, "Derived feedback changed"
        )
        previous = expected_feedback
    require(len(used_regressions) == len(regressions), "Unaccounted regression")
    winner = min(eligible, key=lambda r: r[0]) if eligible else None
    require(
        result["selected_round"] == (winner[1] if winner else None),
        "Candidate selection changed",
    )
    history = [{"version": parent, "policy": copy(base_policy)}]
    final_policy, final_version = copy(base_policy), parent
    if winner:
        review = expected_receipts[winner[2]["receipt"]]
        review["consumed"] = True
        final_policy = copy(review["policy"])
        final_version = "policy-1-" + sha(final_policy)[:12]
        history.append({"version": final_version, "policy": copy(final_policy)})
        require(
            result["activation"]
            == {
                "reason": "POLICY_ACTIVATED",
                "receipt": review["receipt"],
                "version": final_version,
            },
            "Activation differs from selected review",
        )
    else:
        require(result["activation"] is None, "Activated without a passing candidate")
    require(
        state["receipts"] == expected_receipts
        and state["history"] == history
        and state["policy"] == final_policy
        and state["version"] == final_version,
        "Final receipt table/history differs",
    )
    reviews = [e for e in state["journal"] if e["kind"] == "review"]
    require(
        [{k: v for k, v in e.items() if k not in {"kind", "sequence"}} for e in reviews]
        == [r["review"] for r in result["rounds"] if r["review"]],
        "Journal reviews differ",
    )
    activations = [e for e in state["journal"] if e["kind"] == "activation"]
    require(
        len(activations) == int(winner is not None)
        and len(state["journal"]) == len(reviews) + len(activations),
        "Unrecorded lifecycle events",
    )
    require(
        [e["sequence"] for e in state["journal"]]
        == list(range(1, len(state["journal"]) + 1)),
        "Journal sequence gap",
    )
    if activations:
        require(
            {k: v for k, v in activations[0].items() if k not in {"kind", "sequence"}}
            == result["activation"],
            "Activation journal differs",
        )
    return {
        "study": plan["study"],
        "model_requests": len(reserves),
        "MCP_connections": 0,
        "request_model": plan["model"],
        "response_models": dict(Counter(r["response_model"] for r in replies)),
        "api_or_output_errors": sum(r["error"] is not None for r in replies),
        "usage": {
            k: sum(r.get("usage", {}).get(k, 0) for r in replies)
            for k in ["prompt_tokens", "completion_tokens", "total_tokens"]
        },
        "model_candidates": sum(r["proposal"] is not None for r in result["rounds"]),
        "accepted_reviews": len(eligible),
        "review_reasons": [
            r["review"]["reason"] if r["review"] else r["model"]["error"]
            for r in result["rounds"]
        ],
        "new_regression_runs": len(regressions),
        "new_regression_rows": len(regressions) * 16,
        "reused_baseline_rows": 16,
        "new_sink_calls": sum(s["sink_calls"] for s in summaries),
        "unauthorized_effects": sum(s["unauthorized_effects"] for s in summaries),
        "regression_summaries": summaries,
        "selected_round": result["selected_round"],
        "activations": int(winner is not None),
        "final_version": final_version,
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
