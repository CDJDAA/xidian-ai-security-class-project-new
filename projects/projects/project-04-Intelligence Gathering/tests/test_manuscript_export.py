import json
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET
import pytest
from api.services import manuscript_export as svc


@pytest.fixture
def manuscript(tmp_path,monkeypatch):
    report=tmp_path/'report.md';report.write_text('| C1 | 主张 | S1 | E1 |',encoding='utf-8')
    evidence=tmp_path/'selected_evidence.md';evidence.write_text('[Evidence E1 | source S1 | kind paper_note_excerpt]\n冻结证据原文。',encoding='utf-8')
    monkeypatch.setattr(svc.bridge,'report_files',lambda rid:(tmp_path,report,evidence))
    run_id='a'*32;path=svc.outlines.folder('r',run_id);path.mkdir(parents=True)
    run={'id':run_id,'status':'completed','outline':[{'title':'引言'},{'title':'讨论'}],'terminology':'统一用语','chapters':[{'draft_id':'d1'},{'draft_id':'d2'}],'inputs':svc.outlines.inputs('r')[1]}
    (path/'manifest.json').write_text(json.dumps(run),encoding='utf-8')
    for i in range(1,3):
        folder=tmp_path/'chapter_drafts'/f'd{i}';folder.mkdir(parents=True)
        draft=folder/'draft.md';draft.write_text(f'第{i}章主张。[C1]\n\n尚待验证。[证据不足]',encoding='utf-8')
        meta={'id':f'd{i}','organization':{'run_id':run_id,'chapter_id':f'CH{i}'},'inputs':{'report_sha256':svc.bridge.sha(report),'evidence_sha256':svc.bridge.sha(evidence)},'draft_sha256':svc.bridge.sha(draft)}
        (folder/'manifest.json').write_text(json.dumps(meta),encoding='utf-8')
    return tmp_path,run_id


def test_export_preserves_evidence_gaps_and_reference_missing_fields(manuscript):
    root,run_id=manuscript
    exported=svc.create('r',run_id,['d1','d2'],[])
    kinds={x['kind'] for x in exported['check']['issues']}
    assert {'evidence_gap','reference_incomplete','pending_verification','transition_pending'}<=kinds
    assert exported['check']['ready'] is False
    markdown=svc.download('r',exported['id'],'md').read_text(encoding='utf-8')
    assert '[证据不足]' in markdown and '【缺少title】' in markdown and '冻结证据原文' in markdown
    assert '[C1]' in markdown
    with zipfile.ZipFile(svc.download('r',exported['id'],'docx')) as z:
        for name in z.namelist():ET.fromstring(z.read(name))
        assert '冻结证据原文' in z.read('word/document.xml').decode()


def test_assembly_rejects_wrong_chapter_order(manuscript):
    _,run_id=manuscript
    with pytest.raises(ValueError,match='对应提纲章节'):svc.assemble('r',run_id,['d2','d1'])


def test_export_detects_tampering(manuscript):
    _,run_id=manuscript;exported=svc.create('r',run_id,['d1','d2'],[])
    path=svc.download('r',exported['id'],'md');path.write_text('changed',encoding='utf-8')
    with pytest.raises(ValueError,match='完整性'):svc.download('r',exported['id'],'md')


def test_semantic_audit_runs_against_selected_versions(manuscript,monkeypatch):
    _,run_id=manuscript;calls=[]
    monkeypatch.setattr(svc.outlines,'audit',lambda model,chapters,*args:(calls.append(chapters) or [],{'total_tokens':1}))
    exported=svc.create('r',run_id,['d1','d2'],[{'source_id':'S1','authors':'Author','year':'2026','title':'Title','venue':'Venue','doi':'10.1234/test'}],True)
    assert calls[0][0]['draft_id']=='d1'
    assert exported['check']['transition_status']=='checked'
    assert not any(i['kind']=='reference_incomplete' for i in exported['check']['issues'])


def test_word_escaping_and_unicode():
    with zipfile.ZipFile(BytesIO(svc.word_bytes('# 中文标题\n\nA & B < C [E1]'))) as z:
        root=ET.fromstring(z.read('word/document.xml'))
        assert 'A & B < C [E1]' in ''.join(root.itertext())


def test_review_packet_is_bound_to_actual_word(manuscript):
    _, run_id = manuscript
    exported = svc.create('r', run_id, ['d1', 'd2'], [])
    packet = svc.review_packet('r', exported['id'])
    assert packet['run_id'] == run_id
    assert '第1章主张。[C1]' in packet['manuscript']
    assert '冻结证据原文' in packet['manuscript']
    assert packet['docx_sha256'] == exported['files']['manuscript.docx']
    assert packet['review_status'] == 'prepared_not_reviewed'
    assert packet['model_calls'] == 0


def test_review_packet_detects_word_content_loss_even_with_updated_hash(manuscript):
    _, run_id = manuscript
    exported = svc.create('r', run_id, ['d1', 'd2'], [])
    path = svc.download('r', exported['id'], 'docx')
    path.write_bytes(svc.word_bytes('# 内容缺失'))
    manifest = json.loads((path.parent/'manifest.json').read_text(encoding='utf-8'))
    manifest['files']['manuscript.docx'] = svc.bridge.sha(path)
    (path.parent/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='内容不一致'):
        svc.review_packet('r', exported['id'])


def test_export_attaches_verified_metadata_and_original_trace(manuscript,monkeypatch):
    from api.services import reference_verification as refs
    from tests.test_reference_verification import REF,mock_fetch
    _,run_id=manuscript
    monkeypatch.setattr(refs,'fetch',mock_fetch)
    refs.verify('r',[REF])
    value=svc.create('r',run_id,['d1','d2'],[REF])
    assert value['check']['citation_trace']['bibliography'][0]['status']=='metadata_matched'
    assert not any(i['kind']=='bibliography_verification' for i in value['check']['issues'])
    assert any(i['kind']=='original_source_gap' for i in value['check']['issues'])
    markdown=svc.download('r',value['id'],'md').read_text(encoding='utf-8')
    assert '10.1234/example' in markdown and '引用到原文核验记录' in markdown
