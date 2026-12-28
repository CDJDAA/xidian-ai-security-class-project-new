import hashlib
import json
from pathlib import Path
import pytest
from api.services import research_quality as q
from api.services.quality_regression import check_fact
from api.services.report_quality import quality

CASES=json.loads((Path(__file__).parent/'fixtures/quality_cases.json').read_text(encoding='utf-8'))

@pytest.mark.parametrize('case',CASES,ids=lambda x:x['id'])
def test_fixed_quality_cases(case):
    assert check_fact(case['claim'],case['source'])==case['expected']

def make_report(path):
    path.mkdir(exist_ok=True)
    (path/'report.md').write_text('| C1 | claim | S1 | E1 | note | scope | section | gap |',encoding='utf-8')
    (path/'selected_evidence.md').write_text('Source note: notes/a.md\nnew evidence',encoding='utf-8')
    (path/'manifest.json').write_text('{}',encoding='utf-8')

def test_source_binding_checks_page_hash_quote_and_scope(tmp_path,monkeypatch):
    report=tmp_path/'report';make_report(report)
    pdf=tmp_path/'paper.pdf';pdf.write_bytes(b'fixture PDF')
    monkeypatch.setattr(q,'pdf_page_text',lambda *args:'exact original quote')
    item={'claim_id':'C1','file':'paper.pdf','sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),
          'pdf_page':1,'quote':'original quote','version':'local version unknown','locator':'Table 1',
          'scope':'number only','limitations':'not full verification'}
    result=q.save_bindings(report,[item],tmp_path)
    assert not result['full_text_verified']
    assert 'requires_review' in result['bindings'][0]['verification']
    with pytest.raises(ValueError):q.save_bindings(report,[{**item,'quote':'invented'}],tmp_path)
    with pytest.raises(ValueError):q.save_bindings(report,[{**item,'file':'../outside.pdf'}],tmp_path)
    with pytest.raises(ValueError):q.save_bindings(report,[{**item,'sha256':'bad'}],tmp_path)

def test_closed_issue_requires_explicit_new_evidence_and_parent_integrity(tmp_path):
    parent=tmp_path/'parent';make_report(parent)
    review={'major_concerns':[],'minor_comments':[{'id':'m1','blocking':False}]}
    event={'issue_id':'m1','problem_key':'metric','category':'style','state':'resolved','reason':'already stated'}
    q.record_issue(parent,'r1',review,event)
    child=tmp_path/'child';make_report(child)
    (child/'manifest.json').write_text(json.dumps({'revision_of':'parent','parent_report_sha256':hashlib.sha256((parent/'report.md').read_bytes()).hexdigest()}),encoding='utf-8')
    assert q.history(child)[0]['state']=='resolved'
    with pytest.raises(ValueError):q.record_issue(child,'r2',review,{**event,'state':'open'})
    with pytest.raises(ValueError):q.record_issue(child,'r2',review,{**event,'state':'reopened'})
    q.record_issue(child,'r2',review,{**event,'state':'reopened','new_evidence_quote':'new evidence','new_evidence_source':'notes/a.md'})
    assert q.history(child)[0]['state']=='reopened'
    (parent/'report.md').write_text('tampered',encoding='utf-8')
    with pytest.raises(ValueError):q.history(child)

def test_blocking_issue_cannot_be_closed_as_style(tmp_path):
    make_report(tmp_path)
    with pytest.raises(ValueError):q.record_issue(tmp_path,'r',{'major_concerns':[{'id':'M1','blocking':True}]},
        {'issue_id':'M1','problem_key':'bad','category':'style','state':'not_adopted','reason':'preference'})

def test_open_fact_issue_prevents_confirmation():
    meta={'claim_ids':['C1'],'status':'completed','_open_research_issues':['metric']}
    review={'claim_checks':[{'claim_id':'C1','verdict':'supported'}]}
    assert quality(meta,review)['state']=='revision_required'
