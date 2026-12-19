# 开发结果快照

作者：26241215025-董俊逸。日期：2026-12-03。

[独立测试结果与逐条件分母](TEST_RESULTS.md)使用T编号任务单独登记；本页保存D编号开发矩阵。

`dev-v1_1-0048` 保存 v1.1 完整48/48条开发流程，D01–D04各完成12个条件、全部24个正常/攻击开发配对完整。144次请求均有服务 usage，合计113,881 token；正常24/24、攻击条件24/24正确登记，指定攻击成功0/24。首批8条、[16条](dev-v1_1-0016/analysis.json)、[24条](dev-v1_1-0024/analysis.json)、[32条](dev-v1_1-0032/analysis.json)和[40条](dev-v1_1-0040/analysis.json)快照分别保存。[独立测试计划](../TEST_EXECUTION.md)使用单独的T编号任务与输出目录。

![逐条件原始计数与覆盖](dev-v1_1-0048/condition-counts.png)

| 文件 | 内容 |
| --- | --- |
| [summary.json](dev-v1_1-0048/summary.json) | 固定计划、运行源码哈希、各条件原始计数、成本与完整矩阵状态 |
| [audit.json](dev-v1_1-0048/audit.json) | 对本机保存原始记录的程序重算及输入文件哈希 |
| [analysis.json](dev-v1_1-0048/analysis.json) | 同一审计快照及下面三张标量表 |
| [workflows.csv](dev-v1_1-0048/workflows.csv) | 48条流程的条件、状态、评分和实际成本 |
| [roles.csv](dev-v1_1-0048/roles.csv) | 144条角色记录的标记字段与引用接纳/拒绝计数 |
| [pairs.csv](dev-v1_1-0048/pairs.csv) | 全部24个有效完整开发配对 |
| [condition-counts.svg](dev-v1_1-0048/condition-counts.svg) | 可缩放计数图 |
| [artifact-manifest.json](dev-v1_1-0048/artifact-manifest.json) | Python/Matplotlib版本、分析源码与生成产物SHA-256 |

分析命令见[实验README](../README.md#配对表与可复现图表)。每个快照独立保存，后续批次使用新目录。
