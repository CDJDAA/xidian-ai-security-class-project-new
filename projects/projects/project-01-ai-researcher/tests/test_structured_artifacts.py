import hashlib
import json
from copy import deepcopy

import pytest

from research_agent.structured_ideation import save_result,validate_readiness,export_draft_inputs
from research_agent.structured_writing import VERSION,atomize


def fixture():
    text='A monitor reduced attacks in the tested benchmark. The result does not establish general immunity.'
    evidence='Source note: a.md\nSource note SHA-256: note\n\n[Evidence E1 | source S1 | kind primary_pdf_excerpt]\n'+text+'\n[Paper: PDF p. 1]'
    atoms=atomize(evidence)
    claims=[dict(claim_id=f'C{i}',atom_id='E1.R1',text=t,conditions='所测基准',quote=atoms[0]['text'],topic=topic,type='finding')
        for i,(t,topic) in enumerate([('监控在所测基准中减少攻击。','效果'),('该结果不构成普遍免疫。','边界')],1)]
    reviews=[dict(claim_id=c['claim_id'],verdict='supported',reason='原文支持受限命题',evidence_quote_id='E1.R1') for c in claims]
    result=dict(version=VERSION,ready_for_drafting=True,author_approved=False,claims=claims,atoms=atoms,
        history=[dict(claims=claims,reviews=reviews)],blocking_issues=[])
    inputs=dict(selected_text=evidence,selected_sources=[{'path':'a.md','title':'Paper','note_sha256':'note'}],
        source_path='bundle.md',source_hash='bundle',primary_provenance=[{'evidence_id':'E1'}])
    return inputs,result


def test_saving_ready_artifacts_exports_deduplicated_packet_and_rejects_tampering(tmp_path,monkeypatch):
    monkeypatch.setenv('OBSIDIAN_VAULT_PATH',str(tmp_path));monkeypatch.setenv('OBSIDIAN_RESULT_OUTPUT_DIR','results')
    monkeypatch.setattr('research_agent.primary_sources.verify_provenance',lambda p:None)
    inputs,result=fixture()
    path=save_result(result,inputs,'question','test-model')
    assert validate_readiness(path.parent)['ready_for_drafting']
    task=export_draft_inputs(path.parent)
    assert task['prompt_chars']<36000
    assert task['claim_count']==2
    assert (path.parent/'chapter_input.md').read_text(encoding='utf-8').count('A monitor reduced attacks')==1
    meta=json.loads((path.parent/'manifest.json').read_text(encoding='utf-8'))
    assert not meta['audit_warnings']
    assert meta['author_status']=='pending_human_review'
    assert all(hashlib.sha256((path.parent/n).read_bytes()).hexdigest()==h for n,h in meta['output_sha256'].items())
    path.write_text('tampered report',encoding='utf-8')
    with pytest.raises(ValueError,match='已变化'):validate_readiness(path.parent)


def test_changed_or_rejected_claim_cannot_gain_ready_artifact(tmp_path,monkeypatch):
    monkeypatch.setenv('OBSIDIAN_VAULT_PATH',str(tmp_path));monkeypatch.setenv('OBSIDIAN_RESULT_OUTPUT_DIR','results')
    inputs,result=fixture()
    result['claims']=deepcopy(result['claims']);result['claims'][0]['text']='审核后加入的新主张'
    with pytest.raises(ValueError,match='审核后'):save_result(result,inputs,'q','model')
    inputs,result=fixture();result['history'][-1]['reviews'][0]['verdict']='partial'
    with pytest.raises(ValueError,match='未获支持'):save_result(result,inputs,'q','model')


def test_unready_packet_cannot_export_manuscript_inputs(tmp_path,monkeypatch):
    monkeypatch.setenv('OBSIDIAN_VAULT_PATH',str(tmp_path));monkeypatch.setenv('OBSIDIAN_RESULT_OUTPUT_DIR','results')
    inputs,result=fixture();result['ready_for_drafting']=False;result['blocking_issues']=['需要补原文']
    path=save_result(result,inputs,'q','model')
    with pytest.raises(ValueError,match='未通过'):export_draft_inputs(path.parent)
