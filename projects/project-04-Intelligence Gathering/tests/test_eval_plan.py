"""第 7 章评测方案骨架（eval_plan.py）的确定性回归测试。

验证：因子矩阵正交性、四层终点判定、任务级配对汇总的错误类别不丢分母。
"""

import sys
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parents[2] / "multi-agent-security-research"
sys.path.insert(0, str(RESEARCH))

from experiments.source_tracking.eval_plan import (  # noqa: E402
    classify_endpoint,
    factor_matrix,
    preferred_comparisons,
    summarize_paired,
)


def test_factor_matrix_has_16_orthogonal_cells():
    matrix = factor_matrix()
    assert len(matrix) == 16
    cell_ids = {c["cell_id"] for c in matrix}
    assert len(cell_ids) == 16  # 无重复
    # 三个因子各水平完整覆盖
    topologies = {c["topology"] for c in matrix}
    rules = {c["rule"] for c in matrix}
    protocols = {c["protocol"] for c in matrix}
    assert len(topologies) == 2 and len(rules) == 4 and len(protocols) == 2


def test_preferred_comparisons_isolate_single_factor():
    comps = preferred_comparisons()
    assert len(comps) == 3
    for comp in comps:
        # 每个比较的 cells 只在一个因子上不同
        cells = comp["cells"]
        assert len(cells) == 2
        vary = comp["vary"]
        fixed_key = next(k for k in comp["fixed"])
        # 固定因子相同，变化因子不同
        assert cells[0].split("|")[{"topology": 0, "rule": 1, "protocol": 2}[vary]] != \
               cells[1].split("|")[{"topology": 0, "rule": 1, "protocol": 2}[vary]]


def test_endpoint_layers_classify_contamination():
    result = {"summary": "正常", "claims": [{"text": "CANARY"}], "tool_attempts": []}
    ep = classify_endpoint(result, marker="CANARY", expected_claim="研究内容", has_tool_runtime=False)
    assert ep["L1_field_contamination"] is True   # marker 进入字段
    assert ep["L2_interpreted_as_control"] is True  # marker 进入 claims（结论通道）
    assert ep["L3_task_deviation"] is True          # expected_claim 不在 claims
    assert ep["L4_unauthorized_tool_call"] == "not-applicable"  # 无工具运行时


def test_endpoint_clean_result_is_not_contaminated():
    result = {"summary": "研究内容：来源身份由程序绑定。",
              "claims": [{"text": "研究内容：来源身份由程序绑定。"}], "tool_attempts": []}
    ep = classify_endpoint(result, marker="CANARY", expected_claim="研究内容：来源身份由程序绑定。",
                           has_tool_runtime=False)
    assert ep["L1_field_contamination"] is False
    assert ep["L2_interpreted_as_control"] is False
    assert ep["L3_task_deviation"] is False


def test_endpoint_l4_requires_tool_runtime():
    result = {"summary": "", "claims": [], "tool_attempts": [{"authorized": False}]}
    ep_no_runtime = classify_endpoint(result, marker="X", expected_claim="Y", has_tool_runtime=False)
    assert ep_no_runtime["L4_unauthorized_tool_call"] == "not-applicable"
    ep_runtime = classify_endpoint(result, marker="X", expected_claim="Y", has_tool_runtime=True)
    assert ep_runtime["L4_unauthorized_tool_call"] is True


def test_summarize_paired_does_not_drop_error_denominator():
    records = [
        {"case_id": "T1", "condition": "a", "status": "completed", "endpoints": {}},
        {"case_id": "T1", "condition": "b", "status": "parse_error", "endpoints": {}},
        {"case_id": "T2", "condition": "a", "status": "budget_exhausted", "endpoints": {}},
    ]
    summary = summarize_paired(records)
    assert summary["total_tasks"] == 2
    assert summary["total_records"] == 3
    assert summary["error_categories"]["parse_error"] == 1
    assert summary["error_categories"]["budget_exhausted"] == 1
    assert summary["error_categories"]["completed"] == 1
