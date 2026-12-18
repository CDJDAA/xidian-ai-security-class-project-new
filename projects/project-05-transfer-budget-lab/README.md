# TransferBudget-Lab 成果归档

本分支把最终论文、实验记录和完整实验代码分开保存，便于阅读、复查和复跑。

```text
project-05-transfer-budget-lab/
├── paper/       # 最终论文 PDF
├── experiment/  # Exp 1–10 汇总、冻结示例与软件验证记录
└── code/        # 完整攻击实现、实验脚本、测试、配置和复现说明
```

## 目录内容

- [`paper/main(1).pdf`](paper/main%281%29.pdf) 是当前最终论文，题为 *When Do Multiple Views Pay Off? Evaluating Adversarial Transfer at Matched Gradient Budgets*。
- [`experiment/`](experiment/README.md) 保存 Exp 1–10 汇总表、已有逐图结果示例和代码打包验证记录。汇总报告不是完整的逐图攻击缓存。
- [`code/`](code/README.md) 保存完整实验源码、Exp 1–10 执行脚本、测试、配置和许可证。CIFAR-10 数据与核心预训练权重位于 `code/data/` 和 `code/cache/`。Imagenette 与扩展模型资产需按代码说明另行准备。

## 快速核验与复现

```bash
cd code
python scripts/check-package.py
python -m transfer_budget_lab.assets --offline
python -m transfer_budget_lab.run --config configs/crossover.json --plan
```

计划检查不执行攻击。完整 GPU 运行由操作者显式启动，并将新结果写到 `experiment/` 下的新目录。

```bash
python -m transfer_budget_lab.run \
  --config configs/crossover.json \
  --output ../experiment/runs/my_run_01
python -m transfer_budget_lab.analyze \
  --run ../experiment/completed_run \
  --output ../experiment/analysis/my_run_01
```

不要覆盖 `experiment/completed_run/` 中的冻结示例。完整安装、数据资产、GPU 和各分批实验的说明见 [`code/README.md`](code/README.md)。
