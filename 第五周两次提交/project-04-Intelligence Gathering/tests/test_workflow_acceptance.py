"""Full state-transition API acceptance with isolated files and a fake reviewer."""
import hashlib
import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.routers.literature_reviews import router
from api.services import review_bridge as bridge

def test_revision_review_disposition_confirmation_and_tamper(tmp_path, monkeypatch):
    results=tmp_path/'Results';results.mkdir()
    parent=results/'parent';parent.mkdir()
    row='| C1 | statement | S1 | E1 | note | scope | discussion | missing |'
    for name,body in [('report.md',row),('selected_evidence.md','frozen'),('pdf_verification.json','{"excerpts":[]}')]:
        (parent/name).write_text(body,encoding='utf-8')
    manifest={'status':'completed','outputs':{'pdf_verification':'pdf_verification.json'},
              'output_sha256':{p.name:bridge.sha(p) for p in parent.iterdir()}}
    (parent/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    monkeypatch.setattr(bridge,'roots',lambda:(results,tmp_path/'Reviews'))
    # Use the real revision function with its save function redirected to isolated storage.
    import importlib.util
    script=bridge.ROOT.parent/'project-01-ai-researcher/revise_obsidian_report.py'
    import sys
    monkeypatch.syspath_prepend(str(script.parent))
    spec=importlib.util.spec_from_file_location('acceptance_revision',script)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    def save(*args,**kwargs):
        child=results/'child';child.mkdir()
        for name in ('report.md','selected_evidence.md'):
            (child/name).write_text(kwargs['answer'] if name=='report.md' else kwargs['selected_evidence'],encoding='utf-8')
        meta={**manifest,'outputs':{},'output_sha256':{p.name:bridge.sha(p) for p in child.iterdir()}}
        (child/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
        return child/'report.md'
    monkeypatch.setattr(module,'save_ideation_report',save)
    monkeypatch.setattr(module,'annotate_evidence',lambda evidence,sources:evidence)
    monkeypatch.setattr(module,'process_mapping',lambda md,*args:(md,[],[]))
    monkeypatch.setattr(module,'audit_writing_output',lambda *args,**kwargs:[])
    def revision(rid,markdown,change_log):
        child=module.revise(results/rid,markdown,change_log)
        return {'report_id':child.name,'model_calls':0}
    monkeypatch.setattr(bridge,'create_revision',revision)
    ready={'value':False}
    review={'claim_checks':[{'claim_id':'C1','verdict':'supported'}],
            'major_concerns':[],'minor_comments':[{'id':'m1','blocking':False,'concern':'wording'}]}
    monkeypatch.setattr(bridge,'cached_review',lambda *args:{'id':'mock-review','review':review} if ready['value'] else None)
    app=FastAPI();app.include_router(router);client=TestClient(app)
    response=client.post('/literature-reviews/reports/parent/revision',json={'markdown':row+'\nrevised','change_log':'edit'})
    assert response.status_code==200
    child=results/response.json()['report_id']
    assert (child/'pdf_verification.json').read_bytes()==(parent/'pdf_verification.json').read_bytes()
    assert not (child/'author_confirmation.json').exists()
    assert client.post('/literature-reviews/reports/child/confirm',json={'confirmed':True,'expected_hashes':{}}).status_code==400
    ready['value']=True
    saved=client.post('/literature-reviews/reports/child/review-disposition',json={'issue_ids':['m1'],'rationale':{'m1':'checked'}})
    assert saved.status_code==200
    state=saved.json()['quality'];assert state['state']=='pending_author_confirmation'
    accepted=client.post('/literature-reviews/reports/child/confirm',json={'confirmed':True,'expected_hashes':state['hashes']})
    assert accepted.status_code==200 and accepted.json()['quality']['author_confirmed']
    (child/'pdf_verification.json').write_text('tampered',encoding='utf-8')
    meta=json.loads((child/'manifest.json').read_text(encoding='utf-8'))
    assert bridge.load_quality(child,meta,{'id':'mock-review','review':review})['state']=='source_attention'
