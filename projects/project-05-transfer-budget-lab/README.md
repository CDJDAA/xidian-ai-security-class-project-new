# Transfer Budget Lab

固定梯度预算下的 MI-FGSM／BSR 迁移攻击实验系统。它独立生成对抗样本、评价预训练目标模型，并从保存结果生成中文表格、统计分析及 PNG／SVG 图。

本系统使用 `transfer_budget_lab` 包，运行时不加载 AI-Scientist，也不调用模型 API。生成攻击需要 NVIDIA GPU 和可用的 CUDA PyTorch；查看计划及分析已有结果不需要 GPU。

## 课程评测版的增量与验证范围

本目录合入了课程发布包的公开基线、两种输入防御和样本索引。新包的使用范围见 [LICENSE](LICENSE)，第三方声明见 [NOTICE.md](NOTICE.md)。本包未附 AdaBudget 核心、扩展实验执行脚本或论文的完整预测文件。

| 入口 | 支持范围 |
| --- | --- |
| `python -m transfer_budget_lab.run` | 仍使用三个核心 CIFAR-10 模型，每次最多两个目标，生成 MI-FGSM 和 BSR 计划。四个配置都使用探索集。 |
| `transfer_budget_lab.attacks` 与 `defenses` | 另有 DI、SIM、SIA 变换与 JPEG-75、4 位量化封装。标准运行器不会自动遍历这些组合。 |
| `transfer_budget_lab.extra_assets` | 通过 `load_any_cifar_model` 读取核心及扩展模型，加载前核对源码和权重的完整 SHA-256。 |
| `examples/completed_run/` | 原有探索预测，仅对应历史运行。新配置和索引不含新预测。 |

可从本目录执行以下离线检查。课程仓库的 `data/cifar-10-python/cifar-10-batches-py/` 与标准解压布局 `data/cifar-10-batches-py/` 均可用，后者优先。

```bash
python scripts/check-package.py
python -m transfer_budget_lab.assets --offline
python scripts/check-selections.py
```

索引检查读取 CIFAR-10 标签，核对探索集与确认集的唯一性、交集和类别分布。Imagenette 仅检查清单路径和类别计数。原有 `new800` 属于探索集，确认集另见 `selections/cifar10_confirm_v2.json`。

四个可选模型为 ResNet56、VGG16-BN、ShuffleNetV2 和 RepVGG-A0。首次执行 `python scripts/prepare_extra_assets.py --download` 从固定上游版本获取缺少的资产，此后省略 `--download` 可离线校验。扩展权重和缓存不随 Git 提交。`check-package.py --assets` 专用于另行提供的原始压缩资产包，仓库解压版使用上述离线检查。

## 包里有什么

```text
transfer-budget-lab/
├── transfer_budget_lab/       # 攻击、资产校验、运行、统计和绘图
├── configs/crossover.json     # 本次完整实验配置
├── selections/               # 固定测试与开发图片编号
├── tests/                    # 软件约束与统计测试
├── examples/completed_run/   # 历史运行的预测和汇总示例
├── docs/                     # 实验操作与复现说明
├── licenses/                 # 保留的来源许可证
├── requirements.txt
└── requirements-torch-cu126.txt
```

新的实验写入 `experiments/`，分析输出建议写入 `reports/`。模型和数据由资产命令准备在 `cache/v1/`、`data/`。

## 1. 安装环境

Windows 用户建议在已启用 NVIDIA GPU 支持的 WSL2 Ubuntu 中操作。先把独立目录放到自己的 Linux 文件系统，例如 `~/projects/transfer-budget-lab`。组员使用自己的路径即可。

两个 ZIP 的顶层目录都叫 `transfer-budget-lab/`。把收到的两个文件放在同一个父目录，例如 `~/projects`，然后分别解压，让同名目录合并：

```bash
cd ~/projects
unzip transfer-budget-lab-code.zip
unzip transfer-budget-lab-assets.zip
cd transfer-budget-lab
```

不要先进入实验目录再解压资产包，否则可能多套一层 `transfer-budget-lab/`。没有资产包时只解压代码包，后续联网准备即可。

可使用 `bash scripts/setup-ubuntu.sh` 安装本节环境；脚本只准备 Python 依赖，不下载实验资产或启动攻击。下面是已有 Python 3.11 时的手动安装方式。

以下命令均在独立目录根执行：

