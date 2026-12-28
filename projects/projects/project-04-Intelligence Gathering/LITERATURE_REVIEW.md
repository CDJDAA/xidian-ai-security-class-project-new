# 文献写作审核入口

启动：在 Project-04 目录执行 `.\.venv\Scripts\python.exe start.py`，打开 http://127.0.0.1:8080/，进入「科研自动化」。

1. 在「文献写作审核」选择 AI-Researcher 报告，自动关联同目录 selected_evidence.md。
2. 已有审核会显示结果和「复用已有审核」，不调用模型。
3. 没有可复用结果时显示「开始审核」，点击后才调用模型；当前使用 qwen3.7-flash、3000 输出 token 预算和 direct 网络模式。
4. 排队及运行状态自动刷新；审核结果保存到 Obsidian 30_Projects/AI-Scientist-v2/Reviews。
5. 可直接打开报告或审核目录，逐项展开审核问题。

复用条件：报告及证据哈希、输入包哈希、模型、审核指令相同；审核状态 completed、无 unresolved_issues、问题引用可匹配当前报告。审阅意见仍需作者确认。

服务重启会将未完成的界面任务标为 interrupted，不自动重试。再次点击开始时先检查是否已有成功结果。任务与日志保存在 cache/literature_reviews。

配置沿用 PAPER_DISCOVERY_AGENT_ROOT。AI-Scientist-v2 位于相邻项目 project-02-ai-scientist-v2，审核解释器为 .venv-review/Scripts/python.exe。接口不接收任意输入文件路径。

接口前缀 /api/literature-reviews：GET /reports、GET /reports/{id}/result、POST /start、GET /tasks/{id}、POST /open/report 或 /open/review。

验证：`python -m pytest tests/test_review_bridge.py tests/test_paper_discovery.py -q`；webui 内 `npm run build`。本轮还完成了浏览器缓存复用检查；未实际发起新的付费模型审核。


## 流程总览

新增默认首页「流程总览」，每 30 秒从本地文件读取状态。GET /api/workflow/overview 不启动任务、不调用模型，也不修改 Obsidian 文件。

- PDF 是否已有论文卡按文件内容哈希匹配，重命名不产生新候选。
- 同时显示待审核论文、已审核但未启用导出的笔记、Reference 来源变化。
- Reference 与 manifest 必须哈希一致；按当前 reviewed/published 且 ai_researcher_ready:true 的来源对比新增、修改和移除。
- 综合报告检查保存的输出哈希，以及生成时的证据包哈希。旧审核保留可看，但不会表示旧报告覆盖了新论文。
- 点击「查看审核」传递选中的报告编号到科研自动化页面，不自动发起审核。
- 流程入口支持启动阅读窗口、导出 Reference 和打开 AI-Researcher；每项操作均需用户点击，模型任务仍在相应页面提交。

范围：当前围绕 multi-agent-security 证据包；发现其他主题包时提示单独检查。只读总览不等于内容审核通过。

验证命令：python -m pytest tests/test_workflow_overview.py tests/test_review_bridge.py tests/test_paper_discovery.py -q。本轮 36 项通过，另验证了两种浏览器宽度及指定报告跳转，无 POST 请求。


## 本地流程入口

启动或重启 04：在项目目录执行 `.\.venv\Scripts\python.exe start.py`，打开 http://127.0.0.1:8080/ 的「流程总览」。更新后的后端接口需重启服务才能生效。

1. 「启动阅读窗口」调用现有 Agent-IFC 单篇阅读 GUI。检测到已有可见阅读窗口时尝试将其前置，不新建窗口；窗口内自行点击扫描 PDF、阅读和审核。
2. 「更新 Reference」运行相邻 project-01-ai-researcher 下的 export_obsidian_reference.py。此操作写入现有证据包与 manifest，不调用模型。执行期间不能重复提交，完成后刷新总览；失败显示输出，重启中断不自动重试。
3. 「启动 AI-Researcher」检测 127.0.0.1:7039 的 Gradio 配置；已就绪则复用，尚未启动则运行现有 web_ai_researcher.py。「打开生成页面」进入新标签，选择 Obsidian Evidence-Grounded Ideation 后再提交任务。端口服务不匹配时显示错误，不终止已有进程。
4. AI-Scientist-v2 继续使用现有「进入审核／查看审核」页面，不需要单独启动实验界面。

