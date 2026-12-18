import json
import uuid

import httpx
import pytest

from workbench import magpie
from workbench.backend.api.app import create_app
from workbench.backend.services import proposals
from test_workbench_m1 import Fake03, change_document, complete_index, snapshot, store


@pytest.fixture
def setup(store, snapshot, monkeypatch):
    fake = Fake03()
    complete_index(store, snapshot, fake)
    app = create_app(store.root, adapter=fake, operator="reviewer")
    endpoint = "http://127.0.0.1:12345/v1/chat/completions"
    monkeypatch.setattr(magpie, "catalog", lambda: dict(endpoint=endpoint, models=["fixture/text"]))
    monkeypatch.setenv("WORKBENCH_SCIENTIST02_IMAGE", "sha256:" + "a" * 64)
    calls = []
    ideas = [dict({field: field for field in proposals.Idea.model_fields}, question=f"Question {i}", sources=[1]) for i in range(3)]

    def respond(req):
        assert str(req.url) == endpoint and "authorization" not in req.headers
        calls.append(json.loads(req.content))
        return httpx.Response(200, json=dict(model="fixture/text", choices=[dict(message=dict(
            content=json.dumps(dict(ideas=ideas))))], usage=dict(prompt_tokens=30, completion_tokens=60)))

    original = httpx.Client
    monkeypatch.setattr(proposals.httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(respond), **kwargs))
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver/api/workbench/projects/p/",
                               headers={"X-Workbench-Action": "1"})
    body = dict(topic="Structured queries", nonce=str(uuid.uuid4()), model="fixture/text", endpoint=endpoint,
                input_cny_per_million=3, output_cny_per_million=9, fixed=True)
    return client, body, calls, ideas


async def answer(client, snapshot, query="structured queries"):
    result = await client.post("questions", json=dict(query=query, kb_version=1, approved_manifest_hash=snapshot["approved_manifest_hash"]))
    return result.json()["answer_id"]


@pytest.mark.asyncio
async def test_generate_edit_and_prepare_only_fixed_candidate(setup, snapshot, store):
    client, body, calls, _ = setup
    async with client:
        body["answer_id"] = await answer(client, snapshot)
        quote = (await client.post("proposals", json=body)).json()
        assert quote["reserved_cny"] > 0 and not calls
        body["approval"] = quote["checksum"]
        assert (await client.post("proposals", json=dict(body, topic="changed"))).status_code == 409
        assert not calls
        response = await client.post("proposals", json=body)
        assert response.status_code == 200, response.text
        batch = response.json()
        assert len(batch["ideas"]) == 3 and calls[0]["messages"] == quote["messages"]
        assert (await client.post("proposals", json=body)).status_code == 422 and len(calls) == 1
        assert not store.plans("p") and len(store.tasks("p")) == 1
        assert (await client.get("model-usage")).json()[0]["completion_tokens"] == 60
        path = "proposals/" + batch["batch_id"]
        edit = dict(index=0, revision=1, idea=dict(batch["ideas"][0], question="Edited", method="arbitrary"))
        assert (await client.post(path + "/edit", json=edit)).status_code == 200
        assert (await client.post(path + "/edit", json=edit)).status_code == 409
        current, = (await client.get("proposals")).json()
        assert current["ideas"][0]["method"] == proposals.FIXED["method"]
        draft = dict(index=0, revision=2, budget_cny=3)
        updated = dict(batch["provider"], output_cny_per_million=15)
        assert (await client.post("http://testserver/api/workbench/magpie/default", json=updated)).status_code == 200
        assert (await client.post(path + "/draft", json=dict(draft, index=1))).status_code == 409
        saved = await client.post(path + "/draft", json=draft)
        assert saved.status_code == 200, saved.text
        assert quote["experiment_estimate_cny"] == saved.json()["reserved_cny"]
        plan, = store.plans("p")
        assert plan["question"] == "Edited" and "approval" not in plan
        assert plan["config"]["experiment"]["provider"] == batch["provider"]
        assert plan["config"]["max_requests"] == 24 and len(calls) == 1
        assert (store.root / "reviews" / plan["plan_id"] / "proposal.json").is_file()
        change_document(store)
        assert (await client.post(path + "/draft", json=draft)).status_code == 409


@pytest.mark.asyncio
async def test_block_unsupported_evidence_and_invalid_model_citations(setup, snapshot):
    client, body, calls, ideas = setup
    async with client:
        body["answer_id"] = await answer(client, snapshot, "satellite orbits")
        assert (await client.post("proposals", json=body)).status_code == 409
        body["answer_id"] = await answer(client, snapshot)
        assert (await client.post("http://testserver/api/workbench/projects/other/proposals", json=body)).status_code == 404
        assert not calls
        body["approval"] = (await client.post("proposals", json=body)).json()["checksum"]
        ideas[0]["sources"] = [999]
        assert (await client.post("proposals", json=body)).status_code == 422
        assert not (await client.get("proposals")).json() and len(calls) == 1


@pytest.mark.asyncio
async def test_shared_default_persists_and_invalidates_unconfirmed_preview(setup, snapshot, store):
    client, body, calls, _ = setup
    url = "http://testserver/api/workbench/magpie/default"
    profile = {key: body[key] for key in ("endpoint", "model", "input_cny_per_million", "output_cny_per_million")}
    async with client:
        assert (await client.get(url)).json() is None
        assert (await client.post(url, json=dict(profile, model="other"))).status_code == 409
        assert (await client.post(url, json=dict(profile, api_key="not-allowed"))).status_code == 422
        assert (await client.post(url, json=dict(profile, input_cny_per_million=0))).status_code == 422
        assert (await client.post(url, json=profile)).json() == profile
        body["answer_id"] = await answer(client, snapshot)
        body["approval"] = (await client.post("proposals", json=body)).json()["checksum"]
        updated = dict(profile, input_cny_per_million=7)
        assert (await client.post(url, json=updated)).json() == updated
        assert (await client.post("proposals", json=body)).status_code == 409
        assert not calls and not (await client.get("model-usage")).json()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(store.root)),
                                 base_url="http://testserver") as reopened:
        assert (await reopened.get(url)).json() == updated
        assert (await reopened.post(url, json=profile)).status_code == 403
