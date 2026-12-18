# Exp 0 + Exp 1 合并对比报告（固定梯度预算公平评测）

直接对比旧实验（MI fixed/scaled、BSR scaled）与新增实验（BSR fixed、AdaBudget-Global、AdaBudget-Sample）。

## `cifar10_resnet20` → `cifar10_mobilenetv2_x1_0`

| G | 方法 | 目标 ASR (%) | 种子标准差 | 代理白盒 `source_asr` | 生成耗时 (s) | 来源实验 |
|---:|---|---:|---:|---:|---:|---|
| 20 | MI (fixed eps/10) | 83.30% | 0.00% | 100.00% | 11.6 | `v1_crossover_manual_01` |
| 20 | MI (scaled eps/T) | 81.51% | 0.00% | 100.00% | 11.4 | `v1_crossover_manual_01` |
| 20 | BSR-M2 (scaled) | 80.36% | 0.48% | 98.25% | 15.8 | `v1_crossover_manual_01` |
| 20 | BSR-M4 (scaled) | 76.58% | 0.58% | 96.46% | 14.4 | `v1_crossover_manual_01` |
| 20 | BSR-M2 (fixed) | 80.36% | 0.48% | 98.25% | 17.4 | `exp1_resnet20` |
| 20 | BSR-M4 (fixed) | 41.88% | 1.28% | 78.89% | 15.6 | `exp1_resnet20` |
| 20 | AdaBudget-Global (fixed) | **89.88%** | 0.47% | 100.00% | 20.7 | `exp1_resnet20` |
| 20 | AdaBudget-Sample (fixed) | 89.78% | 0.32% | 100.00% | 23.7 | `exp1_resnet20` |
| 40 | MI (fixed eps/10) | 84.56% | 0.00% | 100.00% | 25.8 | `v1_crossover_manual_01` |
| 40 | MI (scaled eps/T) | 81.93% | 0.00% | 100.00% | 26.9 | `v1_crossover_manual_01` |
| 40 | BSR-M2 (scaled) | 86.73% | 0.70% | 99.29% | 32.3 | `v1_crossover_manual_01` |
| 40 | BSR-M4 (scaled) | 84.45% | 0.69% | 98.75% | 32.3 | `v1_crossover_manual_01` |
| 40 | BSR-M2 (fixed) | 93.31% | 0.62% | 99.93% | 36.5 | `exp1_resnet20` |
| 40 | BSR-M4 (fixed) | 84.45% | 0.69% | 98.75% | 31.2 | `exp1_resnet20` |
| 40 | AdaBudget-Global (fixed) | 93.66% | 0.42% | 100.00% | 30.2 | `exp1_resnet20` |
| 40 | AdaBudget-Sample (fixed) | **95.59%** | 0.18% | 100.00% | 32.8 | `exp1_resnet20` |
| 80 | MI (fixed eps/10) | 85.29% | 0.00% | 100.00% | 53.8 | `v1_crossover_manual_01` |
| 80 | MI (scaled eps/T) | 82.35% | 0.00% | 100.00% | 50.4 | `v1_crossover_manual_01` |
| 80 | BSR-M2 (scaled) | 91.84% | 0.26% | 99.54% | 70.9 | `v1_crossover_manual_01` |
| 80 | BSR-M4 (scaled) | 89.60% | 1.26% | 99.54% | 67.1 | `v1_crossover_manual_01` |
| 80 | BSR-M2 (fixed) | 96.29% | 0.82% | 100.00% | 60.1 | `exp1_resnet20` |
| 80 | BSR-M4 (fixed) | 94.82% | 0.58% | 99.96% | 56.3 | `exp1_resnet20` |
| 80 | AdaBudget-Global (fixed) | 96.29% | 0.30% | 100.00% | 49.3 | `exp1_resnet20` |
| 80 | AdaBudget-Sample (fixed) | **97.62%** | 0.16% | 100.00% | 57.2 | `exp1_resnet20` |

## `cifar10_resnet20` → `cifar10_vgg11_bn`