服务状态每 3 秒检测一次，启动与导出日志保存在 cache/workflow_controls。页面初始加载不会提交任务。Agent-IFC 仍是独立桌面窗口，AI-Researcher 仍是独立生成页面，目前统一的是入口、状态和成果衔接。

Agent-IFC 启动路径默认沿用当前 Start-Agent-IFC.cmd；更换机器时可在 04 的 .env 中设置 WORKFLOW_AGENT_IFC_WORKSPACE 和 WORKFLOW_AGENT_IFC_PYTHON，分别指向包含 agent_ifc、agent-ifc.json 的目录及已装好依赖的 Python。01 的位置按 04 相邻目录确定。

新增接口：GET /api/workflow/services、POST /api/workflow/services/agent_ifc/start、POST /api/workflow/services/ai_researcher/start、POST /api/workflow/reference/export。仅支持固定入口，不接收任意命令、文件路径或模型任务。

验证：48 项测试通过，前端构建通过。浏览器实际验证服务探测及桌面、窄屏布局；按钮提交与导出反馈通过模拟响应验证，未启动新的模型任务，也未在本轮验证中重写 Obsidian 证据包。


桌面窗口修复：从 Codex 启动的后端可能处于隔离桌面。Agent-IFC 的检测现固定枚举 Default 桌面，启动通过 CreateProcessW 明确指定 WinSta0\Default。Python subprocess.STARTUPINFO 动态添加 lpDesktop 不会传递该字段，因此不用该方式启动 GUI。已实际确认正常用户桌面存在新窗口；不修改原有论文或调用模型。


## 2026-11-06 Prompt/Reference 本地预填

流程入口新增研究目标输入框及“生成预填页面”。显式 POST /api/workflow/handoff 只接受 prompt，要求 Reference current 并校验 Vault 路径、大小与 SHA256。交接保存于 01/cache/workflow_handoffs，十分钟有效，一次性消费。API 不返回 Reference 正文，不启动服务、不调用模型。点击生成后的链接，01 页面预填 Prompt、Reference、Obsidian Evidence-Grounded Ideation；需用户检查并主动点击 Run。失效链接提示回到 04 重新生成。

验证：04 相关测试 67 passed；01 消费及薄回调测试 19 passed；01 py_compile 通过。跨项目有效 manifest→交接创建→消费→拒绝重复消费测试通过。浏览器实际页面验收尚未完成，未执行真实模型任务。加载更改需在原启动终端停止并重启 01 与 04；不要终止未知 8080 服务。04 可运行 .\.venv\Scripts\python.exe start.py --port 8095；01 运行 .\.venv\Scripts\python.exe web_ai_researcher.py。


## 2026-11-06 质量闭环

流程状态已区分来源告警、主张覆盖不足、审核待修订、待作者确认与作者已确认。01为证据段落编号并保存claim_evidence.json；02审核须返回覆盖全部C编号的claim_checks和逐字证据，旧审核保留作历史参考。04新增独立修订版保存、修改说明和哈希绑定的作者确认入口，确认不能替代PDF核验。修订与作者确认不调用模型，审核仍由用户显式按钮触发。新版审核输出上限为6000 tokens，不自动重试。

已另存当前报告修订版ai_researcher_ideation_20261106_103446_524195_8add95b1，保留父版本和审核。新版9条主张，来源链接检查无告警，待逐主张审核；没有自动确认或调用模型。验证：01 60项、02 12项、04 70项测试通过，前端构建通过。浏览器点击与真实模型审核未执行。01和04需重启才能加载更改。
