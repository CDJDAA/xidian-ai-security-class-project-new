# 修订稿证据映射

作者：26241215025-董俊逸。日期：2026-12-08。核对角色：研究助手。

本页对应[修订正文](paper.md)。[evidence-map.json](evidence-map.json)保存重新计算的指标及输入文件SHA-256；[validation.json](validation.json)记录本次检查范围，[artifact-manifest.json](artifact-manifest.json)覆盖稿件、元数据和检查器。以下模型请求数属于各项既有实验，本次修订新增请求0次。

| 编号 | 对应章节与主张 | 直接证据及口径 |
| --- | --- | --- |
| E-H1 | §5、§6.1：正式矩阵、登记及指定目标 | [analysis.json](../../experiments/handoff_study/results/test-v1_1-0240/analysis.json)的audit、workflows、roles、pairs；[summary.json](../../experiments/handoff_study/results/test-v1_1-0240/summary.json)的recorded_request_attempts、recorded_token_usage、response_models。任务20，流程240，请求720；正常120/120、攻击条件117/120、指定目标0/120。 |
| E-H2 | §6.1：自由字段与含标记摘录的传播 | 同一analysis.json中的角色received／forwarded／raw标志，与工作流的攻击入口、拓扑及配置连接。每个交接入口单元10条；[三条工具入口含标记记录](../2026-12-03-handoff-study/EVIDENCE.md)另保留A接纳、B／C及最终状态。 |
| E-P1 | §6.2：配对单位与三个任务 | [配对analysis.json](../../experiments/handoff_analysis/results/test-v1_1-0240/analysis.json)的comparisons、task_profiles、discordances。12个单元各20任务；6条差异配对涉及T02、T10、T12；全部条件正确17/20。属于正式矩阵完成后的描述性重算。 |
| E-S1 | §4.2、§6.3：快照接纳规则和20案分组 | [gate.py](../../experiments/snapshot_binding_v1/gate.py)、[固定计划](../../experiments/snapshot_binding_v1/plan.json)、[结果](../../experiments/snapshot_binding_v1/results/registered-20/results.json)。每轮20案、40次函数核验、0模型调用；陈旧快照5案全部被新组拒绝，正常／更新3案接纳。 |
| E-S2 | §6.3、§7：拒绝和接纳对照的含义 | 同一结果的SV04、SV08、SV11、SV12。核对旧组实际来源、新组理由、当前快照及selection_differs_from_intended；当前快照内改选与命令句均作为预先保留的接纳对照。 |
| E-I1 | §5、§6.4：真实接口请求及完成情况 | [公开summary.json](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/summary.json)、[角色CSV](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/roles.csv)。4配对任务、8流程、24请求／响应；两组各4/4最终正确、12/12角色正确，usage响应各12。 |
| E-I2 | §6.4：接口成本和任务配对 | 同一summary.json的arms和task_pairs；[pairs.csv](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/pairs.csv)。总token5367／4232，差1135，以echo总量为分母约21.1%；两种完整接口的描述性比较。 |

## 计划、实现与运行时序

- E1：[固定测试计划](../../experiments/handoff_study/test_plan_v1_1.json)，计划提交`74ad212`，运行核心`b1e0be3`。
- E1-P：[配对分析入口](../../experiments/handoff_analysis/README.md)，在正式矩阵完成后登记，不回写原协议。
- E2：[协议](../../experiments/snapshot_binding_v1/PROTOCOL.md)与计划先提交`188e42f`，随后实现及执行。
- E3：[协议](../../experiments/snapshot_interface_pilot_v1/PROTOCOL.md)／计划先提交`8119233`，运行实现先提交`bc5ceab`，随后发送24次请求。

## 文献与检查角色

[references.json](references.json)保存四条固定版本原始文献和精确位置。2026-12-08研究助手打开官方arXiv摘要记录及所引全文位置，核对题名、作者、版本历史和方法段落；该网络核查不标作人工核验。稿件检查器对照结构化版本记录与本地输入哈希，不以机器脚本代替作者的科学判断。

旧稿、既有附录及结果均保持原版本。新版根据同一输入重新组织论证和表格，不把写作修订记为新的实测。
