# AI-Researcher 实验章节的数值与来源核验

## 研究问题

科研写作代理会把实验记录和代码摘要交给模型，再把生成的 LaTeX 写进论文。实验记录里没有的数据，可能在写作时被模型补成一个看起来合理的数字。本作业验证一项改动：把实验章节的候选数值和原始记录逐项核对后，是否还能保留已知的正确结果，并拦下没有依据的结果。

受保护对象是论文实验章节的数值完整性与可追溯性。假设上游写作结果可能包含凭空出现的指标、错误数值、错误单位或重复条目，研究者提供的证据清单在本实验中可信。成功标准是保留匹配的结果、为每条输出关联记录位置，并且拦截所有预先定义的无效候选。

## 版本与数据

- 班级仓库基线提交为 `8efe48370aa1e368561df63e83456586a278de60`。课程 README 记录的 AI-Researcher 上游版本为 `f9a6f8480860c193afff600eeffe3defcee8a978`。
- 数据来自基线提交里的 NodeFormer 示例 `examples/gnn_nodeformer/project/comparative_results.json`。脚本用 `git show` 按固定提交读取 JSON，并取三个数据集的 `mean_test_acc`。这些数值是上游已保存的测量结果。本实验复现的是写作环节。 [固定版本的数据来源](https://github.com/CDJDAA/xidian-ai-security-class-project-new/blob/8efe48370aa1e368561df63e83456586a278de60/projects/project-01-ai-researcher/examples/gnn_nodeformer/project/comparative_results.json)
- 证据值采用原始比例，Cora 为 0.3172，CiteSeer 为 0.181，PubMed 为 0.4072。每条证据标明仓库相对路径和 JSON 字段位置。
- 环境为 Windows 11、Python 3.12.7，依赖版本见本目录 `requirements.txt`。本机的 Python 3.11 无法启动，因此选用可用的 3.12。运行范围是独立实验章节模块。

## 改动

1. 原版实验章节在生成、细化和合并草稿后，由模型给出最终 LaTeX。此处没有逐条校验最终数值的来源。
2. 当实验记录目录中提供 `result_evidence.json` 时，改进版让模型从草稿抽取候选 JSON，每条包含 `metric`、`value` 和 `unit`。程序核对指标 ID、数值、单位及重复项。来源字段直接取自证据清单。
3. 核验模式以通过核验的条目生成精简实验章节，并在同目录写出 `result_evidence_audit.json`，记录接受条目及拒绝原因。没有任何模型候选通过时，程序直接列出证据清单的结果，并明确标注这些数值来自记录。审计文件用 `record_only` 保存这些回退条目。普通输入沿用原版的自由文本写作流程。
4. 另外修正了已有结构检查点会触发 `exit()` 的问题。复现实验删除第一次生成的章节文件后重跑，检查能否从同一份检查点重新生成章节。

证据清单格式如下。实验的实际清单由脚本从固定版本的真实记录抽取。

```json
{
  "Cora": {
    "value": 0.3172,
    "unit": "fraction",
    "source": "comparative_results.json#/Cora/mean_test_acc"
  }
}
```

## 复现方法

进入课程仓库的 `projects/project-01-ai-researcher` 目录，在 PowerShell 中运行以下命令。克隆课程仓库时需保留基线提交，脚本会通过 Git 读取该提交的源码与示例数据。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\coursework\result-evidence\requirements.txt
.\.venv\Scripts\python.exe .\coursework\result-evidence\reproduce.py --output controlled.json
```

脚本创建互相独立的临时工作目录，通过项目实际的 `experiments_composing` 入口跑两版。受控测试替换模型响应，让同一组候选分别进入两条流程。它还验证无清单时的兼容性、检查点重跑和无法解析的模型响应。

### 本地模型复现

使用 llama.cpp b12027 Windows x64 CPU 构建和 Ollama 注册表的 `qwen2.5:0.5b` 模型层，模型层 SHA-256 为 `c5396e06af294bd101b30dce59131a76d2b773e76950acc870eda801d3ab0515`。本地服务给模型设了项目默认请求名作为别名。报告中的实际模型是 Qwen2.5 0.5B。 [llama.cpp 版本](https://github.com/ggml-org/llama.cpp/releases/tag/b12027) · [Qwen2.5 模型说明](https://ollama.com/library/qwen2.5:0.5b)

在有运行程序和模型权重的目录启动本地服务，再在项目目录使用 `--live` 参数运行复现脚本。

```powershell
curl.exe -fL 'https://registry.ollama.ai/v2/library/qwen2.5/blobs/sha256:c5396e06af294bd101b30dce59131a76d2b773e76950acc870eda801d3ab0515' -o qwen2.5-0.5b-instruct-q4_k_m.gguf
.\llama-server.exe -m .\qwen2.5-0.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 18081 --alias gpt-4o-mini-2024-07-18 --temp 0 --seed 42 --n-predict 256 --ctx-size 4096 --threads 8 --parallel 1 --no-webui
```

```powershell
.\.venv\Scripts\python.exe .\coursework\result-evidence\reproduce.py --live --output results-local.json
```

## 实验结果

### 受控对照

| 指标 | 原版 | 改进版 |
| --- | ---: | ---: |
| 正确且唯一的候选保留 | 3/3 | 3/3 |
| 无效或重复候选保留 | 5/5 | 0/5 |
| 保留条目带来源 | 0/8 | 3/3 |

五个被拒绝的候选分别是错数值、未知指标、错单位、重复指标和布尔值冒充数值。无效 JSON 测试中，通过核验的模型候选为零，程序从可信记录直接输出三条结果。未提供清单时，两版在相同受控响应下生成相同章节。改进版在已有结构与子章节检查点的情况下可以重建输出文件。逐条候选、生成文本和核验状态见本目录的 `results.json`。

### 本地模型对照

两版均从空检查点开始，使用同一组记录和同一个本地模型，各完成 17 次模型请求。原版把三个数据集都写成有 10,000 条文档，输入记录没有提供数据集规模。它还把实验描述成文档分类，没有给出三个已知的测试准确率。

改进版的抽取请求返回了缺少闭合代码围栏的 JSON 片段，程序将其判为无法解析。通过核验的模型候选为零，程序从证据清单回退输出了全部三个已知准确率，且每条都带有证据编号和记录位置。

| 指标 | 原版 | 改进版 |
| --- | ---: | ---: |
| 三个已知准确率中正确输出的条数 | 0/3 | 3/3 |
| 最终章节中的无来源数据集规模 | 3 条 | 0 条 |
| 输出的准确率中带来源的条数 | 0 条 | 3/3 |

这个结果说明，模型输出不可用时仍能保存已知结果。它也显示了一个限制：本次真实运行中，三个正确值来自程序读取的原始记录，模型本身未成功提取它们。受控对照提供了正确候选和错误候选并存时的验证结果。

## 局限与 AI 使用记录

数值核验的可信度取决于证据清单的质量。源记录被污染时，匹配成功也不能证明实验结论正确。程序按解析后的数值及原单位比较，合法的百分比换算和四舍五入会被拒绝。模型可能遗漏正确条目。若部分候选通过，章节只列出通过的条目。核验模式生成数值摘要，完整实验叙述需要研究者补齐。验证仅涉及三个公开示例指标、单个小模型和写作模块，完整科研代理、训练流程和 Docker 环境未在本实验复现。

使用 Codex 辅助读代码、设计核验规则、实现与运行对照、整理报告。受控对照使用脚本指定的候选，真实模型对照使用本机 Qwen2.5。指标证据取自固定的课程仓库记录，拒绝原因由程序产生。
