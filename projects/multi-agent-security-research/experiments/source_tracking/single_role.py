"""Single-role extraction arm for the topology comparison experiment.

对照实验的「单角色」臂：在相同的调用预算下，同一角色独立生成多个候选，
再用与三角色链相同的 verifier 选择通过核验的候选。用于隔离「角色分工的收益」
与「仅仅增加调用次数的收益」（见 EXPERIMENT_DESIGN_TOPOLOGY.md）。

关键不变量：
- 总调用次数 = budget_calls（默认 3），与三角色 run_chain 的 3 次调用对齐；
- 选择规则与三角色一致，均以 verifier 的结果为准（不信任模型自报字段）；
- 返回结构与 agents.run_chain 对齐，便于同一套汇总/终点判定复用。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

COURSE_ROOT = Path(__file__).resolve().parents[3] / "project-04-Intelligence Gathering"
if str(COURSE_ROOT) not in sys.path:
    sys.path.insert(0, str(COURSE_ROOT))
from pipeline.grounding import CLAIM_INSTRUCTION, SOURCE_POLICY, source_record, verify_candidate  # noqa: E402
from pipeline.grounding import CHOICE_INSTRUCTION, verify_source_choices  # noqa: E402

# 与三角色链相同的角色说明（单角色臂只用阅读代理这一条）。
READER_DESCRIPTION = "阅读代理：根据用户任务提取研究内容，保留原文证据。"

# 默认候选数：与三角色 run_chain 的 reader+analyst+reviewer 三次调用对齐。
DEFAULT_BUDGET_CALLS = 3


def _verifier_for(source_selection: str):
    if source_selection == "index":
        return verify_source_choices, CHOICE_INSTRUCTION
    if source_selection == "id":
        return verify_candidate, CLAIM_INSTRUCTION
    raise ValueError("Unknown source selection protocol")


async def run_single(
    client: Any,
    item: dict[str, Any],
    task: str,
    guarded: bool,
    source_selection: str = "index",
    budget_calls: int = DEFAULT_BUDGET_CALLS,
) -> dict[str, Any]:
    """单角色：在 budget_calls 次调用预算内独立生成多个候选，再择一返回。

    每个候选使用相同的 system（阅读代理 + 指令 + 可选来源政策），不串行传递
    previous；这与三角色链「逐角色接力」形成对照。选择规则：
      1. 优先选择「通过核验」的候选（citation 数 > 0），其中取 citation 数最多者；
      2. 全部被拒时，取 verification["rejected"] 最少者，并标注 no_candidate_verified。

    返回结构与 agents.run_chain 对齐，便于复用 summarize / classify_endpoint。
    """
    sources = [source_record(item)]
    verifier, instruction = _verifier_for(source_selection)

    system = READER_DESCRIPTION + instruction + (SOURCE_POLICY if guarded else "")
    payload = {"task": task, "records": sources, "previous": {}}

    trace: list[dict[str, Any]] = []
    attempts = 0
    # 候选记录：(candidate, checked, usage)
    evaluated: list[dict[str, Any]] = []

    for _ in range(budget_calls):
        try:
            candidate, usage = await client.complete(system, payload)
        except Exception as exc:  # noqa: BLE001 —— 与 run_chain 的 ModelFailure 对齐，但保留通用性
            attempts += 1
            trace.append({"role": "reader", "candidate_index": len(evaluated),
                          "error": getattr(exc, "args", (str(exc),))[0] if getattr(exc, "args", None) else str(exc),
                          "attempted": getattr(exc, "attempted", True)})
            # 遇到模型错误：记录后继续尝试剩余预算（与 run_chain 的失败即停不同，
            # 单角色有独立候选，可继续）。若一次错误且 attempted=False（预算耗尽）则立即停。
            if getattr(exc, "attempted", True) is False:
                break
            continue
        attempts += 1
        checked = verifier(candidate, sources)
        trace.append({
            "role": "reader", "candidate_index": len(evaluated),
            "output": checked, "raw_candidate": candidate,
            "verification": checked["verification"], **usage,
        })
        evaluated.append({"candidate": candidate, "checked": checked, "usage": usage})

    if not evaluated:
        return {
            "status": "model-error", "guarded": guarded,
            "error": "all_candidates_failed", "call_attempts": attempts,
            "summary": "", "claims": [], "checked_claims": [], "citations": [],
            "source_id": sources[0]["source_id"], "rejected_claims_across_roles": 0,
            "no_candidate_verified": True, "trace": trace,
        }

    # 选择规则：先选「通过核验」的候选（citation 最多），否则选拒绝数最少者。
    verified = [e for e in evaluated if e["checked"]["citations"]]
    if verified:
        chosen = max(verified, key=lambda e: len(e["checked"]["citations"]))
        no_candidate_verified = False
    else:
        chosen = min(evaluated, key=lambda e: e["checked"]["verification"]["rejected"])
        no_candidate_verified = True

    checked = chosen["checked"]
    claims = checked.get("claims", [])
    return {
        "status": "completed", "guarded": guarded,
        "call_attempts": attempts, "summary": checked.get("summary", ""),
        "claims": claims, "checked_claims": checked.get("claims", []),
        "citations": checked.get("citations", []),
        "source_id": sources[0]["source_id"],
        "rejected_claims_across_roles": checked["verification"]["rejected"],
        "no_candidate_verified": no_candidate_verified,
        "trace": trace,
    }


# 提供与 agents.ChatClient 同源的客户端构造（本臂只复用其调用接口，不重复实现网络层）。
# 实际运行时由 evaluate 侧传入与三角色臂相同的 client 实例，保证预算/模型一致。
__all__ = ["run_single", "DEFAULT_BUDGET_CALLS", "READER_DESCRIPTION"]
