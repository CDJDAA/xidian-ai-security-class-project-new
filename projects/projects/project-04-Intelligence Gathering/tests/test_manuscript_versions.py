import json
import pytest
from tests.test_manuscript_export import manuscript
from api.services import manuscript_versions as svc, manuscript_export as exports


def test_save_restore_current_and_keep_parent_history(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初始整稿',None)
    second=svc.save('r',run_id,['d1','d2'],[{'source_id':'S1','title':'核实标题'}],'补充书目',first['id'])
    state=svc.list_versions('r',run_id)
    assert state['current_id']==second['id']
    assert second['parent_id']==first['id']
    assert svc.load('r',run_id,first['id'])['snapshot']['references']==[]
    restored=svc.save('r',run_id,['d1','d2'],[],'恢复初始内容',second['id'])
    assert restored['id']!=first['id'] and restored['parent_id']==second['id']
    assert len(svc.list_versions('r',run_id)['versions'])==3


def test_optimistic_current_pointer_rejects_stale_window(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'窗口一保存',None)
    with pytest.raises(ValueError,match='其他操作更新'):
        svc.save('r',run_id,['d1','d2'],[],'窗口二旧状态保存',None)
    assert svc.list_versions('r',run_id)['current_id']==first['id']


def test_identical_content_reuses_version_and_requires_note(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初稿',None)
    repeated=svc.save('r',run_id,['d1','d2'],[],'无内容修改',first['id'])
    assert repeated['id']==first['id'] and repeated['reused']
    with pytest.raises(ValueError,match='说明'):svc.save('r',run_id,['d1','d2'],[],'',first['id'])


def test_export_rejects_unsaved_bibliography_and_binds_correct_version(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初稿',None)
    with pytest.raises(ValueError,match='不一致'):
        exports.create('r',run_id,['d1','d2'],[{'source_id':'S1'}],version_id=first['id'])
    exported=exports.create('r',run_id,['d1','d2'],[],version_id=first['id'])
    assert exported['manuscript_version_id']==first['id']
    status=svc.list_versions('r',run_id)['versions'][0]
    assert status['check_state']=='valid' and status['exports'][0]['valid']


def test_new_verification_invalidates_existing_export(manuscript):
    directory,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初稿',None)
    exports.create('r',run_id,['d1','d2'],[],version_id=first['id'])
    record={'id':'latest','draft_sha256':svc.bridge.sha(directory/'chapter_drafts/d1/draft.md'),
       'report_sha256':svc.bridge.sha(directory/'report.md'),'evidence_sha256':svc.bridge.sha(directory/'selected_evidence.md'),
       'bindings_sha256':None,'checks':[]}
    (directory/'chapter_drafts/d1/verification_latest.json').write_text(json.dumps(record),encoding='utf-8')
    status=svc.list_versions('r',run_id)['versions'][0]
    assert status['check_state']=='outdated' and not status['exports'][0]['valid']


def test_source_change_preserves_version_as_stale_history(manuscript):
    directory,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初稿',None)
    (directory/'selected_evidence.md').write_text('new evidence',encoding='utf-8')
    state=svc.list_versions('r',run_id)
    assert state['current_id']==first['id'] and state['versions'][0]['stale']


def test_content_tampering_and_path_traversal_rejected(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初稿',None)
    path=svc.root('r',run_id)/(first['id']+'.json')
    record=json.loads(path.read_text(encoding='utf-8'));record['note']='tampered'
    path.write_text(json.dumps(record),encoding='utf-8')
    with pytest.raises(ValueError,match='完整性'):svc.load('r',run_id,first['id'])
    with pytest.raises(ValueError):svc.load('r',run_id,'../bad')


def test_versions_route_and_version_bound_export(manuscript):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.routers.literature_reviews import router
    _,run_id=manuscript
    app=FastAPI();app.include_router(router);client=TestClient(app)
    base='/literature-reviews/reports/r/manuscript-outlines/'+run_id
    assert client.post(base+'/exports',json={'draft_ids':['d1','d2'],'references':[]}).status_code==400
    response=client.post(base+'/versions',json={'draft_ids':['d1','d2'],'references':[],'note':'整稿版本','expected_current':None})
    assert response.status_code==200
    vid=response.json()['id']
    assert client.get(base+'/versions').json()['current_id']==vid
    response=client.post(base+'/exports',json={'draft_ids':['d1','d2'],'references':[],'version_id':vid})
    assert response.status_code==200 and response.json()['manuscript_version_id']==vid


def test_new_bibliography_verification_invalidates_check(manuscript,monkeypatch):
    from api.services import reference_verification as refs
    from tests.test_reference_verification import REF,mock_fetch
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[REF],'含书目的整稿',None)
    exports.create('r',run_id,['d1','d2'],[REF],version_id=first['id'])
    monkeypatch.setattr(refs,'fetch',mock_fetch)
    refs.verify('r',[REF])
    assert svc.list_versions('r',run_id)['versions'][0]['check_state']=='outdated'


def test_reference_edit_creates_new_unchecked_version(manuscript):
    _,run_id=manuscript
    first=svc.save('r',run_id,['d1','d2'],[],'初始整稿',None)
    exports.create('r',run_id,['d1','d2'],[],version_id=first['id'])
    second=svc.save('r',run_id,['d1','d2'],[{'source_id':'S1','doi':'10.1234/test'}],'补充DOI',first['id'])
    rows={v['id']:v for v in svc.list_versions('r',run_id)['versions']}
    assert rows[second['id']]['check_state']=='pending'
    assert rows[first['id']]['check_state']=='valid'