```bash
cd ~/projects/transfer-budget-lab
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cu126 -r requirements-torch-cu126.txt
python -m pip install -r requirements.txt
python -m pip check
```

这里使用原实验已验证的 Python 3.11、PyTorch 2.10.0、torchvision 0.25.0 与 CUDA 12.6 wheel 组合。运行不需要单独安装完整 CUDA Toolkit；主机 NVIDIA 驱动须能支持该 wheel。依赖版本分别记录在两个 requirements 文件中，不复制别人的 `.venv`。

本包按目录直接运行，后续命令保持在实验根目录。若需要可编辑安装，使用 `python -m pip install -e . --no-deps`；不要把普通 wheel 的全局安装当成包含外部配置和数据的完整部署。

## 2. 准备模型与图片

**有离线资产包时**，将它与系统包解压到同一个父目录并合并同名实验目录。完成后应能看到：

```text
data/cifar-10-python.tar.gz
cache/v1/weights/
cache/v1/pytorch-cifar-models-<固定提交>/
cache/v1/cifar10.conf
```

然后执行：

```bash
python -m transfer_budget_lab.assets --offline
```

该命令检查数据、模型源码、权重和预处理配置的哈希；若本地只有已核验的官方 CIFAR-10 压缩包，会安全解压后再检查。它不联网。离线资产包包含数据与权重，Python 依赖仍按第 1 节安装。

**没有离线资产包时**，允许联网准备：

```bash
python -m transfer_budget_lab.assets
```

模型均为已训练好的公开权重，无需自行训练。下载后的文件仍会按固定完整哈希核验；数据获取失败不会被当成准备成功。

## 3. 先预览，再运行

```bash
python -m transfer_budget_lab.run --config configs/crossover.json --plan
```

默认配置包含：ResNet20 代理；MobileNetV2、VGG11-BN 两个目标；1,000 张固定 CIFAR-10 图片；G=20/24/28/32/36/40/80；MI 两种步长规则；BSR 双／四视图及 42/142/242 三个基础种子。

计划应为 **28 个方法配置、56 个生成任务、2,080,000 次 sample-view 梯度**。两个目标复用同一批对抗样本，不将生成任务翻倍。`--plan` 不生成攻击或运行模型推理。

确认后，由运行者主动启动完整实验：

```bash
python -m transfer_budget_lab.run --config configs/crossover.json --output experiments/my_run_01
```

输出目录必须是全新的名字。每次改变配置，使用新的运行目录。只有中断后继续**同一份配置、源码、资产和数据编号**时才使用：

```bash
python -m transfer_budget_lab.run --config configs/crossover.json --resume experiments/my_run_01
```

新独立包只恢复由这套独立源码创建的运行。以前工作区的运行记录继续保留作历史证据；源码与路径已经改变，不能用本包直接续跑其攻击缓存。

## 4. 生成中文结果与图

```bash
python -m transfer_budget_lab.analyze --run experiments/my_run_01 --output reports/my_run_01
```

输出包括中文 `report.md`、完整中文 CSV、已有方法的配对比较、统计敏感性结果及图表。分析只读取保存预测，不需要重新计算攻击。输出目录也应使用新名字。

先用附带的历史示例熟悉分析，不启动实验：

```bash
python -m transfer_budget_lab.analyze --run examples/completed_run --output reports/example_readout
```

若机器暂时没有合适的中文字体，先输出统计与中文 CSV：

```bash
python -m transfer_budget_lab.analyze --run examples/completed_run --output reports/example_tables --no-plots
```

也可单独绘图，使用系统已有的中文字体：

```bash
python -m transfer_budget_lab.plot --run experiments/my_run_01 --output reports/my_run_01_figures --comparisons reports/my_run_01/data/all_comparisons.csv
```

字体查找失败时，按命令提示用 `--font` 指定本机中文字体文件。分析产物无需依赖 Codex、Office 或原工作区。

## 5. 调参前先看两份说明

- [实验配置与结果阅读](docs/experiment-guide.md)：G、T、M、步长、随机种子及补点方式。
- [复现与分享约定](docs/reproducibility.md)：输出文件、恢复边界、示例范围和验证方法。
- [来源与许可证](NOTICE.md)：BSR、预训练模型、数据及原工作区来源。

本包的整理验证面向软件测试、计划预览和资产校验；是否启动新的完整 GPU 实验，由运行者决定。历史示例不构成新的独立确认实验。
