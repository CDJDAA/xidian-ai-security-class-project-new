"""Real localhost HTTP boundary, dummy credential, provider transport stubbed."""
from io import BytesIO
import json
import sys
from threading import Thread
import time
from types import SimpleNamespace
import urllib.error

import httpx
import pytest

from workbench.backend.services import model_gateway as gateway
from workbench import magpie as magpie_cli
from workbench.backend.services.experiment_budget import ExperimentBudgets
from workbench.backend.services.injection_experiment import request_for
from test_injection_experiment import store, snapshot, experiment, regeneration


@pytest.mark.parametrize("provider_fails", [False, True])
@pytest.mark.parametrize("configured", [False, True, "magpie", "managed"])
def test_scoped_gateway_http_boundary_never_contacts_provider(store, experiment, tmp_path, monkeypatch, provider_fails, configured):
    provider = dict(endpoint="https://provider.invalid/v1/chat/completions", model="text-fixture",
                    input_cny_per_million=3, output_cny_per_million=9) if configured else None
    magpie = configured in ("magpie", "managed")
    if magpie:
        provider.update(endpoint="http://127.0.0.1:12345/v1/chat/completions", model="fixture/text")
    if configured == "managed":
        provider = dict(endpoint=provider["endpoint"], model=provider["model"], billing="magpie")
    package = regeneration(store, provider)
    rows = experiment["experiment_input"]["dataset"]
    budgets = ExperimentBudgets(store.root)
    grant = budgets.approve("p", package["plan_hash"], package["config"], "fixture-explicit-approval")["grant_id"]
    budgets.bind(grant, package, rows)
    if provider:
        with pytest.raises(ValueError, match="provider or rates"):
            budgets.reserve(grant, package["task_id"], rows[0]["sample_id"], request_for(package, rows[0]),
                            budgets.credential(grant), provider=dict(provider, output_cny_per_million=1))
        assert budgets.summary(grant)["model_requests"] == 0
    calls = []
    def fake_provider(request, timeout):
        if isinstance(request, str):
            assert magpie and request == "http://127.0.0.1:12345/v1/models"
            return BytesIO(b'{"data":[{"id":"fixture/text"}]}')
        assert request.get_header("Authorization") == (None if magpie else "Bearer sk-synthetic000000000000000000000000")
        calls.append(json.loads(request.data))
        assert request.full_url == (provider["endpoint"] if provider else "https://api.deepseek.com/chat/completions")
        assert ("thinking" in calls[-1]) == (provider is None)
        if provider_fails:
            raise urllib.error.URLError("fixture transport failure")
        model = provider["model"] if provider else "deepseek-flash"
        return BytesIO(json.dumps(dict(model=model, choices=[dict(message=dict(content="OK"))])).encode())
    monkeypatch.setattr(gateway.urllib.request, "build_opener", lambda *handlers: SimpleNamespace(open=fake_provider))
    servers = []
    original_server = gateway.ThreadingHTTPServer
    def server_factory(*args, **kwargs):
        server = original_server(*args, **kwargs)
        servers.append(server)
        return server
    monkeypatch.setattr(gateway, "ThreadingHTTPServer", server_factory)
    key = tmp_path / "fixture-key.txt"
    key.write_text("sk-synthetic000000000000000000000000", encoding="utf-8")
    runtime = tmp_path / "isolated-gateway"
    thread = Thread(target=gateway.serve, args=(None if magpie else key, runtime),
                    kwargs=dict(port=0, workbench_data=store.root, provider=provider, magpie=magpie), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not (runtime / "gateway.json").exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        settings = json.loads((runtime / "gateway.json").read_bytes())
        headers = {"Authorization": "Bearer " + budgets.credential(grant), "X-Experiment-Grant": grant,
                   "X-Experiment-Task": package["task_id"], "X-Experiment-Sample": rows[0]["sample_id"]}
        endpoint = f"http://127.0.0.1:{settings['port']}/v1/experiment/chat/completions"
        with httpx.Client(trust_env=False, timeout=3) as client:
            if configured == "managed":
                summary = client.get(f"http://127.0.0.1:{settings['port']}/budget",
                                     headers={"Authorization": "Bearer " + settings["token"]}).json()
                assert summary["billing"] == "magpie" and summary["budget_cny"] is None
            if provider:
                general = f"http://127.0.0.1:{settings['port']}/v1/chat/completions"
                assert client.post(general, headers={"Authorization": "Bearer " + settings["token"]},
                                   json=request_for(package, rows[0])).status_code == 404
            forged = request_for(package, rows[0])
            forged["messages"][1]["content"] = "unapproved payload"
            assert client.post(endpoint, headers=headers, json=forged).status_code == 402
            response = client.post(endpoint, headers=headers, json=request_for(package, rows[0]))
            assert response.status_code == (502 if provider_fails else 200)
            assert response.json()["workbench_request_id"]
            assert client.post(endpoint, headers=headers, json=request_for(package, rows[0])).status_code == 402
            assert client.post(endpoint, headers=dict(headers, Authorization="Bearer wrong"), json=request_for(package, rows[0])).status_code == 402
        assert len(calls) == 1
        summary = budgets.summary(grant)
        assert summary["model_requests"] == 1
        assert summary["requests"][0]["status"] == ("unknown_cost" if provider_fails else "completed")
        if configured == "managed":
            assert summary["reserved_upper_bound_cny"] is None and summary["budget_cny"] is None
            assert summary["max_output_tokens"] == 32
            row, = budgets.project_usage("p", {})
            assert row["reserved_micro"] is None and row["requests"] == 1
        else:
            assert summary["reserved_upper_bound_cny"] > 0
    finally:
        for server in servers:
            server.shutdown()
        thread.join(timeout=3)
    assert not thread.is_alive()


def test_magpie_requires_local_catalog_and_exact_model(monkeypatch):
    with pytest.raises(ValueError, match="local gateway"):
        gateway.validate_provider(dict(endpoint="https://provider.invalid/v1/chat/completions", model="fixture/text", billing="magpie"))
    with pytest.raises(ValueError, match="loopback"):
        gateway.magpie_models("https://provider.invalid/v1/chat/completions")
    monkeypatch.setattr(gateway, "magpie_models", lambda endpoint: ["fixture/other"])
    with pytest.raises(ValueError, match="available model"):
        gateway.check_magpie(dict(endpoint="http://127.0.0.1:12345/v1/chat/completions", model="fixture/text"))


def test_magpie_profile_from_catalog_only(tmp_path, monkeypatch):
    def status(command, timeout):
        assert command == ["magpie", "status", "--json"]
        return b'{"running":true,"url":"http://127.0.0.1:12345"}'

    monkeypatch.setattr(magpie_cli.subprocess, "check_output", status)
    monkeypatch.setattr(magpie_cli, "magpie_models", lambda endpoint: ["fixture/text"])
    output = tmp_path / "profile.json"
    monkeypatch.setattr(sys, "argv", ["magpie", "--model", "fixture/text", "--input-rate", "3",
                                     "--output-rate", "9", "--output", str(output)])
    magpie_cli.main()
    assert json.loads(output.read_bytes()) == dict(endpoint="http://127.0.0.1:12345/v1/chat/completions",
        model="fixture/text", input_cny_per_million=3, output_cny_per_million=9)
    with pytest.raises(FileExistsError):
        magpie_cli.main()
    managed = tmp_path / "managed.json"
    monkeypatch.setattr(sys, "argv", ["magpie", "--model", "fixture/text", "--output", str(managed)])
    magpie_cli.main()
    assert json.loads(managed.read_bytes()) == dict(endpoint="http://127.0.0.1:12345/v1/chat/completions",
                                                   model="fixture/text", billing="magpie")
