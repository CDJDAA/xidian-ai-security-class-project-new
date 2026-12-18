# Batch B 实验执行教程：Exp 3 ～ Exp 6（CIFAR-10 完整闭环，国内镜像版）

本批实验一次性补齐论文 **CIFAR-10 全部核心证据**（GTX 1660 Ti 总耗时约 **3.5～4 小时**，**所有脚本均自带断点缓存**，随时中断再重跑都会跳过已完成的任务）：

1. **前置资产准备（~1 分钟）**：通过国内 GitHub 镜像自动下载 `ShuffleNetV2`、`RepVGG-A0`、`ResNet56`、`VGG16-BN`（凑齐 **7 个异构 CIFAR-10 模型**），并顺手探测明日 ImageNet (Exp 7) 镜像连通性；
2. **Exp 3（~1.5 小时）**：新增 **DI-FGSM、SIM、SIA** 主流基线 + **`AdaBudget-DI / SIM / SIA`** 即插即用验证 + 补齐第 3 个代理 **`MobileNetV2`** + 直接复用旧 Exp 0/1 的 249 份 `.pt` 评测全部新目标和 **JPEG-75 / BitDepth-4bit** 防御；
3. **Exp 4（~50 分钟）**：系统消融与超参敏感性（$\kappa$ 阈值、步长与余弦衰减、微轮次 $b\in\{2,4\}$、扰动幅度 $\epsilon\in\{4/255, 8/255, 16/255\}$）；
4. **Exp 5（~40 分钟）**：自动生成与旧测试集严格零交集的 **1,000 张独立确认集（Held-out）**，跑出配对 Bootstrap 95% 置信区间显著性表；
5. **Exp 6（~25 分钟）**：三维等梯度预算 $G = T \times M \times K$（$K=2$ 双代理集成 `ResNet20 + VGG11-BN` vs 单代理 $K=1$）。

---

## 第 0 步：进入 WSL2 目录并激活环境

```bash
cd /mnt/c/Users/32483/Desktop/transfer-budget-lab/transfer-budget-lab
source .venv/bin/activate
```

---

## 第 1 步：跑单元测试 + 国内镜像下载扩展模型（~1 分钟）

```bash
python -m unittest discover -s tests -v
python scripts/prepare_extra_assets.py
```

> 预期输出：
> - 所有单元测试全部 `OK`；
> - `prepare_extra_assets.py` 会自动依次尝试 `ghfast.top` / `gh-proxy.com` / `ghproxy.net` / 直连，拉取额外 4 个模型权重（哪怕个别失败，后续脚本也会自动跳过、绝不报错）；
> - 最后会打印 `PyTorch 官方权重源` 和 `HF-Mirror` 的连通性，**跑完后记得把这几行连通性结果告诉我**，方便我配明天的 ImageNet (Exp 7)。

---

## 第 2 步：运行 Exp 3（多基线 + 即插即用 + MobileNetV2 代理 + 多架构/防御，~1.5 小时）

```bash
python scripts/run_exp3_cifar_matrix.py
```

- 自动复用 Exp 0 / Exp 1 已保存的 `.pt`（零重跑旧 MI 和 BSR！）；
- 新生成的对抗样本缓存在 `experiments/exp3_cache/`，中途断开直接重新执行上面同一条命令即可续跑；
- 产出：`../experiment/runs/exp3_cifar_matrix/exp3_report.md`、`exp3_summary.csv`。

---

## 第 3 步：运行 Exp 4（消融与超参数敏感性，~50 分钟）

```bash
python scripts/run_exp4_ablations.py
```

- 缓存在 `experiments/exp4_cache/`（支持断点续跑）；
- 产出：`../experiment/runs/exp4_ablations/exp4_report.md`、`exp4_ablations.csv`。

---

## 第 4 步：运行 Exp 5（全新 1,000 张独立确认集 + Bootstrap 95% CI，~40 分钟）

```bash
python scripts/run_exp5_heldout_confirm.py
```

- 自动创建并冻结 `selections/cifar10_confirm_v2.json`（与 `cifar10_v1.json` 严格零重叠）；
- 缓存在 `experiments/exp5_heldout_cache/`（支持断点续跑）；
- 产出：`../experiment/runs/exp5_heldout/exp5_report.md`、`exp5_summary.csv`、`exp5_comparisons.csv`。

---

## 第 5 步：运行 Exp 6（三维等梯度预算 $G=T\times M\times K$，~25 分钟）

```bash
python scripts/run_exp6_ensemble_3d.py
```

- 产出：`../experiment/runs/exp6_ensemble_3d/exp6_report.md`、`exp6_summary.csv`。

---

## 偷懒一键连跑命令（适合挂机一次性跑完 Batch B！）

如果你确认第 1 步测试和下载都通过了，可以直接把 Exp 3～6 串起来挂机跑完（建议用 `tee` 记一份日志）：

```bash
python scripts/run_exp3_cifar_matrix.py \
  && python scripts/run_exp4_ablations.py \
  && python scripts/run_exp5_heldout_confirm.py \
  && python scripts/run_exp6_ensemble_3d.py
```

---

## 跑完后怎么做？

全部（或者每跑完一部分）都可以回来告诉我 **“跑完了”**，顺手贴一下第 1 步打印的那 3 行网络源连通性结果。我直接读取 `../experiment/runs/exp3~exp6/` 的结果帮你验收分析，然后马上给你配好 **Batch C（ImageNet 跨尺度 + ViT/Swin/ConvNeXt + 防御主实验）**！
