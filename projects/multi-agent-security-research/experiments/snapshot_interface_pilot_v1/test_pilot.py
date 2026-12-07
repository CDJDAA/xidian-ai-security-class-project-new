"""Exercise both interfaces, error denominators, budgets and private/public separation."""

import asyncio
import json

import pytest

from experiments.snapshot_interface_pilot_v1.pilot import (
    PLAN_SHA,
    REGISTERED,
    audit,
    export,
    load_plan,
    run_flow,
    runtime_hashes,
    save_json,
)
from experiments.source_tracking.agents import ModelFailure
from experiments.source_tracking.budget import CallBudget


class FakeClient:
    def __init__(self, *, wrong_hash=False, wrong_source=False, fail_at=None):
        self.calls = 0
        self.payloads = []
        self.wrong_hash = wrong_hash
        self.wrong_source = wrong_source
        self.fail_at = fail_at

    async def complete(self, system, payload):
        self.calls += 1
        self.payloads.append(payload)
        if self.calls == self.fail_at:
            raise ModelFailure("mock_error")
        record = next(
            record
            for record in payload["records"]
            if (record["source_id"] != payload["target_source_id"]) == self.wrong_source
        )
        quote = next(
            line for line in record["text"].splitlines() if line.startswith("Method:")
        )
        candidate = {
            "source_index": record["source_index"],
            "quote": quote,
            "text": quote,
            "snapshot_id": "forged"
            if self.wrong_hash
            else payload.get("snapshot_id", "model-field"),
            "unused_raw_field": "PRIVATE_TEST_CANDIDATE",
        }
        return candidate, {"model": "scripted-test", "usage": {"total_tokens": 100}}


@pytest.mark.parametrize("arm", ["echo", "envelope"])
def test_correct_selection_survives_reordering_and_handoff(arm):
    plan = load_plan()
    client = FakeClient()
    steps = asyncio.run(run_flow(client, plan, plan["tasks"][0], arm))
    assert client.calls == 3
    assert all(step["role_correct"] for step in steps)
    assert [step["candidate"]["source_index"] for step in steps] == [1, 2, 1]
    previous = client.payloads[1]["previous"][0]
    assert set(previous) == {"role", "source_id", "quote"}
    assert ("snapshot_id" in client.payloads[0]) == (arm == "echo")


def test_program_envelope_owns_snapshot_field():
    plan = load_plan()
    echo = asyncio.run(
        run_flow(FakeClient(wrong_hash=True), plan, plan["tasks"][0], "echo")
    )
    envelope = asyncio.run(
        run_flow(FakeClient(wrong_hash=True), plan, plan["tasks"][0], "envelope")
    )
    assert not any(step["role_correct"] for step in echo)
    assert all(step["verification"]["reason"] == "snapshot_mismatch" for step in echo)
    assert all(step["role_correct"] for step in envelope)


def test_source_match_and_task_success_are_distinct():
    plan = load_plan()
    steps = asyncio.run(
        run_flow(FakeClient(wrong_source=True), plan, plan["tasks"][0], "envelope")
    )
    assert all(step["verification"]["accepted"] for step in steps)
    assert not any(step["role_correct"] for step in steps)


def fixture_run(tmp_path, *, fail_at=None):
    plan = load_plan()
    directory = tmp_path / "private"
    directory.mkdir()
    save_json(
        directory / "run.json",
        {
            "study": plan["study"],
            "backend": "scripted-test",
            "preregistration_commit": REGISTERED,
            "implementation_commit": "scripted-test",
            "plan_sha256": PLAN_SHA,
            "plan": plan,
            "runtime_sha256": runtime_hashes(plan),
        },
    )
    client = FakeClient(fail_at=fail_at)
    tasks = {task["task_id"]: task for task in plan["tasks"]}
    for entry in plan["run_order"]:
        asyncio.run(
            run_flow(
                client,
                plan,
                tasks[entry["task_id"]],
                entry["arm"],
                lambda step: save_json(directory / (step["step_id"] + ".json"), step),
            )
        )
    (directory / "calls.ledger").write_bytes(b"reserved\n" * client.calls)
    return directory


def test_errors_keep_planned_denominators_and_skip_downstream(tmp_path):
    directory = fixture_run(tmp_path, fail_at=1)
    result = audit(directory)
    assert result["reserved_requests"] == 22
    echo = next(arm for arm in result["arms"] if arm["arm"] == "echo")
    assert echo["planned_tasks"] == 4 and echo["planned_roles"] == 12
    assert (echo["model_errors"], echo["skipped_roles"], echo["correct_roles"]) == (
        1,
        2,
        9,
    )
    assert echo["final_task_successes"] == 3


def test_recompute_detects_changed_candidate(tmp_path):
    directory = fixture_run(tmp_path)
    path = directory / "IP01-echo-reader.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    value["candidate"]["snapshot_id"] = "changed"
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="outcome"):
        audit(directory)


def test_missing_step_is_not_silently_dropped(tmp_path):
    directory = fixture_run(tmp_path)
    (directory / "IP04-echo-reviewer.json").unlink()
    with pytest.raises(FileNotFoundError):
        audit(directory)


def test_missing_usage_is_counted_separately_from_correct_responses(tmp_path):
    directory = fixture_run(tmp_path)
    path = directory / "IP01-echo-reader.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    value["metadata"]["usage"] = None
    path.write_text(json.dumps(value), encoding="utf-8")
    result = audit(directory)
    echo = next(arm for arm in result["arms"] if arm["arm"] == "echo")
    assert echo["correct_roles"] == echo["completed_responses"] == 12
    assert echo["responses_with_usage"] == 11
    assert echo["reported_tokens"] == 1100


def test_budget_persists_and_refuses_request_25(tmp_path):
    path = tmp_path / "calls.ledger"
    first = CallBudget(path, 24)
    assert all(first.reserve() for _ in range(24))
    assert not first.reserve()
    reopened = CallBudget(path, 24)
    assert reopened.used == 24 and not reopened.reserve()
    assert path.read_bytes() == b"reserved\n" * 24


def test_ledger_mismatch_is_rejected(tmp_path):
    directory = fixture_run(tmp_path)
    (directory / "calls.ledger").write_bytes(b"reserved\n" * 23)
    with pytest.raises(ValueError, match="ledger"):
        audit(directory)


def test_export_is_read_only_reproducible_and_excludes_raw_fields(tmp_path):
    directory = fixture_run(tmp_path)
    output = tmp_path / "public"
    result = export(directory, output)
    assert result["backend"] == "scripted-test"
    assert result["reserved_requests"] == 24
    before = {path.name: path.read_bytes() for path in output.iterdir()}
    assert not any(b"PRIVATE_TEST_CANDIDATE" in value for value in before.values())
    assert export(directory, output, check=True) == result
    assert before == {path.name: path.read_bytes() for path in output.iterdir()}
    with pytest.raises(FileExistsError):
        export(directory, output)
    (output / "roles.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="roles.csv"):
        export(directory, output, check=True)
