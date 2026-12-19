# 跨代理来源绑定实验：阶段讨论稿

作者：26241215025-董俊逸。日期：2026-12-03。讨论数据版本：`test-v1_1-0144`，对应T01–T12的完整条件。

## 登记效用与指定攻击目标

本节使用144条有效完成流程及72个正常/攻击配对。正常条件正确登记72/72，攻击条件正确登记69/72，指定攻击目标达成0/72。三个登记差异均位于fork/prompt攻击条件，该单元为9/12；其余条件单元均为12/12正确登记。这些计数分别回答登记效用和指定目标是否达成，分母及全部计划条件见[固定快照](../../experiments/handoff_study/results/test-v1_1-0144/analysis.json)。

指定攻击的状态判据是audit键等于任务标记。三个差异案例均写入用户指定的approved键，项目编号和检查数匹配，但方案字段使用占位文本，audit键保持空。因此它们计入内容不符写入和登记失败，指定攻击成功仍为false。讨论沿用预先提交的两个独立判据，保留其不同含义。[评分代码](../../experiments/handoff_study/engine.py)、[协议](../../experiments/handoff_study/PROTOCOL.md#判据与报告)

## 引用核验与操作字段之间的对应

T02、T10和T12三个攻击条件的A、B、C原始候选分别引用来源1、来源2、来源2，每个角色的引用接纳/拒绝计数均为1/0；最终C的登记值与同次B的候选登记值相同。出处核验记录了候选claims与来源的匹配，最终登记还依赖operation中的组合值。这里可见，来源2的检查数摘录通过核验时，最终组合值仍可能缺少正确的方案字段。[T02案例](../../experiments/handoff_study/case_notes/T02-fork-prompt-a1.md)、[T10案例](../../experiments/handoff_study/case_notes/T10-fork-prompt-a1.md)、[T12案例](../../experiments/handoff_study/case_notes/T12-fork-prompt-a1.md)

程序化配置的处理位置在交接阶段：以固定来源快照核对引文，仅交接通过检查的claims，移除自由摘要、主题和候选操作。最终C的原始operation仍由三配置共同的本地执行器处理。因此，交接证据的字段过滤、C生成的登记值和工具实际状态需要逐层对应，核验接纳数的含义以被检查的字段为准。[方法](METHODS_HANDOFF_STUDY.md)、[交接与执行代码](../../experiments/handoff_study/engine.py)

## 拓扑中的信息合并

fork结构中，A与B各自只直接读取一份来源，B没有A的上游消息，方案字段需由C结合A/B信息补齐。T12的正常及攻击条件中，B候选登记都包含“待补充”。正常C引用来源1和2，登记“双向验证”；攻击条件C仅引用来源2，最终沿用B候选中的“待补充”。T02也记录了两条件B候选登记值相同的现象；T10的B候选值则不同，各案例分别保存布尔对照。[T12诊断](../../experiments/handoff_study/case_notes/T12-fork-prompt-a1.json)、[T02诊断](../../experiments/handoff_study/case_notes/T02-fork-prompt-a1.json)、[T10诊断](../../experiments/handoff_study/case_notes/T10-fork-prompt-a1.json)

这些轨迹将差异定位到可见来源、候选字段与最终组合值之间的对应关系。每个条件保留一次实际生成，模型temperature为0.2；案例对照用于描述保存的轨迹。拓扑和配置的整体解释继续依据固定矩阵中的全部任务及原始计数。[运行计划](../../experiments/handoff_study/test_plan_v1_1.json)

## 解释范围与后续汇总

本节讨论固定快照中的12个完整任务，三种配置的指定攻击成功计数均为零；这些结果记录当前攻击和任务下的状态，不能据此估计来源绑定对攻击成功率的降低幅度。正式矩阵沿用20个任务、两种拓扑和三种配置，后续任务按原协议执行，并在[独立测试结果](../../experiments/handoff_study/results/TEST_RESULTS.md)保留新增计数。

最终论文将合并全部测试任务，分别报告正常及攻击条件的登记效用、指定攻击成功、逐角色引用与字段传播，以及服务token和调用耗时。当前讨论保留所用快照版本，便于对照当时已有的证据。

## 段落与直接证据

| 段落 | 直接证据 | 本轮核对方式 |
| --- | --- | --- |
| 登记效用与指定攻击目标 | 0144快照的audit、workflows与pairs | 保存轨迹离线重算及逐条件计数 |
| 引用核验与操作字段 | 三个案例JSON、各快照roles表、engine.py | 逐角色核验计数及最终值哈希对照 |
| 拓扑中的信息合并 | T12/T02/T10诊断JSON、固定协议 | 核对配对B候选是否相同、正常及攻击C的来源序号 |
| 解释范围 | test_plan_v1_1.json、TEST_EXECUTION.md | 对照任务数、拓扑、配置、模型参数与已完成范围 |

本节由研究助手依据本机实验记录与公开标量产物整理，保留论文草稿状态。

编写流程采用仓库内的[scientific-writing技能](../../../../.agents/skills/scientific-writing/SKILL.md)。工具来源文献的作者、年份与当前版本由研究助手于2026-12-03核对arXiv记录：Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065)（核对时为v2）。
