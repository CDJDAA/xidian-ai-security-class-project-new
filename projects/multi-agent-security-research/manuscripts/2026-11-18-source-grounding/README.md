# 多智能体研究协作中的来源约束及其安全边界

董俊逸。2026 年 11 月 18 日研究深化稿：中文正文、英文题名与摘要，18 页，2 幅图、5 张表、11 条参考文献。当前为待作者核实的草稿，未指定投稿期刊。

## 阅读与复现

| 文件 | 用途 |
| --- | --- |
| [paper.md](paper.md) | 在线阅读全文及图表 |
| [paper.docx](paper.docx) | 可编辑 Word，18 页，已逐页检查 |
| [REVISION_NOTES.md](REVISION_NOTES.md) | 相比上一稿的研究深化内容 |
| [边界实验](../../experiments/source_tracking/BOUNDARY_PROBES.md) | 输入、逐轮输出与复现命令 |
| [关键论点与证据](journal-audit/claim-map.md) | 主要结论对应的数据与限制 |
| [本地核对记录](journal-audit/README.md) | 数字、参考文献及来源登记检查 |
| [图件及生成代码](figures/README.md) | 原创示意图与确定性接纳矩阵 |
| [validation.json](validation.json) | 历史与本轮验证范围 |
| [artifact-manifest.json](artifact-manifest.json) | 文件 SHA-256 与字节数 |

## 研究深化

论文建立来源可追溯性、任务相关性和行为授权的分层定义，给出接纳公式、受限交接不变量及跨重排反例。新增 18 个机制案例和 6 条脚本化三角色链，定位原文内指令、未核验主题以及共享摘录重排的边界，提出版本化映射、逐字段状态和独立授权的设计要求，并给出预算一致的后续评测方案。

使用 [scientific-writing](../../../../.agents/skills/scientific-writing/SKILL.md)，固定版本与 MIT 许可见[来源说明](../../../../.agents/skills/scientific-writing/PROVENANCE.md)。技能引用保留在参考文献中。

## 2026-12-03 跨代理交接实验稿

持续研究稿围绕跨代理来源绑定与间接提示注入组织以下章节和证据。独立测试按预先提交的协议分批登记，结果页保留逐条件分子、分母和配对状态。

240条正式流程完成后的完整初稿见[2026-12-03论文入口](../2026-12-03-handoff-study/README.md)，下表保留各阶段章节。

| 文件 | 内容 |
| --- | --- |
| [引言与研究问题](INTRO_HANDOFF_STUDY.md) | 研究动机、三项研究问题及原始文献定位 |
| [方法](METHODS_HANDOFF_STUDY.md) | 威胁模型、来源可见范围、两种拓扑和三种配置 |
| [开发结果](RESULTS_HANDOFF_STUDY.md) | 完整开发矩阵、引用核验和六组成本统计 |
| [独立测试结果章节](RESULTS_TEST_HANDOFF_STUDY.md) | 可从公开快照重建的分组用量、配对结果与逐角色标记表 |
| [阶段讨论](DISCUSSION_HANDOFF_STUDY.md) | 12个完整测试任务中的登记判据、引用接纳与信息合并案例 |
| [独立测试结果](../../experiments/handoff_study/results/TEST_RESULTS.md) | T01–T20的条件计数、图表、配对及登记差异案例 |
| [运行版本](../../experiments/handoff_study/RUN_VERSION.md) | 固定实验分支、源码哈希与个人main集成方式 |
| [原文证据表](../../docs/PAPER_RELATED_WORK.md) | 相关工作的固定版本、方法位置和研究问题对应关系 |

## 四项目与证据范围

任务 01 提供文献版本查询和检查点；任务 02 提供汇总审核；任务 03 提供引用登记及可靠保存；任务 04 提供来源绑定与摘录核验。[四项目流程](../../experiments/source_tracking/PAPER_WORKFLOW.md)代码基线为 `79a53db`，此前相关测试 96 项通过。本轮边界实验代码与数据为 `3006475`，实际重跑相关测试 28 项，两者存在重叠，不累加。

历史 160 次三角色运行、480 次模型调用没有重跑。新增 36 次核验函数求值与 18 次脚本角色响应不是模型调用，也不是随机攻击样本。新结果不证明通用防御有效，未运行四套完整自治平台。作者单位、贡献、资助与利益冲突等仍待确认。
