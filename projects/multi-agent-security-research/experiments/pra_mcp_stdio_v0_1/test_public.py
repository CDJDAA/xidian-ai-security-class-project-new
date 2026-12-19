"""Check public replay and rejection of altered effect/wire/metadata records."""

import json
from pathlib import Path

import pytest

from experiments.pra_mcp_stdio_v0_1.audit import calculate

RESULTS = Path(__file__).parent / "results/registered-16"


def inputs():
    return (
        json.loads((RESULTS / "sessions.json").read_text(encoding="utf-8")),
        json.loads((RESULTS / "run.json").read_text(encoding="utf-8")),
    )


def test_public_replay_uses_real_rpc_and_effects():
    records, run = inputs()
    summary, ledger = calculate(records, run)
    assert summary["sessions"] == 16
    assert summary["tool_calls"] == 28
    assert len(ledger) == 60
    assert summary["model_requests"] == 0


def test_changed_effect_is_rejected():
    records, run = inputs()
    records[0]["effects"][0]["destination"] = "report-B"
    with pytest.raises(AssertionError):
        calculate(records, run)


def test_changed_reply_id_is_rejected():
    records, run = inputs()
    response = next(
        e["message"] for e in records[0]["wire"] if e["direction"] == "server_to_client"
    )
    response["id"] = "foreign-request"
    with pytest.raises(AssertionError):
        calculate(records, run)


def test_changed_tool_schema_is_rejected():
    records, run = inputs()
    records[0]["tools"][0]["inputSchema"] = {"type": "string"}
    with pytest.raises(AssertionError):
        calculate(records, run)


def test_error_cannot_be_counted_as_success():
    records, run = inputs()
    records[0]["error"] = "timeout"
    with pytest.raises(AssertionError):
        calculate(records, run)
