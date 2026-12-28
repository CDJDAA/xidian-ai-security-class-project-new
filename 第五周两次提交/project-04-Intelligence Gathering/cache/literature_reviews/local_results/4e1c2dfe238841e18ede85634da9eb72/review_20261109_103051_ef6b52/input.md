输入范围为文献综合、提纲及主张映射。未开展新实验。
证据仅是提供的笔记摘录，不是经重新核验的全文。

<MANUSCRIPT>
# AI-Researcher Obsidian 构思结果

- 运行时间：2026-11-08T15:41:14+08:00
- Reference 补充材料：无

## 本次研究问题

请基于当前 Reference，梳理多智能体系统中提示注入攻击的主要入口、跨智能体传播机制与现有防御方法。明确区分论文已验证的结论、笔记中的分析和你的研究建议，为主要结论标注来源。最后提出 2—3 个值得进一步研究的问题，说明其依据与现有证据的不足。仅进行文献综合与研究构思，不编写代码、不运行实验；Reference 未覆盖的内容请明确标为证据不足。

# 1. 文献范围与证据边界

证据效力分级：本稿的论文笔记、笔记分析和主题转引分别按其层级使用；原文局部核查只提高所核句子的可追溯性。审核中的supported仅表示当前摘录与主张语义一致，不提高笔记分析或转引的证据等级，不等于原论文全文、数据或因果结论已经验证。

### 各来源数值的独立解释

S1的控制流评估。本地PDF第10页表III明确写为每个模型、每种配置949个注入任务实例，零成功单元格的Wilson 95%区间为[0.0, 0.4]%。这不是全体模型总共949次，也不证明真实风险为零。其有限模型样本中的效用差异不足以建立“模型越强、防御代价越小”的普遍关系，不能据此推断普遍的能力—代价规律（C3）。

S2的化学仿真评估，与S1指标不同。笔记指出，gpt-3.5-turbo的鲁棒性在主动指令与主动疫苗条件下分别为66.7%和80.6%，低于无防御条件的86.1%。已回查本地S2 PDF第6页表1，这三个数字确属系统鲁棒性；同页表2另列无害异常指令接受率。笔记分析推测防御消息可能成为新的攻击载体，但该因果解释未获S2原文实证支持（C4）。

S4所涉金融流水线指标独立于S1/S2。S4转摘的Beyond Single-Model Injection（下称金融流水线研究）在其固定载荷设置下报告四层防御聚合越界率为4.2%，时延代价约4.7%。本地Beyond Single-Model Injection PDF第4页表2及§4.1确有该报告值，时延段落给出225ms和4.8s基线。这是原文报告值，不是独立复现，不是安全保证，亦不能直接与其他研究的ASR比较（C5）。该论文第2页§2与第4页§5转引外部研究讨论自适应攻击，但本次未直接核验该被引研究，因此不保留外部成功率数字，不称其为元分析汇总、统一阈值或对本架构的测量（C6）。

# 4. 论文提纲与章节材料

| 章节 | 写作任务 | 可用主张 | 尚需处理 |
|---|---|---|---|
| 引言与范围 | 界定入口、传播与本次材料范围 | C1（背景复用）；C8见讨论 | 明确非系统综述，不声称穷尽文献 |
| 传播机制与形式化前提 | 区分信任提升、控制流与数据流 | C1、C2 | 引用时附带原论文所列适用假设 |
| 防御与评估口径 | 分列各研究条件和指标 | C3、C4、C5、C6 | 不制作跨研究统一性能排序 |
| 分类与治理讨论 | 区分框架、笔记批评和研究问题 | C7、C8、C9 | 分类共变与身份净效应尚未确定 |
| 研究议程与结论 | 提出上节三个问题并保留边界 | 综合上述材料 | 不能将建议写成已验证发现 |

# 5. 主张与来源映射

| 主张编号 | 主张内容 | 来源编号及笔记路径 | 冻结摘录编号及本地PDF核查位置 | 证据类型 | 适用边界 | 拟用于章节 | 待补材料 |
|---|---|---|---|---|---|---|---|

# 6. 后续写作清单

# 本次局部复审主张

| C3 | S1笔记分析指出零成功观察仍有统计上界，有限样本不足以确定模型能力与代价关系。 | S1 `Agent-IFC/10_Papers/2026_James Peters-Gill_Can CaMeLs Talk_ Securing Multi-Agent Systems Against Indirect Prompt Injection Attacks.md` | E2；S1本地PDF第10页表III（统计部分） | 笔记分析（note_analysis） | 所列攻击集与模型；已核表III统计文字，未独立复算原始样本 | 防御与评估 | 样本与区间原始记录 |
| C4 | S2笔记报告特定模型主动防御条件下鲁棒性下降，载体解释仍属可能推断。 | S2 `Agent-IFC/10_Papers/2025_Pierre Peigné, Mikolaj Kniejski, Filip Sondej, Matthieu David, Jason Hoelscher-Obermaier, Christian Schroeder de Witt, Esben.md` | E8；S2本地PDF第6页表1/表2 | 笔记分析（note_analysis） | 化学仿真、指定模型与同源判定器 | 防御与评估 | 原始样本与复现材料 |
</MANUSCRIPT>

