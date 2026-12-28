# 根据 AI-Scientist-v2 审阅意见修订 Obsidian 写作材料

独立命令入口 `revise_obsidian.py` 读取已完成的审阅目录。
自动查找审阅时的原稿路径、结构化意见与输入快照，不需要手动填写 Prompt / Reference。
使用 AI-Researcher 项目的 `.env` 模型设置，直接调用模型，不启动 Docker、检索或实验。
当前是命令行入口，没有新增网页按钮。

## 本次运行

以下是 Windows PowerShell 命令。先进入项目并指定这次已完成的审阅目录。

```powershell
Set-Location 'E:\xidian-ai-security-class-project-new-main\projects\project-01-ai-researcher'
$reviewDir = 'E:\oblidian\file\safetyAI\Agent-IFC\30_Projects\AI-Scientist-v2\Reviews\review_20261024_141237_be9a20'
$outputDir = 'E:\oblidian\file\safetyAI\Agent-IFC\30_Projects\AI-Researcher\Revisions'
```

预检查，不调用模型。此命令会创建独立的 prepared 目录，仅保存输入与元数据。

```powershell
.\.venv\Scripts\python.exe revise_obsidian.py --review-dir $reviewDir --output-dir $outputDir
```

实际修订，会调用模型并产生费用。创建另一独立目录，原稿与审阅结果不覆盖。

```powershell
.\.venv\Scripts\python.exe revise_obsidian.py --review-dir $reviewDir --output-dir $outputDir --execute --direct
```

`--direct` 仅对当前进程忽略环境代理。模型服务需要代理时去掉这个参数。
模型默认读取 `COMPLETION_MODEL`，API 地址读取 `API_BASE_URL`，备选为 `OPENAI_BASE_URL`。
可通过 `--model '供应商/模型名'` 覆盖，名称须与本地 LiteLLM 配置及服务支持保持一致。
省略 `--output-dir` 时根据 `.env` 的 `OBSIDIAN_VAULT_PATH` 保存到同一相对 Revisions 目录。

## 结果和状态

每个运行目录包含输入快照 `input.md`、系统指令 `instructions.txt` 和 `manifest.json`。
模型返回后保留 `model_response.txt`。验证成功才输出以下文件。

- `revised.md` 是完整修订稿，其余正文保持原稿文本。
- `revision_log.md` 按审阅编号记录处理状态、原位置、理由、剩余事项和逐项修改前后文本。
- `revision.json` 是结构化修改记录，供后续步骤读取。
- `manifest.json` 的 `status: completed` 表示程序执行完成。
  `author_status: pending_author_review` 表示仍需作者确认。
  `pending_issue_ids` 列出仍待原文核验的问题。

决策状态包括 `revised`、`pending_verification` 和 `not_adopted`。
程序完成不代表所有问题均已解决，更不代表论文审阅通过。
缺乏原文的区间、归因、术语等应明确保留待核验，不猜测、不自动补数值。

## 失败后恢复

请求单次超时 180 秒，自动重试关闭。没有模型响应时，可重新执行修订命令。
若 `model_response.txt` 已保存，但解析或修改校验失败，保留失败目录。
修正实际问题后可运行以下命令复用响应，不再请求模型。

```powershell
$failedRun = '替换为终端显示的失败运行目录绝对路径'
.\.venv\Scripts\python.exe revise_obsidian.py --review-dir $reviewDir --resume-dir $failedRun
```

恢复要求输入仍与原运行一致，禁止覆盖已完成目录。
若模型输出本身缺失、截断、引文不存在或提出不允许的更改，恢复仍会明确失败。
不要靠移除校验来声称修订通过。

## 验证与局限

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_obsidian_revision.py -v
```

版本校验会阻止用旧审阅修改已变化的原稿；修改须逐字匹配唯一原文且不能重叠。
每条审阅意见必须有处理记录。会拦截新来源、新定位、新编号、新数字和表格列数变化。
这些检查只是结构性约束，不证明来源支持新措辞或模型处理合理。
最终需检查 `revision_log.md`，尤其是仍待核验和未采纳的意见。
确认后可以继续起草正文；本入口不会自动重新审阅或启动实验。
