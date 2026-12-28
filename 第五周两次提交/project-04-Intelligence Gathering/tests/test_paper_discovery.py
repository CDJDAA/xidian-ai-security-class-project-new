import asyncio
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.services import paper_discovery as service
from api.routers.papers import router


@pytest.fixture
def vault(tmp_path, monkeypatch):
    (tmp_path / "10_Papers").mkdir()
    (tmp_path / "90_Attachments").mkdir()
    monkeypatch.setenv("PAPER_DISCOVERY_AGENT_ROOT", str(tmp_path))
    return tmp_path


def note(vault, text):
    (vault / "10_Papers" / "paper.md").write_text(text, encoding="utf-8-sig")


def test_inventory_and_version_title_matching(vault):
    note(vault, '---\ntype: paper\ntitle: "Multi-Agent Security"\narxiv_id: "2505.02077v2"\nstatus: reading\n---\n')
    listing = service.inventory()
    assert listing["papers"][0]["status"] == "reading"
    assert service.annotate({"arxiv_id": "2505.02077", "title": "different title"}, listing)["collection"] == "collected"
    assert service.annotate({"arxiv_id": "2401.00001", "title": "Multi Agent: Security!"}, listing)["collection"] == "collected"


def test_malformed_yaml_is_visible(vault):
    note(vault, '---\ntitle: [bad\n---\n')
    assert len(service.inventory()["warnings"]) == 1


def mock_network(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(service.httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))


def test_search_marks_collected_pending_and_new(vault, monkeypatch):
    note(vault, '---\ntype: paper\ntitle: Collected\narxiv_id: "2401.00001"\n---\n')
    (vault / '90_Attachments/arxiv_2401.00002.pdf').write_bytes(b'%PDF-data')
    entries = ''.join(f'<entry><id>https://arxiv.org/abs/2401.0000{i}v1</id><title>Paper {i}</title><summary>Evidence</summary></entry>' for i in range(1, 4))
    mock_network(monkeypatch, lambda req: httpx.Response(200, text=f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'))
    result = asyncio.run(service.search('security'))
    assert [p['collection'] for p in result['results']] == ['collected', 'pending', 'new']


def test_search_retries_with_fallback_scheme(vault, monkeypatch):
    calls=[]
    def handler(request):
        calls.append(request.url.scheme)
        if len(calls)==1: raise httpx.ConnectTimeout('temporary timeout')
        return httpx.Response(200,text='<feed xmlns="http://www.w3.org/2005/Atom"></feed>')
    mock_network(monkeypatch,handler)
    result=asyncio.run(service.search('security'))
    assert result['results']==[]
    assert calls==['https','http']


def test_search_retries_three_times_then_returns_network_error(vault,monkeypatch):
    calls=[]
    def handler(request):
        calls.append(request.url.scheme)
        raise httpx.ConnectTimeout('offline')
    mock_network(monkeypatch,handler)
    with pytest.raises(httpx.ConnectError,match='after retries'):
        asyncio.run(service.search('security'))
    assert calls==['https','http','https']


def test_download_and_repeat_are_idempotent(vault, monkeypatch):
    calls = []
    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=b'%PDF-1.7\nexample')
    mock_network(monkeypatch, handler)
    result = asyncio.run(service.send_to_reading('2401.00003'))
    assert result['status'] == 'pending'
    assert Path(result['path']).read_bytes().startswith(b'%PDF-')
    asyncio.run(service.send_to_reading('2401.00003'))
    assert len(calls) == 1
    assert not list((vault / '10_Papers').iterdir())


def test_existing_card_never_downloaded(vault):
    note(vault, '---\ntype: paper\ntitle: Existing\narxiv_id: "2401.00001"\n---\n')
    assert asyncio.run(service.send_to_reading('2401.00001'))['status'] == 'collected'
    assert not list((vault / '90_Attachments').iterdir())


@pytest.mark.parametrize('body', [b'<html>blocked</html>', b''])
def test_invalid_pdf_leaves_inbox_clean(vault, monkeypatch, body):
    mock_network(monkeypatch, lambda req: httpx.Response(200, content=body))
    with pytest.raises(ValueError, match='不是 PDF'):
        asyncio.run(service.send_to_reading('2401.00003'))
    assert not list((vault / '90_Attachments').iterdir())


def test_oversized_pdf_leaves_inbox_clean(vault, monkeypatch):
    monkeypatch.setattr(service, 'MAX_PDF_BYTES', 5)
    mock_network(monkeypatch, lambda req: httpx.Response(200, content=b'%PDF-too large'))
    with pytest.raises(ValueError, match='超过'):
        asyncio.run(service.send_to_reading('2401.00003'))
    assert not list((vault / '90_Attachments').iterdir())


def test_duplicate_content_under_other_filename(vault, monkeypatch):
    content = b'%PDF-1.7\nsame'
    (vault / '90_Attachments/original.pdf').write_bytes(content)
    mock_network(monkeypatch, lambda req: httpx.Response(200, content=content))
    result = asyncio.run(service.send_to_reading('2401.00003'))
    assert Path(result['path']).name == 'original.pdf'
    assert len(list((vault / '90_Attachments').iterdir())) == 1


def test_api_validation_and_network_failure(vault, monkeypatch):
    app = FastAPI()
    app.include_router(router, prefix='/api')
    with TestClient(app) as client:
        assert client.post('/api/papers/reading', json={'arxiv_id': '../evil'}).status_code == 422
        assert client.get('/api/papers/search?q=%20%20').status_code == 400
        async def broken(*args):
            raise httpx.ConnectError('unavailable')
        monkeypatch.setattr(service, 'search', broken)
        response = client.get('/api/papers/search?q=security')
        assert response.status_code == 502
        assert '重试备用地址' in response.json()['detail']
