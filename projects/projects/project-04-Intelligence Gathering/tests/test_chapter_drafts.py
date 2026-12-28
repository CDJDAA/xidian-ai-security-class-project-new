from api.services.chapter_drafts import validate_draft
from api.services.chapter_drafts import validate_verification
import pytest

EVIDENCE='[Evidence E1 | source S1 | kind primary]\nThe attack crossed agent boundaries.\n[Evidence E2 | source S2 | kind note_analysis]\nThe defense is unverified.'

def result(quote='The attack crossed agent boundaries.',eid='E1'):
    return [{'paragraph':'跨智能体传播。[E1]','verdict':'supported','reason':'直接支持','evidence':[{'id':eid,'quote':quote,'source':'模型来源','pdf_page':None,'reason':'范围有限'}]}]

def test_verification_requires_full_paragraph_coverage():
    with pytest.raises(ValueError,match='遗漏段落'):
        validate_verification(result(),['跨智能体传播。[E1]','第二段'],EVIDENCE,[],{'E1'})

def test_verification_checks_quote_within_exact_unit():
    with pytest.raises(ValueError,match='对应 Evidence'):
        validate_verification(result('The defense is unverified.'),['跨智能体传播。[E1]'],EVIDENCE,[],{'E1','E2'})

def test_verification_rejects_uncited_support():
    with pytest.raises(ValueError,match='未被该段引用'):
        validate_verification(result('The defense is unverified.','E2'),['跨智能体传播。[E1]'],EVIDENCE,[],{'E1','E2'})

def test_verification_preserves_server_source():
    checks=result()
    validate_verification(checks,['跨智能体传播。[E1]'],EVIDENCE,[],{'E1'})
    assert checks[0]['evidence'][0]['source']=='[Evidence E1 | source S1 | kind primary]'

def test_verification_rejects_invented_pdf_page():
    checks=result();checks[0]['evidence'][0]['pdf_page']=4
    with pytest.raises(ValueError,match='PDF'):
        validate_verification(checks,['跨智能体传播。[E1]'],EVIDENCE,[],{'E1'})

