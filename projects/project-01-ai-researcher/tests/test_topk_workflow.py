import csv
import json

import pytest

from paper_agent.topk_writer import tex
from topk_assistant import audit, trace
from topk_workflow import FIELDS, INPUT, analyze, export_session, load_session, read_evidence, run


def points(tmp_path, cases, *, basic=False):
    path = tmp_path / ("basic.csv" if basic else "points.csv")
    defaults = dict.fromkeys(FIELDS, "")
    defaults.update(
        source_id="test", source_url="" if basic else "https://example.com/paper",
        locator="表1", evidence_type="point", axis="utility",
        setting_id="run1", system="Basic" if basic else "fixture",
        dataset="test QA", k_definition="进入模型的文档数", k_values="5",
        metric="准确率", value="30", unit="%", result="测试用记录", limitation="合成数据",
    )
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        for i, case in enumerate(cases):
            writer.writerow(dict(defaults, evidence_id=f"T{i}") | case)
    return path


def test_public_seed_end_to_end(tmp_path):
    files = run(INPUT / "research_brief.md", INPUT / "literature_evidence.csv", tmp_path)
    assert {p.name for p in files} == {
        "topk_evidence_matrix.csv", "topk_analysis.md", "claim_audit.json",
        "paper.md", "paper.tex", "utility_deltas.svg"
    }
    paper = (tmp_path / "paper.md").read_text(encoding="utf-8")
    assert "1.5个百分点" in paper
    assert "不能画联合权衡曲线" in paper
    assert "未输入 Basic 汇总表" in paper
    assert "额外取回更多文档" in paper  # research-brief question reaches the manuscript
    report = (tmp_path / "topk_analysis.md").read_text(encoding="utf-8")
    assert "没有可重算" in report


def test_compare_same_setting_only(tmp_path):
    rows = read_evidence(points(tmp_path, [
        {}, {"k_values": "10", "value": "42"},
        {"k_values": "20", "value": "99", "system": "other"},
        {"k_values": "20", "value": "70", "setting_id": "run2"},
        {"k_values": "20", "value": "60", "unit": "ratio"},
    ]))
    comparisons, joint = analyze(rows)
    assert [(left.ks, right.ks, diff) for left, right, diff in comparisons] == [((5,), (10,), 12)]
    assert not joint


def test_joint_requires_matching_measured_grid(tmp_path):
    cases = [{}, {"k_values": "10"}, {"axis": "privacy", "metric": "risk"},
             {"axis": "privacy", "metric": "risk", "k_values": "20"}]
    assert not analyze(read_evidence(points(tmp_path, cases)))[1]
    cases[-1]["k_values"] = "10"
    assert analyze(read_evidence(points(tmp_path, cases)))[1]


@pytest.mark.parametrize("case", [
    {"system": "Local"}, {"value": "Infinity"}, {"k_values": "1;2"},
    {"evidence_type": "risk_context"},
])
def test_basic_rejects_invalid_records(tmp_path, case):
    with pytest.raises(ValueError):
        read_evidence(points(tmp_path, [case], basic=True), basic=True)


def test_duplicate_measurement_rejected(tmp_path):
    with pytest.raises(ValueError, match="重复记录"):
        analyze(read_evidence(points(tmp_path, [{}, {"value": "20"}])))


def test_tex_escapes_user_text():
    assert tex(r"\input{secret} # 2%") == r"\textbackslash{}input\{secret\} \# 2\%"


def test_literature_plan_and_trace(tmp_path):
    _, rows, cards = load_session(INPUT / "research_brief.md", INPUT / "literature_evidence.csv")
    result = audit("utility", rows, cards, literature_only=True)
    assert result["status"] == "仅在所列设定下支持"
    assert "同来源" in audit("joint", rows, cards)["gap"]
    assert "保持" in result["plan"]
    assert "图11" in trace(result["findings"][0], rows)


@pytest.mark.parametrize("origin", ["course", "simulated"])
def test_joint_origin_and_export(tmp_path, origin):
    path = points(tmp_path, [
        {}, {"k_values": "10", "value": "42"},
        {"axis": "privacy", "metric": "测试风险指标"},
        {"axis": "privacy", "metric": "测试风险指标", "k_values": "10"},
    ], basic=True)
    session = load_session(INPUT / "research_brief.md", INPUT / "literature_evidence.csv",
                           path, origin=origin)
    _, rows, cards = session
    result = audit("joint", rows, cards)
    assert result["findings"][0]["evidence_ids"] == ["T0", "T2", "T1", "T3"]
    assert "42" in trace(result["findings"][0], rows)
    assert audit("joint", rows, cards, literature_only=True)["status"] == "证据不足"
    export_session(session, tmp_path / "output")
    paper = (tmp_path / "output" / "paper.md").read_text(encoding="utf-8")
    data = json.loads((tmp_path / "output" / "claim_audit.json").read_text(encoding="utf-8"))
    assert result["findings"][0]["id"] in data["traces"]
    assert ("课程实验结果" in paper) == (origin == "course")
    assert ("【T0】" in paper) == (origin == "course")
    assert ("不能画联合权衡曲线" in paper) == (origin == "simulated")


def test_selection_does_not_leak_other_findings(tmp_path):
    session = load_session(INPUT / "research_brief.md", INPUT / "literature_evidence.csv")
    export_session(session, tmp_path, selected=["E:U01"])
    assert "【U02】" not in (tmp_path / "paper.md").read_text(encoding="utf-8")
    assert "【U02】" in (tmp_path / "topk_analysis.md").read_text(encoding="utf-8")


def test_exposure_is_not_privacy_and_mismatch_is_explained(tmp_path):
    path = points(tmp_path, [
        {}, {"k_values": "10", "setting_id": "run2"},
        {"axis": "exposure", "metric": "上下文暴露率"},
        {"axis": "exposure", "metric": "上下文暴露率", "k_values": "10"},
    ], basic=True)
    _, rows, cards = load_session(INPUT / "research_brief.md", INPUT / "literature_evidence.csv",
                                  path, origin="course")
    assert audit("joint", rows, cards)["status"] == "证据不足"
    assert audit("privacy", rows, cards)["status"] == "证据不足"
    assert "setting_id" in next(c.method for c in cards if c.id == "E:T1")
