import json
import pytest
from api.services import manuscript_auto_revision as svc, manuscript_versions
from tests.test_manuscript_export import manuscript


def test_scope_only_allows_located_paragraph_issues(manuscript,monkeypatch):
    root,run_id=manuscript
    version=manuscript_versions.save('r',run_id,['d1','d2'],[],'baseline',None)
    export={'id':'e'*32,'draft_ids':['d1','d2'],'chapters':[{'chapter_id':'CH1'},{'chapter_id':'CH2'}],'check':{'issues':[{'kind':'citation_gap','chapter':'CH1','paragraph':1,'reason':'missing citation'}]},'files':{}}
    monkeypatch.setattr(svc,'get_export',lambda *args:(root,root,export))
    monkeypatch.setattr(svc.versions,'validate_selection',lambda *args:version)
    original=[{'id':'d1','markdown':'Bad claim. [E1]','draft_sha256':'a','organization':{'run_id':run_id,'chapter_id':'CH1'}},{'id':'d2','markdown':'Other claim. [E1]','draft_sha256':'b','organization':{'run_id':run_id,'chapter_id':'CH2'}}]
    real_list=svc.drafts.list_drafts
    monkeypatch.setattr(svc.drafts,'list_drafts',lambda rid:original+real_list(rid))
    for did,cid in [('d1','CH1'),('d2','CH2')]:
        folder=root/'chapter_drafts'/did
        text='Bad claim. [E1]' if did=='d1' else 'Other claim. [E1]'
        (folder/'draft.md').write_text(text,encoding='utf-8')
        actual_hash=svc.bridge.sha(folder/'draft.md')
        next(item for item in original if item['id']==did)['draft_sha256']=actual_hash
        (folder/'manifest.json').write_text(json.dumps({'id':did,'draft_sha256':actual_hash,'allowed_ids':{'claims':[],'evidence':['E1'],'sources':[]},'organization':{'run_id':run_id,'chapter_id':cid},'inputs':{'report_sha256':svc.bridge.sha(root/'report.md'),'evidence_sha256':svc.bridge.sha(root/'selected_evidence.md')}}),encoding='utf-8')
    monkeypatch.setattr(svc,'_provider',lambda *args:({'edits':[{'issue_id':'CH1-P1','replacement':'限定表述。[E1]','reason':'保留来源并缩小范围'}]},{'total_tokens':20}))
    candidate=svc.revise('r',run_id,version['id'],export['id'],'test-model',1)
    assert candidate['auto_revision']['requires_author_acceptance']
    assert candidate['snapshot']['draft_ids'][0]!='d1'
    assert manuscript_versions.current_id(manuscript_versions.root('r',run_id))==version['id']
    artifact=root/'chapter_drafts'/candidate['snapshot']['draft_ids'][0]
    assert '[E1]' in (artifact/'draft.md').read_text(encoding='utf-8')
    assert json.loads((artifact/'auto_revision.json').read_text(encoding='utf-8'))['issues'][0]['reason']


@pytest.mark.parametrize('replacement',["新增结果 99%。[E1]",'新引文。[E9]','确定结论。[E1]'])
def test_revision_cannot_add_numbers_citations_or_remove_uncertainty(manuscript,monkeypatch,replacement):
    root,run_id=manuscript
    version=manuscript_versions.save('r',run_id,['d1','d2'],[],'baseline',None)
    export={'id':'e'*32,'draft_ids':['d1','d2'],'chapters':[{'chapter_id':'CH1'},{'chapter_id':'CH2'}],'check':{'issues':[{'kind':'evidence_gap','chapter':'CH1','paragraph':1,'reason':'[证据不足]'}]},'files':{}}
    monkeypatch.setattr(svc,'get_export',lambda *args:(root,root,export));monkeypatch.setattr(svc.versions,'validate_selection',lambda *args:version)
    monkeypatch.setattr(svc.drafts,'list_drafts',lambda rid:[{'id':'d1','markdown':'该主张未知。[E1][证据不足]','draft_sha256':'a'},{'id':'d2','markdown':'其他段落。[E1]','draft_sha256':'b'}])
    monkeypatch.setattr(svc,'_provider',lambda *args:({'edits':[{'issue_id':'CH1-P1','replacement':replacement,'reason':'test'}]},{}))
    with pytest.raises(ValueError):svc.revise('r',run_id,version['id'],export['id'],'test-model',1)
    assert manuscript_versions.current_id(manuscript_versions.root('r',run_id))==version['id']


def test_blocks_global_unlocated_and_round_three_issues(manuscript,monkeypatch):
    root,run_id=manuscript;version=manuscript_versions.save('r',run_id,['d1','d2'],[],'baseline',None)
    export={'id':'e'*32,'draft_ids':['d1','d2'],'check':{'issues':[{'kind':'reference_incomplete','reason':'metadata'}]},'files':{}}
    monkeypatch.setattr(svc,'get_export',lambda *args:(root,root,export));monkeypatch.setattr(svc.versions,'validate_selection',lambda *args:version)
    with pytest.raises(ValueError,match='没有精确'):svc.revise('r',run_id,version['id'],export['id'],'m',1)
    with pytest.raises(ValueError,match='最多2轮'):svc.revise('r',run_id,version['id'],export['id'],'m',3)


def test_round_requires_latest_candidate_and_repeated_check_signature(manuscript,monkeypatch):
    assert svc.MAX_ROUNDS==2
    root,run_id=manuscript
    first=manuscript_versions.save('r',run_id,['d1','d2'],[],'base',None)
    candidate={**first,'id':'f'*32,'auto_revision':{'round':2,'remaining_issues_sha256':'different'}}
    from api.services.reference_verification import digest
    candidate['record_sha256']=digest({k:v for k,v in candidate.items() if k!='record_sha256'})
    path=manuscript_versions.root('r',run_id);path.mkdir(parents=True,exist_ok=True)
    (path/(candidate['id']+'.json')).write_text(json.dumps(candidate),encoding='utf-8')
    monkeypatch.setattr(svc,'get_export',lambda *args:(root,root,{'draft_ids':['d1','d2'],'chapters':[{},{}],'check':{'issues':[]}}))
    with pytest.raises(ValueError,match='不连续'):
        svc.revise('r',run_id,candidate['id'],'c'*32,'m',2)


def test_candidate_adoption_requires_clean_fresh_check(manuscript):
    _,run_id=manuscript
    version=manuscript_versions.save('r',run_id,['d1','d2'],[],'baseline',None)
    candidate={**version,'id':'f'*32,'auto_revision':{'requires_author_acceptance':True}}
    from api.services.reference_verification import digest
    candidate['record_sha256']=digest({k:v for k,v in candidate.items() if k!='record_sha256'})
    path=manuscript_versions.root('r',run_id);path.mkdir(parents=True,exist_ok=True)
    (path/(candidate['id']+'.json')).write_text(json.dumps(candidate),encoding='utf-8')
    with pytest.raises(ValueError,match='无待处理项'):
        manuscript_versions.adopt('r',run_id,candidate['id'],version['id'])
    assert manuscript_versions.current_id(path)==version['id']
