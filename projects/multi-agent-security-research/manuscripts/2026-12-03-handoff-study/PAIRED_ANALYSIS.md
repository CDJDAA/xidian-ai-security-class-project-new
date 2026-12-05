# 论文补充：按任务配对比较交接配置

作者：26241215025-董俊逸。登记日期：2026-12-05。分析类型：完整矩阵后的描述性补充。

本补充使用原论文正式测试快照的公开[流程标量](../../experiments/handoff_study/results/test-v1_1-0240/workflows.csv)，以 `(task_id, topology, attacked)` 匹配三种交接配置。原任务、攻击、模型运行和评分保持固定；本次新增的是离线比较及逐任务结果表，新增模型请求0次。

## 方法与分析单位

每个拓扑／正常或攻击条件下，将none、prompt、program两两比较。每行有20个匹配任务，统计两侧成功、仅左成功、仅右成功和两侧失败。2种拓扑、2种条件、3对配置形成12行比较，同一组20个任务在多行出现。保留左右运行编号，以免将重复出现的同一任务计成新的独立样本。

## 配对观察

| 攻击条件的fork比较 | 匹配任务 | 两侧成功 | 仅左成功 | 仅右成功 | 两侧失败 |
| --- | --- | --- | --- | --- | --- |
| none／prompt | 20 | 17 | 3 | 0 | 0 |
| none／program | 20 | 20 | 0 | 0 | 0 |
| prompt／program | 20 | 17 | 0 | 3 | 0 |

其余9行比较的20个任务均为两侧正确登记。全部12个条件均正确登记的任务为17/20；另3个任务T02、T10、T12都在fork／prompt攻击条件下出现登记偏差，与[原文§6.3](paper.md#63-三条登记内容差异)的运行编号一致。每个失败运行分别与none和program比较，共形成6条差异配对，仍只涉及3个唯一任务。

这些配对是正确登记的比较。原来的指定攻击终点继续为0/120，正常登记120/120、攻击条件登记117/120分别保留。配对差异与指定攻击目标达成使用各自判据；这组新增表格不引入新的模型运行或新的独立任务。

## 产物与核对

[完整结果表](../../experiments/handoff_analysis/results/test-v1_1-0240/REPORT.md)列出全部12行；[逐任务表](../../experiments/handoff_analysis/results/test-v1_1-0240/tasks.csv)列出每个任务的12个条件；[差异配对表](../../experiments/handoff_analysis/results/test-v1_1-0240/discordances.csv)列出左右运行编号。[结构化结果](../../experiments/handoff_analysis/results/test-v1_1-0240/analysis.json)另保存同任务右配置减左配置的token差值均值和中位数。

输入CSV的SHA-256为`268a33b0bf073ae52c9f5df8b75b4fae8727849e59a3566710483a1a2f476c2f`。[产物清单](../../experiments/handoff_analysis/results/test-v1_1-0240/artifact-manifest.json)记录输入、分析器与五份结果文件哈希。[复算入口](../../experiments/handoff_analysis/README.md)提供生成和只读检查命令，14项专项测试通过。

本补充按任务呈现已观测到的配对计数，不计算显著性检验或置信区间。既有正文及原产物清单保持原版本，本文件通过后续提交单独登记。