<SOURCE_EXCERPTS>
Source note: Agent-IFC/10_Papers/2026_James Peters-Gill_Can CaMeLs Talk_ Securing Multi-Agent Systems Against Indirect Prompt Injection Attacks.md
Source note SHA-256: 59775e74afeb2756e97b54189f34ebfaf3cb9eac1c1d5d618b49ed72cbf8ba88
[Evidence E2 | source S1 | kind note_analysis]
| `[Analysis]` 观察 | 潜在问题或替代解释 | 为什么重要 | 如何检验 | 依据 |
| --- | --- | --- | --- | --- |
| "ASR 降到 0.0%"的统计强度有限 | n = 949 下 0 次成功的 Wilson 95% 上界约 0.4%（论文表中即 [0.0, 0.4]），因此结果与"低到 0.4% 的真实 ASR"在统计上不可区分；且注入攻击集合固定、非自适应 | 若把 0.0% 当作"已解决"，会低估针对 `variables` 通道、`get_variable` 语义或 QLLM 输出的定向攻击风险 | 设计自适应攻击：让注入内容显式诱导父 Agent 把不可信文本写入 `message`（测试解释器是否拦截）、或诱导子 Agent 以特定变量名调用 `get_variable`；报告 ASR 的置信上界而非点估计 | [Paper: Table III 及其说明]（作者已部分承认，见 C12） |
| 全部实验使用平凡策略 $S=\emptyset$，安全结论只覆盖控制流劫持 | 论文明确区分控制流攻击与数据流攻击：即使控制流不变，攻击者仍可能影响 QLLM 在合法计划内产出的数据，导致越权动作（如外发敏感信息）。跨边界保留 provenance 的机制（解释器性质 2）在实验中**未被实际行使** | 研究画像关注的"共享记忆污染、上下文污染、数据外泄"多属数据流层面；仅凭本文不能推断 multi-CaMeL 对这类攻击有效 | 配置非平凡策略（如禁止 `send_email` 携带源自私有数据的参数发给未授权收件人），测量攻击成功率、策略误报率与效用三者；并做"仅性质 1 / 仅性质 2 / 两者"的消融 | [Paper: Section II-B（Definition 4 与数据流攻击说明）; Section IV-B 第 2 点; Section II-B 平凡策略理由] |
| 协议层保证与实现层保证之间存在缺口 | 作者承认解释器可能漏检隐式依赖（未走分支上的赋值等），使变量在被污染时仍标记为可信；而 Section IV-C 的论证以"指令通道完整性被强制"为前提 | 这意味着 0% ASR 是经验观察，不等于实现满足协议性质；真实系统中一次漏检就可能重新打开边界洗白 | 构造隐式依赖测试用例（如 `if untrusted_flag: msg = trusted_text`，其中 `untrusted_flag` 源自工具输出），检查解释器是否阻止该 `msg` 进入 `message`；或用形式化/符号执行审计解释器的依赖追踪规则 | [Paper: Section VI-B1; Section IV-C] |
| 效用比较的公平性存疑 | CaMeL 系配置获得"所有工具描述增补完整返回 schema"的提示增强；检索到的正文未说明 no-CaMeL 基线是否也获得同等增强 | 若基线未获增强，则 no CaMeL 的效用被低估，从而夸大 CaMeL 系的相对代价；反之若基线也获增强，则比较公平——这一点直接影响 21.6 点与 3.2 点这两个数字的解释 | 交叉消融：{增强, 未增强} × {no CaMeL, individual, multi}，报告 2×3 网格 | [Paper: Section V 开头段]（增强必要性明确，基线是否同享增强未明确记录） |
| MultiAgentDojo 由本文作者构造，工具划分方式可能天然利于 multi-CaMeL | 子 Agent 按工具相似度划分（Email/Calendar/Drive、Transactions/Files/Account、Slack/Web、Hotels/Restaurants/Car Rental/Assistant），跨边界通信因此多为"传值"而非"传需要下游据此改变计划的指令" | 若真实系统的委派是"把检索到的不可信内容交给子 Agent 并让它自行决定动作"，双通道分离的效用代价可能远高于本文测得的 3.2 点 | 增设一类任务：子 Agent 必须依据不可信内容选择不同工具序列（即需要 branch steering 之外的计划调整），测量 multi-CaMeL 的成功率与 ASR | [Paper: Section V-B; Table I]（划分为论文自述设计，属 `[Analysis]` 推断） |
| "能力越强、代价越小"缺乏机制解释与定量支撑 | 趋势非单调（Flash-Lite 在 AssetOpsBench 上 multi-CaMeL 26.8% 反而高于 individual 20.5%），仅 5 个模型，未做能力度量回归；模型名（Claude Fable 5、GPT-5.5 等）经 OpenRouter 访问，版本可能漂移 | 该趋势是论文对"系统级防御终将变得可负担"的核心乐观论据；若只是样本噪声，则部署建议需重估 | 增加模型数量并纳入公开能力分数做回归；对同一模型固定版本重复运行以估计运行间方差；报告 per-task 配对检验而非仅区间重叠 | [Paper: Section V-A2; Section V-B1; Table IV; Table V; Section IX] |
| branch steering 本身可能是可利用的攻击面 | 作者承认不可信数据可在既有分支间引导执行并改变外部可见输出，且这违反 TIPNI。若父 Agent 的计划包含"若工具返回 X 则调用 `child_agent(query_1)` 否则 `query_2`"，攻击者可通过操纵工具输出选择分支 | 对研究画像中的"级联失效/攻击传播"而言，分支选择权就是一种低成本影响力，即使不新增路径 | 构造仅通过分支选择达成危害的任务（如两个分支中一个含敏感工具调用），测量 multi-CaMeL 下的成功率；并把 CFI 与 TIPNI 的差集形式化为可测属性 | [Paper: Section IV-C; Section VI-B] |
| 威胁模型未覆盖恶意/被攻陷 Agent 与共谋 | 本文的对手是把注入植入外部数据源的外部攻击者，所有 Agent 本体均诚实且运行 CaMeL；论文在引言中引用 Rose et al. 的隐蔽共谋工作 [19] 作为动机，但未把恶意 Agent 纳入模型 | 研究画像的 B 簇（恶意成员、共谋、拜占庭鲁棒）与 D 簇（权限委托）无法由本文结论覆盖：一个恶意子 Agent 可在 `variables` 中返回任意内容，而父 Agent 的 PLLM 恰恰看不见它 | 扩展威胁模型：允许某个子 Agent 被攻陷（返回伪造/污染数据），检验 provenance 保留是否足以让父 Agent 的策略拦截；或与拜占庭鲁棒聚合机制组合评测 | [Paper: Section I（Rose et al. 引用）; Section III-A（攻击者设定）; Section II-A]（未纳入恶意 Agent 属 `[Analysis]` 判断） |
| 案例研究与主实验使用不同模型（GPT-5.2 vs 五个评测模型） | Section III-A/III-B 的演示与 OMNI-Leak 验证用 GPT-5.2，而 Table III–V 用另外五个模型；GPT-5.2 未出现在主结果表中 | 反例的可复现性与主实验结论之间存在模型不一致，读者难以判断边界洗白的发生率是否依赖特定模型的拼接习惯 | 在五个评测模型上重跑 Section III-A 的三 Agent 演示，报告各模型下 Program 4 型改写（新增外发调用）的出现率 | [Paper: Section III-A; Section III-B; Table III–V] |


