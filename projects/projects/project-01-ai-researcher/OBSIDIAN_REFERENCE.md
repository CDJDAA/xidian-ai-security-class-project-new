# Obsidian Reference 证据包

本阶段只完成本地笔记筛选和证据包导出，不启动研究任务、不调用模型、不修改 AI-Researcher 原来的 Prepare Agent，也不会自动把笔记当作原始 PDF 重新验证。

## 运行

在项目目录使用已配置的虚拟环境：

```powershell
.\.venv\Scripts\python.exe export_obsidian_reference.py --dry-run
.\.venv\Scripts\python.exe export_obsidian_reference.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_obsidian_reference.py -v
```

配置在 `.env` 的 `OBSIDIAN_` 条目中。Vault 根目录是 `E:/oblidian/file/safetyAI`。只扫描 `Agent-IFC/10_Papers` 和 `Agent-IFC/20_Themes`，不扫描日志、下载区或模板。

## 纳入规则

同时满足以下条件才纳入：

- `type: paper` 或 `type: theme`。
- `status: reviewed` 或 `status: published`。
- `ai_researcher_ready: true`，必须是 YAML 布尔值，不能写成字符串 `"true"`。

标记是显式授权接入，不是自动判断论文质量。以后增加其他研究方向时，应使用单独来源目录或调整标记，避免混入同一个证据包。原工作流如果重新生成卡片覆盖了此标记，需要人工重新确认。

## 本次选择与调整

纳入 CaMeLs、ORBIT、Beyond Single-Model Injection、MADBench 四篇已审核论文卡，以及“多Agent协作的安全防护”主题综述。前四篇仅新增接入标记；主题的 `published` 根据已有总控运行 `agent_20261018_133916_42e54cc0` 恢复，并记录运行编号。

不纳入：Zero-Resource Hallucination Prevention（虽然 reviewed，但本次主题不匹配）；Where Rules End and Judges Begin 和课程知识图谱论文（reading）；课程知识图谱主题（非本次主题且无已发布状态）。没有修改这四份笔记。

主题综述目前只覆盖前三篇，尚未覆盖 MADBench。导出时保留此边界，将 MADBench 作为独立来源加入；没有伪造新的综合结论。

## 输出及使用边界

输出到 `Agent-IFC/30_Projects/AI-Researcher/References`：

- `multi-agent-security.reference.md`：来源清单、YAML 元数据、论文卡 02/03/07/10/11/12/13/16 节、主题正文、原文定位索引。
- `multi-agent-security.manifest.json`：同一批提取内容、纳入/排除原因、时间、来源路径、笔记散列和证据包散列。

同名包重新生成会更新这两个文件。短文件名避免把论文标题拼接进路径；严格 UTF-8 读写，临时文件与目标文件在同一目录，避免跨目录重命名下载文件的旧问题。单个文件采用原子替换，但两个文件之间不是事务；可用散列检查是否匹配。

论文卡中的 `source_hash` 原样保留，它与导出时的 `note_sha256` 不是一回事。前者通常标识原 PDF，后者用于识别笔记内容是否变化。定位索引只是从正文提取 `[Paper: ...]`，不是自动验证原文。研究想法仍然是假设，不是实验证据。

导出器负责生成经过筛选的本地证据包；AI-Researcher 的读取和使用方式见下方“证据驱动构思”。导出结果仍是论文卡的整理内容，不等于模型重新核验了 PDF。

## AI-Researcher 证据驱动构思

网页端新增 `Obsidian Evidence-Grounded Ideation` 模式。选择该模式后，每次运行都会从 `.env` 中的 Vault 路径、输出目录与 slug 自动读取对应的 `.reference.md`，并将可选的 Reference 文本作为补充证据。默认 slug 为 `multi-agent-security`，也可设置 `OBSIDIAN_REFERENCE_SLUG`；需要时可用 `OBSIDIAN_REFERENCE_FILE` 指定完整文件路径。

该模式直接调用已配置的模型，围绕已选 Obsidian 论文卡和主题综述生成有来源定位的证据综合、研究缺口、待验证假设与最小评估计划；它不进入 Prepare Agent 的 GitHub 五仓库选择，不启动 Docker，也不执行代码或实验。输出附证据包路径和 SHA-256，便于确认本次实际读取的版本。后续若要基于该方案开展代码复现，再把审定后的研究问题交给现有实验流程。

为避免把整个证据包塞进 Prompt，该模式根据本次研究问题对论文卡章节和主题综述分段做词项相关性筛选，默认最多纳入 4 个来源、每个来源最多 6,000 字符，总证据最多 16,000 字符。输出会列出实际采用的来源路径、散列和字符数。可在 `.env` 中用 `OBSIDIAN_MAX_EVIDENCE_CHARS` 调整证据上限，用 `OBSIDIAN_MAX_PROMPT_CHARS` 限制完整 Prompt（默认 36,000 字符）；超过上限会报错，不会静默截断。

这是轻量词项筛选，不是向量检索，也不能保证语义相关性或覆盖完整。研究问题要包含核心论文名、关键概念和拟研究的边界；若某条关键证据未进入输出来源清单，可缩小问题、补充精确术语，或提高证据上限后重试。来源引用定位仍需人工回看原文。

## 网页缓存策略

Gradio 运行时没有可回答终端菜单的通道。`.env` 中的 `AI_RESEARCHER_CACHE_MODE=no` 会让旧工具和 Agent 缓存失效并重新执行，避免前一个问题的参考仓库、论文或输出混入新任务。更改 Prompt 或 Reference 时应保持 `no`。

只有确认问题、Reference 和运行阶段都完全相同时，才可在重启网页服务前将该值改为 `yes`（完整采用缓存）或 `resume`（从 Agent 缓存继续）。缓存文件为空、菜单无法回答或配置值不适用于当前阶段时，程序会保守地选择 `no`，而非中断网页请求。
