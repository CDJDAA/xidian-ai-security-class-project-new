from research_agent.claim_evidence import clean_excerpt, clean_evidence, build_ledger, quantity_in_excerpt


def test_inline_duplicate_row_keeps_complete_suffix_and_is_idempotent():
    prefix = '| S1:C03 | setting | truncated'
    complete = prefix + ' full | comparison | result | support | limit | locator | review |'
    raw = prefix + complete
    assert clean_excerpt(raw) == complete
    assert clean_excerpt(complete) == complete


def test_different_claim_reference_in_cell_is_not_deleted():
    row = '| S1:C03 | cites | S1:C04 | other cells |'
    assert clean_excerpt(row) == row


def test_note_contradictions_are_quarantined_without_rewriting_quote():
    raw = '[Evidence E6 | source S1 | kind paper_note_excerpt]\n变体数量显著更多；未统计变体数。'
    cleaned, _ = clean_evidence(raw, [{'path': 'a'}])
    assert '变体数量显著更多；未统计变体数。' in cleaned
    assert '变体总量未知' in cleaned
    assert clean_evidence(cleaned, [{'path': 'a'}])[0] == cleaned


def test_risky_generation_patterns_are_review_flags():
    answer = 'multi-CaMeL ASR 0.0%–0.2%\n单次模拟运行\n当前主流协议都基于树\n疫苗示例训练显著提升'
    _, warnings = build_ledger(answer, '', [])
    assert any('配置核验' in w for w in warnings)
    assert any('实验条件核验' in w for w in warnings)
    assert any('整个领域' in w for w in warnings)
    assert any('干预核验' in w for w in warnings)


def test_separated_configurations_and_scoped_wording_do_not_trigger_flags():
    answer = 'individual CaMeL 为 0.2%，multi-CaMeL 为 0.0%。\n该论文分析层级树；主动疫苗报告均值较高，统计显著性未知。'
    _, warnings = build_ledger(answer, '', [])
    assert not any('配置核验' in w or '整个领域' in w or '干预核验' in w for w in warnings)


def test_percentage_point_delta_notation_requires_explicit_rate_difference():
    text = '任务成功率，$\\Delta$（no CaMeL → multi-CaMeL）：−37.5、−20.6'
    assert quantity_in_excerpt('37.5 个百分点', text)
    assert quantity_in_excerpt('20.6pp', text)
    assert not quantity_in_excerpt('7.5 个百分点', text)
    assert not quantity_in_excerpt('37.5%', text)
    assert not quantity_in_excerpt('37.5 个百分点', '成功率 37.5%')
    assert not quantity_in_excerpt('37.5 个百分点', '任务成功率 37.5%')
    assert quantity_in_excerpt('9.2 个百分点', 'costs −9.2 pts of multi-issue resolution')
    assert not quantity_in_excerpt('9.2 个百分点', 'costs 9.2 dollars')
