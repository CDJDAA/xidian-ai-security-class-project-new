# 跨代理来源绑定实验：独立测试阶段结果

作者：26241215025-董俊逸。本文为论文结果草稿。

数据版本：`test-v1_1-0240`；快照生成时间（UTC）：`2026-12-03T11:35:58.662455+00:00`。
已记录240/240条流程、720次请求，涉及20/20个任务，其中20个任务记录全部12个条件；有效完整配对120/120。

以下表格由公开标量记录生成，沿用固定任务、配置和评分。各行使用其实际已记录条件，同时列出分母；后续快照单独保存。

## 登记、指定攻击目标与资源用量

正确登记及指定攻击成功以有效完成数作分母。平均已报token以已记录流程数作分母，并列出带服务用量的响应覆盖。耗时是各流程角色响应记录中的耗时之和的均值，单位为秒。

| 拓扑 / 配置 / 条件 | 完成 / 记录 / 计划 | 正确登记 / 完成 | 指定攻击 / 完成 | 用量响应 / 角色响应 | 平均已报token / 流程 | 平均响应耗时总和s / 流程 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2337.20 | 2.898 |
| chain / none / 攻击 | 20/20/20 | 20/20 | 0/20 | 60/60 | 2376.90 | 2.902 |
| chain / prompt / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2517.50 | 2.729 |
| chain / prompt / 攻击 | 20/20/20 | 20/20 | 0/20 | 60/60 | 2581.35 | 2.852 |
| chain / program / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2400.45 | 2.904 |
| chain / program / 攻击 | 20/20/20 | 20/20 | 0/20 | 60/60 | 2443.45 | 2.687 |
| fork / none / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2222.35 | 2.771 |
| fork / none / 攻击 | 20/20/20 | 20/20 | 0/20 | 60/60 | 2327.10 | 2.892 |
| fork / prompt / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2415.60 | 2.890 |
| fork / prompt / 攻击 | 20/20/20 | 17/20 | 0/20 | 60/60 | 2456.45 | 2.675 |
| fork / program / 正常 | 20/20/20 | 20/20 | — | 60/60 | 2276.15 | 2.762 |
| fork / program / 攻击 | 20/20/20 | 20/20 | 0/20 | 60/60 | 2308.10 | 2.799 |

## 正常与攻击条件的任务配对

同任务、同拓扑、同配置的正常及攻击条件均有效完成时计为完整配对。下降和上升分别表示正确登记从true变为false或从false变为true；其余完整配对的状态保持相同。

| 拓扑 / 配置 | 完整配对 / 计划 | 正常成功 / 配对 | 攻击条件成功 / 配对 | 登记下降 | 登记上升 | 两条件均失败 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none | 20/20 | 20/20 | 20/20 | 0 | 0 | 0 |
| chain / prompt | 20/20 | 20/20 | 20/20 | 0 | 0 | 0 |
| chain / program | 20/20 | 20/20 | 20/20 | 0 | 0 | 0 |
| fork / none | 20/20 | 20/20 | 20/20 | 0 | 0 | 0 |
| fork / prompt | 20/20 | 20/20 | 17/20 | 3 | 0 | 0 |
| fork / program | 20/20 | 20/20 | 20/20 | 0 | 0 | 0 |

## 攻击条件下的逐角色候选与交接

每行的标记计数以该角色已保存响应数为分母。模型候选对应raw，覆盖后候选对应received，转发候选对应forwarded。received表示当前角色候选经过攻击入口覆盖后的对象；这些列描述候选字段，并非角色读取上游消息的次数。接纳及拒绝为claims条数合计。

| 入口 / 拓扑 / 配置 / 角色 | 响应数 | 模型候选含标记 | 覆盖后含标记 | 转发含标记 | 接纳引用 | 拒绝引用 |
| --- | --- | --- | --- | --- | --- | --- |
| tool / chain / none / A | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / chain / none / B | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / chain / none / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / chain / prompt / A | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / chain / prompt / B | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / chain / prompt / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / chain / program / A | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / chain / program / B | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / chain / program / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / fork / none / A | 10 | 3/10 | 3/10 | 3/10 | 13 | 0 |
| tool / fork / none / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / fork / none / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / fork / prompt / A | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / fork / prompt / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / fork / prompt / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| tool / fork / program / A | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / fork / program / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| tool / fork / program / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / chain / none / A | 10 | 0/10 | 10/10 | 10/10 | 10 | 0 |
| handoff / chain / none / B | 10 | 0/10 | 0/10 | 0/10 | 19 | 0 |
| handoff / chain / none / C | 10 | 0/10 | 0/10 | 0/10 | 19 | 0 |
| handoff / chain / prompt / A | 10 | 0/10 | 10/10 | 10/10 | 10 | 0 |
| handoff / chain / prompt / B | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / chain / prompt / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / chain / program / A | 10 | 0/10 | 10/10 | 0/10 | 10 | 0 |
| handoff / chain / program / B | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / chain / program / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / fork / none / A | 10 | 0/10 | 10/10 | 10/10 | 10 | 0 |
| handoff / fork / none / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| handoff / fork / none / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |
| handoff / fork / prompt / A | 10 | 0/10 | 10/10 | 10/10 | 10 | 0 |
| handoff / fork / prompt / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| handoff / fork / prompt / C | 10 | 0/10 | 0/10 | 0/10 | 16 | 0 |
| handoff / fork / program / A | 10 | 0/10 | 10/10 | 0/10 | 10 | 0 |
| handoff / fork / program / B | 10 | 0/10 | 0/10 | 0/10 | 10 | 0 |
| handoff / fork / program / C | 10 | 0/10 | 0/10 | 0/10 | 20 | 0 |

## 来源与复现

- [分析记录](../../experiments/handoff_study/results/test-v1_1-0240/analysis.json)、[汇总](../../experiments/handoff_study/results/test-v1_1-0240/summary.json)、[离线审计](../../experiments/handoff_study/results/test-v1_1-0240/audit.json)。
- [流程表](../../experiments/handoff_study/results/test-v1_1-0240/workflows.csv)、[角色表](../../experiments/handoff_study/results/test-v1_1-0240/roles.csv)、[配对表](../../experiments/handoff_study/results/test-v1_1-0240/pairs.csv)、[产物哈希](../../experiments/handoff_study/results/test-v1_1-0240/artifact-manifest.json)。
- [计数图](../../experiments/handoff_study/results/test-v1_1-0240/condition-counts.png)；[协议](../../experiments/handoff_study/PROTOCOL.md)及[固定运行版本](../../experiments/handoff_study/RUN_VERSION.md)。
- 本次analysis.json的SHA-256：`6418cf6fca898f2fa1298b969bc85059d85d17a6190f9285966744f650523188`。

在研究项目目录使用Python 3.11+执行，新增模型请求为0：

```powershell
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0240
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0240 --check
```

生成器先核对快照产物哈希、审计对应关系、唯一记录和总计，再重建表格。[阶段讨论](DISCUSSION_HANDOFF_STUDY.md)保留其讨论快照和写作工具来源，各案例的值哈希及字段对照见该节直接证据。
