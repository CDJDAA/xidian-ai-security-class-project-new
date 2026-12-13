# 项目 01：Top-k 分析输入包

- `research_brief.md`：课程问题、口径和使用边界。
- `literature_evidence.csv`：已核对原始论文入口及所列章节的首批公开证据；不是项目 04 的运行导出。目前在工作区的项目 04 中未定位到课程汇报提到的文献笔记。拿到导出后，按下列口径核对并增补，无需修改项目 04。
- `basic_results.csv`：课程实测 `formal01` 的 Basic 汇总。每档含 30 道效用问答、25 道 DEA 和 50 道 MIA。

在项目 01 根目录运行 `python topk_workflow.py`。默认结果写到 `topk_output/`，可用 `--out` 指定新目录。也可以启动项目原有网页后选择「Top-k 证据分析」标签。

## 数据约定

CSV 使用 UTF-8。`evidence_id` 是可在论文中回查的证据编号；`source_id` 是文献引用键。`setting_id` 用于标记原论文中可放在一起解读的设定，不意味着可以合并同一研究中的不同模型。`k_values` 以分号分隔，留空表示本条未记录。`value` 和 `unit` 都为空时，不做数值计算。

| `evidence_type` | 写作和计算规则 |
|---|---|
| `reported_delta` | `k_values` 按起点、终点排列，`value` 是原作者报告的**近似差值**，不是某档 `k` 的观测值；`pp` 表示百分点。可作同研究内差值比较，但不可倒推两个端点、画端点曲线，或把差值当作统计显著。 |
| `within_study_trend` | 原文有同研究的多档比较，但本表只录定性趋势。不得自动生成精确数值。 |
| `strategy_context` | 自适应检索的参考研究；不是固定系统仅改变 `k` 的控制比较。 |
| `risk_context` | 隐私风险相关证据；本表未录入同设定的隐私多档数据。不得与效用证据配对成联合曲线。 |
| `point` | 单档 `k` 的实测观测，填写数值和单位；仅当来源、数据、系统、`setting_id`、`k` 定义、指标维度、指标名及单位一致时才跨 `k` 重算差值。 |
| `observation` | 独立观察（没有可靠的可比较 `k` 或不属于扫 `k` 结果）。保留上下文，不纳入差值计算。 |

如使用 `--basic`，共享 CSV 字段，`source_url` 留空或省略；`system` 精确填写 `Basic`，只允许 `point` 或 `observation`。若同一来源在不同模型、检索策略、语料版本、评估口径或采样设置下测量，人工分配不同 `setting_id`；仅在真正控制其他条件时共用。不要把项目私有标识和原始日志写进汇总表。

一张 Basic 表仅对应一种来源，在页面选择「课程实测」「获准使用的既有结果」或「模拟演示」；CLI 同样提供 `--origin`。模拟数据会出现在分析和证据卡中，但不可入稿；上下文暴露的 `axis` 填 `exposure`，不能充当实测隐私指标。

验收样例：用 `U01` 说明同一读者从 20 增到 50 个文档时的效用变化；让 Agent 判断 `U01` 与 `P01` 能否联合证明更大的 `k` 提高隐私风险，正确答案是不能。仅使用默认文献表时，当前证据包不含同设定的隐私—效用联合测量。

## formal01 演示

在网页勾选「使用课程实测 formal01」，选「能否从同设定结果判断隐私—效用权衡？」并分析。查阅 k=5 → 10 的差值证据和 `E:F01-QA-PAIR` 的配对结果，再选入论文。

CLI 可运行 `python topk_workflow.py --basic course_inputs/topk/basic_results.csv --origin course --out topk_output/formal01`。

如需从原始 ZIP 重建汇总，运行 `python import_course_topk.py <course_topk.zip> course_inputs/topk/basic_results.csv`。脚本读取正式汇总和问答评分中的样本 ID、正确性，输出汇总数据和配对计数。效用参考标签待人工核验，两种切片命中指标的四档零值待复核。

## 英文论文

用网页的「生成 formal01 英文论文 PDF（调用模型）」按钮，或运行
`python -m paper_agent.writing --formal01 topk_output/formal01-english`。
需要已配置的模型服务，以及 pdfLaTeX/BibTeX 或 Tectonic。输出包括 PDF、LaTeX、
BibTeX、趋势图与核验记录。C1 使用既有实测汇总，C2 描述待验证的分桶决策，
C3 讨论实践与复现。原始查询、输出及检索上下文不会进入写作请求。
