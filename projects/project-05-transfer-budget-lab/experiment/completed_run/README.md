# 已完成实验的结果示例

这里保留原 `v1_crossover_manual_01` 的逐图预测、汇总、种子结果、配对差以及实际配置和来源记录，方便组员在没有 GPU 的情况下先熟悉分析流程。

- 1,000 张 CIFAR-10，ResNet20 代理，MobileNetV2 与 VGG11-BN 目标。
- G=20/24/28/32/36/40/80；MI 两种步长；BSR 双／四视图、三个攻击种子。
- 实际 56 个生成任务、208 万次样本视图梯度，原始表有 168／336／168／112,000 行。
- CSV、配置和来源记录按原字节保留。旧路径及旧模块名只是历史来源信息，不是新系统运行依赖。

从 `code/` 目录运行：

```bash
python -m transfer_budget_lab.analyze --run ../experiment/completed_run --output ../experiment/analysis/example
```

只分析、不画图：

```bash
python -m transfer_budget_lab.analyze --run ../experiment/completed_run --output ../experiment/analysis/example-tables --no-plots
```

输出目录须使用新名字。此过程读取保存预测，不运行分类模型或生成新攻击。

本示例只保留后处理需要的记录，没有大体积对抗样本缓存、`inputs.pt` 和原执行源码快照，因此不能从这里续跑攻击。原 `completion.json` 原样保留为历史校验信息；本示例实际提供文件的校验清单是 `sample_manifest.json`。

原有观察是 Mobile 双视图对固定 MI 的采样均值在 G24–G28 变号，两端区间都跨零；VGG 在已测点未观察到交叉。新增 800 张是全部 1,000 张的子集，不能视为独立确认数据。
