import json
import pytest
from api.services import manuscript_outline as svc


def test_outline_requires_distinct_titles_and_purposes():
    with pytest.raises(ValueError): svc.validate_outline([{'title':'引言','purpose':'背景'}],'')
    with pytest.raises(ValueError,match='重复'):
        svc.validate_outline([{'title':'引言','purpose':'背景'},{'title':'引言','purpose':'讨论'}],'')
    with pytest.raises(ValueError,match='职责'):
        svc.validate_outline([{'title':'引言','purpose':'背景'},{'title':'讨论','purpose':''}],'')


def test_detects_duplicate_paragraph_and_invalid_cross_reference():
    paragraph='这是足够长的跨章节重复段落，用于确认程序能识别原样重复的内容，避免同一论证被反复呈现。[E1]'
    issues=svc.deterministic_issues([{'markdown':paragraph},{'markdown':paragraph+'\n\n参见[章节:CH9]。'}])
    assert {i['kind'] for i in issues}=={'duplicate','cross_reference'}
    assert svc.deterministic_issues([{'markdown':'参见[章节:CH2]。'},{'markdown':'其他内容。'}])==[]


def test_audit_rejects_fabricated_quotes_and_single_chapter_contradiction():
    chapters=[{'markdown':'方法有效。'},{'markdown':'方法无效。'}]
    issue={'kind':'contradiction','chapters':['CH1','CH2'],'reason':'适用条件可能不同',
           'quotes':[{'chapter':'CH1','text':'方法有效。'},{'chapter':'CH2','text':'方法无效。'}]}
    svc.validate_audit({'issues':[issue]},chapters)
    with pytest.raises(ValueError,match='原文'):
        svc.validate_audit({'issues':[{**issue,'quotes':[{'chapter':'CH1','text':'不存在'}]}]},chapters)
    with pytest.raises(ValueError,match='两个章节'):
        svc.validate_audit({'issues':[{**issue,'quotes':issue['quotes'][:1]}]},chapters)


@pytest.fixture
def run_context(tmp_path,monkeypatch):
    report=tmp_path/'report.md';report.write_text('report',encoding='utf-8')
    evidence=tmp_path/'selected_evidence.md';evidence.write_text('evidence',encoding='utf-8')
    monkeypatch.setattr(svc.bridge,'report_files',lambda rid:(tmp_path,report,evidence))
    run_id='a'*32;path=svc.folder('r',run_id);path.mkdir(parents=True)
    value={'id':run_id,'report_id':'r','model':'test-model','outline':[{'title':'引言','purpose':'背景'},{'title':'讨论','purpose':'局限'}],
      'terminology':'统一术语','inputs':svc.inputs('r')[1],'chapters':[],'status':'queued'}
    return path,value,evidence


def test_worker_passes_order_terms_previous_text_and_saves_results(run_context,monkeypatch):
    path,value,_=run_context;calls=[]
    def generate(rid,model,title,purpose,organization):
        calls.append(organization)
        return {'id':str(len(calls)),'markdown':title+'正文。[E1]','validation_errors':[]}
    monkeypatch.setattr(svc.drafts,'generate',generate)
    monkeypatch.setattr(svc,'audit',lambda *args:([],{'total_tokens':12}))
    svc.worker(path,value)
    saved=svc.bridge.read_json(path/'manifest.json')
    assert saved['status']=='completed' and len(saved['chapters'])==2
    assert calls[1]['terminology']=='统一术语'
    assert calls[1]['previous_chapters'][0]['markdown']=='引言正文。[E1]'
    assert svc.list_runs('r')[0]['stale'] is False


def test_generation_failure_preserves_first_chapter(run_context,monkeypatch):
    path,value,_=run_context
    def generate(rid,model,title,purpose,organization):
        if title=='讨论':raise ValueError('模型失败')
        return {'id':'first','markdown':'正文[E1]','validation_errors':[]}
    monkeypatch.setattr(svc.drafts,'generate',generate)
    svc.worker(path,value)
    saved=svc.bridge.read_json(path/'manifest.json')
    assert saved['status']=='failed' and saved['chapters'][0]['draft_id']=='first'


def test_version_change_stops_later_generation(run_context,monkeypatch):
    path,value,evidence=run_context
    def generate(*args):
        evidence.write_text('changed',encoding='utf-8')
        return {'id':'first','markdown':'正文[E1]','validation_errors':[]}
    monkeypatch.setattr(svc.drafts,'generate',generate)
    svc.worker(path,value)
    assert value['status']=='failed' and len(value['chapters'])==1
    assert svc.list_runs('r')[0]['stale'] is True


def test_restart_marks_running_task_interrupted(run_context):
    path,value,_=run_context
    value['status']='running';svc.write(path,value)
    assert svc.list_runs('r')[0]['status']=='interrupted'