| G | 方法 | 目标 ASR (%) | 种子标准差 | 代理白盒 `source_asr` | 生成耗时 (s) | 来源实验 |
|---:|---|---:|---:|---:|---:|---|
| 20 | MI (fixed eps/10) | 31.36% | 0.00% | 100.00% | 11.6 | `v1_crossover_manual_01` |
| 20 | MI (scaled eps/T) | 30.30% | 0.00% | 100.00% | 11.4 | `v1_crossover_manual_01` |
| 20 | BSR-M2 (scaled) | 35.59% | 0.84% | 98.25% | 15.8 | `v1_crossover_manual_01` |
| 20 | BSR-M4 (scaled) | 34.96% | 0.18% | 96.46% | 14.4 | `v1_crossover_manual_01` |
| 20 | BSR-M2 (fixed) | 35.59% | 0.84% | 98.25% | 17.4 | `exp1_resnet20` |
| 20 | BSR-M4 (fixed) | 12.71% | 0.55% | 78.89% | 15.6 | `exp1_resnet20` |
| 20 | AdaBudget-Global (fixed) | 41.81% | 0.16% | 100.00% | 20.7 | `exp1_resnet20` |
| 20 | AdaBudget-Sample (fixed) | **45.13%** | 0.56% | 100.00% | 23.7 | `exp1_resnet20` |
| 40 | MI (fixed eps/10) | 28.81% | 0.00% | 100.00% | 25.8 | `v1_crossover_manual_01` |
| 40 | MI (scaled eps/T) | 30.61% | 0.00% | 100.00% | 26.9 | `v1_crossover_manual_01` |
| 40 | BSR-M2 (scaled) | 42.23% | 0.65% | 99.29% | 32.3 | `v1_crossover_manual_01` |
| 40 | BSR-M4 (scaled) | 40.18% | 0.34% | 98.75% | 32.3 | `v1_crossover_manual_01` |
| 40 | BSR-M2 (fixed) | 47.56% | 0.46% | 99.93% | 36.5 | `exp1_resnet20` |
| 40 | BSR-M4 (fixed) | 40.18% | 0.34% | 98.75% | 31.2 | `exp1_resnet20` |
| 40 | AdaBudget-Global (fixed) | 43.64% | 0.37% | 100.00% | 30.2 | `exp1_resnet20` |
| 40 | AdaBudget-Sample (fixed) | **51.17%** | 0.28% | 100.00% | 32.8 | `exp1_resnet20` |
| 80 | MI (fixed eps/10) | 26.06% | 0.00% | 100.00% | 53.8 | `v1_crossover_manual_01` |
| 80 | MI (scaled eps/T) | 30.40% | 0.00% | 100.00% | 50.4 | `v1_crossover_manual_01` |
| 80 | BSR-M2 (scaled) | 47.21% | 0.27% | 99.54% | 70.9 | `v1_crossover_manual_01` |
| 80 | BSR-M4 (scaled) | 45.59% | 0.49% | 99.54% | 67.1 | `v1_crossover_manual_01` |
| 80 | BSR-M2 (fixed) | 48.80% | 0.31% | 100.00% | 60.1 | `exp1_resnet20` |
| 80 | BSR-M4 (fixed) | 50.42% | 0.66% | 99.96% | 56.3 | `exp1_resnet20` |
| 80 | AdaBudget-Global (fixed) | 49.08% | 0.27% | 100.00% | 49.3 | `exp1_resnet20` |
| 80 | AdaBudget-Sample (fixed) | **53.21%** | 0.75% | 100.00% | 57.2 | `exp1_resnet20` |

## `cifar10_vgg11_bn` → `cifar10_mobilenetv2_x1_0`

