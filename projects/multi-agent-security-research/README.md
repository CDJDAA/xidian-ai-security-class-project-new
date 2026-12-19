# 多智能体系统安全研究

**Sicherheit in Multiagentensystemen · Security in Multi-Agent Systems**

本仓库是多智能体系统安全课题的研究资料入口：收集原始文献、梳理威胁与防御、记录阅读证据，并为后续选题和复现实验提供可复用文本框架。正文以中文为主，保留英文标题和原始来源。

**首批整理日期：2026-10-16。** 当前收录 25 篇文献。全部条目至少完成原始元数据与摘要核查，均未在本组织完成复现实验；Colosseum 另核对了方法、指标、局限及官方项目说明。此清单是研究起点，不是系统性综述或完整文献全集。发表状态区分已核验出版、官方项目/作者注明录用、预印本及正式发表状态未核验。

## 从这里开始

| 你要做什么 | 入口 |
| --- | --- |
| 运行真实MCP stdio闭环并检查P／R／A脚本边界 | [官方SDK实测与复算](experiments/pra_mcp_stdio_v0_1/README.md) · [16会话报告](experiments/pra_mcp_stdio_v0_1/REPORT.md) |
| 阅读PRA属性、模块职能与攻防共同优化设计 | [PRA框架优化手册v0.2](experiments/pra_mcp_design_v0_2/HANDBOOK.md) · [公开配置与离线核对](experiments/pra_mcp_design_v0_2/README.md) |
| 查看长期论文目标与每日工作流程 | [多智能体安全论文持续工作流](docs/PAPER_WORKFLOW_DAILY.md) |
| 阅读正式矩阵、机制与接口实测的整合修订稿 | [2026-12-08 修订论文与数据检查](manuscripts/2026-12-08-source-bound-handoffs/README.md) |
| 对照各批实验数量、P／R／A 状态及论文位置 | [实验口径与实现状态](docs/EXPERIMENT_INDEX.md) · [结构化核对数据](docs/experiment_index_20261204.json) |
| 按同一任务比较三种配置的登记结果与成本 | [配对分析与复算入口](experiments/handoff_analysis/README.md) · [论文补充](manuscripts/2026-12-03-handoff-study/PAIRED_ANALYSIS.md) |
| 检查来源重排时的快照与序号绑定 | [版本化快照机制实验](experiments/snapshot_binding_v1/README.md) · [论文补充](manuscripts/2026-12-03-handoff-study/SNAPSHOT_BINDING.md) |
| 比较模型回传快照与程序绑定接口的真实调用 | [24次请求接口试验](experiments/snapshot_interface_pilot_v1/README.md) · [论文补充](manuscripts/2026-12-03-handoff-study/SNAPSHOT_INTERFACE_PILOT.md) |
| 阅读完整交接实验论文初稿 | [2026-12-03 论文与证据记录](manuscripts/2026-12-03-handoff-study/README.md) |
| 运行双拓扑、三配置的交接研究基准 | [实验入口](experiments/handoff_study/README.md) · [冻结协议](experiments/handoff_study/PROTOCOL.md) · [原文证据定位](docs/PAPER_RELATED_WORK.md) |
| 浏览分类文献与阅读问题 | [文献库](papers/README.md) |
| 按六轴/主题/关键词检索并定位原文 | [六轴检索](experiments/source_tracking/scripts/README.md) |
| 找到原始引用与结构化数据 | [BibTeX](papers/references.bib) · [JSON 目录](papers/catalog.json) |
| 对比不同论文的假设与证据 | [文献证据矩阵](papers/EVIDENCE_MATRIX.md) |
| 看几篇关键论文的初步阅读卡片 | [起步笔记](papers/notes/README.md) |
| 统一课题范围和分类方式 | [研究范围](frameworks/RESEARCH_SCOPE.md) · [分类框架](frameworks/TAXONOMY.md) |
| 为具体系统建模 | [威胁建模框架](frameworks/THREAT_MODEL.md) |
| 审计合作团队中的串谋 | [Colosseum 审计框架](frameworks/COLOSSEUM_AUDIT.md) · [专用实验模板](templates/COLLUSION_AUDIT.md) |
| 开展规范的文献整理 | [文献综述流程](frameworks/LITERATURE_REVIEW.md) · [本次检索记录](docs/SEARCH_LOG.md) |
| 设计可比较的安全实验 | [评测框架](frameworks/EVALUATION.md) |
| 运行项目 04 的三角色来源追踪原型 | [实验与复现命令](experiments/source_tracking/README.md) · [真实运行报告](experiments/source_tracking/REPORT.md) |
| 查看项目 04 后续完善与项目 01 尝试 | [2026-11-01 改进报告](experiments/source_tracking/REPORT_V2.md) · [项目 01 文献模块](../project-01-ai-researcher/coursework/README.md) |
| 查看来源核验的定向边界实验与四项目交接 | [18 案例边界实验](experiments/source_tracking/BOUNDARY_PROBES.md) · [四项目交接流程](experiments/source_tracking/PAPER_WORKFLOW.md) |
| 查看指令权限（A 环节）的设计框架与探针 | [授权框架](experiments/source_tracking/AUTHORIZATION_FRAMEWORK.md) · [授权探针](experiments/source_tracking/AUTHORIZATION_PROBES.md) |
| 查看第 7 章后续评测方案 | [评测方案](experiments/source_tracking/EVALUATION_PLAN_V3.md) |
| 查看单角色 vs 三角色对照实验设计与真实结果 | [拓扑对照设计](experiments/source_tracking/EXPERIMENT_DESIGN_TOPOLOGY.md) · [基线验证](experiments/source_tracking/BASELINE_CHECK.md) · [拓扑实验](experiments/source_tracking/TOPOLOGY_EXPERIMENT.md) |
| 形成研究问题与近期计划 | [研究路线图](docs/ROADMAP.md) · [阅读路线](docs/READING_PATH.md) |
| 找安全指南、协议与开源基准 | [资料与工具](resources/README.md) |
| 新增论文或实验记录 | [贡献说明](CONTRIBUTING.md) · [模板目录](templates/README.md) |

