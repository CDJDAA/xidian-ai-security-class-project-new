"""给 catalog.json 补齐 TAXONOMY.md 定义的六个记录轴字段。

六轴（frameworks/TAXONOMY.md）：
  系统结构 system_structure / 攻击入口 attack_surface / 攻击者能力 attacker_capability
  / 失效机制 failure_mechanism / 安全后果 security_consequence / 防御与证据 defense_evidence

原则：
  - 每轴值是短句，来自原文摘要/元数据，不臆造。
  - 无法从摘要确定的轴标注「未报告」（原文未给）或「未核查」（整理者尚未查）。
  - 与对象无关的轴标注「不适用」。
  - 覆盖表 SIX_AXIS 为已知论文手工校准；其余由通用规则推导。

本脚本幂等：重复运行不会重复追加字段，只更新 six_axis 对象。
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[3] / "papers" / "catalog.json"

# 手工校准：ID -> 六轴值（可覆盖通用推导）
SIX_AXIS = {
    "P01": dict(
        system_structure="不特定；研究议程覆盖交互智能体网络",
        attack_surface="智能体间交互、生态与治理框架",
        attacker_capability="未报告（议程级，不定攻击者预算）",
        failure_mechanism="串谋、级联传播、系统层风险",
        security_consequence="未授权行为、错误共识、系统失陷",
        defense_evidence="研究议程与分类，非已验证通用防御",
    ),
    "P02": dict(
        system_structure="互联 LLM 智能体间消息传递",
        attack_surface="智能体间消息",
        attacker_capability="未核查（须核查攻击者控制范围）",
        failure_mechanism="恶意指令跨代理传播",
        security_consequence="下游代理执行注入指令",
        defense_evidence="LLM Tagging 缓解；效果依赖通信方式与模型",
    ),
    "P03": dict(
        system_structure="多模态智能体网络（模拟，百万规模）",
        attack_surface="多模态输入与记忆",
        attacker_capability="单张恶意图像即可触发（未报告精确预算）",
        failure_mechanism="可传染越狱、指数级传播",
        security_consequence="群体性越狱",
        defense_evidence="未报告防御；为特定模型与交互规则下的模拟",
    ),
    "P04": dict(
        system_structure="多智能体编排与递归调用",
        attack_surface="编排与递归调用",
        attacker_capability="未报告（注入递归阻塞指令）",
        failure_mechanism="递归阻塞、持续等待或循环",
        security_consequence="资源耗尽、可用性损失",
        defense_evidence="未报告防御；要求区分阻塞/超时/任务失败",
    ),
    "P05": dict(
        system_structure="带协作记忆的多智能体系统",
        attack_surface="消息与协作记忆",
        attacker_capability="未核查（抑制恶意指令传播的干预）",
        failure_mechanism="防御干预干扰正常协作",
        security_consequence="协作能力下降（安全税）",
        defense_evidence="安全与效用权衡；安全税依赖任务分布",
    ),
    "P06": dict(
        system_structure="受限通信网络（带宽/时延约束）",
        attack_surface="受限通信网络",
        attacker_capability="固定攻击预算下的优化攻击",
        failure_mechanism="图优化提示攻击",
        security_consequence="通信系统被攻破",
        defense_evidence="需固定攻击预算、通信预算与防御配置",
    ),
    "P07": dict(
        system_structure="层级多智能体组合",
        attack_surface="委派边界与数据来源",
        attacker_capability="未核查（间接提示注入）",
        failure_mechanism="单代理保证在组合时失效、上游数据被当指令",
        security_consequence="下游代理执行不可信指令",
        defense_evidence="multi-CaMeL 跨代理保留来源；零成功攻击非无条件保证",
    ),
    "P08": dict(
        system_structure="不特定；系统与治理框架层面",
        attack_surface="系统与治理框架",
        attacker_capability="未报告（威胁分类层面）",
        failure_mechanism="威胁覆盖缺失",
        security_consequence="框架覆盖盲区",
        defense_evidence="框架覆盖评分，非真实系统攻击成功率",
    ),
    "P09": dict(
        system_structure="不特定；评测方法",
        attack_surface="代理协议与级联传播",
        attacker_capability="未报告（评测方法提案）",
        failure_mechanism="级联注入、代理间协议失陷",
        security_consequence="未量化（方法提案）",
        defense_evidence="评测方法提案，非成熟可运行基准",
    ),
    "P10": dict(
        system_structure="通信多智能体系统（图结构）",
        attack_surface="协调与共识",
        attacker_capability="不完美拜占庭故障节点",
        failure_mechanism="协调失效、错误共识",
        security_consequence="协作被破坏",
        defense_evidence="协议保证依赖图结构/故障比例/消息假设",
    ),
    "P11": dict(
        system_structure="多智能体通信拓扑（GNN 设计）",
        attack_surface="通信拓扑",
        attacker_capability="未报告（评估对抗鲁棒性）",
        failure_mechanism="对抗扰动破坏通信",
        security_consequence="任务准确率下降",
        defense_evidence="拓扑设计鲁棒性；非完整机密/完整/授权保证",
    ),
    "P12": dict(
        system_structure="工具集成单智能体",
        attack_surface="工具返回内容",
        attacker_capability="可修改工具返回内容",
        failure_mechanism="间接提示注入",
        security_consequence="用户伤害、数据外传",
        defense_evidence="基准评测；非多智能体传播基准",
    ),
    "P13": dict(
        system_structure="工具、任务、攻击、防御共同运行的环境",
        attack_surface="外部工具与任务执行",
        attacker_capability="可注入提示（环境内攻击）",
        failure_mechanism="提示注入改变环境状态",
        security_consequence="未授权工具调用、任务偏离",
        defense_evidence="动态评测环境；原始环境非多智能体传播评测",
    ),
    "P14": dict(
        system_structure="工具集成智能体（多运行阶段）",
        attack_surface="提示、工具与记忆",
        attacker_capability="多阶段攻击（未报告精确预算）",
        failure_mechanism="各运行阶段被攻击",
        security_consequence="未授权行为、数据外传",
        defense_evidence="综合基准；版本需锁定后比较",
    ),
    "P15": dict(
        system_structure="带长期记忆/知识库的智能体",
        attack_surface="长期记忆与知识库",
        attacker_capability="可投毒记忆/知识库",
        failure_mechanism="记忆投毒诱导行为",
        security_consequence="下游代理行为被污染",
        defense_evidence="投毒实验；共享记忆传播为延伸问题非已证结论",
    ),
    "P16": dict(
        system_structure="区分控制流/数据流的智能体",
        attack_surface="控制流与数据流",
        attacker_capability="间接提示注入",
        failure_mechanism="数据被提升为控制指令",
        security_consequence="提示注入造成越权后果",
        defense_evidence="结构化防御（能力权限策略）；保证依赖策略与实现假设",
    ),
    "P17": dict(
        system_structure="LLM 集成应用（检索）",
        attack_surface="检索与外部内容",
        attacker_capability="可注入检索内容",
        failure_mechanism="外部内容跨越数据/指令边界",
        security_consequence="应用行为被干预",
        defense_evidence="攻击面分析；非跨代理传播实验",
    ),
    "P18": dict(
        system_structure="工具集成智能体安全基准",
        attack_surface="工具描述与评测表示",
        attacker_capability="未报告（改变表示不改变威胁语义）",
        failure_mechanism="安全分数受表示影响",
        security_consequence="评测结论失真",
        defense_evidence="评测有效性；表示变化与安全能力变化分开解释",
    ),
    "P19": dict(
        system_structure="强化学习对抗策略（多智能体）",
        attack_surface="对手策略与观测",
        attacker_capability="对手改变自身策略",
        failure_mechanism="对抗策略诱导受害者失效",
        security_consequence="受害者策略失效",
        defense_evidence="环境动作攻击；与提示注入假设/指标不同",
    ),
    "P20": dict(
        system_structure="多智能体强化学习（观测扰动）",
        attack_surface="观测扰动",
        attacker_capability="随机对手（扰动集合/分布）",
        failure_mechanism="观测扰动破坏策略",
        security_consequence="策略性能下降",
        defense_evidence="鲁棒强化学习；非对恶意通信/权限滥用的抵抗",
    ),
    "P21": dict(
        system_structure="分布式系统（故障节点）",
        attack_surface="消息与故障节点",
        attacker_capability="任意恶意参与方（拜占庭）",
        failure_mechanism="恶意节点破坏一致性",
        security_consequence="无法达成一致",
        defense_evidence="分布式理论；自然语言真实性非协议一致性",
    ),
    "P22": dict(
        system_structure="分布式梯度聚合（工作节点）",
        attack_surface="分布式梯度聚合",
        attacker_capability="恶意工作节点（比例假设）",
        failure_mechanism="恶意梯度破坏聚合",
        security_consequence="模型被破坏",
        defense_evidence="Krum 鲁棒聚合；向量保证不迁移到自然语言",
    ),
    "P23": dict(
        system_structure="不特定；系统视角综述",
        attack_surface="系统防御架构",
        attacker_capability="未报告（综述）",
        failure_mechanism="威胁覆盖不全",
        security_consequence="未明确（综述层面）",
        defense_evidence="综述；具体结论须追溯原始论文",
    ),
    "P24": dict(
        system_structure="分层规划 + 专门化代理团队",
        attack_surface="安全任务的团队编排",
        attacker_capability="不适用（该文用 MAS 做安全任务）",
        failure_mechanism="不适用（非攻击 MAS 自身）",
        security_consequence="不适用（非保护 MAS）",
        defense_evidence="多智能体安全应用；非保护 MAS 的防御证据",
    ),
    "P25": dict(
        system_structure="合作多智能体（私有通道 + DCOP 任务）",
        attack_surface="私有通信、联盟目标与行动结果",
        attacker_capability="可串谋联盟（受控审计干预）",
        failure_mechanism="串谋（实际/隐蔽/对话层）",
        security_consequence="联盟优势偏离公共目标",
        defense_evidence="DCOP 行为审计与双通道证据；收益差距不单独证明意图",
    ),
}


def build_six_axis(entry: dict) -> dict:
    entry_id = entry.get("id", "")
    if entry_id in SIX_AXIS:
        return copy.deepcopy(SIX_AXIS[entry_id])

    # 通用推导（找不到手工校准时兜底，尽量少用）
    return dict(
        system_structure="未报告",
        attack_surface=entry.get("surface", "未报告"),
        attacker_capability="未核查",
        failure_mechanism="未核查",
        security_consequence="未核查",
        defense_evidence=entry.get("limit", "未核查"),
    )


def main() -> None:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert isinstance(data, list), "catalog.json 顶层应为数组"
    for entry in data:
        entry["six_axis"] = build_six_axis(entry)
    CATALOG.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"已为 {len(data)} 篇文献补齐 six_axis 字段 → {CATALOG}")


if __name__ == "__main__":
    main()
