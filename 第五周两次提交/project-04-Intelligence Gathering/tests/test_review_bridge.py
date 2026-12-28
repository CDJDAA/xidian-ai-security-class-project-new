import hashlib
import json
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.services import review_bridge as s
from api.routers.literature_reviews import router


@pytest.fixture
def setup(tmp_path, monkeypatch):
    results=tmp_path/'Results'; reviews=tmp_path/'Reviews'
    run=results/'test_report';run.mkdir(parents=True);reviews.mkdir()
    (run/'report.md').write_text('A limited claim.',encoding='utf-8')
    (run/'selected_evidence.md').write_text('Source excerpt.',encoding='utf-8')
    (run/'manifest.json').write_text(json.dumps({'question':'A topic','created_at':'2026-11-04T16:20:00'}),encoding='utf-8')
    monkeypatch.setattr(s,'roots',lambda:(results,reviews))
    monkeypatch.setattr(s,'task_root',lambda:tmp_path)
    s.ACTIVE.clear()
    return run,reviews


def cache(run,reviews,model='qwen3.7-flash'):
    _,module=s.reviewer()
    draft,packet,meta=module.build_packet(run/'report.md',run/'selected_evidence.md')
    directory=reviews/'review_test';directory.mkdir()
    review={'summary':'Careful review.','strengths':[],'major_concerns':[],'minor_comments':[],
            'revision_order':[],'not_assessable':[],'limitations':['Excerpts only.']}
    meta.update(status='completed',model=model,packet_sha256=hashlib.sha256(packet.encode()).hexdigest(),unresolved_issues=[])
    for name,value in [('manifest.json',meta),('review.json',review)]:
        (directory/name).write_text(json.dumps(value),encoding='utf-8')
    (directory/'instructions.txt').write_text(module.SYSTEM+'\n\n'+module.FORM,encoding='utf-8')
    (directory/'review.md').write_text('Review.',encoding='utf-8')
    return directory


def test_reuse_existing_review_never_starts_subprocess(setup,monkeypatch):
    run,reviews=setup;cache(run,reviews)
    monkeypatch.setattr(s.subprocess,'run',lambda *a,**k:pytest.fail('model called'))
    app=FastAPI();app.include_router(router)
    client=TestClient(app)
    listing=client.get('/literature-reviews/reports').json()['reports']
    assert listing[0]['cached_review']['id']=='review_test'
    response=client.post('/literature-reviews/start',json={'report_id':'test_report'})
    assert response.status_code==200
    assert response.json()['reused'] is True


@pytest.mark.parametrize('change',['report','evidence','model','instructions','quote','partial_scope'])
def test_changed_inputs_or_bad_quotes_cannot_be_reused(setup,change):
    run,reviews=setup;directory=cache(run,reviews)
    if change in ('report','evidence'):
        (run/('report.md' if change=='report' else 'selected_evidence.md')).write_text('changed',encoding='utf-8')
    elif change=='instructions':
        (directory/'instructions.txt').write_text('changed',encoding='utf-8')
    elif change=='quote':
        review=json.loads((directory/'review.json').read_text())
        review['major_concerns']=[{'id':'M1','blocking':False,'claim_pointer':'C1','claim_quote':'Invented quote',
            'evidence_pointer':'source','concern':'issue','why_it_matters':'reason','resolution_test':'fix'}]
        (directory/'review.json').write_text(json.dumps(review),encoding='utf-8')
    elif change=='partial_scope':
        meta=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
        meta['review_scope']='partial'
        (directory/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
        assert s.previous_review('test_report','qwen3.7-flash') is None
    assert s.cached_review('test_report','other-model' if change=='model' else 'qwen3.7-flash') is None


@pytest.mark.parametrize('value',['../outside','../../.env','C:/secret','x/y'])
def test_path_traversal_rejected(setup,value):
    with pytest.raises(ValueError):s.report_files(value)


def test_interrupted_task_not_relaunched(setup):
    task={'id':'a'*32,'status':'running','report_id':'test_report'}
    s.save_task(task)
    assert s.get_task(task['id'])['status']=='interrupted'


def test_duplicate_running_task_returns_same_id(setup,monkeypatch):
    run,reviews=setup
    task={'id':'b'*32,'status':'running','report_id':'test_report','model':'qwen3.7-flash'}
    s.save_task(task);s.ACTIVE.add(task['id'])
    try:
        monkeypatch.setattr(s.threading,'Thread',lambda *a,**k:pytest.fail('duplicate worker'))
        assert s.start('test_report','qwen3.7-flash')['id']==task['id']
    finally:s.ACTIVE.clear()


@pytest.mark.parametrize('exit_code',[0,1])
def test_worker_records_success_or_failure_without_retry(setup,monkeypatch,exit_code):
    from types import SimpleNamespace
    run,reviews=setup
    task={'id':'c'*32,'status':'queued','report_id':'test_report','model':'qwen3.7-flash',
          'report_sha256':s.sha(run/'report.md'),'evidence_sha256':s.sha(run/'selected_evidence.md')}
    calls=[]
    def fake(command,**kwargs):
        calls.append(command)
        if exit_code==0:cache(run,reviews)
        return SimpleNamespace(returncode=exit_code)
    monkeypatch.setattr(s.subprocess,'run',fake)
    script,_=s.reviewer()
    s.ACTIVE.add(task['id'])
    s.worker(task,script,Path('python.exe'),run/'report.md',run/'selected_evidence.md')
    saved=s.get_task(task['id'])
    assert saved['status']==('completed' if exit_code==0 else 'failed')
    assert len(calls)==1
    assert '--direct' in calls[0]
    assert task['id'] not in s.ACTIVE
