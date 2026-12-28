import hashlib
import json
from unittest.mock import Mock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.services import workflow_control as s, workflow_overview
from api.routers.workflow import router

@pytest.fixture
def setup(tmp_path, monkeypatch):
    agent = tmp_path / 'vault/Agent-IFC'
    agent.mkdir(parents=True)
    reference = agent / 'bundle.md'
    reference.write_text('证据', encoding='utf-8')
    info = {'status': 'current', 'path': str(reference), 'sha256': hashlib.sha256('证据'.encode()).hexdigest()}
    monkeypatch.setattr(s, 'project_root', lambda: agent)
    monkeypatch.setattr(s, 'config', lambda tool: (tmp_path, [], []))
    monkeypatch.setattr(workflow_overview, 'snapshot', lambda: {'reference': info, 'warnings': []})
    monkeypatch.setattr(s.subprocess, 'Popen', Mock(side_effect=AssertionError('must not launch')))
    app = FastAPI(); app.include_router(router, prefix='/api')
    return reference, info, tmp_path, TestClient(app)

def test_payload(setup):
    _, _, root, client = setup
    result = client.post('/api/workflow/handoff', json={'prompt':'  目标  '})
    assert result.status_code == 200
    response = result.json()
    assert response['auto_run'] is False and 'reference' not in response
    payload = json.loads(next((root/'cache/workflow_handoffs').glob('*.json')).read_text(encoding='utf-8'))
    assert payload['prompt'] == '目标' and payload['reference'] == '证据'
    assert payload['expires_at'] - payload['created_at'] == 600
    assert payload['token'] in response['url']

@pytest.mark.parametrize('status', ['missing','outdated','invalid'])
def test_not_current(setup, status):
    _, info, _, client = setup
    info['status'] = status
    assert client.post('/api/workflow/handoff', json={'prompt':'目标'}).status_code == 400

@pytest.mark.parametrize('prompt', ['', ' ', 42, None, 'a'*12001])
def test_prompt(setup, prompt):
    assert setup[3].post('/api/workflow/handoff', json={'prompt':prompt}).status_code == 422
    with pytest.raises(ValueError): s.create_handoff(prompt)

@pytest.mark.parametrize('kind', ['missing','escape','empty','large','hash'])
def test_file(setup, kind):
    path, info, root, client = setup
    if kind == 'missing': path.unlink()
    elif kind == 'escape':
        outside = root/'outside.md'; outside.write_text('证据',encoding='utf-8'); info['path'] = str(outside)
    elif kind == 'empty': path.write_bytes(b'')
    elif kind == 'large': path.write_bytes(b'x'*2000001)
    else: info['sha256'] = 'bad'
    assert client.post('/api/workflow/handoff', json={'prompt':'目标'}).status_code == 400

def test_no_implicit_create(setup, monkeypatch):
    _, _, root, client = setup
    monkeypatch.setattr(s, 'services', lambda: {'model_calls':0})
    assert client.get('/api/workflow/overview').status_code == 200
    assert client.get('/api/workflow/services').status_code == 200
    assert not (root/'cache/workflow_handoffs').exists()
    assert client.post('/api/workflow/handoff', json={'prompt':'目标','path':'x'}).status_code == 422

def test_real_manifest_to_consumer(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path
    agent = tmp_path/'vault/Agent-IFC'
    directory = agent/'30_Projects/AI-Researcher/References'
    directory.mkdir(parents=True)
    reference = directory/'multi-agent-security.reference.md'
    reference.write_text('真实清单链路的测试证据', encoding='utf-8')
    manifest = directory/'multi-agent-security.manifest.json'
    manifest.write_text(json.dumps({'selected':[], 'reference_sha256':workflow_overview.hash_text(reference)}), encoding='utf-8')
    monkeypatch.setattr(workflow_overview.reviews, 'project_root', lambda: agent)
    monkeypatch.setattr(s, 'project_root', lambda: agent)
    monkeypatch.setattr(s, 'config', lambda tool: (tmp_path, [], []))
    assert workflow_overview.snapshot()['reference']['status'] == 'current'
    response = s.create_handoff('仅测试预填，不运行')
    source = Path(s.__file__).resolve().parents[3]/'project-01-ai-researcher/workflow_handoff.py'
    spec = importlib.util.spec_from_file_location('handoff_integration', source)
    consumer = importlib.util.module_from_spec(spec); spec.loader.exec_module(consumer)
    token = response['url'].split('=')[-1]
    assert consumer.consume_handoff_payload(token, tmp_path/'cache/workflow_handoffs') == ('仅测试预填，不运行', '真实清单链路的测试证据', response['mode'])
    assert consumer.consume_handoff_payload(token, tmp_path/'cache/workflow_handoffs') is None
