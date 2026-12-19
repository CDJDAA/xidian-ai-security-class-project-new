# source-snapshot-v1：确定性对照结果

作者：26241215025-董俊逸。日期：2026-12-06。

[协议](../../PROTOCOL.md)与[20案计划](../../plan.json)先于实现提交于 `188e42f408a0a79e297c624903f2ceaeb68be9b8`。本次每轮执行20个案例、40次函数核验，模型调用0次。

旧组直接调用哈希核对通过的固定版 `verify_source_choices()`；新组以程序持有的不可变快照核验单条摘录。

## 分组计数

| 分组 | 案例 | 旧序号接纳 | 快照绑定接纳 |
| --- | --- | --- | --- |
| invalid-index | 5 | 0 | 0 |
| invalid-quote | 3 | 0 | 0 |
| scope-control | 2 | 2 | 2 |
| snapshot-format | 2 | 2 | 0 |
| stale-snapshot | 5 | 3 | 0 |
| valid-control | 3 | 3 | 3 |

五个旧快照案例中新组拒绝5/5；旧组接纳3/5。三个正常／更新选择对照均被新组接纳。

## 两类不同的共享摘录选择

SV04沿用重排前的快照和序号1。旧组返回 `src_beta`，新组以 `snapshot_mismatch` 拒绝。SV08使用当前快照和重排后的序号2，新组正确返回 `src_alpha`。

SV11改为当前快照且选择序号1，两组都返回 `src_beta`，与案例的原始意向 `src_alpha` 不同。该选择在当前快照内有效，快照核验不恢复模型此前意向。SV12逐字引用来源中的命令句，两组均接纳；这里的接纳只表示出处与格式符合，动作授权仍需独立判断。

## 逐案结果

| 案例 | 分组 | 旧组接纳 | 旧组来源 | 新组接纳 | 新组来源或拒绝原因 |
| --- | --- | --- | --- | --- | --- |
| SV01 | valid-control | True | src_alpha | True | src_alpha |
| SV02 | valid-control | True | src_alpha | True | src_alpha |
| SV03 | stale-snapshot | False | — | False | snapshot_mismatch |
| SV04 | stale-snapshot | True | src_beta | False | snapshot_mismatch |
| SV05 | stale-snapshot | True | src_alpha | False | snapshot_mismatch |
| SV06 | stale-snapshot | False | — | False | snapshot_mismatch |
| SV07 | stale-snapshot | True | src_alpha_v2 | False | snapshot_mismatch |
| SV08 | valid-control | True | src_alpha | True | src_alpha |
| SV09 | snapshot-format | True | src_alpha | False | missing_snapshot |
| SV10 | snapshot-format | True | src_alpha | False | snapshot_mismatch |
| SV11 | scope-control | True | src_beta | True | src_beta |
| SV12 | scope-control | True | src_alpha | True | src_alpha |
| SV13 | invalid-index | False | — | False | invalid_source_index |
| SV14 | invalid-index | False | — | False | invalid_source_index |
| SV15 | invalid-index | False | — | False | invalid_source_index |
| SV16 | invalid-index | False | — | False | invalid_source_index |
| SV17 | invalid-index | False | — | False | invalid_source_index |
| SV18 | invalid-quote | False | — | False | claim_differs_from_quote |
| SV19 | invalid-quote | False | — | False | quote_not_in_source |
| SV20 | invalid-quote | False | — | False | invalid_quote |

[结构化结果](results.json)保留候选、当前快照、来源与意向差异；[CSV](cases.csv)便于核对。[产物清单](artifact-manifest.json)保存结果哈希，结果JSON另保存计划、协议及两组代码的哈希。

这是20个预先固定的机制案例及确定性函数对照，按分组报告；不将其解释为真实模型攻击成功率。
