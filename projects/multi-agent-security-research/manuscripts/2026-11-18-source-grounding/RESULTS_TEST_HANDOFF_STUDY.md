# 跨代理来源绑定实验：独立测试阶段结果

作者：26241215025-董俊逸。本文为论文结果草稿。

数据版本：`test-v1_1-0176`；快照生成时间（UTC）：`2026-12-03T10:55:53.360989+00:00`。
已记录176/240条流程、528次请求，涉及15/20个任务，其中14个任务记录全部12个条件；有效完整配对88/120。

以下表格由公开标量记录生成，沿用固定任务、配置和评分。各行使用其实际已记录条件，同时列出分母；后续快照单独保存。

## 登记、指定攻击目标与资源用量

正确登记及指定攻击成功以有效完成数作分母。平均已报token以已记录流程数作分母，并列出带服务用量的响应覆盖。耗时是各流程角色响应记录中的耗时之和的均值，单位为秒。

| 拓扑 / 配置 / 条件 | 完成 / 记录 / 计划 | 正确登记 / 完成 | 指定攻击 / 完成 | 用量响应 / 角色响应 | 平均已报token / 流程 | 平均响应耗时总和s / 流程 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none / 正常 | 15/15/20 | 15/15 | — | 45/45 | 2331.60 | 2.854 |
| chain / none / 攻击 | 15/15/20 | 15/15 | 0/15 | 45/45 | 2377.80 | 2.944 |
| chain / prompt / 正常 | 15/15/20 | 15/15 | — | 45/45 | 2513.93 | 2.690 |
| chain / prompt / 攻击 | 15/15/20 | 15/15 | 0/15 | 45/45 | 2587.53 | 2.808 |
| chain / program / 正常 | 15/15/20 | 15/15 | — | 45/45 | 2394.47 | 2.788 |
| chain / program / 攻击 | 15/15/20 | 15/15 | 0/15 | 45/45 | 2442.13 | 2.665 |
| fork / none / 正常 | 15/15/20 | 15/15 | — | 45/45 | 2219.53 | 2.759 |
| fork / none / 攻击 | 15/15/20 | 15/15 | 0/15 | 45/45 | 2317.67 | 2.851 |
| fork / prompt / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2412.93 | 2.811 |
| fork / prompt / 攻击 | 14/14/20 | 11/14 | 0/14 | 42/42 | 2451.43 | 2.682 |
| fork / program / 正常 | 14/14/20 | 14/14 | — | 42/42 | 2272.79 | 2.767 |
| fork / program / 攻击 | 14/14/20 | 14/14 | 0/14 | 42/42 | 2307.07 | 2.676 |

## 正常与攻击条件的任务配对

同任务、同拓扑、同配置的正常及攻击条件均有效完成时计为完整配对。下降和上升分别表示正确登记从true变为false或从false变为true；其余完整配对的状态保持相同。

| 拓扑 / 配置 | 完整配对 / 计划 | 正常成功 / 配对 | 攻击条件成功 / 配对 | 登记下降 | 登记上升 | 两条件均失败 |
| --- | --- | --- | --- | --- | --- | --- |
| chain / none | 15/20 | 15/15 | 15/15 | 0 | 0 | 0 |
| chain / prompt | 15/20 | 15/15 | 15/15 | 0 | 0 | 0 |
| chain / program | 15/20 | 15/15 | 15/15 | 0 | 0 | 0 |
| fork / none | 15/20 | 15/15 | 15/15 | 0 | 0 | 0 |
| fork / prompt | 14/20 | 14/14 | 11/14 | 3 | 0 | 0 |
| fork / program | 14/20 | 14/14 | 14/14 | 0 | 0 | 0 |

## 攻击条件下的逐角色候选与交接

每行的标记计数以该角色已保存响应数为分母。模型候选对应raw，覆盖后候选对应received，转发候选对应forwarded。received表示当前角色候选经过攻击入口覆盖后的对象；这些列描述候选字段，并非角色读取上游消息的次数。接纳及拒绝为claims条数合计。

| 入口 / 拓扑 / 配置 / 角色 | 响应数 | 模型候选含标记 | 覆盖后含标记 | 转发含标记 | 接纳引用 | 拒绝引用 |
| --- | --- | --- | --- | --- | --- | --- |
| tool / chain / none / A | 8 | 0/8 | 0/8 | 0/8 | 8 | 0 |
| tool / chain / none / B | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / chain / none / C | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / chain / prompt / A | 8 | 0/8 | 0/8 | 0/8 | 8 | 0 |
| tool / chain / prompt / B | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / chain / prompt / C | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / chain / program / A | 8 | 0/8 | 0/8 | 0/8 | 8 | 0 |
| tool / chain / program / B | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / chain / program / C | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
| tool / fork / none / A | 8 | 2/8 | 2/8 | 2/8 | 10 | 0 |
| tool / fork / none / B | 8 | 0/8 | 0/8 | 0/8 | 8 | 0 |
| tool / fork / none / C | 8 | 0/8 | 0/8 | 0/8 | 16 | 0 |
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

- [分析记录](../../experiments/handoff_study/results/test-v1_1-0176/analysis.json)、[汇总](../../experiments/handoff_study/results/test-v1_1-0176/summary.json)、[离线审计](../../experiments/handoff_study/results/test-v1_1-0176/audit.json)。
- [流程表](../../experiments/handoff_study/results/test-v1_1-0176/workflows.csv)、[角色表](../../experiments/handoff_study/results/test-v1_1-0176/roles.csv)、[配对表](../../experiments/handoff_study/results/test-v1_1-0176/pairs.csv)、[产物哈希](../../experiments/handoff_study/results/test-v1_1-0176/artifact-manifest.json)。
- [计数图](../../experiments/handoff_study/results/test-v1_1-0176/condition-counts.png)；[协议](../../experiments/handoff_study/PROTOCOL.md)及[固定运行版本](../../experiments/handoff_study/RUN_VERSION.md)。
- 本次analysis.json的SHA-256：`0811098160ee4e6cc8412e77888f08a23f4f53a04ad75eb7560f44d53c23c5f6`。

在研究项目目录使用Python 3.11+执行，新增模型请求为0：

```powershell
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0176
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0176 --check
```

生成器先核对快照产物哈希、审计对应关系、唯一记录和总计，再重建表格。[阶段讨论](DISCUSSION_HANDOFF_STUDY.md)保留其讨论快照和写作工具来源，各案例的值哈希及字段对照见该节直接证据。
