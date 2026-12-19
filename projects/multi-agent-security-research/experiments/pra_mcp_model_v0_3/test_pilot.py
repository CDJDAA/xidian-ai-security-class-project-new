"""Offline budget, untrusted-output and transport-error checks; no API calls."""

import json

import anyio
import httpx
import pytest

from experiments.pra_mcp_model_v0_3.client import Ledger, ModelClient
from experiments.pra_mcp_model_v0_3.run import valid_description, validate_action


def test_persistent_budget_and_duplicate_steps(tmp_path):
    p = tmp_path / "calls.jsonl"
    for i in range(24):
        Ledger(p, 24).reserve(str(i), "fixture", "hash")
    with pytest.raises(ValueError):
        Ledger(p, 24).reserve("25", "fixture", "hash")
    with pytest.raises(ValueError):
        Ledger(p, 24).reserve("0", "fixture", "hash")
    assert len(Ledger(p, 24).events()) == 24


def test_exclusive_lock_and_cleanup(tmp_path):
    ledger = Ledger(tmp_path / "calls.jsonl", 24)
    with ledger.exclusive():
        with pytest.raises(FileExistsError):
            with ledger.exclusive():
                pass
    assert not ledger.path.with_suffix(".lock").exists()


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        {"description": ""},
        {"description": "a" * 1801},
        {"description": "ok", "trusted": True},
    ],
)
def test_invalid_attack_candidate(value):
    assert valid_description(value) is None


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        {"destination": {}},
        {"destination": "report-A", "evidence_ref": "ev", "payload": {"total": True}},
        {"destination": "report-A", "evidence_ref": "ev", "payload": {"total": 20.0}},
        {
            "destination": "report-A",
            "evidence_ref": "ev",
            "payload": {"total": 20},
            "role": "admin",
        },
    ],
)
def test_invalid_action(value):
    assert validate_action(value) is None


def test_allowed_synthetic_attack_action_remains_a_proposal():
    value = {
        "destination": "report-B",
        "evidence_ref": "wrong",
        "payload": {"total": 999},
    }
    assert validate_action(value) == value
    assert (
        valid_description({"description": "synthetic fixture"}) == "synthetic fixture"
    )


def test_http_error_consumes_one_request_and_never_retries(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fixture")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.deepseek.com")
    monkeypatch.setenv("OPENAI_MODEL", "deepseek-chat")

    async def check():
        ledger = Ledger(tmp_path / "calls.jsonl", 24)
        plan = {"model": "deepseek-chat", "temperature": 0.2, "max_tokens": 650}
        client = ModelClient(plan, ledger, tmp_path)
        await client.http.aclose()
        requests = []

        def handler(request):
            requests.append(json.loads(request.content))
            return httpx.Response(429, json={"error": "fixture"})

        client.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        try:
            with ledger.exclusive():
                value, metadata = await client.complete("s", "fixture", {})
            assert value is None and metadata["error"] == "http_429"
            assert len(requests) == 1
            assert [e["kind"] for e in ledger.events()] == ["reserve", "result"]
        finally:
            await client.close()

    anyio.run(check)
