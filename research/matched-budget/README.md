# 等梯度预算评测流程

本流程在项目仓库内运行，使用已完成的论文和项目 05 实验结果。已有流程提交的日期用于标记研究阶段。各次验证的实际起止时间和运行版本记录在输出目录的 `run.json` 中。

四个项目分别使用 Python 3.11 环境。项目 04 解析文献，03 构建可追溯问答，02 整理研究提案并核对统计，01 汇总证据并审阅中英文源稿。项目 05 提供冻结的实验结果。论文与模型输出保留在工作区之外。

## 输入、输出和使用顺序

| 项目与环境 | 输入 | 输出及用途 |
| --- | --- | --- |
| 04 · `ai-security-p04` | 论文的 `references.bib` 与公开 PDF 首页 | `literature.md/json` 记录 27 个题录键。按完整题名匹配到 1 篇 BSR 原文，保存第一页摘要和页码。 |
| 03 · `ai-security-p03` | 04 的索引与 `main_zh.tex` 评测协议 | `notes.md/json` 含 BSR、ASR、梯度预算、数据划分和配对区间五张双语卡片。按固定短语定位证据，保存原文和行号。 |
| 02 · `ai-security-p02` | 卡片、项目 05 的 `examples/completed_run`、论文表 7 | `proposal.md/json` 分列已有研究问题与模型候选，保留原始响应。`statistics.json` 分开保存图 1 的重算值与表 7 的报告值。 |
| 01 · `ai-security-p01` | 两版 TeX、图表、题录与前序输出 | `audit.md/json` 核对图 1、表 7、引文集合和图表路径。在线模式追加统计措辞建议。 |

论文和实验已经完成。候选提案用于讨论如何解释现有数据。模型回答不作为原论文选题或实验过程的历史证据。

## 在本机重跑

从工作区根目录执行。默认读取仓库同级的 `current/ourpapers` 和 `current/paperandppts`。流程和测试优先读取仓库内项目 05 的 `examples/completed_run`。该目录不存在时，改用仓库同级 `current/transfer-budget-lab/fulllab/transfer-budget-lab` 下的同名目录。输出目录已有内容时，会自动新建时间戳子目录。成功后 `run.json` 记录实际 UTC 起止时间、运行选项与 Git 版本。

```bash
python research/matched-budget/run.py
python research/matched-budget/run.py --online --compile
conda run -n ai-security-p04 python research/matched-budget/test_workflow.py -v
```

默认离线。可通过 `--paper`、`--pdf-dir`、`--lab`、`--output` 和 `--envs` 切换路径。实验目录参数指向包含 examples 的项目根目录。编译只在输出副本执行，使用本机 latexmk、pdfLaTeX、XeLaTeX 和 BibTeX。优先使用工作区同级的 `.venvs/matched-tex/bin/x86_64-linux`。

在线模式调用四次文本服务，输入限于公开摘要、卡片简述、研究问题与聚合数字。请单独保存生成结果，尤其是含论文摘录的 notes.json。配置脚本在对应环境中运行，例如 `conda run --no-capture-output -n ai-security-p03 python research/matched-budget/configure.py 3`。编号按 1 至 4 替换，在提示时输入密钥。已配置的环境无需重复执行。项目 03 使用本地模型目录，其他三个项目使用各自的 .env。

## 从空环境安装与启动

分别执行 `conda create -n ai-security-p01 python=3.11 pip`，将环境名依次替换为 p02、p03、p04 对应的完整名称。下列命令分别在对应项目目录运行。

| 项目 | 在对应 Conda 环境安装 | 独立入口 |
| --- | --- | --- |
| 01 | `python -m pip install -r requirements-web.txt -r requirements-review.txt` | `python web_ai_researcher.py`，可设置 GRADIO_SERVER_PORT |
| 02 | `python -m pip install -r requirements-ideation.txt` | `python -m ai_scientist.perform_ideation_temp_free --help` |
| 03 | `python -m pip install -e .`，在 web 目录执行 `npm ci --legacy-peer-deps` | 回项目目录执行 `deeptutor start --dev` |
| 04 | `python -m pip install -r requirements-literature.txt` | `python start.py --port 8080` |

## 本地验证记录

- 2026 年 12 月 17 日 13:49 至 13:50（UTC+8），在版本 `98cfbeb` 上完成四阶段在线运行及双语编译，使用 deepseek-flash。
- 同日 16:31（UTC+8），迁移至 01–04 分支后，在版本 `c855a8b` 上重新完成四阶段离线运行及双语编译，五项回归测试通过。
- 本地检查覆盖四个环境的依赖。01 和 04 的首页、03 的前端和后端文档接口均返回 HTTP 200。02 验证了选题命令行、JSON 提案与双请求，01 另验证了工具调用参数。验证范围不包括全自动实验代理、训练或所有可选插件。
- 图 1 使用 ResNet20 到 MobileNetV2 的 1,000 张探索集图像。仅 952 张目标模型干净预测正确的图像进入分母。先在图像内平均种子，再计算两组 ASR。BSR 减固定步长 MI 在 G=20 为 −2.94 pp，在 G=80 为 +6.55 pp。未舍入差值均与 comparisons.csv 一致。
- 表 7 Panel A 用的是确认集的 AdaBudget-BSR 减 DI-M1。跨预算交互为 +4.05 pp，95% 区间为 [+3.37, +4.74]。G=80 单点为 +0.16 pp，区间为 [−0.31, +0.63]，无法据此证明等效。数值直接读取表格，未重新计算确认集 Bootstrap。Exp 5、9、10 复用同一确认集。
- 两稿共享 27 个引用键、6 组图、7 张表，各生成 13 页 PDF。中文稿第 132 行有约 9.15 pt 的超宽提示，另有粗斜体字体替代。原稿保持不变。
- 五项离线测试覆盖已知结果、重复图像记录、逆序区间、方向颠倒与缺失图文件。测试使用默认论文目录和项目 05 的冻结示例。
- 本分支只读取已有实验结果，项目 05 的代码和数据保留在原实验分支。
