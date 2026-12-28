import json
import pytest
from api.services.report_quality import quality, load_quality
from api.services import review_bridge as bridge

META = {'status':'completed','claim_ids':['C1'],'audit_warnings':[]}
REVIEW = {'claim_checks':[{'claim_id':'C1','verdict':'supported'}],'major_concerns':[],'minor_comments':[]}

def test_distinguish_execution_review_revision_and_acceptance():
    assert quality(META)['state']=='pending_review'
    assert quality(META,{})['state']=='incomplete_review'
    assert quality(META,REVIEW)['state']=='pending_author_confirmation'
    assert quality({**META,'status':'needs_attention'},REVIEW)['state']=='source_attention'
    assert quality(META,{**REVIEW,'minor_comments':[{'id':'m1'}]})['state']=='revision_required'
    assert quality(META,{**REVIEW,'claim_checks':[{'claim_id':'C1','verdict':'partial'}]})['state']=='revision_required'
    hashes={'report':'r','evidence':'e','review':'v'}
    acceptance={'confirmed':True,'hashes':hashes}
    assert quality(META,REVIEW,acceptance,hashes)['author_confirmed']
    assert not quality(META,REVIEW,acceptance,{**hashes,'review':'new'})['author_confirmed']

def test_duplicate_coverage_cannot_pass():
    assert not quality(META,{**REVIEW,'claim_checks':REVIEW['claim_checks']*2})['confirmation_allowed']

def test_nonblocking_major_requires_disposition_but_blocking_major_never_passes():
    issue={'id':'M1','blocking':False}
    review={**REVIEW,'major_concerns':[issue]}
    assert quality(META,review)['state']=='revision_required'
    meta={**META,'_review_id':'review1','_disposition':{
        'review_id':'review1','all_issues_recorded':True,'issue_ids':['M1']}}
    assert quality(meta,review)['state']=='pending_author_confirmation'
    assert quality(meta,{**review,'major_concerns':[{**issue,'blocking':True}]})['state']=='revision_required'

def test_confirmation_binds_content_and_review(tmp_path,monkeypatch):
    (tmp_path/'report.md').write_text('| C1 | text | S1 | E1 | 分析 | b | s | m |',encoding='utf-8')
    (tmp_path/'selected_evidence.md').write_text('evidence',encoding='utf-8')
    meta = {**META,'output_sha256':{name:bridge.sha(tmp_path/name) for name in ('report.md','selected_evidence.md')}}
    (tmp_path/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    monkeypatch.setattr(bridge,'report_files',lambda rid:(tmp_path,tmp_path/'report.md',tmp_path/'selected_evidence.md'))
    monkeypatch.setattr(bridge,'cached_review',lambda *args:{'id':'review1','review':REVIEW})
    hashes=load_quality(tmp_path,meta,{'review':REVIEW})['hashes']
    with pytest.raises(ValueError): bridge.confirm_author('report','model',hashes,False)
    with pytest.raises(ValueError): bridge.confirm_author('report','model',{},True)
    assert bridge.confirm_author('report','model',hashes,True)['quality']['author_confirmed']
    (tmp_path/'report.md').write_text('tampered',encoding='utf-8')
    with pytest.raises(ValueError): bridge.confirm_author('report','model',hashes,True)

def test_disposition_records_every_minor_and_binds_current_review(tmp_path,monkeypatch):
    (tmp_path/'report.md').write_text('| C1 | text | S1 | E1 | 笔记分析 | b | s | m |',encoding='utf-8')
    (tmp_path/'selected_evidence.md').write_text('evidence',encoding='utf-8')
    meta={**META,'output_sha256':{name:bridge.sha(tmp_path/name) for name in ('report.md','selected_evidence.md')}}
    (tmp_path/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    issue={'id':'m1','blocking':False,'concern':'concern'}
    review={**REVIEW,'minor_comments':[issue]}
    monkeypatch.setattr(bridge,'report_files',lambda rid:(tmp_path,tmp_path/'report.md',tmp_path/'selected_evidence.md'))
    monkeypatch.setattr(bridge,'cached_review',lambda *args:{'id':'review1','review':review})
    with pytest.raises(ValueError): bridge.save_review_disposition('report','model',[],{})
    saved=bridge.save_review_disposition(tmp_path.name,'model',['m1'],{'m1':'已核对报告第2节并改为单独陈述。'})
    assert saved['quality']['state']=='pending_author_confirmation'
    assert saved['quality']['confirmation_allowed']
    disposition=json.loads((tmp_path/'review_disposition.json').read_text(encoding='utf-8'))
    assert disposition['review_id']=='review1' and disposition['all_issues_recorded']
    hashes=saved['quality']['hashes']
    assert load_quality(tmp_path,meta,{'id':'review1','review':review})['confirmation_allowed']
    disposition['report_sha256']='stale'
    (tmp_path/'review_disposition.json').write_text(json.dumps(disposition),encoding='utf-8')
    assert not load_quality(tmp_path,meta,{'id':'review1','review':review})['confirmation_allowed']
    (tmp_path/'review_disposition.json').write_text('{}',encoding='utf-8')
    assert load_quality(tmp_path,meta,{'review':review})['hashes'] != hashes
