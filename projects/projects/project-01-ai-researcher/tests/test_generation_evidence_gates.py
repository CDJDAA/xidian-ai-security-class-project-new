from research_agent.obsidian_ideation import select_relevant_evidence
from research_agent.claim_evidence import build_ledger
import pytest


def bundle(items):
    return "\n\n".join(f"## 来源 {i}：{title}\n```yaml\ntitle: '{title}'\nsource_note: Agent-IFC/10_Papers/{i}.md\nnote_sha256: hash\n```\n### 提取内容\n{body}\n### 原文证据定位索引\n" for i,(title,body) in enumerate(items,1))


def test_named_paper_survives_source_cap_and_heading_only_chunks():
    data=bundle([(f'Agent security {i}', '## 研究想法\n\nsecurity attack defense ' * 8) for i in range(5)] + [('Thought Virus: Viral Misalignment', '## 10 实验\nSubliminal propagation 9.4× [Paper: p.6]')])
    evidence,sources=select_relevant_evidence('security attack defense; 必须包含 Thought Virus',data,6000)
    assert any(s['required_by_question'] and 'Thought Virus' in s['title'] for s in sources)
    assert '9.4×' in evidence


def test_required_paper_budget_failure_is_explicit():
    data=bundle([('Thought Virus: Viral Misalignment', '## Results\n' + 'propagation ' * 100)])
    with pytest.raises(ValueError,match='必需论文未进入'):
        select_relevant_evidence('Thought Virus',data,500)


def test_numbers_checked_against_bound_source_and_undefined_claims():
    evidence='[Evidence E1 | source S1 | kind paper_note_excerpt]\nRate 60.7% [Paper: A]\n[Evidence E2 | source S2 | kind paper_note_excerpt]\nRate 26.4% [Paper: B]'
    row='| C1 | Rate 26.4% | S1 | E1 [Paper: B] | 原论文结论 | limited | intro | none |\n提纲 C9'
    ledger,issues=build_ledger(row,evidence,[])
    assert any('数值未' in i for i in issues)
    assert any('定位未在绑定' in i for i in issues)
    assert any('C9' in i for i in issues)
    assert not ledger['semantic_verified']


def test_hypothesis_cannot_be_promoted_to_finding():
    evidence='[Evidence E1 | source S1 | kind hypothesis]\n[Hypothesis] 签名可能降低风险 [Paper: A]'
    row='| C1 | 签名降低风险 | S1 | E1 [Paper: A] | 原论文结论 | limited | intro | none |'
    _,issues=build_ledger(row,evidence,[])
    assert any('不能直接标为原论文' in i for i in issues)
    assert any('研究假设被归入' in i for i in issues)


def test_orbit_short_name_and_four_primary_papers_are_required():
    titles=['ORBIT: A Framework', 'Multi-Agent Security Tax: Costs', 'Can CaMeLs Talk? Security', 'Thought Virus: Viral Misalignment']
    data=bundle([(t,'## Findings\nA bounded security finding [Paper: p.1]\n\n## 研究想法\n[Hypothesis] security '*2) for t in titles])
    evidence,sources=select_relevant_evidence('ORBIT; Security Tax; Can CaMeLs Talk; Thought Virus',data,6000)
    assert len(sources)==4
    assert all(s['required_by_question'] for s in sources)
    assert all(s['primary_excerpt_selected'] for s in sources)


def test_missing_named_paper_and_heading_evidence_are_rejected():
    from research_agent.claim_evidence import annotate_evidence
    with pytest.raises(ValueError,match='指定论文未'):
        select_relevant_evidence('ORBIT security',bundle([('Other security','## Facts\nsecurity findings')]),1000)
    sources=[{'path':'a'}]
    evidence=annotate_evidence('Source note: a\nSource note SHA-256: hash\n\n## Title only\n\nActual finding [Paper: A]',sources)
    assert '[Evidence E1 |' in evidence
    assert '[Evidence E2 |' not in evidence
    assert evidence.index('[Evidence E1 |') > evidence.index('## Title only')
    _,warnings=build_ledger('| C1 | finding | S1 | E1 | 原论文结论 | limited | intro | none |','[Evidence E1 | source S1 | kind paper_note_excerpt]\n## Title only',sources)
    assert any('只有标题' in w for w in warnings)


def test_primary_papers_exclude_duplicate_theme():
    data=bundle([('ORBIT: A Framework','## Findings\nsecurity [Paper: p.1]'),('Theme','## Findings\nsecurity ORBIT [Paper: p.1]')])
    data=data.replace('Agent-IFC/10_Papers/2.md','Agent-IFC/20_Themes/theme.md')
    _,sources=select_relevant_evidence('ORBIT security',data,1500)
    assert all('/20_Themes/' not in s['path'] for s in sources)