def test_verify_saves_and_reads_hash_bound_history(tmp_path,monkeypatch):
    import json
    from api.services import chapter_drafts as svc
    report=tmp_path/'report.md'; report.write_text('| C1 | 跨智能体传播 | S1 | E1 |',encoding='utf-8')
    evidence=tmp_path/'selected_evidence.md'; evidence.write_text(EVIDENCE,encoding='utf-8')
    folder=tmp_path/'chapter_drafts'/'test'; folder.mkdir(parents=True)
    draft=folder/'draft.md';draft.write_text('跨智能体传播。[E1]',encoding='utf-8')
    meta={'draft_sha256':svc.bridge.sha(draft),'inputs':{'report_sha256':svc.bridge.sha(report),'evidence_sha256':svc.bridge.sha(evidence)},'allowed_ids':{'claims':['C1'],'evidence':['E1','E2'],'sources':['S1','S2']}}
    (folder/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    monkeypatch.setattr(svc.bridge,'report_files',lambda rid:(tmp_path,report,evidence))
    monkeypatch.setenv('AI_API_KEY','test-only')
    class Response:
        def raise_for_status(self): pass
        def json(self):return {'choices':[{'message':{'content':json.dumps({'checks':result()})}}],'usage':{'total_tokens':50}}
    monkeypatch.setattr(svc.httpx,'post',lambda *args,**kwargs:Response())
    saved=svc.verify_draft('report','test','test-model')
    assert svc.verifications('report','test')[0]['id']==saved['id']
    evidence.write_text(EVIDENCE+'changed',encoding='utf-8')
    assert svc.verifications('report','test')==[]


@pytest.fixture
def revision_context(tmp_path,monkeypatch):
    import json
    from api.services import chapter_drafts as svc
    report=tmp_path/'report.md';report.write_text('report',encoding='utf-8')
    evidence=tmp_path/'selected_evidence.md';evidence.write_text(EVIDENCE,encoding='utf-8')
    folder=tmp_path/'chapter_drafts'/'parent';folder.mkdir(parents=True)
    draft=folder/'draft.md';draft.write_text('# 标题\n\n跨智能体传播。[E1]\n',encoding='utf-8')
    meta={'id':'parent','section':'引言','inputs':{'report_sha256':svc.bridge.sha(report),'evidence_sha256':svc.bridge.sha(evidence)},'draft_sha256':svc.bridge.sha(draft),'allowed_ids':{'claims':[],'evidence':['E1'],'sources':[]}}
    (folder/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    review={'id':'review','checks':result(),'draft_sha256':svc.bridge.sha(draft),'report_sha256':svc.bridge.sha(report),'evidence_sha256':svc.bridge.sha(evidence),'bindings_sha256':None}
    (folder/'verification_review.json').write_text(json.dumps(review),encoding='utf-8')
    monkeypatch.setattr(svc.bridge,'report_files',lambda rid:(tmp_path,report,evidence))
    return svc,draft


def test_author_revision_independent_and_history_readable(revision_context):
    svc,parent=revision_context
    original=parent.read_bytes()
    child=svc.revise_verified_draft('r','parent','review',[{'paragraph_index':0,'action':'modify','reason':'限定结论范围','replacement':'仅在所述威胁模型中观察到跨智能体传播。[E1]'}])
    assert parent.read_bytes()==original
    assert child['parent_id']=='parent' and child['needs_verification'] is True
    assert '# 标题' in child['markdown']
    assert svc.verifications('r',child['id'])==[]
    row=next(d for d in svc.list_drafts('r') if d['id']==child['id'])
    assert row['decisions'][0]['reason']=='限定结论范围'


@pytest.mark.parametrize('decisions',[
    [],
    [{'paragraph_index':1,'action':'reject','reason':'不同意'}],
    [{'paragraph_index':0,'action':'reject','reason':''}],
    [{'paragraph_index':0,'action':'modify','reason':'修改','replacement':'跨智能体传播。[E1]'}],
    [{'paragraph_index':0,'action':'reject','reason':'不同意','replacement':'改写'}],
])
def test_author_revision_rejects_incomplete_or_ambiguous_actions(revision_context,decisions):
    svc,_=revision_context
    with pytest.raises(ValueError): svc.revise_verified_draft('r','parent','review',decisions)


def test_author_reject_keeps_original_and_requires_valid_review(revision_context):
    svc,parent=revision_context
    decisions=[{'paragraph_index':0,'action':'reject','reason':'经作者核对保留'}]
    child=svc.revise_verified_draft('r','parent','review',decisions)
    assert child['markdown']==parent.read_text(encoding='utf-8')
    with pytest.raises(ValueError,match='过期'):
        svc.revise_verified_draft('r','parent','unknown',decisions)


def test_adopting_problem_requires_revision_and_no_verification_is_inherited(revision_context):
    import json
    svc,parent=revision_context
    path=parent.parent/'verification_review.json'
    review=svc.bridge.read_json(path);review['checks'][0]['verdict']='partial'
    path.write_text(json.dumps(review),encoding='utf-8')
    decision={'paragraph_index':0,'action':'adopt','reason':'补充适用范围'}
    with pytest.raises(ValueError,match='需提供修订正文'):
        svc.revise_verified_draft('r','parent','review',[decision])
    child=svc.revise_verified_draft('r','parent','review',[{**decision,'replacement':'范围尚未证实。[证据不足]'}])
    assert child['needs_verification'] and child['model_calls']==0


def test_stale_evidence_blocks_revision(revision_context):
    svc,parent=revision_context
    evidence=parent.parent.parent.parent/'selected_evidence.md'
    evidence.write_text('new evidence',encoding='utf-8')
    with pytest.raises(ValueError,match='过期'):
        svc.revise_verified_draft('r','parent','review',[{'paragraph_index':0,'action':'reject','reason':'保留'}])


def test_accepts_existing_claim_and_evidence_markers_with_wrapped_paragraph():
    text = '该结论来自冻结证据摘录，\n并且仅适用于所述威胁模型。[C1][E2]\n\n证据尚不足以确认边界。 [证据不足]'
    assert validate_draft(text, {'C1'}, {'E2'}, {'S1'}) == []


def test_rejects_unknown_citation_and_uncited_factual_paragraph():
    text = '结果显示该方法有效。[E9]\n\n该方法在其他场景也有效。'
    errors = validate_draft(text, {'C1'}, {'E2'}, set())
    assert any('不存在的编号 [E9]' in error for error in errors)
    assert any('缺少引用' in error for error in errors)


def test_ignores_headings_and_markdown_tables():
    text = '# 引言\n\n| 项目 | 内容 |\n| --- | --- |\n| 方法 | 描述 |\n\n本段尚无支持材料。[证据不足]'
    assert validate_draft(text, set(), set(), set()) == []
