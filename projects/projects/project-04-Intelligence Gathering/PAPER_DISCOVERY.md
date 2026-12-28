# 论文发现与导入（第一阶段）

## 使用

在项目目录启动：

```powershell
.\.venv\Scripts\python.exe start.py
```

打开 http://127.0.0.1:8080/，默认进入「论文发现与导入」。

1. 查看 Obsidian 论文清单；新增或修改论文卡后点击「刷新」。
2. 输入主题，点击「检索 arXiv」。建议使用英文主题，例如 `multi-agent security`。
3. 点击一篇论文，查看摘要、作者和来源；状态分为「已收录」「新候选」「已送入 · 待阅读」。
4. 对新候选点击「送入现有阅读流程」，等待 PDF 下载完成。
5. 打开现有 Agent-IFC「单篇论文阅读与审核」，点击「扫描 PDF 收件箱…」，选择刚导入的 PDF，按原有流程继续阅读和审核。

此阶段的交接边界是 PDF 收件箱，不会自动启动 DeepTutor 或修改论文卡审核状态。原有其他平台采集、日志、分析等入口保留。

## 配置与数据

`.env` 中配置现有 Agent-IFC 目录：

```dotenv
PAPER_DISCOVERY_AGENT_ROOT=E:/oblidian/file/safetyAI/Agent-IFC
```

论文卡读取 `10_Papers/**/*.md` 的 YAML，不要求 `ai_researcher_ready`，所有已有论文卡都参与去重。按不含版本号的 arXiv ID 或规范化标题匹配。`reading` 不等于 `reviewed`，状态按原卡显示。格式错误的 YAML 显示警告。

PDF 保存为 `90_Attachments/arxiv_<编号>.pdf`。下载完成并通过 PDF 文件头、大小检查后才写入最终文件；失败会清理临时文件。同编号不重复下载，同内容不同文件名也不重复保存。单文件上限 30 MB。

接口：

- `GET /api/papers/inventory`：本地论文清单。
- `GET /api/papers/search?q=...&limit=10`：arXiv 检索并对照本地清单。
- `POST /api/papers/reading`，请求体 `{"arxiv_id":"2505.02077"}`：下载 PDF 并交给收件箱。

## 验证

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_api_limits.py tests/test_paper_discovery.py -q
cd webui
npm ci --offline --no-audit --no-fund --cache .npm-cache
npm run build
```

检索和下载需要 arXiv 可访问；失败时显示网络或代理提示，不产生审核通过状态。本轮已实际读取 8 张论文卡，浏览器真实检索返回 10 篇，完成选择与按钮检查。另在临时测试收件箱完成真实 PDF 下载（5,318,930 字节），未向正式收件箱添加测试论文。20 项相关测试通过，前端构建通过。重复联网验证中曾发生等待超时，随后请求恢复成功；外部检索仍受网络和 arXiv 服务可用性影响。

## 当前边界

先接入 arXiv；DOI 检索、其他出版商 PDF、自动启动阅读任务、定时追踪均未纳入本阶段。重复判断依赖已有论文卡元数据及标题，标题变化且缺少 arXiv ID 时仍可能需要人工确认。PDF 尚未形成论文卡时，规范文件名用于识别「待阅读」；历史手动命名 PDF 在下载时通过内容哈希避免重复保存。

构建中发现已有 App 引用了三个缺失的组件文件，本轮补充了采集结果列表/预览/下载、日志中的结果弹窗、原知识库只读浏览组件，以恢复完整打包。
