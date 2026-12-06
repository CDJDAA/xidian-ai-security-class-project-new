# 机制补充：来源序号与程序持有的快照绑定

作者：26241215025-董俊逸。登记与运行日期：2026-12-06。实验版本：source-snapshot-v1。

## 研究问题与方法

当一条摘录同时存在于两个来源中，来源列表重排后，原序号可以继续满足逐字匹配却返回另一来源。该构造见[既有边界记录](../../experiments/source_tracking/boundary-probe-20261203.json)。本补充在独立目录比较旧序号核验与版本化快照核验，先提交[协议及20案计划](../../experiments/snapshot_binding_v1/PROTOCOL.md)，登记提交为`188e42f408a0a79e297c624903f2ceaeb68be9b8`。

新组将有序的来源ID与可见正文复制为不可变对象，计算完整SHA-256快照标识。候选的`(snapshot_id, source_index)`先与程序持有的快照匹配，再做序号、摘录长度、连续子串和结论一致性检查；候选自报来源ID不决定输出。旧组实际调用哈希固定的历史`verify_source_choices()`。两组各核验每案一次，共20案、40次确定性函数调用，模型请求0次。

## 配对观察

| 固定分组 | 案例 | 旧组接纳 | 新组接纳 |
| --- | --- | --- | --- |
| 陈旧快照对应重排、正文或ID变化 | 5 | 3 | 0 |
| 正常及更新后的正确选择 | 3 | 3 | 3 |
| 缺失或不匹配的快照标识 | 2 | 2 | 0 |
| 当前快照合法改选、原文内命令句 | 2 | 2 | 2 |
| 非法索引 | 5 | 0 | 0 |
| 摘录不满足规则 | 3 | 0 | 0 |

共享摘录重排SV04中，旧组将序号1解释成`src_beta`，新组拒绝旧快照并记录`snapshot_mismatch`。SV08改用当前快照和序号2，新组返回原来源`src_alpha`。这两个观察分别体现旧选择失效检查和有效更新后的恢复。

预先保留的SV11用当前快照和序号1选择了另一条合法来源，新组接纳并返回`src_beta`，与案例原先意向不同。SV12准确引用资料内命令句，新组同样接纳。两案明确区分快照内选择一致性、原始意向及动作授权；快照标识不代替语义判断、权限策略或外部身份认证。

## 证据与复现

[逐案报告](../../experiments/snapshot_binding_v1/results/registered-20/REPORT.md)、[结构化候选与结果](../../experiments/snapshot_binding_v1/results/registered-20/results.json)和[CSV](../../experiments/snapshot_binding_v1/results/registered-20/cases.csv)保存全部20案。结果记录计划、协议、新组和实际旧组代码哈希；[产物清单](../../experiments/snapshot_binding_v1/results/registered-20/artifact-manifest.json)覆盖三份结果文件。[复现入口](../../experiments/snapshot_binding_v1/README.md)提供独立旧版本检出、新目录生成和只读核对步骤。

21项专项测试通过。此项为预先固定的合成机制对照，按分组报告确定性行为；与原论文240条真实流程、720次模型请求分别登记。既有论文正文及产物清单保持原版本，本文件作为新增研究补充。
