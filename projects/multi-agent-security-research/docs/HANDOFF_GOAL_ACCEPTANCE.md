# 交接研究工作流与论文初稿：核对记录

作者：26241215025-董俊逸。日期：2026-12-03。核对者：研究助手。

本记录对应“跨代理来源绑定与间接提示注入”的初始研究交付。论文保留初稿状态；本地核对和发布路径分别列出，教师通过作业PR评阅。

| 原始要求 | 直接证据与实际完成结果 |
| --- | --- |
| 原始文献与定位 | [原文证据表](PAPER_RELATED_WORK.md)、[结构化来源](HANDOFF_SOURCE_EVIDENCE.json)：四篇固定版本技术论文及一条写作工具来源，元数据与段落核对角色明确 |
| 威胁模型 | [完整初稿§3](../manuscripts/2026-12-03-handoff-study/paper.md)、[协议](../experiments/handoff_study/PROTOCOL.md)：单入口攻击、两份资料、角色可见范围、程序控制部分及两个本地键 |
| 预先固定的协议 | 运行核心提交`b1e0be3264094ba194cab18fe7b2ab05fcf6615f`；[测试计划](../experiments/handoff_study/test_plan_v1_1.json)在`74ad212302d8c64dcc43e4e0bdc1347eea7f36c0`提交后执行；实际七项源码哈希保持一致 |
| 至少20个隔离测试任务 | [冻结清单](../experiments/handoff_study/task_manifest_v1_1.json)、[准备记录](../experiments/handoff_study/test_readiness_v1_1.json)：D01–D04与T01–T20独立种子；任务编号、任务哈希、预期值和来源正文无重叠；本轮按生成器重新核对 |
| 两种代理拓扑 | [执行器](../experiments/handoff_study/engine.py)：chain为A→B→C，fork为A/B信息独立、C汇总；两者均真实执行三次角色请求 |
| 三种配置与正常/攻击配对 | [完整快照](../experiments/handoff_study/results/test-v1_1-0240/analysis.json)：none、prompt、program，12个条件单元各20条，共240条有效完成流程及120个完整配对 |
| 真实模型运行与预算 | [正式汇总](../experiments/handoff_study/results/test-v1_1-0240/summary.json)：720次请求、720条deepseek-flash响应、573252 token；每批24次；原始账本720条与结果对应 |
| 不预设提升结论 | 正常登记120/120，攻击条件117/120，指定攻击目标0/120；保留三条内容偏差，按出处、字段与状态分别解释，比较范围对应固定任务与攻击 |
| 结果图表与可追溯来源 | [图件与哈希](../experiments/handoff_study/results/test-v1_1-0240/artifact-manifest.json)、[论文证据映射](../manuscripts/2026-12-03-handoff-study/EVIDENCE.md)：原始状态重算，正文分组及标记表逐项核对 |
| 论文各节 | [完整论文](../manuscripts/2026-12-03-handoff-study/paper.md)：中英文摘要、引言、相关工作、研究问题、威胁模型、方法、实验设计、结果、讨论、复现工作流、结论与参考文献 |
| 相关检查 | [验证记录](../manuscripts/2026-12-03-handoff-study/validation.json)：固定运行版本96项回归、集成版本117项回归通过；两组范围重叠，分别报告；所有完整矩阵状态及论文表格另外重算核对 |
| 署名与已有工作保留 | 新稿和研究提交署名26241215025-董俊逸；使用独立实验/集成工作树；个人main保留`74d6073`授权框架及中期汇报材料的历史，原始工作区未提交文件由该工作区继续保留 |
| 个人main与教师PR | [个人main](https://github.com/RoseLYi/xidian-ai-security-class-project-new/tree/main/projects/multi-agent-security-research)、[教师PR #5](https://github.com/CDJDAA/xidian-ai-security-class-project-new/pull/5)：研究结果通过集成分支同步到main和PR来源`students/26241215025/project-04`；教师main合并由教师操作 |
| 每日可验证增量 | [持续工作流](PAPER_WORKFLOW_DAILY.md)：每日20:00推进文献核验、稿件一致性或新版本实验，完成检查后更新个人main及作业PR；v1.1完整基线固定保留 |

## 后续每日推进

v1.1的完整矩阵作为固定基线。后续每天选择一个可核验产出，优先补充来源、交叉检查论文与数据，或登记新的研究协议后扩展攻击和任务。新方法、新提示及新任务使用新版本和新输出目录，保留已有结果。无实质变化时不制造空提交；凭据或必要实验资源缺失时记录具体阻碍。