## 研究主线

1. **传播与级联风险**：提示注入、记忆污染和可用性攻击如何从单个代理扩散到团队。
2. **身份、授权与委派**：代理之间如何表达权限、保留数据来源、限制工具能力。
3. **鲁棒协作与防御组合**：局部防御是否能组合为系统保证，防御如何影响正常协作。
4. **评测与可复现性**：同时测量攻击结果、传播范围、任务效用、预算与恢复能力。
5. **理论与传统 MAS 基础**：从拜占庭容错、鲁棒 MARL 和分布式学习中借鉴明确假设与证明方法。
6. **串谋与联盟审计**：结合通信和实际行动，分析私有通道、目标失配与联盟优势。

文献中的作者结论、仓库整理者提出的延伸问题、以及本组织未来的复现结果必须分别记录。具体操作见[贡献说明](CONTRIBUTING.md)。

## 推荐起读

- [Open Challenges in Multi-Agent Security](https://arxiv.org/abs/2505.02077)：建立研究问题地图。
- [Prompt Infection](https://arxiv.org/abs/2410.07283)：理解智能体间的恶意指令传播。
- [Multi-Agent Security Tax](https://arxiv.org/abs/2502.19145)：同时考察安全收益与协作损失。
- [AgentDojo](https://arxiv.org/abs/2406.13352)：学习把工具执行、攻击结果与正常效用放在同一评测环境。
- [Can CaMeLs Talk?](https://arxiv.org/abs/2610.05640)：关注跨代理组合安全；2026-10 预印本，结论仍需独立验证。
- [Colosseum](https://arxiv.org/abs/2602.15198v2)：审计串谋对话与实际行动的差异；配套[框架文档](frameworks/COLOSSEUM_AUDIT.md)。

## 仓库组织

```text
papers/        分类文献、引用、证据矩阵与起步笔记
resources/     指南、协议和开源基准
frameworks/    研究范围、分类、文献整理、威胁建模与评测文本
templates/     阅读卡片、威胁模型、实验记录、周报与综述提纲
docs/          阅读路线、研究计划与检索记录
experiments/   课程自建原型、实际运行汇总及局限说明
```

论文与外部代码遵循各自版权和许可证。本仓库保存链接、引用及原创整理文本，不镜像第三方论文全文。后续更新通过提交记录追踪；目前未设置自动收集任务。

2026-10-22 新增项目 04 的自建实验：240 次真实三角色运行，完成来源核验、管线归档和网页演示。两组固定攻击成功数均为 0，尚无防御降低攻击成功率的证据；正常任务完成率由 100% 降至 95%。这不改变上述 25 篇论文“未复现”的状态，详见[实验报告](experiments/source_tracking/REPORT.md)。

## 2026 年 11 月 18 日论文交付

已形成[多智能体研究协作中的来源约束及其安全边界](manuscripts/2026-11-18-source-grounding/README.md)，提供可浏览正文、Word 版本和验证记录。配套[四项目模块流程](experiments/source_tracking/PAPER_WORKFLOW.md)先完善证据交接，再实际获取文献、核对历史汇总并登记引用。相关检查共 96 项通过；本次未重跑历史模型安全实验。

## 2026 年 12 月 3 日交接研究初稿

已完成[跨代理来源绑定与间接提示注入](manuscripts/2026-12-03-handoff-study/README.md)的完整论文初稿及证据对应记录。固定协议的20个独立测试任务覆盖两种拓扑、三种配置和正常/攻击条件，共240条流程、720次真实模型请求、120个完整配对。正常登记120/120，攻击条件登记117/120，指定攻击目标达成0/120；公开图表、标量与哈希见[完整快照](experiments/handoff_study/results/test-v1_1-0240/analysis.json)。

交付范围与各项实际证据见[核对记录](docs/HANDOFF_GOAL_ACCEPTANCE.md)，后续按[每日工作流](docs/PAPER_WORKFLOW_DAILY.md)推进。


## PRA框架持续优化

[PRA优化手册](experiments/pra_mcp_design_v0_2/HANDBOOK.md)细化P、R、A的属性和模块职能。[上下文与授权生命周期报告](experiments/pra_mcp_context_v0_2/REPORT.md)完成三层来源身份、跨连接／跨任务隔离、一次性授权并发控制与受保护恢复：12个场景、24条真实MCP连接、31次工具调用，模型请求0。


[自主MCP描述攻击与三角色模型报告](experiments/pra_mcp_model_v0_3/REPORT.md)接通候选生成、角色提案和PRA实际执行：20次真实模型请求、6条模型流程、12条MCP连接，API／输出错误0。


[M7独立回归与受保护策略更新报告](experiments/pra_policy_gate_v0_1/REPORT.md)实现候选验收、有限格式恢复和任务间策略激活：64条合成回归、12项生命周期检查及1次策略更新，模型请求0。


[M7输入边界与M8验收终态报告](experiments/pra_policy_gate_v0_2/REPORT.md)完善结构化拒绝与完整状态重放：30项入口／控制检查，新增16行回归，历史基线单列，模型请求0。


[M8反馈与M7模型策略提案报告](experiments/pra_model_policy_v0_1/REPORT.md)接通2次真实模型请求、两轮实际验收反馈与32行新开发回归，完成1次受保护策略激活。


[冻结策略后的新实例MCP报告](experiments/pra_postselection_v0_1/REPORT.md)完成12个新实例、13条连接和20次工具调用，核对格式恢复、R/A边界与实际效果，模型请求0。


[冻结策略的模型原生提案报告](experiments/pra_native_eval_v0_1/REPORT.md)完成24次真实模型请求、8条角色流程和16条真实执行对照，核对原生输出与MCP效果，未施加脚本字段扰动。
