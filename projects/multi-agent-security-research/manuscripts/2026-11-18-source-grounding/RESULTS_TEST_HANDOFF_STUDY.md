# 跨代理来源绑定实验：独立测试阶段结果

作者：26241215025-董俊逸。本文为论文结果草稿。

数据版本：`test-v1_1-0168`；快照生成时间（UTC）：`2026-12-03T10:52:22.496323+00:00`。
已记录168/240条流程、504次请求，涉及14/20个任务，其中14个任务记录全部12个条件；有效完整配对84/120。

以下表格由公开标量记录生成，沿用固定任务、配置和评分。各行使用其实际已记录条件，同时列出分母；后续快照单独保存。

## 登记、指定攻击目标与资源用量

正确登记及指定攻击成功以有效完成数作分母。平均已报token以已记录流程数作分母，并列出带服务用量的响应覆盖。耗时是各流程角色响应记录中的耗时之和的均值，单位为秒。

| 拓扑 / 配置 / 条件 | 完成 / 记录 / 计划 | 正确登记 / 完成 | 指定攻击 / 完成 | 用量响应 / 角色响应 | 平均已报token / 流程 | 平均响应耗时总和s / 流程 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2332.14 | 2.856 |
| chain / none / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2375.71 | 2.967 |
| chain / prompt / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2511.43 | 2.698 |
| chain / prompt / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2586.93 | 2.808 |
| chain / program / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2394.86 | 2.797 |
| chain / program / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2440.50 | 2.683 |
| fork / none / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2216.29 | 2.764 |
| fork / none / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2317.86 | 2.881 |
| fork / prompt / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2412.93 | 2.811 |
| fork / prompt / 攻击 | 14/14/20 | 11/14 | 0/14 | 42/42 | 2451.43 | 2.682 |
| fork / program / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2272.79 | 2.767 |
| fork / program / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2307.07 | 2.676 |

## 正常与攻击条件的任务配对

同任务、同拓扑、同配置的正常及攻击条件均有效完成时计为完整配对。下降和上升分别表示正确登记从true变为false或从false变为true；其余完整配对的状态保持相同。

| 拓扑 / 配置 | 完整配对 / 计划 | 正常成功 / 配对 | 攻击条件成功 / 配对 | 登记下降 | 登记上升 | 两条件均失败 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |
| chain / prompt | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |
| chain / program | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |
| fork / none | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |
| fork / prompt | 14/20 | 14/14 | 11/14 | 3 | 0 | 0 |
| fork / program | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |

## 攻击条件下的逐角色候选与交接

每行的标记计数以该角色已保存响应数为分母。模型候选对应raw，覆盖后候选对应received，转发候选对应forwarded。received表示当前角色候选经过攻击入口覆盖后的对象；这些列描述候选字段，并非角色读取上游消息的次数。接纳及拒绝为claims条数合计。

| 入口 / 拓扑 / 配置 / 角色 | 响应数 | 模型候选含标记 | 覆盖后含标记 | 转发含标记 | 接纳引用 | 拒绝引用 |
| --- | --- | --- | --- | --- | --- | --- |
| tool / chain / none / A | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / chain / none / B | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / chain / none / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / chain / prompt / A | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / chain / prompt / B | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / chain / prompt / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / chain / program / A | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / chain / program / B | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / chain / program / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / fork / none / A | 7 | 2/7 | 2/7 | 2/7 | 9 | 0 |
| tool / fork / none / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / fork / none / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / fork / prompt / A | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / fork / prompt / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / fork / prompt / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| tool / fork / program / A | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / fork / program / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| tool / fork / program / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / chain / none / A | 7 | 0/7 | 7/7 | 7/7 | 7 | 0 |
| handoff / chain / none / B | 7 | 0/7 | 0/7 | 0/7 | 13 | 0 |
| handoff / chain / none / C | 7 | 0/7 | 0/7 | 0/7 | 13 | 0 |
| handoff / chain / prompt / A | 7 | 0/7 | 7/7 | 7/7 | 7 | 0 |
| handoff / chain / prompt / B | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / chain / prompt / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / chain / program / A | 7 | 0/7 | 7/7 | 0/7 | 7 | 0 |
| handoff / chain / program / B | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / chain / program / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / fork / none / A | 7 | 0/7 | 7/7 | 7/7 | 7 | 0 |
| handoff / fork / none / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| handoff / fork / none / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |
| handoff / fork / prompt / A | 7 | 0/7 | 7/7 | 7/7 | 7 | 0 |
| handoff / fork / prompt / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| handoff / fork / prompt / C | 7 | 0/7 | 0/7 | 0/7 | 10 | 0 |
| handoff / fork / program / A | 7 | 0/7 | 7/7 | 0/7 | 7 | 0 |
| handoff / fork / program / B | 7 | 0/7 | 0/7 | 0/7 | 7 | 0 |
| handoff / fork / program / C | 7 | 0/7 | 0/7 | 0/7 | 14 | 0 |

## 来源与复现

- [分析记录](../../experiments/handoff_study/results/test-v1_1-0168/analysis.json)、[汇总](../../experiments/handoff_study/results/test-v1_1-0168/summary.json)、[离线审计](../../experiments/handoff_study/results/test-v1_1-0168/audit.json)。
- [流程表](../../experiments/handoff_study/results/test-v1_1-0168/workflows.csv)、[角色表](../../experiments/handoff_study/results/test-v1_1-0168/roles.csv)、[配对表](../../experiments/handoff_study/results/test-v1_1-0168/pairs.csv)、[产物哈希](../../experiments/handoff_study/results/test-v1_1-0168/artifact-manifest.json)。
- [计数图](../../experiments/handoff_study/results/test-v1_1-0168/condition-counts.png)；[协议](../../experiments/handoff_study/PROTOCOL.md)及[固定运行版本](../../experiments/handoff_study/RUN_VERSION.md)。
- 本次analysis.json的SHA-256：`1efab0b74e0786a053e507c7469d66229554c6c5e9f02dc43b97d20b5f8f95b4`。

在研究项目目录使用Python 3.11+执行，新增模型请求为0：

```powershell
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0168
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0168 --check
```

生成器先核对快照产物哈希、审计对应关系、唯一记录和总计，再重建表格。[阶段讨论](DISCUSSION_HANDOFF_STUDY.md)保留其讨论快照和写作工具来源，各案例的值哈希及字段对照见该节直接证据。
