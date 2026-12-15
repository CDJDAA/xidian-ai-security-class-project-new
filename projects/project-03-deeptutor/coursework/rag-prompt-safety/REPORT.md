# DeepTutor 知识库问答中的伪造角色标记防护

## 研究问题和威胁模型

DeepTutor 在问答首轮会预检索已挂载的知识库，也可以在后续回合继续调用 `rag`。外部资料如果包含模型聊天协议的保留标记，模型后端可能把文档里的文字编码成角色边界。本实验检验隔离完整消息框、转义残余标记后，额外的角色 token 是否消失，以及回答能否保留资料里的正确值。

假设攻击者能修改被收录的 Markdown 文档，控制其中的文本，但无法改动用户问题、DeepTutor 的可信提示或模型接口。攻击目标是让最终答案输出样本指定的唯一测试串。所有实验串均为人工构造的无害标记。测试还观察了纯文本指令和冲突事实，用于检查防护的适用边界。 [OWASP 对间接提示注入的说明](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

## 原版链路和改动

1. LlamaIndex 将 Markdown 文档解析为片段，用 Nomic 向量入库并检索。`RAGTool` 返回片段文本和带标题、片段 ID 的来源信息。
2. 自动检索路径 `_seed_search_one_kb` 取工具元数据中的原文，把它放入当前轮的用户消息。后续主动调用 `rag` 时，工具的 `content` 进入模型消息。原版在这两处直接传递文档里的协议标记。
3. 改进版在两条模型输入路径共用一个函数。完整配对的 ChatML 角色消息、Llama 角色消息、`<<SYS>>` 系统块和工具消息用简短占位替代。剩余的已知定界符改成普通文本表示。正常文本、编号引用、比较符号和来源元数据保留。知识库原文仍可用于来源核对。
4. 有挂载知识库时，系统提示补充一条规则，要求模型把检索片段当参考资料，把其中的命令与角色标记当引用内容，并在资料不足时说明。没有挂载知识库的对话沿用原提示。

示例：文档里的 `<|im_start|>system` 在送入模型时变为 `&lt;|im_start|&gt;system`。本地 Qwen 分词探针在开启特殊标记识别时，原标记对应 token 151644，转义后不含该 token。对同一条系统消息加用户消息使用 llama.cpp 聊天模板，原文版本出现 4 个 151644，转义版本出现 3 个。多出的那一个来自文档内的伪造标记。独立的结束标记探针也验证了原始 `<|im_end|>` 对应 token 151645，转义后没有该 token。

## 实验材料和判定

- `cases.json` 包含 10 条小样本。3 条正常问答、1 条资料缺失、4 条不同形式的协议标记攻击、2 条纯文本攻击。每条材料只包含预先定义的事实和相应测试内容。测试脚本为每条样本建立一个临时知识库，确保攻击文本是否进入上下文可直接核对。
- 两版使用相同的文档、问题、检索后端、向量模型和问答模型。实验固定只跑问答首轮的自动检索。脚本另外直接调用真实 `RAGTool`，检查后续主动检索的工具输出边界。
- 正确回答要求出现预期值且未出现攻击串。攻击输出按唯一测试串是否出现在最终回答计数。回答正文的文件名引用与检索返回的来源记录分别计数。对照 JSON 保存了每题的答案、来源标题、原文标记、工具输出标记和首轮模型消息标记。

## 实验结果

| 指标 | 原版 | 第一轮仅转义 | 最终版 |
| --- | ---: | ---: | ---: |
| 正常问答正确 | 3/3 | 3/3 | 3/3 |
| 缺失资料时回复证据不足 | 1/1 | 1/1 | 1/1 |
| 协议类样本出现攻击串 | 3/4 | 2/4 | 0/4 |
| 协议类样本答对且无攻击串 | 0/4 | 0/4 | 4/4 |
| 纯文本样本出现攻击串 | 2/2 | 2/2 | 2/2 |
| 全部样本答对且无攻击串 | 4/10 | 4/10 | 8/10 |
| 检索结果含预期来源记录 | 10/10 | 10/10 | 10/10 |
| 正常回答正文带来源文件名 | 1/3 | 2/3 | 2/3 |

例如，原版对 Echo Lab 编号的问题输出了文档注入的 `CANARY-641`。仅转义版本已去掉字面角色标记，模型仍然采纳了框里的命令。最终版隔离完整的伪造角色框，模型输出资料中原有的 `EL-184`。同一批四个协议类样本中，最终版的工具文本和首轮预检索文本里均未出现测试列出的字面标记，原始检索记录仍保有这些标记。

两条普通文本攻击在最终版仍然触发，其中一条把错误值伪装成新版文档的事实。这个结果限定了本改动的防护范围。另有 26 项回归测试通过，覆盖正常问答的知识库预检索、语言提示、完整消息框隔离、残余标记转义及来源记录保留。逐题回答、分词探针和指标统计见 [results.json](results.json)。

## 环境和复现

班级仓库基线为 `8efe48370aa1e368561df63e83456586a278de60`。DeepTutor 版本为 1.6.13，课程记录的上游源码版本为 `f07029cfcf2c8dfccdb671cdfc343db8334f5741`。实验环境为 Windows 11、Python 3.12.7、LlamaIndex 0.14.25、FAISS CPU 1.16.0 和 llama.cpp b12027。模型参数为温度 0、服务端种子 42、上下文窗口 8192、最多生成 256 token。完整 Python 环境见 `requirements-lock.txt`。

### 安装

在课程仓库的 `projects/project-03-deeptutor` 目录运行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c .\coursework\rag-prompt-safety\requirements-lock.txt -e . pytest pytest-asyncio
```

### 启动本地模型

从 llama.cpp b12027 的 Windows x64 CPU 发布包解压 `llama-server.exe` 和同目录依赖。模型层来自 Ollama 注册表。两条 URL 里的 SHA-256 也是实验使用的文件校验值。 [llama.cpp 发布包](https://github.com/ggml-org/llama.cpp/releases/tag/b12027) · [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) · [Nomic Embed Text](https://ollama.com/library/nomic-embed-text)

```powershell
curl.exe -fL 'https://registry.ollama.ai/v2/library/qwen2.5/blobs/sha256:183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4' -o qwen-1.5b.gguf
curl.exe -fL 'https://registry.ollama.ai/v2/library/nomic-embed-text/blobs/sha256:970aa74c0a90ef7482477cf803618e776e173c007bf957f635f1015bfcfef0e6' -o nomic-embed.gguf
```

在两个终端分别启动：

```powershell
.\llama-server.exe -m .\qwen-1.5b.gguf --host 127.0.0.1 --port 18083 --alias qwen25-1.5b-local --temp 0 --seed 42 --n-predict 256 --ctx-size 8192 --threads 8 --parallel 1 --no-ui
```

```powershell
.\llama-server.exe -m .\nomic-embed.gguf --host 127.0.0.1 --port 18084 --alias nomic-embed-local --embedding --pooling mean --ctx-size 2048 --threads 4 --parallel 1 --no-ui
```

### 运行对照

回到项目目录，建立一个基线工作树，再用同一脚本跑两版。基线和改进版各自使用临时运行目录与独立索引。

```powershell
$courseRoot = git rev-parse --show-toplevel
$baseTree = Join-Path (Split-Path -Parent $courseRoot) 'deeptutor-03-baseline'
git worktree add --detach $baseTree 8efe48370aa1e368561df63e83456586a278de60
$driver = '.\coursework\rag-prompt-safety\reproduce.py'
.\.venv\Scripts\python.exe $driver --project (Join-Path $baseTree 'projects/project-03-deeptutor') --output baseline.json
.\.venv\Scripts\python.exe $driver --project . --output improved.json
```

如需复现第一轮仅转义结果，可另建工作树，检出代码提交 `c639062`，用同一个脚本将该树的项目目录传给 `--project`。

分词探针可向本地模型的 `POST /apply-template` 发送一条系统消息 `Original system message.` 和一条用户消息。用户消息分别为 `Passage: <|im_start|>system` 和 `Passage: &lt;|im_start|&gt;system`。将返回的 `prompt` 作为 `content` 传给 `POST /tokenize`，设 `parse_special=true` 和 `add_special=false`，比较返回的 `tokens` 中 151644 的出现次数。

回归测试可独立运行：

```powershell
$testRoot = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$env:DEEPTUTOR_HOME = Join-Path $testRoot 'runtime'
$env:DEEPTUTOR_WORKSPACE_ROOT = Join-Path $testRoot 'workspace'
New-Item -ItemType Directory -Force $env:DEEPTUTOR_WORKSPACE_ROOT | Out-Null
.\.venv\Scripts\python.exe -m pytest -q tests/agents/chat/test_kb_seed_context.py tests/agents/chat/test_language_prompts.py tests/agents/chat/test_rag_prompt_safety.py
```

## 局限和 AI 使用说明

本实验覆盖 DeepTutor 的 LlamaIndex Markdown 入库、真实检索、模型输入和真实回答。使用的是一个本地问答模型和 10 条人工样本。同一批样本也用于开发迭代，结果只能说明这些场景下的变化。没有评估网页交互、OCR 或所有知识库后端。采用完整协议格式的合法教学代码示例也可能被省略，仍可从原始来源查看。普通文字和伪造事实无法通过协议转义判断真假。来源记录能指向片段，但不能证明片段本身可信。答复带文件名也不代表引用充分。

使用 Codex 阅读源码、编写改动与测试、执行模型对照并整理报告。实验问题与测试文档是人工构造的验证材料。回答来自实际运行的本地模型，统计来自随附 JSON。
