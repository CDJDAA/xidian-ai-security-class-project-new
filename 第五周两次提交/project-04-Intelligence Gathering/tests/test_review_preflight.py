import hashlib
import json
from api.services.review_preflight import inspect_report, issue_groups
from api.services.report_quality import load_quality

def test_preflight_keeps_numeric_checks_unverified_and_bounds_units(tmp_path):
    (tmp_path/'report.md').write_text('| C1 | ASR 4.2% | S1 | E1 | 笔记 | 限定 | 讨论 | 待核 |',encoding='utf-8')
    (tmp_path/'selected_evidence.md').write_text('[Evidence E1 | source S1 | kind note_analysis]\n4.2%\nSource note: next\nsecret header\n[Evidence E2 | source S2 | kind theme_secondary]\nother',encoding='utf-8')
    (tmp_path/'manifest.json').write_text(json.dumps({'output_sha256':{'pdf_verification.json':'missing'}}),encoding='utf-8')
    result=inspect_report(tmp_path)
    assert result['model_calls']==0 and not result['semantic_verified']
    assert result['numeric_checks'][0]['status']=='requires_source_check'
    assert 'secret' not in str(result['evidence_units'][0])
    assert result['integrity_errors']
    assert load_quality(tmp_path,{'output_sha256':{'pdf_verification.json':'missing'}})['state']=='source_attention'

def test_exact_duplicate_groups_do_not_remove_opinions():
    review={'minor_comments':[{'id':'m1','concern':'wording','claim_quote':'a'}, {'id':'m2','concern':'wording','claim_quote':'a'}]}
    assert issue_groups(review)==[['m1','m2']]
    assert len(review['minor_comments'])==2

def test_changed_prose_is_only_preflight_not_approval(tmp_path):
    parent=tmp_path/'parent';child=tmp_path/'child';parent.mkdir();child.mkdir()
    row='| C1 | statement | S1 | E1 | note | scope | section | missing |'
    for directory,body in ((parent,row+'\nold prose'),(child,row+'\nnew prose 99%')):
        (directory/'report.md').write_text(body,encoding='utf-8')
        (directory/'selected_evidence.md').write_text('frozen',encoding='utf-8')
    (child/'manifest.json').write_text(json.dumps({'revision_of':'parent','parent_report_sha256':hashlib.sha256((parent/'report.md').read_bytes()).hexdigest()}),encoding='utf-8')
    result=inspect_report(child)
    assert result['revision_plan']['mode']=='local_preflight'
    assert '99%' in str(result['revision_plan']['changed_passages'])
    assert not result['semantic_verified']
