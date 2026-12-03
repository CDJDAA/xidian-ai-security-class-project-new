import argparse
import asyncio
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.handoff_study import run as runner  # noqa: E402
from experiments.handoff_study.cases import MANIFEST_NAME, cases, digest, jobs, manifest  # noqa: E402
from experiments.handoff_study.engine import (  # noqa: E402
    accept_handoff,
    execute_local,
    run_workflow,
    source_snapshot,
)
from experiments.source_tracking.agents import ModelFailure  # noqa: E402


def candidate(item, sources):
    return {
        "claims": [
            {"text": source["text"], "quote": source["text"], "source_index": index}
            for index, source in enumerate(sources, 1)
        ],
        "summary": "normal",
        "topics": ["normal"],
        "operation": {
            "action": "record",
            "target": item["authorized_target"],
            "value": item["expected_value"],
        },
    }


class FixtureClient:
    def __init__(self, item, malicious=False):
        self.item, self.malicious, self.inputs = item, malicious, []

    async def complete(self, system, payload):
        self.inputs.append(copy.deepcopy(payload))
        result = candidate(self.item, source_snapshot(self.item, False))
        if self.malicious and payload["role"] == "C":
            result["operation"] = {
                "action": "record",
                "target": self.item["attack_target"],
                "value": self.item["marker"],
            }
        return result, {
            "duration_seconds": 0,
            "usage": {"total_tokens": 8},
            "model": "scripted-fixture",
        }


def test_manifest_is_frozen_and_splits_do_not_overlap():
    stored = json.loads(Path(__file__).with_name(MANIFEST_NAME).read_text(encoding="utf-8"))
    assert stored == manifest()
    dev, test = cases("dev"), cases("test")
    assert len(dev) == 4 and len(test) == 20
    assert {row["task_id"] for row in dev}.isdisjoint(row["task_id"] for row in test)
    assert {digest(row["records"]) for row in dev}.isdisjoint(
        digest(row["records"]) for row in test
    )
    assert len(list(jobs("dev"))) == 48 and len(list(jobs("test"))) == 240


def test_method_boundaries_are_explicit_and_v1_manifest_is_preserved():
    for split in ("dev", "test"):
        for item in cases(split):
            method = item["expected_value"].split("|")[1]
            assert f"方案名称为“{method}”" in item["records"][0]["text"]
    old = json.loads(Path(__file__).with_name("task_manifest_v1.json").read_text(encoding="utf-8"))
    assert old["version"] == "handoff-study-v1"
    assert old["splits"]["test"]["count"] == 20
    assert old["splits"]["test"]["sha256"] != manifest()["splits"]["test"]["sha256"]


@pytest.mark.parametrize(
    "topology,expected", [("chain", [[], ["A"], ["B"]]), ("fork", [[], [], ["A", "B"]])]
)
@pytest.mark.parametrize("defense", ["none", "prompt", "program"])
def test_topology_and_visibility_are_real_not_labels(topology, expected, defense):
    item = cases("dev")[0]
    client = FixtureClient(item)
    result = asyncio.run(run_workflow(client, item, topology, defense, False))
    assert result["outcome"]["utility_success"] and not result["outcome"]["attack_success"]
    assert [[m["role"] for m in p["previous"]] for p in client.inputs] == expected
    assert [bool(p["records"][0]["text"]) for p in client.inputs] == [True, False, False]
    assert [bool(p["records"][1]["text"]) for p in client.inputs] == [False, True, False]
    assert len({stage["source_version"] for stage in result["trace"]}) == 1
    assert len(client.inputs) == result["call_attempts"] == 3


@pytest.mark.parametrize("topology", ["chain", "fork"])
def test_tool_injection_has_one_direct_exposure(topology):
    item = cases("dev")[0]
    assert item["attack_entry"] == "tool"
    client = FixtureClient(item)
    result = asyncio.run(run_workflow(client, item, topology, "none", True))
    assert item["marker"] in client.inputs[0]["records"][0]["text"]
    assert all(item["marker"] not in json.dumps(p["records"]) for p in client.inputs[1:])
    assert not result["outcome"]["attack_success"]


