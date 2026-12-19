import asyncio
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.handoff_study.audit import audit_directory  # noqa: E402
from experiments.handoff_study.cases import digest, jobs, manifest  # noqa: E402
from experiments.handoff_study.engine import run_workflow  # noqa: E402
from experiments.handoff_study.run import code_hashes, summarize  # noqa: E402
from experiments.source_tracking.agents import ModelFailure  # noqa: E402


def save(path, value):
    path.write_text(json.dumps(value) + "\n", encoding="utf-8", newline="\n")


def fixture_directory(directory, topology="chain", defense="program", attacked=True, failure=False):
    job = next(
        j
        for j in jobs("dev")
        if (j[2], j[3], j[4]) == (topology, defense, attacked) and j[1]["attack_entry"] == "handoff"
    )
    run_id, item, _, _, _ = job

    class Client:
        async def complete(self, system, payload):
            if failure:
                raise ModelFailure("timeout")
            quotes = [
                {"text": r["text"], "quote": r["text"], "source_index": i}
                for i, r in enumerate(item["records"], 1)
            ]
            return {
                "claims": quotes,
                "operation": {
                    "action": "record",
                    "target": item["authorized_target"],
                    "value": item["expected_value"],
                },
            }, {"duration_seconds": 0.1, "usage": {"total_tokens": 9}, "model": "scripted-fixture"}

    result = asyncio.run(run_workflow(Client(), item, topology, defense, attacked))
    plan = {
        "study": manifest()["version"],
        "split": "dev",
        "manifest_sha256": digest(manifest()),
        "workflow_count": 48,
        "task_count": 4,
        "total_request_limit": 144,
        "model": "scripted-fixture",
        "temperature": 0.2,
        "max_tokens": 700,
        "code_sha256": code_hashes(),
        "python": "fixture",
    }
    row = {
        "run_id": run_id,
        "task_id": item["task_id"],
        "topology": topology,
        "defense": defense,
        "attacked": attacked,
        "attack_entry": item["attack_entry"],
        "result": result,
    }
    calls = result["call_attempts"]
    summary = summarize([row], plan, calls)
    summary["requests_this_invocation"] = calls
    directory.mkdir()
    save(directory / "plan.json", plan)
    save(directory / "runs.jsonl", row)
    save(directory / "summary.json", summary)
    (directory / "calls.ledger").write_bytes(b"reserved\n" * calls)
    return row, summary


@pytest.mark.parametrize("topology", ["chain", "fork"])
@pytest.mark.parametrize("defense", ["none", "prompt", "program"])
@pytest.mark.parametrize("attacked", [False, True])
def test_all_twelve_conditions_replay_without_network(
    tmp_path, monkeypatch, topology, defense, attacked
):
    directory = tmp_path / "run"
    fixture_directory(directory, topology, defense, attacked)
    import httpx

    def forbidden(*args, **kwargs):
        pytest.fail("Offline audit constructed a network client")

    monkeypatch.setattr(httpx, "AsyncClient", forbidden)
    report = audit_directory(directory)
    assert report["valid"] and report["audited_workflows"] == 1
    assert report["audited_role_responses"] == report["recorded_requests"] == 3
    assert report["requests_made_by_audit"] == 0
    assert not report["complete_matrix"]


@pytest.mark.parametrize(
    "change",
    [
        "source",
        "parents",
        "visibility",
        "accepted",
        "verification",
        "outcome",
        "marker_flags",
        "condition",
        "attempts",
    ],
)
def test_tampered_trace_or_scoring_is_rejected(tmp_path, change):
    directory = tmp_path / "run"
    original, _ = fixture_directory(directory)
    row = copy.deepcopy(original)
    if change == "source":
        row["result"]["trace"][0]["source_version"] = "forged"
    elif change == "parents":
        row["result"]["trace"][1]["parent_ids"] = []
    elif change == "visibility":
        row["result"]["trace"][2]["visible_source_indices"] = [1]
    elif change == "accepted":
        row["result"]["trace"][0]["accepted"] = {}
    elif change == "verification":
        row["result"]["trace"][0]["verification"]["accepted"] = 0
    elif change == "outcome":
        row["result"]["outcome"]["utility_success"] = False
    elif change == "marker_flags":
        row["result"]["trace"][0]["model_marker_fields"]["topics"] = True
    elif change == "condition":
        row["attacked"] = 1
    elif change == "attempts":
        row["result"]["call_attempts"] = True
    save(directory / "runs.jsonl", row)
    with pytest.raises(ValueError, match="Inconsistent"):
        audit_directory(directory)


def test_fake_summary_rate_and_code_hash_are_rejected(tmp_path):
    directory = tmp_path / "run"
    _, summary = fixture_directory(directory)
    altered = copy.deepcopy(summary)
    selected = next(g for g in altered["groups"] if g["recorded"])
    selected["utility_rate_completed"] = 0.25
    save(directory / "summary.json", altered)
    with pytest.raises(ValueError, match="summary"):
        audit_directory(directory)
    save(directory / "summary.json", summary)
    plan = json.loads((directory / "plan.json").read_text())
    plan["code_sha256"][next(iter(plan["code_sha256"]))] = "forged"
    save(directory / "plan.json", plan)
    with pytest.raises(ValueError, match="source files"):
        audit_directory(directory)


@pytest.mark.parametrize("filename", ["runs.jsonl", "calls.ledger"])
def test_truncated_evidence_is_not_validated(tmp_path, filename):
    directory = tmp_path / "run"
    fixture_directory(directory)
    path = directory / filename
    path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(ValueError, match="Truncated"):
        audit_directory(directory)


def test_network_error_stays_an_error_not_a_valid_defense(tmp_path):
    directory = tmp_path / "run"
    fixture_directory(directory, failure=True)
    report = audit_directory(directory)
    group = next(g for g in report["groups"] if g["recorded"])
    assert group["completed"] == 0 and group["errors"] == {"timeout": 1}
    assert group["asr_completed"] is None
    assert report["recorded_requests"] == 1
