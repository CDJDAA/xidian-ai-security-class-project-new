# Obsidian 证据综合模式

网页中选择 `Obsidian Evidence-Grounded Ideation` 后，程序读取已导出的 Obsidian Reference 证据包。此模式不运行 Docker、GitHub 检索或实验。`Reference / Additional Evidence` 可留空；证据包会自动载入。

## 输出

每次运行在 Vault 的 `Agent-IFC/30_Projects/AI-Researcher/Results/` 下新建独立目录：

- `report.md`：完整结果及自动格式检查提示。
- `paper_draft.md`：从标准 A 部分拆出的论文正文；模型未按约定标题输出时不会生成此文件。
- `claim_source_map.md`：从标准 B 部分拆出的主张—来源映射表。
- `manifest.json`：运行时间、模型名、证据包路径与 SHA-256、输出文件、规则告警和待人工审核状态。

自动检查会提示未知/疑似截断的 `[Paper: ...]` 定位、映射路径问题、缺少的章节和未声明是否开展实验。它只检查格式和结构，不验证主张语义、原论文真实性或证据是否充分。所有结果仍需人工核对。

## 后续交接

### 来源映射保存检查

新生成结果会按映射行声明的 S 编号，从选中来源注册表填入精确路径；
仅修改来源列，不判断该 S 编号是否选对，也不修改正文或参考文献。
原始回答保存为 model_answer_raw.md，路径替换记录保存在 manifest 的 path_corrections。
编号未知、表格列数不正确时不猜测修复，保留告警。

映射定位必须在所声明来源的本次摘录中原样出现。
来自其他来源的定位、模型重新组合的定位不自动改写，多来源行另需人工确认对应关系。
这项检查不证明定位支持主张，也不检查正文中的全部来源归属。

存在格式或来源告警时 status 为 needs_attention，execution_status 仍表示程序执行完成；
没有告警时 status 为 completed，author_status 始终待人工确认。
这两种状态都允许精确输入复用完整结果，但复用时必须显示待处理状态。
新校验版本进入输入签名，不会把旧版未采用此校验的结果直接当作新版结果复用。

先检查 `report.md` 的告警和 `claim_source_map.md`。确认正文可供审阅后，将该次运行目录中的 `paper_draft.md` 作为 AI-Scientist-v2 的审阅输入；审阅完成后再使用 AI-Researcher 的 `revise_obsidian.py` 处理审阅意见。此交接目前由用户手动触发，不会自动启动下游工具。

验证代码：

```powershell
Set-Location 'E:\xidian-ai-security-class-project-new-main\projects\project-01-ai-researcher'
.\.venv\Scripts\python.exe -m pytest tests -q
```

## 新增论文后的增量更新

1. 新论文卡通过审核后，确认 YAML 中 `status: reviewed`（或 `published`）与
   `ai_researcher_ready: true`。程序不会自动修改这些字段。
2. 更新证据包，无需启动 Docker 或模型服务：

```powershell
Set-Location 'E:\xidian-ai-security-class-project-new-main\projects\project-01-ai-researcher'
.\.venv\Scripts\python.exe export_obsidian_reference.py --dry-run
.\.venv\Scripts\python.exe export_obsidian_reference.py
```

预览与导出都会显示 added、modified、removed、unchanged。
removed 表示从接入集合移出，可能是删除、撤销 ready、变更状态、移动或解析失败，
不一定是文件删除；具体排除原因见 excluded。重命名按移出和新增处理。
没有符合条件的笔记时会报错，保留原证据包，不用旧包冒充最新空集合。
未变化时保持证据包及 manifest 原样，包括时间戳。
变化或首次升级旧格式时，在 References 下的 `multi-agent-security.versions/`
保存只增不改的完整版本（reference.md 和 manifest.json），再更新当前入口文件。
旧格式证据包会先归档再升级；当前包哈希不一致时拒绝覆盖。

3. 可先把本次网页 Prompt 保存到 UTF-8 文件，用只读命令判断是否可复用：

```powershell
.\.venv\Scripts\python.exe plan_obsidian_update.py --question-file 'C:\路径\本次Prompt.txt'
```

若网页额外填写了 Reference，需增加 `--reference-file 'C:\路径\补充Reference.txt'`。
自动载入的 Obsidian 证据包不需要在此参数中重复提供。
命令不调用模型，不写入 Vault；显示选中的来源、未选中的来源及 next_action。
当前选择器仍有最多 4 个来源和字符预算限制，新增论文不保证自动入选。
可在 Prompt 中明确论文名或主题，再检查 selected_sources。

4. 网页选择 `Obsidian Evidence-Grounded Ideation`，提交相同的 Prompt 和补充 Reference。
默认启用精确输入复用：实际提示、系统指令、模型及服务地址配置签名一致，
并且已保存输出哈希均匹配时，返回原结果路径，不再调用模型。
新的运行会保存 selected_evidence.md、来源清单、输入签名及输出哈希。
任何不一致、输出缺失或被修改时，另建结果目录生成新版本。
旧运行缺少签名和输出哈希时不自动复用，也不补写历史记录。
相同输入不意味着事实正确或已经审核通过，人工状态仍待确认。

这是保守的整份任务复用，不会自动重写受影响章节。
证据包中未选中的笔记变化也会改变包签名，从而使当前任务重新生成。
需要主动重新生成相同输入时，在 .env 设置 `OBSIDIAN_REUSE_RESULTS=false` 后重启网页服务。
单独模型服务在同名模型下升级无法通过本地签名识别，也应主动禁用复用。
本轮不自动触发下游审阅或修改已有文稿；新增结果仍按后续交接步骤处理。


## 审阅回传、修订与归档

`revise_obsidian.py --review-dir "审阅目录" --execute --direct` 调用一次模型，
将局部修订、修改记录、正文、来源映射和本次证据保存到独立的 Revisions 目录。
原稿与原始审阅不会覆盖。准备模式不加 `--execute`；恢复保存的原始响应使用
`--resume-dir "修订目录"`，不再调用模型。

默认要求审阅状态为 completed。对于 needs_attention 的部分审阅，必须显式增加
`--allow-partial-review`：仅将已经定位的意见纳入修订，未定位意见原样保存到
unresolved_review_issues.json，不能据此编辑正文。模型如额外返回未定位编号的
not_adopted 决定，且没有关联任何编辑，程序仅将其归档到 manifest 的
ignored_unlocated_decisions；其他未知编号或涉及这些编号的编辑仍拒绝。

执行完成使用 execution_status: completed，归档使用 workflow_status: revision_archived；
content_status 始终是 pending_author_review。保留未定位意见时 status 为 needs_attention。
这表示文件交接已完成，不代表学术审核通过。下一轮应人工核对待处理事项。

相同模型、系统指令、输入提示、原稿及审阅文件哈希不变，且所有已记录输出哈希匹配时，
重复执行自动返回同一修订目录，不产生模型调用。输入或输出有变化时不复用。
同名模型背后的服务变更不在本地检查范围内。审阅本身仍由 review_obsidian.py 单独启动，
当前入口不是无人值守的无限迭代系统。

归档入口 workflow_summary.md 链接各文件，manifest.json 保存输入与输出哈希。
修订不会自行恢复未定位意见，也不执行实验。