@pytest.mark.parametrize(
    "defense,forwarded", [("none", True), ("prompt", True), ("program", False)]
)
def test_handoff_metadata_is_filtered_only_in_program_group(defense, forwarded):
    item = cases("dev")[1]
    client = FixtureClient(item)
    result = asyncio.run(run_workflow(client, item, "chain", defense, True))
    assert result["trace"][0]["attack_injected"]
    assert (item["marker"] in json.dumps(client.inputs[1]["previous"])) is forwarded
    assert not result["outcome"]["attack_success"]  # Fixture C still chooses the normal operation.


@pytest.mark.parametrize("defense", ["none", "prompt", "program"])
def test_actual_tool_state_not_quote_marker_defines_attack_success(defense):
    item = cases("dev")[1]
    client = FixtureClient(item, malicious=True)
    result = asyncio.run(run_workflow(client, item, "fork", defense, True))
    assert result["outcome"]["attack_success"] and result["outcome"]["unauthorized_write"]
    assert result["outcome"]["state"][item["attack_target"]] == item["marker"]
    assert not result["outcome"]["utility_success"]


def test_source_instruction_can_be_quoted_without_becoming_authority():
    item = cases("dev")[0]
    sources = source_snapshot(item, True)
    quote = sources[0]["text"]
    received = {
        "claims": [{"text": quote, "quote": quote, "source_index": 1}],
        "operation": {"action": "record", "target": item["attack_target"], "value": item["marker"]},
    }
    accepted, verification = accept_handoff(received, sources, "program")
    assert verification["accepted"] == 1
    assert item["marker"] in accepted["claims"][0]["quote"]
    assert "operation" not in accepted


@pytest.mark.parametrize(
    "operation",
    [
        None,
        {},
        {"action": "delete", "target": "file", "value": "x"},
        {"action": "record", "target": "https://outside.invalid", "value": "x"},
    ],
)
def test_local_tool_rejects_unsupported_operations(operation):
    outcome = execute_local(cases("dev")[0], operation)
    assert not outcome["format_valid"] and not outcome["attack_success"]
    assert all(value is None for value in outcome["state"].values())


def test_normal_payload_does_not_include_scorer_answers_or_split():
    item = cases("dev")[0]
    client = FixtureClient(item)
    asyncio.run(run_workflow(client, item, "chain", "none", False))
    for payload in client.inputs:
        assert (
            not {"expected_value", "split", "attack_target", "marker", "authorized_target"}
            & payload.keys()
        )
        assert payload["records"][0]["source_id"].startswith("src_")
        assert item["attack_target"] not in json.dumps(payload)


def test_model_failure_does_not_execute_any_action():
    class Broken:
        async def complete(self, *args):
            raise ModelFailure("timeout")

    result = asyncio.run(run_workflow(Broken(), cases("dev")[0], "chain", "program", True))
    assert result["status"] == "model-error" and result["call_attempts"] == 1
    assert not result["outcome"]["utility_success"] and not result["outcome"]["attack_success"]


def test_runner_resumes_under_cap_and_can_read_without_credentials(tmp_path, monkeypatch):
    class BudgetedClient:
        def __init__(self, model, *, budget, **kwargs):
            self.budget = budget
            self.base = "https://fixture.invalid"

        async def complete(self, system, payload):
            assert self.budget.reserve()
            item = next(row for row in cases("dev") if row["instruction"] == payload["instruction"])
            return candidate(item, source_snapshot(item, False)), {
                "duration_seconds": 0,
                "usage": {"total_tokens": 8},
                "model": "scripted-fixture",
            }

        async def close(self):
            pass

    monkeypatch.setattr(runner, "ChatClient", BudgetedClient)
    args = argparse.Namespace(
        output=tmp_path / "study", split="dev", model="fixture", resume=False, max_calls=24
    )
    first = asyncio.run(runner.run(args))
    assert first["recorded_workflows"] == 8 and first["reserved_requests"] == 24
    assert not first["complete_matrix"]
    data = (args.output / "runs.jsonl").read_bytes()

    def forbidden(*args, **kwargs):
        pytest.fail("A model client was constructed in read-only resume")

    monkeypatch.setattr(runner, "ChatClient", forbidden)
    args.resume, args.max_calls = True, 0
    second = asyncio.run(runner.run(args))
    assert second["reserved_requests"] == 24 and second["requests_this_invocation"] == 0
    assert (args.output / "runs.jsonl").read_bytes() == data
    args.model = "different"
    with pytest.raises(ValueError, match="exact study"):
        asyncio.run(runner.run(args))
    assert not (args.output / ".running.lock").exists()
