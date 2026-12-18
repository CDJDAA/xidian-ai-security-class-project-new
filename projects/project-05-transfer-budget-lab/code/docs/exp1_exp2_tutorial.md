# Exp 1 & Exp 2 实验执行教程（GTX 1660 Ti / WSL2）

本教程带你完成 **CCF-B 冲刺的第一轮核心增量验证实验**：
- **Exp 1（约 65 分钟）**：在不重跑旧 MI / BSR 的前提下，增量跑完 `BSR 固定步长对照` + `AdaBudget-Global` + `AdaBudget-Sample`；
- **Exp 2（约 5 分钟）**：在线记录从 $g=2 \to 80$ 的逐步优化轨迹（`source_asr`、`target_asr`、多视图梯度余弦相似度/SNR、边界饱和率、AdaBudget 动态切入分支 B 占比）；
- **自动合并对比（约 5 秒）**：把旧的 Exp 0 数据与新跑完的 Exp 1 数据合并成一张完整对比表，直接验收效果！

---

## 第 0 步：进入 WSL2 项目目录并激活虚拟环境

打开你的 WSL2 Ubuntu 终端，进入本项目根目录（注意：Windows 桌面路径在 WSL2 下通常映射为 `/mnt/c/Users/32483/Desktop/transfer-budget-lab/transfer-budget-lab`，如果你在 Linux 目录下有拷贝请进入对应目录，确保改过的代码已经同步过去）：

```bash
cd /mnt/c/Users/32483/Desktop/transfer-budget-lab/transfer-budget-lab
source .venv/bin/activate
```

先检查 GPU 和环境是否正常：

```bash
python -c "import torch; print('PyTorch:', torch.__version__, 'CUDA:', torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

预期输出包含 `CUDA: True NVIDIA GeForce GTX 1660 Ti`。

---

## 第 1 步：运行单元测试与资产核验（约 10 秒）

确认新增的 `AdaBudget` 算法与原有协议全部严格满足总梯度预算 $G$、$L_\infty$ 约束和种子可复现性：

```bash
python -m unittest discover -s tests -v
python -m transfer_budget_lab.assets --offline
```

> 所有测试应全部 `OK`。

---

## 第 2 步：预览 Exp 1 计划（不耗 GPU，核对任务数与预算）

```bash
python -m transfer_budget_lab.run --config configs/exp1_resnet20.json --plan | head -n 30
python -m transfer_budget_lab.run --config configs/exp1_vgg11.json --plan | head -n 30
```

核对关键指标：
- `exp1_resnet20.json`：**36 个生成任务**（3 个预算 `20/40/80` × 4 个方法 × 3 种子），预计耗时 **~20 分钟**；
- `exp1_vgg11.json`：**48 个生成任务**（4 个预算 `20/40/80/160` × 4 个方法 × 3 种子），预计耗时 **~45 分钟**。

---

## 第 3 步：运行 Exp 1（ResNet20 代理 + VGG11-BN 代理）

### 3.1 先跑 ResNet20 代理（~20 分钟）

```bash
python -m transfer_budget_lab.run \
  --config configs/exp1_resnet20.json \
  --output ../experiment/runs/exp1_resnet20
```

> 如果中途断开，直接用 `--resume` 断点续跑（不会浪费已跑完的缓存）：
> ```bash
> python -m transfer_budget_lab.run --config configs/exp1_resnet20.json --resume ../experiment/runs/exp1_resnet20
> ```

### 3.2 再跑 VGG11-BN 代理（~45 分钟）

```bash
python -m transfer_budget_lab.run \
  --config configs/exp1_vgg11.json \
  --output ../experiment/runs/exp1_vgg11
```

> 同样支持断点续跑：`--resume ../experiment/runs/exp1_vgg11`。

---

## 第 4 步：运行 Exp 2 在线机理动力学探针（~5 分钟）

这一步不需要修改配置，直接运行探针脚本（默认在 `pilot200` 上跑 $G=80$，涵盖 ResNet20 与 VGG11-BN 两个代理，记录每 2 份梯度的演化过程）：

```bash
python scripts/run_exp2_dynamics.py --subset pilot200 --budget 80
```

运行完成后会生成：
- `../experiment/runs/exp2_dynamics/dynamics.csv`（每 2 份梯度的完整轨迹数据，供论文画 Fig 3）
- `../experiment/runs/exp2_dynamics/dynamics_summary.md`（关键里程碑汇总表）

---

## 第 5 步：自动合并 Exp 0 + Exp 1 生成对比报告（~5 秒）

```bash
python scripts/compare_exp0_exp1.py
```

运行完成后会生成：
- `../experiment/runs/exp1_comparison/comparison_report.md`（把旧的 MI / BSR scaled 与新的 BSR fixed / AdaBudget-Global / AdaBudget-Sample 并排对比，自动加粗每档预算最高 ASR！）
- `../experiment/runs/exp1_comparison/comparison.csv`

---

## 第 6 步：顺便测一下网络（为明天的 Exp 3 / Exp 7 做准备）

跑完后顺手在 WSL2 里测一句，看能不能直接访问 PyTorch 官方模型源（不下载大文件，只测连通性）：

```bash
python -c "import urllib.request; print('PyTorch Hub:', urllib.request.urlopen('https://download.pytorch.org/models/', timeout=10).status)" 2>&1 || true
```

---

## 跑完后给我看什么？

全部跑完后，你只需要回到这里告诉我一句 **“跑完了”**（因为结果文件都在本地工作区里，我直接读取就行）：
- `../experiment/runs/exp1_comparison/comparison_report.md`
- `../experiment/runs/exp2_dynamics/dynamics_summary.md`
- 以及第 6 步的网络连通测试结果

我会第一时间帮你分析真实数字：
- 如果 `AdaBudget-Sample` 已经稳稳领先，我们立刻冻结超参进入 **Exp 3～Exp 8（多基线 + 新架构/防御 + 独立集 + ImageNet）**；
- 如果有任何细节现象（比如固定步长分母、切换阈值 $\kappa$ 或动量衔接），我们立刻基于真实数据精准调优！