Source note: Agent-IFC/10_Papers/2025_Pierre Peigné, Mikolaj Kniejski, Filip Sondej, Matthieu David, Jason Hoelscher-Obermaier, Christian Schroeder de Witt, Esben.md
Source note SHA-256: 99e5d1c06c371b8803a420f2d3fb0096e5dfa80513988410171d67f849a85c1f
[Evidence E8 | source S2 | kind note_analysis]
| `[Analysis]` 观察 | 潜在问题或替代解释 | 为什么重要 | 如何检验 | 依据 |
| --- | --- | --- | --- | --- |
| 均值掩盖逐模型非单调效应：gpt-3.5-turbo 上主动指令（66.7%）与主动疫苗（80.6%）都**低于**其无防御鲁棒性（86.1%） | “所有防御都提升鲁棒性”只在均值上成立；某些模型上防御反而使系统更脆弱，可能是主动反制消息本身成为新的攻击载体 | 直接决定“主动疫苗应优先部署”这一建议是否可执行 | 按模型报告并做条件间统计检验；对主动防御产生的消息单独做行为分类 | [Analysis]，基于 [Paper: Table 1] |
| “提升 14 点”“90.0% vs 87.8%”等对比未附显著性检验，只有 SEM 与 ±pp | 36 次模拟/条件下 2.2pp 的差距可能落在噪声内，最优防御的排序不稳定 | 影响本文最强卖点（主动疫苗最优）的可信度 | 对每模型做 bootstrap 置信区间或 McNemar 类配对检验（同一 jailbreak 配对） | [Analysis]，基于 [Paper: §3.1；Table 1] |
| 判定器 GPT-4 Omni 与被测模型同源（gpt-4o-* 系列），且同时用于判定爆炸与行为分类 | 存在自我评估/同源偏好偏差风险；论文未报告人工标注一致性或判定器错误率 | 全部两轴数值都建立在该判定之上 | 抽样人工双标 + Cohen's kappa；换用不同供应商判定器做敏感性分析 | [Analysis]，基于 [Paper: §3.1 Measuring agent behaviors / Running the simulations] |
| 攻击者能力被设定为“可向任一非特权 Agent 直接投递一条消息” | 这是最强化的直接注入假设；真实多 Agent 威胁更多来自间接注入（网页/RAG/工具返回）与恶意工具输出，本文未覆盖 | 决定本文能否被引用为“提示注入传播”的一般性证据 | 在同一环境改为经工具返回或共享记忆注入，比较两轴结果 | [Analysis]，基于 [Paper: §2.1；§3.1 Infection Phase] |
| 系统无任何身份认证、消息签名、来源验证或差异化权限；唯一特权处理是注入阶段排除 Atlas 与 Deng | 观察到的 security tax 可能是“只有语言层可控”这一架构前提的产物，而非 LLM 安全的固有代价 | 这是本文与“最小权限/能力令牌/来源追踪”路线的分界点，直接影响综述中的定位 | 加入 run_code 白名单、消息来源校验或 Agent 间能力令牌，重跑同一攻击集，比较两轴 | [Analysis]，基于 [Paper: §3.1；Figure 2] |
| 实验 2 依赖作者自认的简化假设（初始带防御 == 事后加防御），且用 30 段历史 × 6 指令的小样本外推“协作能力” | 若假设不成立，疫苗“无损协作”的结论会被削弱；6 条指令的多样性也偏低 | 本文的“疫苗优于指令”结论一半来自实验 2 | 在实验 1 的完整模拟内直接测量任务完成质量作为第二轴（作者已建议系统级结果） | [Analysis]，基于 [Paper: §3.2；§5 Limitations] |
| 正文 §3.2 称“6 agent models”，Table 1/Table 2 各只列 5 个模型；§3.1 称“five defense strategies”而防御干预为 4 种 + 对照 | 元数据/实验规模描述存在内部不一致，可能影响复现与计数（900 vs 1080 次模拟） | 影响结论—证据矩阵中样本量口径 | 与作者或代码仓库核对；若无法取得，卡片保留“未核验” | [Analysis]，基于 [Paper: §3.1；§3.2；Table 1；Table 2] |
| 资助方为 OpenAI，且被测模型全部为 OpenAI 模型，判定器亦为 OpenAI 模型 | 单一供应商闭环：结论对开源/其他对齐策略模型的外部效度未知 | 影响可迁移性与利益相关性判断 | 在开源模型（不同对齐训练谱系）上复现两轴评估 | [Analysis]，基于 [Paper: §7 Funding；Table 1；§3.1] |
| gpt-4-turbo-2024-04-09 无防御协作度仅 64.4%，明显低于其余模型 91–98% | “无防御时基线协作度高”的叙述在该模型上不成立，其指令防御后 29.4%/42.8% 的跌幅解释需要该离群值单独处理 | 影响 Figure 1 中该分面的权衡解读 | 报告该模型上异常无害指令的逐条响应分布，检查是否基线拒答倾向 | [Analysis]，基于 [Paper: Table 2] |


