import pytest
from research_agent.claim_evidence import build_ledger
from research_agent.obsidian_traceability import split_mapping_row, process_mapping
from research_agent.obsidian_ideation import audit_writing_output


def row(locator='E1', kind='待验证假设'):
    return f'| C1 | 可能有效 | S1 | {locator} | {kind} | limited | discussion | 待验证 |'


def test_full_evidence_tag_does_not_break_table_or_change_claim():
    text=row('[Evidence E1 | source S1 | kind theme_secondary]')
    assert len(split_mapping_row(text)) == 10
    out,changes,issues=process_mapping(text,'', [{'path':'Agent-IFC/20_Themes/a.md'}])
    assert not issues
    assert any(c['scope']=='escape_evidence_annotation_pipes' for c in changes)
    assert r'\|' in out
    ledger,warnings=build_ledger(out,'[Evidence E1 | source S1 | kind theme_secondary]\n可能有效', [{'path':'Agent-IFC/20_Themes/a.md'}])
    assert ledger['claims'][0]['evidence_ids']==['E1']
    assert not warnings


def test_theme_claim_is_rejected_even_without_e_binding():
    _,issues=build_ledger(row('', '原论文结论'),'', [{'path':'Agent-IFC/20_Themes/a.md'}])
    assert any('二手来源' in i for i in issues)
    assert any('未绑定' in i for i in issues)


def test_no_experiment_statement_and_format_example_are_not_false_alarms():
    report='不开展新实验。所有主张均已绑定原文 `[Paper: ...]` 定位。\n' + row('定位缺失')
    warnings=audit_writing_output(report,'', [],output_kind='synthesis')
    assert not any('是否开展' in w or '[Paper: ...]' in w for w in warnings)
    real_claim=row('[Paper: ...]')
    assert any('疑似被截断' in w for w in audit_writing_output(real_claim,'',[]))


def test_percentage_points_and_scope_flags_remain_review_required():
    text='含环拓扑（DAG/共享状态）\nPD（Prompt Denial）\n语言层防御固有的高协作税\n' + row('E1','笔记分析').replace('可能有效','协作度下降 34.8 个百分点')
    _,issues=build_ledger(text,'[Evidence E1 | source S1 | kind note_analysis]\n降幅 26.4 个百分点',[])
    for token in ('数值未','DAG','PD','范围核验'):
        assert any(token in i for i in issues)
