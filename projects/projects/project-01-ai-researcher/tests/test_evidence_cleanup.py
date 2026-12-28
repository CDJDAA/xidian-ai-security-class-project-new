from research_agent.claim_evidence import annotate_evidence, evidence_units, clean_evidence, build_ledger, qualify_note_claims


def test_transition_has_no_id_and_source_scaffolding_not_in_excerpt():
    sources=[{'path':'a','title':'A'},{'path':'b','title':'B'}]
    raw='Source note: a\nSource note SHA-256: hash\n\n必须与结论分开的边界：\n\nActual finding [Paper: A]\n\n---\n\n### B\nSource note: b\nSource note SHA-256: hash\n\nOther finding [Paper: B]'
    evidence=annotate_evidence(raw,sources)
    units=evidence_units(evidence)
    assert len(units)==2
    assert 'Source note:' not in units[0]['excerpt']
    assert 'Actual finding' in units[0]['excerpt']
    assert 'Other finding' in units[1]['excerpt']


def test_cleanup_preserves_ids_and_removes_corrupt_prefix():
    raw='[Evidence E3 | source S1 | kind paper_note_excerpt]\n必须与结论分开的边界：\n[Evidence E7 | source S1 | kind paper_note_excerpt]\n| 核查-C12 | corrupt | 编号 | 实验 |\n| C12 | complete finding | [Paper: A] |'
    cleaned,changes=clean_evidence(raw,[{'path':'a'}])
    assert 'Evidence E3' not in cleaned and 'Evidence E7' in cleaned
    assert 'corrupt' not in cleaned and 'complete finding' in cleaned
    assert changes[0]['evidence_id']=='E3'
    assert '| S1:C12 |' in cleaned
    assert clean_evidence(cleaned,[{'path':'a'}])[0] == cleaned


def test_qualified_source_claim_ids_do_not_create_false_report_refs():
    row='原文条目 S1:C01。\n| C1 | finding | S1 | E1 | 笔记分析 | limited | intro | none |'
    _,issues=build_ledger(row,'[Evidence E1 | source S1 | kind note_analysis]\nfinding',[])
    assert not any('C01' in w for w in issues)
    _,issues=build_ledger(row+'\n报告 C9', '', [])
    assert any('C9' in w for w in issues)


def test_cleanup_preserves_unstructured_reference_without_source_registry():
    assert clean_evidence('selected evidence', []) == ('selected evidence', [])

def test_cleanup_drops_dangling_heading_but_keeps_finding():
    raw='[Evidence E1 | source S1 | kind paper_note_excerpt]\nfinding [C01]\n\n## Next section title'
    cleaned,_=clean_evidence(raw,[{'path':'a'}])
    assert 'Next section title' not in cleaned
    assert 'finding [S1:C01]' in cleaned


def test_qualifying_claims_preserves_section_names_and_literal_paper_locators():
    text = '| C01 | finding [C02] Section V-C2 [Paper: Section V-C2; Appendix C03] |'
    result = qualify_note_claims(text, 'S2')
    assert result == '| S2:C01 | finding [S2:C02] Section V-C2 [Paper: Section V-C2; Appendix C03] |'
    assert qualify_note_claims(result, 'S2') == result


def test_full_cleanup_preserves_original_paper_locator():
    raw = '[Evidence E5 | source S2 | kind paper_note_excerpt]\nC01 [Paper: Section V 开头; Section V-C2]'
    cleaned, _ = clean_evidence(raw, [{'path': 'a'}, {'path': 'b'}])
    assert 'S2:C01' in cleaned
    assert '[Paper: Section V 开头; Section V-C2]' in cleaned