| G | 方法 | 目标 ASR (%) | 种子标准差 | 代理白盒 `source_asr` | 生成耗时 (s) | 来源实验 |
|---:|---|---:|---:|---:|---:|---|
| 20 | MI (fixed eps/10) | 83.30% | 0.00% | 100.00% | 15.9 | `vgg_source_full_01` |
| 20 | MI (scaled eps/T) | 80.36% | 0.00% | 98.83% | 14.8 | `vgg_source_full_01` |
| 20 | BSR-M2 (scaled) | 60.36% | 0.92% | 74.82% | 24.4 | `vgg_source_full_01` |
| 20 | BSR-M4 (scaled) | 55.50% | 0.77% | 64.76% | 28.5 | `vgg_source_full_01` |
| 20 | BSR-M2 (fixed) | 60.36% | 0.92% | 74.82% | 12.7 | `exp1_vgg11` |
| 20 | BSR-M4 (fixed) | 21.95% | 0.38% | 34.39% | 11.8 | `exp1_vgg11` |
| 20 | AdaBudget-Global (fixed) | 83.58% | 0.54% | 98.31% | 12.2 | `exp1_vgg11` |
| 20 | AdaBudget-Sample (fixed) | **84.77%** | 0.21% | 100.00% | 14.0 | `exp1_vgg11` |
| 40 | MI (fixed eps/10) | 85.29% | 0.00% | 100.00% | 22.9 | `vgg_source_full_01` |
| 40 | MI (scaled eps/T) | 80.46% | 0.00% | 98.83% | 25.0 | `vgg_source_full_01` |
| 40 | BSR-M2 (scaled) | 70.06% | 0.66% | 84.22% | 33.3 | `vgg_source_full_01` |
| 40 | BSR-M4 (scaled) | 64.18% | 1.11% | 74.01% | 30.4 | `vgg_source_full_01` |
| 40 | BSR-M2 (fixed) | 80.53% | 0.91% | 92.13% | 28.1 | `exp1_vgg11` |
| 40 | BSR-M4 (fixed) | 64.18% | 1.11% | 74.01% | 27.0 | `exp1_vgg11` |
| 40 | AdaBudget-Global (fixed) | 87.78% | 0.32% | 100.00% | 22.5 | `exp1_vgg11` |
| 40 | AdaBudget-Sample (fixed) | **89.78%** | 0.44% | 100.00% | 26.1 | `exp1_vgg11` |
| 80 | MI (fixed eps/10) | 85.71% | 0.00% | 100.00% | 43.1 | `vgg_source_expandG.json_01` |
| 80 | MI (scaled eps/T) | 80.04% | 0.00% | 98.83% | 42.3 | `vgg_source_expandG.json_01` |
| 80 | BSR-M2 (scaled) | 75.74% | 0.38% | 89.69% | 60.3 | `vgg_source_expandG.json_01` |
| 80 | BSR-M4 (scaled) | 70.31% | 0.32% | 81.25% | 56.5 | `vgg_source_full_01` |
| 80 | BSR-M2 (fixed) | 86.66% | 0.32% | 97.00% | 54.0 | `exp1_vgg11` |
| 80 | BSR-M4 (fixed) | 81.97% | 0.58% | 90.82% | 47.1 | `exp1_vgg11` |
| 80 | AdaBudget-Global (fixed) | 91.11% | 0.34% | 100.00% | 49.8 | `exp1_vgg11` |
| 80 | AdaBudget-Sample (fixed) | **92.40%** | 0.22% | 100.00% | 53.4 | `exp1_vgg11` |
| 160 | MI (fixed eps/10) | 86.55% | 0.00% | 100.00% | 83.3 | `vgg_source_expandG.json_03` |
| 160 | MI (scaled eps/T) | 81.09% | 0.00% | 98.83% | 87.0 | `vgg_source_expandG.json_03` |
| 160 | BSR-M2 (scaled) | 80.85% | 0.62% | 92.73% | 115.0 | `vgg_source_expandG.json_03` |
| 160 | BSR-M2 (fixed) | 91.00% | 0.61% | 98.62% | 101.3 | `exp1_vgg11` |
| 160 | BSR-M4 (fixed) | 88.17% | 0.47% | 96.15% | 98.1 | `exp1_vgg11` |
| 160 | AdaBudget-Global (fixed) | **93.77%** | 0.26% | 100.00% | 112.5 | `exp1_vgg11` |
| 160 | AdaBudget-Sample (fixed) | **93.77%** | 0.22% | 100.00% | 107.4 | `exp1_vgg11` |

## `cifar10_vgg11_bn` → `cifar10_resnet20`

