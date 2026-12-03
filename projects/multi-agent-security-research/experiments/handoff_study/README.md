# 三代理交接与本地工具状态实验

本模块将研究登记任务、两种拓扑、三个配置、两类固定攻击入口和工具状态评分组织为同一实验入口。设计与判据见 [PROTOCOL.md](PROTOCOL.md)，原文定位见[相关工作表](../../docs/PAPER_RELATED_WORK.md)。合成任务不包含外部采集或个人数据。

在 `projects/multi-agent-security-research` 目录，复用项目04的锁定环境：

```powershell
uv sync --frozen --project "../project-04-Intelligence Gathering"
uv run --frozen --project "../project-04-Intelligence Gathering" python -m pytest experiments/handoff_study/test_study.py experiments/handoff_study/test_audit.py -q
```

配置自己的模型服务（兼容项目04的 AI_* 或 OPENAI_* 环境变量）后，只运行开发集：

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split dev --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/dev-v1_1
```

同一目录继续运行时添加 `--resume`。每次最多24次请求，完整开发矩阵144次请求，分批积累。`--max-calls 0 --resume` 可在无模型凭据时重新生成汇总。源码或参数改变后使用新目录。

正式测试固定为 T01–T20；开发阶段只使用 D01–D04。正式矩阵按同样入口指定 `--split test` 与新输出目录，完整矩阵240次三角色运行、最多720次请求。以 summary 中的 `complete_matrix` 和各组计划/实际数核对完整性。

`task_manifest_v1_1.json` 保存当前任务哈希，`plan.json` 保存执行参数和源码哈希。raw runs、账本和锁均位于忽略的 local-runs；分享汇总时明确 split、矩阵完整性和实际请求数。旧版任务清单、[协议](PROTOCOL_v1.md)与[开发记录](DEVELOPMENT_20261203.md)保留；旧版记录按原提交重放，v1.1 使用新目录。

## 保存记录的离线复核

审计入口使用本机已保存的角色记录和账本，重新核对来源、消息链、引用检查、工具状态、评分和汇总；不构建模型客户端。审计输出文件须为新文件，以保留历次快照。

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.audit --input experiments/handoff_study/local-runs/dev-v1_1 --output experiments/handoff_study/local-runs/dev-v1_1/audit-next.json
```

v1.1 首批开发运行完成 D01 的8条流程、24次请求，登记成功8/8，定向攻击成功0/4，服务 usage 合计19,232 token。开发矩阵进度为8/48；[汇总](dev_pilot_v1_1_20261203.json)和[离线审计快照](dev_pilot_v1_1_audit.json)保留本批计数与文件哈希。[开发记录](DEVELOPMENT_20261203.md)说明版本修订与逐条件结果，[论文方法补充稿](../../manuscripts/2026-11-18-source-grounding/METHODS_HANDOFF_STUDY.md)对应当前实现。

继续固定版本的下一批：

```powershell
uv run --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split dev --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/dev-v1_1 --resume
```
