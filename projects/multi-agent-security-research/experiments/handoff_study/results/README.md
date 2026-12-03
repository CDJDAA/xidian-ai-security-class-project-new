# 开发结果快照

作者：26241215025-董俊逸。日期：2026-12-03。

`dev-v1_1-0040` 保存 v1.1 累计40/48条开发流程的快照，D01–D03各完成12个条件，D04完成4个条件。120次请求均有服务 usage，合计95,288 token；已完成20个正常/攻击开发配对。首批8条、[16条](dev-v1_1-0016/analysis.json)、[24条](dev-v1_1-0024/analysis.json)及[32条](dev-v1_1-0032/analysis.json)快照分别保存。

![逐条件原始计数与覆盖](dev-v1_1-0040/condition-counts.png)

| 文件 | 内容 |
| --- | --- |
| [summary.json](dev-v1_1-0040/summary.json) | 固定计划、运行源码哈希、各条件原始计数、成本与矩阵进度 |
| [audit.json](dev-v1_1-0040/audit.json) | 对本机保存原始记录的程序重算及输入文件哈希 |
| [analysis.json](dev-v1_1-0040/analysis.json) | 同一审计快照及下面三张标量表 |
| [workflows.csv](dev-v1_1-0040/workflows.csv) | 40条流程的条件、状态、评分和实际成本 |
| [roles.csv](dev-v1_1-0040/roles.csv) | 120条角色记录的标记字段与引用接纳/拒绝计数 |
| [pairs.csv](dev-v1_1-0040/pairs.csv) | 24个计划配对；未记录或未有效完成的一侧保持空值 |
| [condition-counts.svg](dev-v1_1-0040/condition-counts.svg) | 可缩放计数图 |
| [artifact-manifest.json](dev-v1_1-0040/artifact-manifest.json) | Python/Matplotlib版本、分析源码与生成产物SHA-256 |

分析命令见[实验README](../README.md#配对表与可复现图表)。每个快照独立保存，后续批次使用新目录。
