import copy
import pytest
from research_agent.verified_claims import create_catalog, record_review, chapter_material


def catalog(kind='笔记分析',issues=None):
    ledger={'claims':[{'claim_id':'C1','claim':'limited','evidence_ids':['E1'],'evidence_type':kind,'link_issues':issues or []}],
            'sources':[{'path':'a'}], 'evidence_units':[{'id':'E1','source_id':'S1','kind':'note_analysis','excerpt':'limited [Paper: A]'}]}
    return create_catalog(ledger,'report','bundle')


def approve(c):
    return record_review(c,'C1','supported','author','主张与摘录一致','只核验笔记摘录，未核验PDF')


def test_new_catalog_is_not_verified():
    c=catalog()
    with pytest.raises(ValueError,match='未通过'): chapter_material(c,['C1'],'bundle')


def test_review_records_history_and_scope():
    c=approve(catalog())
    assert '未核验PDF' in chapter_material(c,['C1'],'bundle')
    assert len(c['history'])==1
    record_review(c,'C1','partial','author','条件遗漏','笔记摘录')
    with pytest.raises(ValueError): chapter_material(c,['C1'],'bundle')


@pytest.mark.parametrize('field',['claim','evidence'])
def test_mutated_basis_cannot_reuse_review(field):
    c=approve(catalog())
    if field=='claim': c['claims'][0]['basis']['claim']['claim']='changed'
    else: c['claims'][0]['basis']['evidence'][0]['excerpt']='changed'
    with pytest.raises(ValueError): chapter_material(c,['C1'],'bundle')


def test_changed_bundle_unknown_claim_and_empty_selection_blocked():
    c=approve(catalog())
    for ids,b in [(['C1'],'new'),(['C9'],'bundle'),([], 'bundle')]:
        with pytest.raises(ValueError): chapter_material(c,ids,b)


def test_unsupported_and_hypotheses_never_become_fact_inputs():
    with pytest.raises(ValueError): approve(catalog(issues=['missing']))
    c=approve(catalog(kind='待验证假设'))
    with pytest.raises(ValueError,match='假设'): chapter_material(c,['C1'],'bundle')


def test_chapter_preparation_uses_only_reviewed_material(tmp_path, monkeypatch):
    import json
    from research_agent import obsidian_ideation as mod
    c=approve(catalog())
    file=tmp_path/'catalog.json'
    file.write_text(json.dumps(c),encoding='utf-8')
    monkeypatch.setattr(mod,'load_obsidian_bundle',lambda:(tmp_path/'bundle','UNREVIEWED EXTRA MATERIAL','bundle'))
    monkeypatch.setenv('OBSIDIAN_VERIFIED_CLAIMS_FILE',str(file))
    monkeypatch.setenv('OBSIDIAN_CHAPTER_CLAIMS','C1')
    result=mod.prepare_writing_inputs('起草章节')
    assert result['generation_scope']=='verified_claims_chapter'
    assert 'UNREVIEWED EXTRA MATERIAL' not in result['prompt']
    assert '[Paper: A]' in result['prompt']
    with pytest.raises(ValueError,match='补充 Reference'):
        mod.prepare_writing_inputs('章节','绕过证据范围')
    monkeypatch.setenv('OBSIDIAN_CHAPTER_CLAIMS','C2')
    with pytest.raises(ValueError): mod.prepare_writing_inputs('章节')


def test_shared_long_evidence_is_not_repeated_for_each_chapter_claim():
    c=catalog()
    for i in range(2,9):
        item=copy.deepcopy(c['claims'][0]);item['claim_id']=f'C{i}'
        item['basis']['claim']['claim_id']=f'C{i}'
        from research_agent.verified_claims import fingerprint
        item['basis_hash']=fingerprint(item['basis']);c['claims'].append(item)
    for item in c['claims']:
        record_review(c,item['claim_id'],'supported','machine reviewer','matched','excerpt only')
    prompt=chapter_material(c,[f'C{i}' for i in range(1,9)],'bundle')
    assert prompt.count('limited [Paper: A]')==1
