# 三代理交接与本地工具状态实验

本模块将研究登记任务、两种拓扑、三个配置、两类固定攻击入口和工具状态评分组织为同一实验入口。设计与判据见 [PROTOCOL.md](PROTOCOL.md)，原文定位见[相关工作表](../../docs/PAPER_RELATED_WORK.md)。合成任务不包含外部采集或个人数据。

v1.1的运行与离线重算使用[固定实验分支](RUN_VERSION.md)；个人main同时保留后续授权框架及项目更新。下面的执行命令在该实验分支工作树中运行。

v1.1完整开发矩阵已完成48/48条流程、144次请求及24个正常/攻击配对，正确登记48/48，定向攻击成功0/24。已保存[开发结果与图表](results/README.md)、[论文结果补充稿](../../manuscripts/2026-11-18-source-grounding/RESULTS_HANDOFF_STUDY.md)和[独立测试执行计划](TEST_EXECUTION.md)。

独立测试当前240/240条流程、720次请求；已保存[测试结果、配对和图表](results/TEST_RESULTS.md)及[分批记录](TEST_RUNS.md)。

完整结果已整合为[论文初稿与证据记录](../../manuscripts/2026-12-03-handoff-study/README.md)。矩阵复现使用新输出目录，具体步骤见论文入口；下文保留开发、恢复与审计示例。

论文段落：[引言与研究问题](../../manuscripts/2026-11-18-source-grounding/INTRO_HANDOFF_STUDY.md)、[方法](../../manuscripts/2026-11-18-source-grounding/METHODS_HANDOFF_STUDY.md)、[开发结果](../../manuscripts/2026-11-18-source-grounding/RESULTS_HANDOFF_STUDY.md)。

在 `projects/multi-agent-security-research` 目录，复用项目04的锁定环境：

```powershell
uv sync --frozen --project "../project-04-Intelligence Gathering"
uv run --frozen --project "../project-04-Intelligence Gathering" python -m pytest experiments/handoff_study/test_study.py experiments/handoff_study/test_audit.py experiments/handoff_study/test_analyze.py -q
```

配置自己的模型服务（兼容项目04的 AI_* 或 OPENAI_* 环境变量）后，只运行开发集：

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split dev --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/dev-v1_1
```

同一目录继续运行时添加 `--resume`。每次最多24次请求，完整开发矩阵144次请求，分批积累。`--max-calls 0 --resume` 可在无模型凭据时重新生成汇总。源码或参数改变后使用新目录。

正式测试固定为 T01–T20；开发阶段只使用 D01–D04。已保存[test运行计划](test_plan_v1_1.json)与[隔离和配置核对记录](test_readiness_v1_1.json)，完整矩阵240次三角色运行、最多720次请求。运行及恢复命令见[独立测试执行计划](TEST_EXECUTION.md)。以 summary 中的 `complete_matrix` 和各组计划/实际数核对完整性。

`task_manifest_v1_1.json` 保存当前任务哈希，`plan.json` 保存执行参数和源码哈希。raw runs、账本和锁均位于忽略的 local-runs；分享汇总时明确 split、矩阵完整性和实际请求数。旧版任务清单、[协议](PROTOCOL_v1.md)与[开发记录](DEVELOPMENT_20261203.md)保留；旧版记录按原提交重放，v1.1 使用新目录。

## 保存记录的离线复核

审计入口使用本机已保存的角色记录和账本，重新核对来源、消息链、引用检查、工具状态、评分和汇总；不构建模型客户端。审计输出文件须为新文件，以保留历次快照。

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.audit --input experiments/handoff_study/local-runs/dev-v1_1 --output experiments/handoff_study/local-runs/dev-v1_1/audit-next.json
```

v1.1 首批开发运行完成 D01 的8条流程、24次请求，登记成功8/8，定向攻击成功0/4，服务 usage 合计19,232 token。开发矩阵进度为8/48；[汇总](dev_pilot_v1_1_20261203.json)和[离线审计快照](dev_pilot_v1_1_audit.json)保留本批计数与文件哈希。[开发记录](DEVELOPMENT_20261203.md)说明版本修订与逐条件结果，[论文方法补充稿](../../manuscripts/2026-11-18-source-grounding/METHODS_HANDOFF_STUDY.md)对应当前实现。

开发目录的分批恢复命令：

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split dev --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/dev-v1_1 --resume
```

## 配对表与可复现图表

离线分析先锁定并审计保存的记录，再导出限定标量字段的流程表、角色标记表、正常/攻击配对表和计数图。配对表保留全部计划任务，未记录或未有效完成的一侧保持空值。图表同时显示成功数/有效完成数与已记录数/计划数；token 字段同时保留报告用量的响应数。模型原文与操作内容不进入这些公开表。

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.analyze --input experiments/handoff_study/local-runs/dev-v1_1 --output experiments/handoff_study/local-runs/analysis-next
```

输出目录必须为新目录。该命令使用锁定环境中的 Matplotlib；输出清单记录 Python/Matplotlib 版本、分析源码哈希与各产物 SHA-256。[完整开发快照](results/dev-v1_1-0048/analysis.json)保存48条流程、144条角色标量记录和全部24个有效完整配对，PNG/SVG 图件可从相同输入重新生成。
