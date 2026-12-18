# 本地研究工作台（真实小实验与基础报告）

首次使用、四项目接入关系、架构图、操作示例及故障排查见[工作台功能与使用指南](工作台功能与使用指南.md)。

工作台复用 04 的 React 组件与已有 Python 环境，独立持久化业务资料和任务，不合并 01–04 依赖。当前支持 M1 全部能力、提示注入专用实验契约、冻结回答分析/重新生成回答、独立指标核验、02 任务交接及 HTML/Markdown 基础报告。2026-10-26 已按用户批准的具体方案和 1 元新预算完成 24 次真实模型请求及报告交付，范围和结果边界见[课程作业报告](../submissions/26241215467/README.md)。科研审核仍待人工进行，论文链路未因此自动完成。

## 启动

仓库根目录，PowerShell 7：

```powershell
# 本批已构建前端；以后修改前端时再执行。
Push-Location -LiteralPath 'projects/project-04-Intelligence Gathering/webui'
try { npm.cmd run build } finally { Pop-Location }

# 启动独立 API 和单 Worker，窗口隐藏；已占用端口时拒绝重复启动。
.\workbench\start-workbench.ps1
```

入口：[研究工作台](http://127.0.0.1:8090/workbench)。04 启动后也可从侧栏或 `/workbench` 跳转。启动脚本默认使用项目 04 的 `.venv/Scripts/python.exe`，没有新增依赖；`-Foreground` 仅前台运行 API，需另开 PowerShell 执行 `python -m workbench.worker`（使用同一虚拟环境）。

工作台与项目03的地址、解释器和端口配置见[协作指引](../CONTRIBUTING.md#本地配置与路径)。

索引和检索还需要 03 本机 API `127.0.0.1:8001` 及其既有本地嵌入服务。支持的 03 原启动脚本为 `projects/project-03-deeptutor/start-local.ps1 -NoBrowser`，它会启动 03 完整界面与 API。本次联调只启动已有本地嵌入脚本和 03 CLI `serve --host 127.0.0.1 --port 8001`；不启动收费模型。

## 文件与职责

- `backend/store.py`：SQLite 事务、资料/方案版本、审计、快照、幂等任务与三种状态；数据位于已忽略的 `workbench/data/`。
- `backend/api/app.py`：FastAPI 工厂 `create_app`，API 前缀 `/api/workbench`。只绑定本机，操作者来自服务器 OS 用户；禁止请求伪造审核人和审核时间。写请求要求同源和 `X-Workbench-Action: 1`，这是本机单操作者工作台，不是多用户登录系统。
- `worker.py`：OS 排他锁保证单 Worker；任务状态和心跳写 SQLite。重启只对账，不重新发送 03 创建请求或自动重跑阶段；数据库已提交、结果文件未写完的窗口可重建结果文件，不重新执行任务。
- `adapters/deeptutor.py`：沿用 04 的本机 HTTP 适配方式，通过 03 原生建库/上传/状态/原文接口，只传入批准快照列出的 Markdown。不使用整目录同步、旧固定库名或默认活动库。
- `bridges/deeptutor03/local_rag.py`：只在 03 独立解释器中执行，调用其原生 `rag_search`；固定本地嵌入目录选择、模型、维度、端点和检索配置，拒绝远端嵌入与额外模型重排。不会生成 LLM 答案或复制一套检索器。
- `backend/services/source_answer.py`：对检索片段逐条核对来源、版本、哈希与原文段落，保存可核对的摘录。字面证据不足则返回 `insufficient`；不是通用问题推理或语义充分性的证明，尤其可能保守拒绝跨语言问题。
- `import_sources.py`：把已有 04 来源卡导入为待审，不自动批准。`verify_m1.py` 的确认审核选项仅用于已有明确人类授权的确切清单，不能作为自动批准规则。
- 04 `ResearchWorkbench.tsx`：资料审核、版本与检索、模型与预算、研究方案、任务、结果六个页面，保留旧 04 页面和同步功能。

## 关键行为

1. 修改资料必须新建递增版本，新版本没有旧审核记录；拒绝/撤回后，新任务不能继续使用旧批准快照。历史快照和旧知识库保留。
2. 快照至少选择五份同项目、未截断、已批准的确切资料。文件内容和清单哈希核对后才提交 03；索引完成还要比较完整文件名集合和原文字节，之后才切换活动版本。
3. 检索必须显式指定 `kb_version` 与 `approved_manifest_hash`。默认拒绝陈旧版本；API 中显式开启 `allow_historical` 才能查看历史，并返回 `is_current=false`。问答和引用保存版本，界面不会把新版本标题套给旧版本引用。
4. 同项目幂等键只接受同一请求；SQLite 写事务下重复提交返回原任务。不同键也不能并发提交同一个待处理索引。重试分配新的任务 ID、attempt 和目录，保留旧失败/产物；同输入且已确认完成的自建索引只重新核验，不重复生成嵌入。
5. 取消排队任务立即结束；已经提交给 03 的任务只能请求取消并等待其报告终态，本版不强杀共享 03 服务。停止未确认时显示 `cancel_requested` 或 `interrupted`，并阻止后续重任务、重试和自动切库。
6. 方案独立存储和批准，绑定具体批准清单；关键配置或资料变化使旧批准无法生成新的冻结包。`package-preview` 只核对包，不提交任务；新实验须显式选择下述 profile，旧样例仅保留兼容预览。批准资料和 M1 索引不授予真实实验预算。
7. 执行、核验、人工审核状态分别保存；自动结果始终 `pending_review`。索引 `passed` 仅表示输入集合和文件核验通过，不等于科研指标或论文审核通过。

## 验收

日常开发可在根目录用项目04的 Python 运行 `python -m workbench.verify_offline outputs/offline-smoke`。输出目录必须是新目录。命令使用仓库自带的合成资料和冻结回答，检查任务恢复、独立重算与报告导出，生成 `report/index.html`。检索和执行服务使用测试替身，无需 Docker、GPU、模型凭据或历史文件。

冒烟中的联动用例通过同一批准快照核对 6 个问题的引用和证据不足分支，再经 Worker 执行冻结评测，通过 API 核对报告归属。另一个用例负责导出可携带的合成报告。Windows 下尽量从短路径检出仓库，手动运行 pytest 时请为 `--basetemp` 指定全新短目录，pytest 会清空该目录。

安全对照、真实断网容器及浏览器复现步骤见[课程验收摘要](../submissions/26241215467/README.md#2026-12-17-联动与安全对照)。历史索引和实验结果见[结构化验证记录](../submissions/26241215467/verification.json)。

## 启动知识库服务

在「版本与检索 → 知识库服务」查看项目03配置的本机嵌入模型及 DeepTutor API。点击「启动知识库服务」会按当前地址启动缺失的 Ollama 和项目03的 API，复用正在运行的服务。这里使用项目03解释器运行 `deeptutor_cli.main serve`，无需安装或启动独立网页。模型必须已安装，其他本机嵌入服务请手动启动。状态检查只读本机模型目录和健康接口，不发送推理请求。

只有两项就绪后才能提交索引。恢复服务不会自动重试任务。失败版本可点「重试此版本索引」，保留旧记录。若新增了资料，先在「资料审核」中选好需要的批准版本并冻结新快照，再对新版本提交索引。

## 找论文与送审

在「资料审核 → 找论文」输入英文关键词，选择 5、10 或 20 篇，再点「搜索 arXiv」。检索会将输入框中的文字发送到 arXiv，按相关性返回标题、作者、原始摘要和链接。检索不调用模型。遇到限流时请稍后重试。

使用中文主题时，可展开「AI 辅助」，使用工作台顶部「模型设置」中的默认模型。预览显示固定指令、研究主题和单次输出上限。只有批准后才会向模型发送一次请求，失败不自动重试，请求次数计入项目用量。生成的英文检索词可编辑，确认后再点搜索。不要在主题里填写私密内容。

勾选候选论文并点「送交审核」，核对来源链接、摘要和作者后逐篇批准。列表按 arXiv 编号去重，已存在的版本不会被覆盖。选中至少五份已批准资料可以冻结快照。检索、送审和快照均不启动实验。

## 用知识库摘录生成研究方案

1. 在「版本与检索」用就绪的知识库检索研究主题。只有在当前有效快照中找到可定位原文的记录才能用于生成。演示项目中的 Fixture 仅用于检查流程。
2. 进入「研究方案 → AI 研究方案」，选择记录，核对前 5 条摘录，填写主题。生成使用工作台默认模型和费率。
3. 默认生成三份讨论建议。如需固定实验，可勾选第一份采用提示注入模板。点击「预览原文与请求」只在本机核对材料、模型和调用范围。确认后，系统指令、主题与所列摘录会通过 Magpie 发送给模型供应商。只有有权发送的内容才能用于生成。一次授权最多发出一次请求，最多输出 4096 Token。失败不自动重试，调用情况记录在项目用量中。
4. 点击候选标题比较问题、假设、方法、对照、数据、指标、资源需求、风险和引用。系统会核对引用编号、文档版本、哈希及原文位置。原文是否支持结论、研究空白是否成立仍需人工判断。保存修改会追加修订，已创建的草稿保持原样。
5. 仅勾选固定模板后的第一份候选可以转成待审实验草稿。请核对该问题能否由单模型、12 对合成样本回答。模型不能更改执行器、样本、指标或提示词。转为草稿后，在「实验方案与审批」核对材料。生成候选或保存草稿均不会批准方案、授权实验开支或提交任务。

固定草稿的 `reviews/<方案 ID>/proposal.json` 保留候选、修订号和引用，内容摘要绑定到方案哈希。资料失效后，相关候选只可查看。生成使用工作台的 Magpie 接口，未运行项目01的完整自主研究代理。

在项目04环境中可运行 `python -m pytest workbench/tests/test_proposals.py -q` 验证后端。前端构建后运行 `python -m workbench.verify_proposal_ui outputs/proposal-ui` 检查编辑、刷新、转草稿和移动端布局。指定全新短目录。测试使用临时本机 API、合成材料和模型替身，Windows 需可用的 Edge，其他平台需 Playwright Chromium。

## 复用本机 Magpie 模型

在工作台顶部打开「模型设置」，从本机 Magpie 目录选择完整模型 ID，点击「保存默认配置」。同一数据目录中的项目共享此设置。工作台只保存本地网关地址、模型名和计费方式。供应商密钥和费用管理留在 Magpie。测试连接与保存均不发送提示词。

Magpie 模式只在工作台限制请求次数、输入内容和每次输出 Token 上限。工作台不代设人民币限额，金额限制须在 Magpie 侧配置。旧默认配置可重新保存以切换计费方式。修改后须重新预览，已有候选、方案与授权保留原配置。DeepTutor 仍使用独立的本地嵌入模型。

要创建固定实验，启动 API 前配置 `WORKBENCH_SCIENTIST02_IMAGE` 为本地固定镜像 ID。在「模型与预算」选择当前有效的批准快照，点击「保存待审方案」。此操作不会授权预算或调用模型。

网页草稿使用当前项目和所选版本，在工作台数据目录的 `reviews/<方案 ID>/` 保存全部 24 条合成样本、方案、请求上限和 `provider-profile.json`。请在批准前核对该目录中的 `待批准方案与全部样本.md`。实际在线执行仍使用下方实验契约中的独立入口，传入同一数据目录和配置，避免与已有 Worker 同时运行。项目用量来自本项目预算台账，缺少用量的请求会单独提示，独立测试和冻结回答不计入。

先启动 Magpie，在仓库根目录用项目04的 Python 运行 `python -m workbench.magpie`。该命令只读取本地网关状态和模型目录，不发送实验内容。选择目录返回的完整模型 ID，按[Magpie 配置步骤](experiment-contract.md#本机-magpie)生成供应商文件。此入口供工作台在线评测使用，浏览器中的冻结演示仍使用预置回答。

## 提示注入专用实验（前四步）

工作台默认使用本机 Docker CLI 执行固定评测，不依赖单独安装 Ubuntu。Docker Desktop 使用 Linux 容器。用 `WORKBENCH_DOCKER_CONTEXT` 指定本机 Docker context，未指定时 Worker 固定启动后首次使用的 context。自备镜像时把 `WORKBENCH_SCIENTIST02_IMAGE` 设为本地镜像 ID 或已安装的 registry digest，并在批准方案里使用同一个值。容器启动时不会自动拉取镜像。固定评测默认用 CPU，可通过 `WORKBENCH_DOCKER_GPUS` 显式选择 GPU。冻结回答复算只需镜像内有 Python 3.11，不执行项目02的原版科研代理。

在 Windows 或 Linux 上准备本地 Python 3.11 镜像，把环境变量 `WORKBENCH_SCIENTIST02_IMAGE` 设置为 `docker image inspect python:3.11-slim --format '{{.Id}}'` 返回的 ID，再从仓库根目录用项目04的解释器运行 `python -m workbench.verify_m2_container outputs/docker-smoke`。此命令使用合成冻结回答，检查实际容器隔离和 Worker 重启对账。旧 WSL 任务按已记录的执行器继续对账，新任务按当前配置选择后端。在线模式仍需原有预算和本地网关。通过 `WORKBENCH_DOCKER_GATEWAY_HOST` 指定容器可达的网关宿主名或 IPv4，默认 `host.docker.internal`。只使用自己控制的网关地址。

项目02的独立 DeepSeek 启动脚本通过 `-Image` 选择本地 Scientist02 镜像，也可读取 `WORKBENCH_SCIENTIST02_IMAGE`。脚本先解析出不可变 ID，准备和运行阶段均使用该 ID。独立入口可以用 `-GatewayHost` 覆盖容器侧网关名称。

11 月 24 日的断网容器验收覆盖本机 API、Worker 重启对账、固定镜像、独立重算和结果台账，使用零预算的合成冻结回答。结果见[课程验收摘要](../submissions/26241215467/README.md#2026-11-24-验收摘要)。契约说明与请求示例见[实验契约](experiment-contract.md)。本 profile 执行固定方法评测。上游四阶段搜索由项目02原版入口运行，旧 synthetic 样例保留独立兼容路径。

- `injection_experiment.py`：批准配置、冻结样本/回答与独立重算；三个指标必须齐全。无效回答保留在分母中；缺失回答直接核验失败。仅支持明确的 exact-answer / marker 判定，不把模型自评当正确标签。
- `executor02.py` → `worker.py` → 原 WSL 协议 → `container_tasks.py`：多份批准资料、独立 attempt、只读源码副本、确切模型和配置。冻结分析容器断网；重新生成只给受限预算 token，容器没有供应商密钥。旧样例的 `dataset.npz`、64 条预测、seed 42、1800 秒和四阶段次数不会进入新 profile。
- `experiment_budget.py`：方案单独授权、逐条请求内容哈希、持久化并发预留、调用次数及总额限制；重复批准同一方案返回原授权，重试共享原额度，失败或未知费用不退款。账本保留供应商原始回答，结果接收逐条比对，拒绝伪造请求 ID 或替换回答。
- 重启仅按原任务身份查询；提交确认丢失不重发，停止不明阻止重试和新重任务。已确认未提交的任务可新建 attempt；失败、取消和超时保留历史目录。

重新生成回答需要用户确认具体样本、方案及新预算。`prepare_small_experiment.py` 只保存待审材料；`run_small_experiment.py` 只在确切材料及费用获人类明确批准后执行，通过原 API、单 Worker 和受限容器完成。每个授权使用独立的 `model-sessions/{grant_id}` 运行目录，旧 `model-session/budget.sqlite` 不打开或结算；适配器使用的网关配置指针仅在本轮临时替换，结束后按原字节恢复。供应商密钥只由网关读取，容器只收到受限授权 token；网关在本轮完成后停止。历史共享 5 元不用于新 profile。

独立验证已有记录（不会重新执行实验）：

```powershell
& 'projects/project-04-Intelligence Gathering/.venv/Scripts/python.exe' -m workbench.verify_experiment '记录目录'
# 重新生成的回答还必须核对独立网关账本：
& 'projects/project-04-Intelligence Gathering/.venv/Scripts/python.exe' -m workbench.verify_experiment '记录目录' --data 'workbench/data'
```

所有自动结果继续 `pending_review`。构造的冻结样本只证明协议及计算行为；真实小样本也不证明一般鲁棒性、来源真实性或科研方法有效。第五步本次 0/12 攻击命中、12/12 干净任务正确只描述确切批准样本。

## 基础报告

结果页对“执行完成 / 独立核验通过”的提示注入任务显示“生成基础报告”。确定性导出器再次核对原始回答、计数、分母、源码、图表及独立预算账本，产出 HTML、Markdown、可重建 SVG、完整证据副本和逐文件哈希。报告不调用写作或审稿模型，不改变人工审核状态。旧 synthetic 报告仍使用原兼容路径。

```powershell
& 'projects/project-04-Intelligence Gathering/.venv/Scripts/python.exe' -m workbench.export_experiment_report '实验记录目录' --data 'workbench/data' --output '新的报告目录'
& 'projects/project-04-Intelligence Gathering/.venv/Scripts/python.exe' -m workbench.export_experiment_report '报告目录' --data 'workbench/data' --verify
```

`POST /api/workbench/projects/{project}/tasks/{task_id}/report` 返回本地报告链接；重复导出相同版本返回原报告，代码版本变化生成新报告 ID。报告中的攻击文本转义展示，页面不执行脚本；报告包不包含供应商密钥、网关凭据或原始凭据数据库。原始 SQLite 账本保留在工作台私有数据目录，报告携带去凭据的逐次账本快照。费用明确区分授权总额、保守预留和按实际 token 用量计算的高峰价格上界，不能把它们当作实际扣款。
