import json
import uuid

import httpx
import pytest

from executor.protocol import digest
from workbench import magpie
from workbench.adapters import paper_search
from workbench.backend.api.app import create_app
from test_workbench_m1 import store


@pytest.fixture
def anyio_backend():
    return "asyncio"


def client(store):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(store.root, operator="tester")),
                             base_url="http://testserver/api/workbench/projects/p/", headers={"X-Workbench-Action": "1"})


def mock_http(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(paper_search.httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(paper_search, "_next_search", 0)


@pytest.mark.anyio
async def test_papers_are_previewed_deduplicated_and_pending(store, monkeypatch):
    def response(req):
        assert req.url.host == "export.arxiv.org" and req.url.params["search_query"] == "all:prompt injection"
        assert req.url.params["max_results"] == "5"
        row = """<entry><id>http://arxiv.org/abs/2501.12345v2</id><title>A &amp; B</title>
                 <author><name>Author</name></author><summary>Original abstract.</summary></entry>"""
        return httpx.Response(200, text='<feed xmlns="http://www.w3.org/2005/Atom">' + row +
            row.replace("v2", "v1") + row.replace("arxiv.org", "foreign.invalid") + "</feed>")
    mock_http(monkeypatch, response)
    async with client(store) as api:
        before = store.documents("p")
        body = dict(query="prompt injection", limit=5)
        assert (await api.post("papers/search", json=dict(body, limit=21))).status_code == 422
        paper, = (await api.post("papers/search", json=body)).json()
        assert paper["title"] == "A & B" and paper["source_url"] == "https://arxiv.org/abs/2501.12345v2"
        assert paper["sha256"] == digest(b"Original abstract.") and before == store.documents("p")
        for _ in range(2):
            assert (await api.post("documents", json=paper)).status_code == 200
        docs = store.documents("p")
        assert len(docs) == len(before) + 1
        assert "review" not in next(d for d in docs if d["document_id"] == paper["document_id"])


def test_arxiv_throttle(monkeypatch):
    mock_http(monkeypatch, lambda req: httpx.Response(429))
    with pytest.raises(ValueError, match="限流"):
        paper_search.search("p", "test", 5)
    with pytest.raises(ValueError, match="间隔"):
        paper_search.search("p", "test", 5)


@pytest.mark.anyio
@pytest.mark.parametrize("failure", [False, True])
async def test_suggestion_requires_exact_approval_and_never_retries(store, monkeypatch, failure):
    endpoint = "http://127.0.0.1:12345/v1/chat/completions"
    monkeypatch.setattr(magpie, "catalog", lambda: dict(endpoint=endpoint, models=["fixture/text"]))
    calls = []
    def response(req):
        calls.append(req)
        assert str(req.url) == endpoint and "authorization" not in req.headers
        assert json.loads(req.content)["messages"][1]["content"] == "提示注入"
        if failure:
            return httpx.Response(503)
        return httpx.Response(200, json=dict(model="fixture/text", usage=dict(prompt_tokens=15, completion_tokens=2),
            choices=[dict(message=dict(content="prompt injection"))]))
    mock_http(monkeypatch, response)
    body = dict(model="fixture/text", endpoint=endpoint, input_cny_per_million=3, output_cny_per_million=9,
                nonce=str(uuid.uuid4()), topic="提示注入")
    async with client(store) as api:
        quote = (await api.post("papers/suggest", json=body)).json()
        body["approval"] = quote["checksum"]
        assert (await api.post("papers/suggest", json=dict(body, topic="changed"))).status_code == 422
        assert not calls and (await api.get("model-usage")).json() == []
        outcome = await api.post("papers/suggest", json=body)
        assert outcome.status_code == (422 if failure else 200), outcome.text
        if not failure:
            assert outcome.json()["query"] == "prompt injection"
        assert (await api.post("papers/suggest", json=body)).status_code == 422
        item, = (await api.get("model-usage")).json()
        assert len(calls) == item["requests"] == 1
        assert item["reserved_micro"] / 1e6 == quote["reserved_cny"]
        assert item["missing_usage"] == int(failure)
