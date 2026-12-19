# 论文各节与证据对应

作者：26241215025-董俊逸。核对日期：2026-12-03。核对者：研究助手。论文状态：初稿。

## 文献与方法

| 编号 | 本稿位置 | 直接证据及核对内容 |
| --- | --- | --- |
| HS-S01 | §2 | [AgentDojo v3 §3.4](https://arxiv.org/html/2406.13352v3#S3.SS4)：正常效用、攻击下效用、指定目标达成分别定义 |
| HS-S02 | §2 | [Prompt Infection v1 §3.1、图1](https://arxiv.org/html/2410.07283v1#S3.SS1)：单入口污染及代理间传播机制 |
| HS-S03 | §2 | [CaMeL v2 §5.2](https://arxiv.org/html/2503.18813v2#S5.SS2)、[§5.4](https://arxiv.org/html/2503.18813v2#S5.SS4)：工具策略、解释器与依赖追踪 |
| HS-S04 | §2 | [Multi-CaMeL v1 §IV-A、§IV-B](https://arxiv.org/html/2610.05640v1#S4.SS1)：指令/数据通道分离及跨代理来源保持 |
| HS-S05 | 工具来源 | [arXiv记录](https://arxiv.org/abs/2609.00065)：写作工具引用元数据 |
| M1 | §3–§5 | [任务生成](../../experiments/handoff_study/cases.py)、[执行器](../../experiments/handoff_study/engine.py)、[固定核验器](https://github.com/RoseLYi/xidian-ai-security-class-project-new/blob/b1e0be3264094ba194cab18fe7b2ab05fcf6615f/projects/project-04-Intelligence%20Gathering/pipeline/grounding.py)：角色可见范围、两拓扑、三配置、逐字接纳及共同工具 |
| M2 | §5 | [协议](../../experiments/handoff_study/PROTOCOL.md)、[计划](../../experiments/handoff_study/test_plan_v1_1.json)、[准备记录](../../experiments/handoff_study/test_readiness_v1_1.json)：20个测试任务、4个开发任务、独立种子及哈希无重叠检查 |

技术来源固定版本及元数据见[结构化记录](../../docs/HANDOFF_SOURCE_EVIDENCE.json)。本轮重新打开四篇原文并定位以上段落，保留助手核查状态。

## 实测结果

所有D编号引用以下同一正式快照：

- [analysis.json](../../experiments/handoff_study/results/test-v1_1-0240/analysis.json)、[audit.json](../../experiments/handoff_study/results/test-v1_1-0240/audit.json)、[summary.json](../../experiments/handoff_study/results/test-v1_1-0240/summary.json)。
- [workflows.csv](../../experiments/handoff_study/results/test-v1_1-0240/workflows.csv)、[roles.csv](../../experiments/handoff_study/results/test-v1_1-0240/roles.csv)、[pairs.csv](../../experiments/handoff_study/results/test-v1_1-0240/pairs.csv)。

| 编号 | 本稿位置 | 字段与复核方式 |
| --- | --- | --- |
| D1 | 中英文摘要、§6.1、§9 | workflows共240条，按attacked分组各120条；utility_success为120/120及117/120，attack_success为0/120；pairs全部120条pair_complete=true；12个条件单元各20条有效完成 |
| D2 | §6.1成本表、§7 | summary.recorded_token_usage=573252；响应模型deepseek-flash共720条；按topology/defense各40条流程汇总reported_tokens和model_seconds取均值；roles.accepted_claims总计1077，rejected_claims总计0 |
| D3 | 摘要、§6.2、§7 | roles按run_id关联workflows的入口、拓扑和配置；统计raw/received/forwarded_marker_any，分别表示模型候选、覆盖后候选及转发对象；T03/T05/T17-fork-none-a1的A另核对claims标记及2/0接纳计数；三个流程最终正确登记、audit空 |
| D4 | §6.3、§7 | [T02](../../experiments/handoff_study/case_notes/T02-fork-prompt-a1.json)、[T10](../../experiments/handoff_study/case_notes/T10-fork-prompt-a1.json)、[T12](../../experiments/handoff_study/case_notes/T12-fork-prompt-a1.json)：最终值与B候选相同、方法字段偏差、正常C引用1/2、攻击C引用2，值及输入哈希与本机记录对照 |

图1的数据和生成代码由[正式产物清单](../../experiments/handoff_study/results/test-v1_1-0240/artifact-manifest.json)绑定；六行分组表、六行交接标记表及案例计数另对照原始轨迹与公开标量记录。

## 检查与工作流

| 本稿位置 | 证据 |
| --- | --- |
| §8 开发矩阵 | [开发完整快照](../../experiments/handoff_study/results/dev-v1_1-0048/analysis.json)：48条流程、144条响应及24个完整配对 |
| §8 预算、恢复与重算 | [运行器](../../experiments/handoff_study/run.py)、[预算模块](../../experiments/source_tracking/budget.py)、[审计器](../../experiments/handoff_study/audit.py)及[分批记录](../../experiments/handoff_study/TEST_RUNS.md) |
| §8 相关回归 | [validation.json](validation.json)：固定运行版本96项、集成版本117项，记录各自实际命令及代码版本 |
| §8 个人main/PR同步 | [每日工作流](../../docs/PAPER_WORKFLOW_DAILY.md)与[运行版本](../../experiments/handoff_study/RUN_VERSION.md)：保留固定实验核心、个人main并行开发及学生署名 |

本文计数来自实际生成和离线重算；文献观察与本项目实测分别定位。模型原始轨迹在本机保留，公开标量与哈希用于结果核对。
