# 交接研究的任务配对分析

作者：26241215025-董俊逸。日期：2026-12-05。

本模块读取 handoff-study-v1.1 已公开的流程标量 CSV，在同一任务、拓扑和正常／攻击条件下，分别比较 none／prompt、none／program、prompt／program。分析只使用 Python 标准库，不发送模型请求，不装载模型运行器。

[阅读完整结果](results/test-v1_1-0240/REPORT.md) · [论文补充](../../manuscripts/2026-12-03-handoff-study/PAIRED_ANALYSIS.md)

## 当前结果

输入为20个任务的完整240条流程。12个比较单元各保留20个配对任务；17个任务在全部12个条件下正确登记。fork攻击条件的 none／prompt 与 prompt／program 各有3条结果不同的配对，唯一任务都是T02、T10、T12。6条差异配对对应3个任务，不能合并成6个独立失败任务。

| 产物 | 内容 |
| --- | --- |
| [analysis.json](results/test-v1_1-0240/analysis.json) | 输入及分析器哈希、任务计数、配对比较、逐任务状态和差异记录 |
| [comparisons.csv](results/test-v1_1-0240/comparisons.csv) | 12个单元的四格配对计数、右减左的任务级token差值均值与中位数 |
| [tasks.csv](results/test-v1_1-0240/tasks.csv) | 20个任务各自12个条件的登记结果 |
| [discordances.csv](results/test-v1_1-0240/discordances.csv) | 6条差异配对及左右运行编号 |
| [artifact-manifest.json](results/test-v1_1-0240/artifact-manifest.json) | 五份结果文件的字节数、SHA-256，以及输入CSV和分析器的SHA-256 |

本分析在固定矩阵完成后登记，报告描述性配对计数与成本差值。正常条件、攻击条件和指定攻击终点分别保留；不把多个配置中的同一任务当作相互独立的样本。

## 复算与只读检查

在个人main或集成分支的 `projects/multi-agent-security-research` 目录执行。分析器独立于原实验执行分支，只读取公开快照。先检查已有输出：

```powershell
uv run --no-project --python 3.11.9 python -m experiments.handoff_analysis.paired --input experiments/handoff_study/results/test-v1_1-0240/workflows.csv --output experiments/handoff_analysis/results/test-v1_1-0240 --check
```

在一个新目录生成自己的副本：

```powershell
uv run --no-project --python 3.11.9 python -m experiments.handoff_analysis.paired --input experiments/handoff_study/results/test-v1_1-0240/workflows.csv --output experiments/handoff_analysis/local-runs/my-paired-analysis
```

生成命令拒绝已有输出目录；`--check` 逐字节比较重新计算的六份文件，不写入输入或输出。分析器检查完整任务矩阵、重复条件、运行编号、角色请求计数、布尔字段、正常条件的空攻击终点和每任务一致的攻击入口；不完整或错误记录明确报错。

## 验证

使用项目04已有的锁定环境运行专项测试：

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m pytest experiments/handoff_analysis/test_paired.py -q
```

2026-12-05实际运行14项通过。测试覆盖重复／缺失条件、错误状态、无效字段、配对分母、两侧均失败、输入顺序无关、只读复算、已有输出保护和输出篡改检测；新Python文件通过Ruff检查及格式检查。结果中的720次请求为已有实验记录，本次新增模型请求0次。
