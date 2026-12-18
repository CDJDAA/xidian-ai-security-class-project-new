# TransferBudget-Lab（完整算法与 Exp 1–10 代码包）

等梯度预算（G = T × M × K）下的对抗样本迁移评测系统与自适应预算分配算法 **AdaBudget** 完整代码实现。本目录包含核心算法、基线实现、防御包装、Exp 1–10 全部实验脚本、单元测试和交互式演示。课程归档同时附带了核心 CIFAR-10 数据与三个基础模型权重，分别位于 `data/` 和 `cache/`。扩展架构权重、Imagenette 图片及对抗样本运行缓存不随归档提供。

最终论文、实验汇总和冻结结果示例分别位于项目根目录的 `paper/` 与 `experiment/`。新实验统一输出到 `../experiment/runs/`，分析结果输出到 `../experiment/analysis/`。

## 目录结构

```text
transfer-budget-lab/
├── transfer_budget_lab/       # 核心框架与完整算法实现
│   ├── attacks.py             # MI-FGSM / DI / SIM / SIA / BSR + AdaBudget-Global / Sample / V2-M1M2 / V2-Hybrid
│   ├── defenses.py            # JPEG-75 压缩与 BitDepth-4bit 量化输入净化防御
│   ├── assets.py              # CIFAR-10 数据与预训练模型 SHA-256 资产校验
│   ├── extra_assets.py        # 扩展 CIFAR-10 多架构加载器（ResNet56 / VGG16-BN / ShuffleNetV2 / RepVGG）
│   ├── run.py                 # 等预算实验规划器（--plan）、执行与断点恢复（--resume）
│   ├── metrics.py             # 条件攻击成功率（ASR）与配对 Bootstrap 95% CI
│   ├── multiplicity.py        # 多重比较敏感性分析
│   ├── analyze.py & plot.py   # 中文/英文统计分析与绘图
│   └── runtime.py             # 设备与推理工具
├── scripts/                   # Exp 1–10、先导实验、机理诊断、数据下载与复核脚本
│   ├── compare_exp0_exp1.py           # Exp 0 + Exp 1 合并对比
│   ├── run_exp2_dynamics.py           # Exp 2 在线动力学探针
│   ├── run_exp3_cifar_matrix.py       # Exp 3 CIFAR-10 15 变体 × 7 架构 + 4 防御大矩阵
│   ├── run_exp4_ablations.py          # Exp 4 消融实验（κ / 步长与余弦 / 微轮次 b / 扰动半径 ε）
│   ├── run_exp5_heldout_confirm.py    # Exp 5 独立留出集确认与 Bootstrap 95% CI
│   ├── run_exp6_ensemble_3d.py        # Exp 6 三维等预算 G=T×M×K（双代理集成 vs 单代理）
│   ├── run_exp7_8_imagenet.py         # Exp 7 & 8 ImageNet-1K 跨架构（CNN + ViT/Swin/ConvNeXt）与防御
│   ├── run_exp9_di_m1_confirmation.py # Exp 9 留出集 DI-M1-fixed 强基线对决与跨预算交互检验
│   ├── run_exp10_permuted_switch.py   # Exp 10 Permuted-Switch 机制消融
│   ├── diagnose_existing_runs.py      # 零 GPU 机理诊断（ASR 条件分解与边界饱和率）
│   ├── pilot_adabudget_v2.py & pilot_v2_normcos.py  # AdaBudget-V2 先导验证
│   ├── audit_raw_predictions.py       # 原始逐图预测独立复核脚本
│   ├── generate_paper_assets.py       # 论文图表自动化生成
│   ├── prepare_extra_assets.py / download_extra_models_win.py / download_imagenet_assets_win.ps1
│   └── setup-ubuntu.sh
├── configs/                   # Exp 0 与 Exp 1 配置文件（含 exp1_resnet20.json / exp1_vgg11.json）
├── selections/                # 固定样本索引（CIFAR-10 探索集/留出集 & Imagenette-1000）
├── app/                       # 交互式 Web 攻防演示与离线回放系统（server.py + index.html）
├── docs/                      # 实验分批执行教程与复现指南（Exp 1–8）
├── tests/                     # 单元测试套件（预算守恒、梯度计数、统计检验等）
├── data/ + cache/             # 随分支提供的 CIFAR-10 数据和核心权重
└── LICENSE / NOTICE.md / licenses/
```

## 快速复现步骤

1. **安装环境**（建议 Python 3.11 + CUDA / WSL2）：
   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   python -m pip install --index-url https://download.pytorch.org/whl/cu126 -r requirements-torch-cu126.txt
   python -m pip install -r requirements.txt -r requirements-dev.txt
   ```

2. **检查核心数据与预训练模型权重**（本分支附带 CIFAR-10 和 3 个基础模型，可离线核验）：
   - `python -m transfer_budget_lab.assets --offline`
   - 缺少资产时，可联网运行 `python -m transfer_budget_lab.assets`
   - 额外 4 个 CIFAR-10 架构权重：`python scripts/prepare_extra_assets.py`（Windows 亦可用 `python scripts/download_extra_models_win.py`）
   - ImageNet（Imagenette2-320 + 6 个 224×224 模型权重）：Windows PowerShell 执行 `powershell -ExecutionPolicy Bypass -File scripts/download_imagenet_assets_win.ps1`

3. **运行测试与 Exp 1–10**：
   - 单元测试：`python -m unittest discover -s tests -v`
   - 详细分批命令见 `docs/exp1_exp2_tutorial.md`、`docs/batch_b_tutorial.md`、`docs/batch_c_imagenet_tutorial.md`。
   - Exp 9 / Exp 10：`python scripts/run_exp9_di_m1_confirmation.py`、`python scripts/run_exp10_permuted_switch.py`

Exp 1–10 汇总在 `../experiment/aggregate-reports/`。`../experiment/completed_run/` 是已有冻结示例。运行分析或新增实验时，使用独立的新输出目录，避免覆盖归档结果。
