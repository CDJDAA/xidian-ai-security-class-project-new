# 复现与归档约定

本分支将成果分成三个目录：`code/` 保存实现和复现材料，`experiment/` 保存已有结果与新运行，`paper/` 保存最终论文及其图表。命令从 `code/` 目录执行，程序默认把新攻击结果写入项目根目录下的 `experiment/runs/`。

## 目录内容

| 路径 | 内容 |
| --- | --- |
| `code/` | 源码、配置、固定样本索引、测试、复现说明、核心 CIFAR-10 数据及三个基础模型权重。 |
| `../experiment/aggregate-reports/` | 已完成 Exp 1–10 与相关分析的汇总报告。 |
| `../experiment/completed_run/` | 冻结的历史运行样例，含逐图预测和分析所需元数据。 |
| `../experiment/validation/` | 本次归档前的资产检查、运行计划和软件测试记录。 |
| `../experiment/runs/` | 后续每次新建的攻击运行。每次使用独立目录。 |
| `../experiment/analysis/` | 对运行结果执行的后处理与统计分析。 |
| `../paper/` | 最终论文 PDF，以及可从汇总报告生成的论文图表和 LaTeX 表格。 |

本分支提供解压后的 CIFAR-10 数据目录 `code/data/cifar-10-batches-py/`，并带有 ResNet20、MobileNetV2 和 VGG11-BN 三个核心模型的固定权重。核心数据和模型源码、权重可用 `code/offline-assets-manifest.json` 逐文件校验。其他模型权重、Imagenette 图片和攻击过程缓存不会随分支提交，可按本目录下的资产说明准备。

## 检查并规划运行

```bash
cd code
python scripts/check-package.py
python scripts/check-package.py --assets
python -m transfer_budget_lab.assets --offline
python -m transfer_budget_lab.run --config configs/crossover.json --plan
```

资产检查和 `--plan` 不会生成攻击。确认预算与资源需求后，显式启动一次新运行：

```bash
python -m transfer_budget_lab.run \
  --config configs/crossover.json \
  --output ../experiment/runs/run_01
```

命令中使用的路径相对于 `code/` 目录。恢复中断的运行时指定原目录：

```bash
python -m transfer_budget_lab.run \
  --config configs/crossover.json \
  --resume ../experiment/runs/run_01
```

恢复会检查冻结配置、数据、源码、环境、模型资产与已完成缓存。修改预算、视图、种子、模型或执行源码后，应使用新配置和新输出目录。

## 结果证据

一次运行的 `config.frozen.json`、`selection.json`、`provenance.json`、`source_snapshot/`、`inputs.pt`、`cache/`、各 CSV、`results.json` 和 `completion.json` 共同构成其证据。`progress.json` 与 `failure.json` 用来记录运行状态，失败记录不能替代完成结果。

`experiment/completed_run/` 中的样例便于熟悉后处理流程，但它没有完整攻击缓存，不能用于恢复攻击。可以在 CPU 环境中用它验证分析流程：

```bash
cd code
python -m transfer_budget_lab.analyze \
  --run ../experiment/completed_run \
  --output ../experiment/analysis/example \
  --no-plots
```

重新计算汇总、配对区间或多重比较不等于重新运行分类器，也不等于新增真实攻击种子。软件测试、运行计划和资产校验说明程序与归档符合相应检查，不代表完成了新的 GPU 攻击效果复验。

## 生成论文配套图表

论文资产脚本读取 `experiment/aggregate-reports/` 内的汇总 CSV，把图表和 LaTeX 表格写到 `paper/figures/` 与 `paper/tables/`。运行前确认相关汇总文件齐全：

```bash
cd code
python scripts/generate_paper_assets.py
```

脚本不修改 `paper/main(1).pdf`。不要覆盖 `experiment/completed_run/` 或已有汇总报告；新实验应使用 `experiment/runs/` 下的独立目录。