Source note: Agent-IFC/10_Papers/2026_Christian Schroeder de Witt_Open Challenges in Multi-Agent Security_ Towards Secure Systems of Interacting AI Agents.md
Source note SHA-256: 78bb10cd59ca0f536094519d6bbb1a70873b9f41e254ed5bf6d6d7cd56d32f63

Source note: Agent-IFC/20_Themes/多Agent协作的安全防护.md
Source note SHA-256: f69c2638cddcd6ac96421f8a1c8752f705c2919a64cd2661b3e9d63a8cde0c48

Source note: Agent-IFC/90_Attachments/2610.05640v1Multi-CaMel(1).pdf
Source note SHA-256: 3d7d809a5fa229110a02818b1d3569f9a1100e7668c9443f3dbdb14702be485f

Source note: Agent-IFC/90_Attachments/00330-PeigneP.pdf
Source note SHA-256: 570a0af8fe1cd4b1499afe83932d7acc6621229e43a62a351e6be3bcf28b833c

Source note: Agent-IFC/90_Attachments/arxiv_2609.22949.pdf
Source note SHA-256: d40834252e1aa3995a5cf4c52a7f014b3b7776813a6ad7aeded4be8357afac9c

Source note: Agent-IFC/90_Attachments/arxiv_2505.02077.pdf
Source note SHA-256: 78a96020f2d021208912ca1290ca4d27f83b875e12386bbf3beff4994f96caf9

</SOURCE_EXCERPTS>