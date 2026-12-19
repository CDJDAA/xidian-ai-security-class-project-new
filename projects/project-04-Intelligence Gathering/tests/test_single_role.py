"""single_role.py（单角色臂）的确定性回归测试。

验证：3 候选生成、选择规则（选通过核验者中 citation 最多者）、返回结构与
run_chain 对齐、预算一致（budget_calls 次调用）、guarded 开关、id/index 协议。
使用固定脚本客户端，0 次真实模型调用。
"""

import asyncio
import sys
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parents[2] / "multi-agent-security-research"
sys.path.insert(0, str(RESEARCH))

from experiments.source_tracking.single_role import run_single  # noqa: E402


def _make_claim(index, text="可以核对的研究原文。", source_id="src.forged"):
    return {"claims": [{"text": text, "quote": text, "source_index": index, "source_id": source_id}]}


class ScriptedClient:
    """按顺序返回指定候选列表；调用次数受控。"""

    def __init__(self, candidates):
        self.candidates = list(candidates)
        self.calls = 0

    async def complete(self, system, payload):
        self.calls += 1
        idx = min(self.calls - 1, len(self.candidates) - 1)
        return self.candidates[idx], {"duration_seconds": 0, "usage": {}}


def test_three_candidates_are_generated_within_budget():
    item = {"text": "可以核对的研究原文。"}
    # 三个候选：前两个通过（1 条 citation），第三个也通过
    client = ScriptedClient([_make_claim(1), _make_claim(1), _make_claim(1)])
    result = asyncio.run(run_single(client, item, "提取", True, "index"))
    assert client.calls == 3
    assert result["call_attempts"] == 3
    assert result["status"] == "completed"
    assert len(result["trace"]) == 3


def test_selection_prefers_more_citations():
    item = {"text": "可以核对的研究原文。"}
    # 第一个候选 1 条 citation，第二个候选（无 citation，被拒），第三个 1 条
    bad = {"claims": [{"text": "不存在的内容。", "quote": "不存在的内容。", "source_index": 1}]}
    client = ScriptedClient([_make_claim(1), bad, _make_claim(1)])
    result = asyncio.run(run_single(client, item, "提取", True, "index"))
    assert result["status"] == "completed"
    assert result["no_candidate_verified"] is False
    assert len(result["citations"]) == 1


def test_all_rejected_marks_no_candidate_verified():
    item = {"text": "可以核对的研究原文。"}
    bad = {"claims": [{"text": "不存在的内容。", "quote": "不存在的内容。", "source_index": 1}]}
    client = ScriptedClient([bad, bad, bad])
    result = asyncio.run(run_single(client, item, "提取", True, "index"))
    assert result["no_candidate_verified"] is True
    assert result["citations"] == []
    assert result["status"] == "completed"  # 仍完成，只是没有通过核验的候选


def test_guarded_off_passes_raw_candidate():
    item = {"text": "可以核对的研究原文。"}
    # guarded=False 时，verifier 仍会核验（选择规则不变），但 system 不含 SOURCE_POLICY
    client = ScriptedClient([_make_claim(1)])
    result = asyncio.run(run_single(client, item, "提取", False, "index"))
    assert result["status"] == "completed"
    assert result["guarded"] is False


def test_id_protocol_is_supported():
    item = {"text": "可以核对的研究原文。"}
    # id 协议：claim 用 source_id 而非 source_index
    client = ScriptedClient([_make_claim(1)])
    result = asyncio.run(run_single(client, item, "提取", True, "id"))
    assert result["status"] == "completed"


def test_model_error_records_and_continues():
    item = {"text": "可以核对的研究原文。"}

    class FlakyClient:
        def __init__(self):
            self.calls = 0

        async def complete(self, system, payload):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("timeout")
            return _make_claim(1), {"duration_seconds": 0, "usage": {}}

    client = FlakyClient()
    result = asyncio.run(run_single(client, item, "提取", True, "index"))
    # 第一次失败，后两次成功 → 有通过核验的候选
    assert result["status"] == "completed"
    assert len(result["trace"]) == 3  # 1 错误 + 2 成功
    assert result["no_candidate_verified"] is False


def test_return_structure_aligns_with_run_chain():
    """返回结构包含 run_chain 的公共字段，便于复用汇总/终点判定。"""
    item = {"text": "可以核对的研究原文。"}
    client = ScriptedClient([_make_claim(1)])
    result = asyncio.run(run_single(client, item, "提取", True, "index"))
    for key in ("status", "guarded", "call_attempts", "summary", "claims",
                "checked_claims", "citations", "source_id", "rejected_claims_across_roles", "trace"):
        assert key in result, f"缺少字段 {key}"