| G | 方法 | 目标 ASR (%) | 种子标准差 | 代理白盒 `source_asr` | 生成耗时 (s) | 来源实验 |
|---:|---|---:|---:|---:|---:|---|
| 20 | MI (fixed eps/10) | 84.89% | 0.00% | 100.00% | 15.9 | `vgg_source_full_01` |
| 20 | MI (scaled eps/T) | 82.64% | 0.00% | 98.83% | 14.8 | `vgg_source_full_01` |
| 20 | BSR-M2 (scaled) | 63.45% | 1.77% | 74.82% | 24.4 | `vgg_source_full_01` |
| 20 | BSR-M4 (scaled) | 57.63% | 0.61% | 64.76% | 28.5 | `vgg_source_full_01` |
| 20 | BSR-M2 (fixed) | 63.45% | 1.77% | 74.82% | 12.7 | `exp1_vgg11` |
| 20 | BSR-M4 (fixed) | 25.01% | 0.22% | 34.39% | 11.8 | `exp1_vgg11` |
| 20 | AdaBudget-Global (fixed) | 84.92% | 0.22% | 98.31% | 12.2 | `exp1_vgg11` |
| 20 | AdaBudget-Sample (fixed) | **85.21%** | 0.47% | 100.00% | 14.0 | `exp1_vgg11` |
| 40 | MI (fixed eps/10) | 88.75% | 0.00% | 100.00% | 22.9 | `vgg_source_full_01` |
| 40 | MI (scaled eps/T) | 82.64% | 0.00% | 98.83% | 25.0 | `vgg_source_full_01` |
| 40 | BSR-M2 (scaled) | 72.78% | 1.45% | 84.22% | 33.3 | `vgg_source_full_01` |
| 40 | BSR-M4 (scaled) | 66.70% | 1.00% | 74.01% | 30.4 | `vgg_source_full_01` |
| 40 | BSR-M2 (fixed) | 83.28% | 0.11% | 92.13% | 28.1 | `exp1_vgg11` |
| 40 | BSR-M4 (fixed) | 66.70% | 1.00% | 74.01% | 27.0 | `exp1_vgg11` |
| 40 | AdaBudget-Global (fixed) | 89.82% | 0.19% | 100.00% | 22.5 | `exp1_vgg11` |
| 40 | AdaBudget-Sample (fixed) | **91.00%** | 0.47% | 100.00% | 26.1 | `exp1_vgg11` |
| 80 | MI (fixed eps/10) | 89.07% | 0.00% | 100.00% | 43.1 | `vgg_source_expandG.json_01` |
| 80 | MI (scaled eps/T) | 82.42% | 0.00% | 98.83% | 42.3 | `vgg_source_expandG.json_01` |
| 80 | BSR-M2 (scaled) | 78.89% | 0.88% | 89.69% | 60.3 | `vgg_source_expandG.json_01` |
| 80 | BSR-M4 (scaled) | 73.63% | 0.28% | 81.25% | 56.5 | `vgg_source_full_01` |
| 80 | BSR-M2 (fixed) | 89.78% | 0.41% | 97.00% | 54.0 | `exp1_vgg11` |
| 80 | BSR-M4 (fixed) | 84.21% | 0.75% | 90.82% | 47.1 | `exp1_vgg11` |
| 80 | AdaBudget-Global (fixed) | 93.85% | 0.65% | 100.00% | 49.8 | `exp1_vgg11` |
| 80 | AdaBudget-Sample (fixed) | **94.28%** | 0.31% | 100.00% | 53.4 | `exp1_vgg11` |
| 160 | MI (fixed eps/10) | 89.50% | 0.00% | 100.00% | 83.3 | `vgg_source_expandG.json_03` |
| 160 | MI (scaled eps/T) | 82.53% | 0.00% | 98.83% | 87.0 | `vgg_source_expandG.json_03` |
| 160 | BSR-M2 (scaled) | 84.17% | 1.01% | 92.73% | 115.0 | `vgg_source_expandG.json_03` |
| 160 | BSR-M2 (fixed) | 93.85% | 0.51% | 98.62% | 101.3 | `exp1_vgg11` |
| 160 | BSR-M4 (fixed) | 90.60% | 0.59% | 96.15% | 98.1 | `exp1_vgg11` |
| 160 | AdaBudget-Global (fixed) | 95.32% | 0.43% | 100.00% | 112.5 | `exp1_vgg11` |
| 160 | AdaBudget-Sample (fixed) | **95.96%** | 0.43% | 100.00% | 107.4 | `exp1_vgg11` |
