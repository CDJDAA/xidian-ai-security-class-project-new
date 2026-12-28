import hashlib
import json
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.services import workflow_overview as s
from api.routers.workflow import router


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value),encoding='utf-8')


def files(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    root=tmp_path/'Agent-IFC'
    for name in ('10_Papers','20_Themes','90_Attachments','30_Projects/AI-Researcher/Results','30_Projects/AI-Scientist-v2/Reviews'):
        (root/name).mkdir(parents=True,exist_ok=True)
    note=root/'10_Papers/paper.md'
    note.write_text('---\ntype: paper\ntitle: A reviewed paper\nstatus: reviewed\nai_researcher_ready: true\n---\nEvidence',encoding='utf-8')
    monkeypatch.setattr(s.reviews,'project_root',lambda:root)
    monkeypatch.setattr(s.reviews,'cached_review',lambda *a:None)
    return root,note


def reference(root,note):
    directory=root/'30_Projects/AI-Researcher/References';directory.mkdir(parents=True,exist_ok=True)
    md=directory/'multi-agent-security.reference.md';md.write_text('Evidence bundle',encoding='utf-8')
    write_json(directory/'multi-agent-security.manifest.json',{'selected':[{'path':note.relative_to(root.parent).as_posix(),'note_sha256':s.hash_text(note)}],
        'reference_sha256':s.hash_text(md)})
    return md


def report(root,bundle):
    directory=root/'30_Projects/AI-Researcher/Results/run_20261104';directory.mkdir()
    for name in ('report.md','selected_evidence.md'):(directory/name).write_text('Saved text',encoding='utf-8')
    write_json(directory/'manifest.json',{'question':'Topic','evidence_sha256':s.hash_text(bundle),
        'output_sha256':{name:s.reviews.sha(directory/name) for name in ('report.md','selected_evidence.md')}})
    return directory


def test_missing_reference_recommends_export_without_writes(setup):
    root,note=setup;before=files(root)
    data=s.snapshot()
    assert data['next_action']=='export_reference'
    assert data['read_only'] and data['model_calls']==0
    assert before==files(root)


def test_new_evidence_recommends_regeneration(setup):
    root,note=setup;reference(root,note)
    assert s.snapshot()['next_action']=='generate_synthesis'


@pytest.mark.parametrize('change',['added','modified','removed'])
def test_reference_changes_are_detected(setup,change):
    root,note=setup;reference(root,note)
    if change=='added':(note.parent/'extra.md').write_text(note.read_text(),encoding='utf-8')
    elif change=='modified':note.write_text(note.read_text()+'\nnew evidence',encoding='utf-8')
    else:note.unlink()
    data=s.snapshot()
    assert data['reference']['status']=='outdated'
    assert len(data['reference'][change])==1
    assert data['next_action']=='export_reference'


def test_tampered_reference_is_not_current(setup):
    root,note=setup;md=reference(root,note);md.write_text('tampered',encoding='utf-8')
    data=s.snapshot()
    assert data['reference']['status']=='invalid'
    assert data['warnings']


def test_current_report_links_to_review_then_existing_result(setup,monkeypatch):
    root,note=setup;md=reference(root,note);report(root,md)
    assert s.snapshot()['next_action']=='review_report'
    monkeypatch.setattr(s.reviews,'cached_review',lambda *a:{'path':'existing review'})
    before=files(root);data=s.snapshot()
    assert data['next_action']=='view_review'
    assert data['reports'][0]['current'] is True
    assert before==files(root)


def test_old_bundle_report_stays_historical_even_with_existing_review(setup,monkeypatch):
    root,note=setup;md=reference(root,note);directory=report(root,md)
    meta=s.reviews.read_json(directory/'manifest.json');meta['evidence_sha256']='old'
    write_json(directory/'manifest.json',meta)
    monkeypatch.setattr(s.reviews,'cached_review',lambda *a:{'path':'old review'})
    data=s.snapshot()
    assert data['reports'][0]['reviewed']
    assert not data['reports'][0]['current']
    assert data['next_action']=='generate_synthesis'


def test_modified_report_requires_inspection(setup):
    root,note=setup;md=reference(root,note);directory=report(root,md)
    (directory/'report.md').write_text('Modified by another process',encoding='utf-8')
    assert s.snapshot()['next_action']=='inspect_report'


def test_unreviewed_and_unmarked_notes_remain_separate(setup):
    root,note=setup
    (note.parent/'reading.md').write_text('---\ntype: paper\nstatus: reading\n---\nDraft',encoding='utf-8')
    (note.parent/'excluded.md').write_text('---\ntype: paper\nstatus: reviewed\nai_researcher_ready: false\n---\nExcluded',encoding='utf-8')
    data=s.snapshot()
    assert data['counts']['reading']==1 and data['counts']['unmarked']==1
    assert data['counts']['ready']==1


def test_pdf_deduplication_by_content_hash(setup):
    root,note=setup;raw=b'%PDF-test'
    digest=hashlib.sha256(raw).hexdigest()
    note.write_text(note.read_text().replace('title: A reviewed paper','title: A reviewed paper\nsource_hash: '+digest),encoding='utf-8')
    (root/'90_Attachments/renamed.pdf').write_bytes(raw)
    (root/'90_Attachments/new.pdf').write_bytes(b'%PDF-new')
    data=s.snapshot()
    assert [p['name'] for p in data['pending_pdfs']]==['new.pdf']


def test_api_is_read_only(setup):
    root,note=setup;reference(root,note);before=files(root)
    app=FastAPI();app.include_router(router)
    response=TestClient(app).get('/workflow/overview')
    assert response.status_code==200
    assert response.json()['model_calls']==0
    assert before==files(root)
