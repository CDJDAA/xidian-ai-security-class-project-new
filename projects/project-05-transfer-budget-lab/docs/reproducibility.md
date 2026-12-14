# 复现、恢复与分享约定

## 独立目录的边界

运行代码、配置、固定编号与资产入口均在本独立目录内。程序根据自身位置推导实验根目录，不需要原课程仓库、项目编号目录或其中的 Python 包。

分享包分为两部分：

| 部分 | 内容 | 使用方式 |
| --- | --- | --- |
| 轻量系统包 | 源码、配置、编号、测试、说明和历史预测示例 | 安装 Python 依赖后可预览计划、分析示例；完整实验还需资产 |
| 离线资产包 | 三模型权重、固定提交模型定义及许可证、预处理配置、官方 CIFAR-10 tar | 与系统包合并到同一实验根，再运行 `assets --offline` |

资产包不是整套 Python 离线环境。它不替代 requirements 中的依赖，也不替代 GPU 驱动。两份包不携带个人虚拟环境、API Key 或账号配置；本实验本身不使用模型服务。

两个 ZIP 都有 `transfer-budget-lab/` 顶层目录，应在同一个父目录解压并合并。资产包约 220 MB，实际校验总字节数记录在分享包清单中。不要在已经进入的实验根目录里再次解压而形成双层目录。

## 创建一次新运行

所有命令从独立根目录执行：

```bash
source .venv/bin/activate
python -m transfer_budget_lab.assets --offline
python -m transfer_budget_lab.run --config configs/crossover.json --plan
python -m transfer_budget_lab.run --config configs/crossover.json --output experiments/run_01
```

第一条资产检查核验模型源码、权重、归一化配置和数据。先看 `--plan`，确认预算、更新步数、视图和真实种子数，再由自己决定启动最后一条。

创建运行后，将以下内容作为同一批证据保留：

| 文件／目录 | 含义 |
| --- | --- |
| `config.frozen.json` | 本次实际配置快照 |
| `selection.json` | 本次图片编号及顺序、集合划分 |
| `provenance.json` | 环境、源文件与资产的签名及限制 |
| `source_snapshot/` | 生成本次结果所用执行源码 |
| `inputs.pt` | 实际输入图片、标签和编号缓存 |
| `cache/` | 每个生成任务的对抗样本、计数及完整性标记 |
| `summary.csv`、`per_seed.csv`、`predictions.csv`、`comparisons.csv` | 方法汇总、种子、逐图与配对记录 |
| `results.json` | 完整结构化指标、配置派生信息及实际梯度计数 |
| `completion.json` | 完成结果的文件哈希 |
| `progress.json`、`failure.json` | 运行进度或失败记录；失败记录不能替代完成结果 |

## 什么时候可以续跑

同一份配置和执行源码下，中断后可以：

```bash
python -m transfer_budget_lab.run --config configs/crossover.json --resume experiments/run_01
```

恢复会检查冻结配置、数据、源码、环境、模型资产与已完成缓存。缺少完整标记或哈希不同的缓存不会被当成可信结果。

修改预算、视图、种子、步长、batch、模型、图片编号或执行源码后，使用新的配置文件与输出目录。文档说明可以继续完善；不要编辑运行目录里的冻结证据来让一次旧运行看起来符合新方案。

本包重组了模块名及源码位置，所以不能直接续跑原工作区创建的运行。旧记录仍用于核对和后处理；从本包创建的新运行，才使用本包自己的续跑检查。

## 历史示例包含什么

`examples/completed_run/` 保存一次已完成研究运行的 CSV 和必要元数据，便于组员直接学习和验证分析工具。它不是完整的攻击缓存归档，不能用于恢复攻击生成。

示例使用固定 ResNet20 代理、MobileNetV2／VGG11-BN 目标、1,000 张图片、三种 BSR 种子、七个预算、双／四视图及两种 MI 步长。它共有 28 个方法配置和 56 个生成任务。

示例中遗留的历史来源路径只说明当时记录的位置，不是新系统的运行依赖。后处理根据传入的 `--run` 读取本地示例文件，不要求组员拥有旧目录。

```bash
python -m transfer_budget_lab.analyze --run examples/completed_run --output reports/example --no-plots
```

原始模型预测来自此前已完成的实验。重新计算汇总、配对区间或多重比较，不等于重新运行了分类器，也不等于新增真实攻击种子。

## 单独检查多重比较

先列出该集合实际记录中的比较家族：

```bash
python -m transfer_budget_lab.multiplicity --run examples/completed_run --subset full1000 --family bsr_vs_mi --plan
```

然后选择新的输出目录：

```bash
python -m transfer_budget_lab.multiplicity --run examples/completed_run --subset full1000 --family bsr_vs_mi --output reports/example_bsr_vs_mi
```

这里的 `all` 表示输入结果已经记录的全部比较，不自动创造尚不存在的方法对。需要补齐全部两两比较时，使用 `analyze`。家族大小随输入配置变化，不预设永远是 24、56 或 84；查看实际输出。

全1000与其中800存在重叠，分别运行统计不构成独立重复，也不自动控制合并家族的错误率。分析结果中的条件性和近似性声明应随图表一起保留。

## 软件验证与效果复验的区别

软件验证可执行资产完整性检查、`--plan`、CPU 单元测试、固定输入的统计复算及源码依赖检查。这些检查说明程序结构和计算约束符合预期，不代表完成新一轮 GPU 攻击效果复验。

打包过程不会替组员启动完整实验。需要新的效果结论时，由运行者主动运行 `run --output`，保留实际生成的完成证据；不要把示例结果或模拟测试写成自己机器的新结果。

建议分享轻量包和资产包时同时附上各自校验清单。若只传轻量包，组员可以联网运行 `assets` 准备相同固定版本的资产。
