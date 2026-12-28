# 人工智能安全课程项目 01 学习与开发成果

**姓名：李丹琪｜学号：26241215220｜提交分支：`26241215220-LDQ-project01`**
本分支汇总 AI-Researcher（项目 01）的部署排查、文献阅读、Obsidian 研究资料接入、证据约束生成与审阅后修订相关工作，包含第 2—8 周报告、部署问题专题材料和第五周代码文件。

工作从解决部署与运行问题开始，逐步转向基于已有文献证据的研究辅助：筛选可用笔记、控制模型输入、接入本地 PDF、核对单条主张，再为综述起草和审阅后修订提供可追溯记录。各阶段的实现与验证范围以对应报告为准，报告中描述的功能与本分支已收录的代码并不完全一致，详见文末“验证与材料范围”。

## 教师快速查阅

1. **看整体进展**：先浏览“目录与阶段总览”，了解每周主要工作。
2. **看部署与可靠性改进**：查看部署专题、第二周排查报告和第四周报告。
3. **看核心研究辅助流程**：查看第三周的 Obsidian 接入、第六周的原文证据与主张复核、第七周的起草准入，以及第八周的审阅后修订。
4. **看代码交付**：查看“第五周提交-项目文件优化”中的模块、说明与测试；四个课程基础项目保留在 `projects/` 中。

## 目录与阶段总览

| 阶段 | 材料目录 | 主要工作与产出 |
| --- | --- | --- |
| 部署专题 | [Project01部署问题解决](Project01%E9%83%A8%E7%BD%B2%E9%97%AE%E9%A2%98%E8%A7%A3%E5%86%B3/) | 整理 Windows 部署、工具导入、Docker 就绪与引擎连接问题；记录 Prepare 空缓存复现、结果校验和终端文件 URI 兼容改进。 |
| 第二周 | [第二周提交](%E7%AC%AC%E4%BA%8C%E5%91%A8%E6%8F%90%E4%BA%A4/) | 阅读多智能体“安全税”论文；整理端口占用、代理连接失败和 GitHub 认证失败的排查材料。 |
| 第三周 | [第三周提交](%E7%AC%AC%E4%B8%89%E5%91%A8%E6%8F%90%E4%BA%A4/) | 说明 Obsidian 专用构思模式、按审核状态筛选笔记、Reference/Manifest 导出，以及输入预算和证据边界优化。 |
| 第四周 | [第四周提交](%E7%AC%AC%E5%9B%9B%E5%91%A8%E6%8F%90%E4%BA%A4/) | 整理输入控制、Prepare 结果校验、Prepare-only、日志兼容、代理处理和生成结果归档等改进。 |
| 第五周 | [第五周提交-项目文件优化](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/) | 提交原文证据、主张核对、结构化生成和预填交接相关模块，附配套测试与说明。 |
| 第六周 | [第六周提交](%E7%AC%AC%E5%85%AD%E5%91%A8%E6%8F%90%E4%BA%A4/) | 说明本地 PDF 原文取证、主张生成与独立调用复核，以及最多三轮修复流程。 |
| 第七周 | [第七周提交](%E7%AC%AC%E4%B8%83%E5%91%A8%E6%8F%90%E4%BA%A4/) | 说明综述起草准入、章节输入导出、版本化主张清单与受约束章节生成。 |
| 第八周 | [第八周提交](%E7%AC%AC%E5%85%AB%E5%91%A8%E6%8F%90%E4%BA%A4/) | 说明读取审阅意见后受约束修订、另存修订稿与逐条记录处理结果。 |
| 课程基础项目 | [projects](projects/) | 保留 AI-Researcher、AI-Scientist-v2、DeepTutor 和 Intelligence Gathering 四个项目源码与使用说明。 |

## 部署专题与每周工作

### 部署专题：问题复现与故障定位

- [AI_Researcher部署问题与解决方案汇报](Project01%E9%83%A8%E7%BD%B2%E9%97%AE%E9%A2%98%E8%A7%A3%E5%86%B3/AI_Researcher%E9%83%A8%E7%BD%B2%E9%97%AE%E9%A2%98%E4%B8%8E%E8%A7%A3%E5%86%B3%E6%96%B9%E6%A1%88%E6%B1%87%E6%8A%A5.docx)：区分 Python 工具函数导入、容器内部服务就绪检查与 Docker Desktop Linux 引擎连接三类故障，整理报错、处理步骤及验收条件。报告记录 Obsidian 文献处理链路已运行，但未将其等同于完整自动研究链路验收。
- [空缓存问题_](Project01%E9%83%A8%E7%BD%B2%E9%97%AE%E9%A2%98%E8%A7%A3%E5%86%B3/%E7%A9%BA%E7%BC%93%E5%AD%98%E9%97%AE%E9%A2%98_.docx)：记录 Prepare Agent 空缓存被误复用导致 `reference_papers` 缺失的问题，以及缓存判定、统一结果解析、Prepare-only 和 Windows 文件 URI 转换改进。报告中的 5 个离线样例用于检查缓存与解析行为，不代表 5 次真实模型实验。
### 第三周：接入 Obsidian 研究成果

- [AI-Researcher新增功能说明_Obsidian研究成果接入](%E7%AC%AC%E4%B8%89%E5%91%A8%E6%8F%90%E4%BA%A4/AI-Researcher%E6%96%B0%E5%A2%9E%E5%8A%9F%E8%83%BD%E8%AF%B4%E6%98%8E_Obsidian%E7%A0%94%E7%A9%B6%E6%88%90%E6%9E%9C%E6%8E%A5%E5%85%A5.docx)：说明 Obsidian Evidence-Grounded Ideation 专用模式，按 `paper/theme`、`reviewed/published` 和 `ai_researcher_ready: true` 筛选来源，并生成 Reference 证据正文与 Manifest 来源清单。
- [AI-Researcher已完成优化说明_Obsidian模式](%E7%AC%AC%E4%B8%89%E5%91%A8%E6%8F%90%E4%BA%A4/AI-Researcher%E5%B7%B2%E5%AE%8C%E6%88%90%E4%BC%98%E5%8C%96%E8%AF%B4%E6%98%8E_Obsidian%E6%A8%A1%E5%BC%8F.docx)：说明按研究问题选择章节、限制来源数与输入篇幅、区分原论文结论和研究设想，并校验常规 Prepare 阶段输出。报告中的默认设置为约 16,000 字符证据预算、最多 4 个来源、36,000 字符总 Prompt 上限。

该阶段建立从已整理笔记到研究构思或文献综合的输入流程；Obsidian 专用模式与常规仓库检索、Docker 和实验链路分别处理。

### 第四周：阶段控制与运行可靠性

- [AI-Researcher输入控制与证据约束及Prepare校验改进汇报](%E7%AC%AC%E5%9B%9B%E5%91%A8%E6%8F%90%E4%BA%A4/AI-Researcher%E8%BE%93%E5%85%A5%E6%8E%A7%E5%88%B6%E4%B8%8E%E8%AF%81%E6%8D%AE%E7%BA%A6%E6%9D%9F%E5%8F%8APrepare%E6%A0%A1%E9%AA%8C%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：说明证据相关性筛选、输入超限检查、限制专用模式工具执行，以及对 `reference_codebases`、`reference_paths`、`reference_papers` 的结构校验。报告记录了 6 种本地校验情况，不包含完整研究流程重跑。
- [AI-Researcher阶段控制与运行可靠性改进汇报](%E7%AC%AC%E5%9B%9B%E5%91%A8%E6%8F%90%E4%BA%A4/AI-Researcher%E9%98%B6%E6%AE%B5%E6%8E%A7%E5%88%B6%E4%B8%8E%E8%BF%90%E8%A1%8C%E5%8F%AF%E9%9D%A0%E6%80%A7%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：说明 Prepare-only 截停与运行记录、实时日志状态规范化、代理配置处理，以及 Obsidian 结果自动保存。报告记录了 8 种日志状态输入的本地检查，未据此宣称网页、Docker 或模型全流程通过。

### 第五周：项目文件优化与代码交付

本周提交目录为 [第五周提交-项目文件优化](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/)。该目录按功能保存部分模块与测试，便于检查实现；文件数量和布局不同于完整项目，部署前需结合基础项目结构核对依赖和模块位置。

| 文件或分组 | 主要用途 |
| --- | --- |
| [README.md](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/README.md)、[STRUCTURED_WRITING.md](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/STRUCTURED_WRITING.md) | 项目使用说明与有证据约束的综述整稿准入说明。 |
| [primary_sources.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/primary_sources.py) | 接入本地 PDF，提取原文证据、文件页码与哈希，并检查来源记录。 |
| [claim_evidence.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/claim_evidence.py) | 处理主张与证据的关联及核对逻辑。 |
| [structured_ideation.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/structured_ideation.py)、[structured_writing.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/structured_writing.py) | 组织结构化生成、主张与复核结果检查，以及有限轮次修复和正文组装。 |
| [workflow_handoff.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/workflow_handoff.py) | 读取并消费预填交接数据，检查令牌与有效期。 |
| [main_ai_researcher.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/main_ai_researcher.py)、[global_state.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/global_state.py)、[constant.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/constant.py)、[pyproject.toml](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/pyproject.toml) | 运行入口、状态与常量配置，以及项目依赖定义。 |
| [test_claim_evidence.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/test_claim_evidence.py)、[test_structured_writing.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/test_structured_writing.py)、[test_workflow_handoff.py](%E7%AC%AC%E4%BA%94%E5%91%A8%E6%8F%90%E4%BA%A4-%E9%A1%B9%E7%9B%AE%E6%96%87%E4%BB%B6%E4%BC%98%E5%8C%96/test_workflow_handoff.py) | 主张证据、结构化写作与预填交接的配套测试文件。 |

### 第六周：原文证据与独立主张复核

- [本地PDF原文证据接入改进汇报](%E7%AC%AC%E5%85%AD%E5%91%A8%E6%8F%90%E4%BA%A4/%E6%9C%AC%E5%9C%B0PDF%E5%8E%9F%E6%96%87%E8%AF%81%E6%8D%AE%E6%8E%A5%E5%85%A5%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：将笔记综合扩展为读取本地 PDF，使用 `primary_provenance.json` 记录文件、页码、连续摘录及哈希；说明缺少原文、扫描件无法提取或输入超预算时的处理边界。
- [独立主张复核与有限轮次修复改进汇报](%E7%AC%AC%E5%85%AD%E5%91%A8%E6%8F%90%E4%BA%A4/%E7%8B%AC%E7%AB%8B%E4%B8%BB%E5%BC%A0%E5%A4%8D%E6%A0%B8%E4%B8%8E%E6%9C%89%E9%99%90%E8%BD%AE%E6%AC%A1%E4%BF%AE%E5%A4%8D%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：说明将主张生成和复核分成不同模型调用，逐条检查条件、数字与引文支持，最多执行三轮修复，并保存候选、排除原因与核验记录。不同调用不等于不同模型，也不保证错误相互独立。
### 第七周：综述起草准入与受约束章节生成

- [综述起草准入与章节输入导出改进汇报](%E7%AC%AC%E4%B8%83%E5%91%A8%E6%8F%90%E4%BA%A4/%E7%BB%BC%E8%BF%B0%E8%B5%B7%E8%8D%89%E5%87%86%E5%85%A5%E4%B8%8E%E7%AB%A0%E8%8A%82%E8%BE%93%E5%85%A5%E5%AF%BC%E5%87%BA%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：说明通过 `draft_readiness.json` 区分报告已生成与材料可起草；要求各选中来源具有覆盖效果与边界的原文支持主张，通过后导出 `chapter_input.md` 和 `manuscript_plan.json`，读取时复核来源及材料版本。
- [主张清单管理与受约束章节生成改进汇报](%E7%AC%AC%E4%B8%83%E5%91%A8%E6%8F%90%E4%BA%A4/%E4%B8%BB%E5%BC%A0%E6%B8%85%E5%8D%95%E7%AE%A1%E7%90%86%E4%B8%8E%E5%8F%97%E7%BA%A6%E6%9D%9F%E7%AB%A0%E8%8A%82%E7%94%9F%E6%88%90%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx)：说明版本化记录 `supported`、`partial`、`insufficient` 和 `conflict` 等核验结论，仅将符合条件的主张纳入章节事实范围；新修订稿不自动继承旧稿的核验结论。

### 第八周：审阅意见驱动修订与逐项记录

[审阅意见驱动修订与逐项记录改进汇报](%E7%AC%AC%E5%85%AB%E5%91%A8%E6%8F%90%E4%BA%A4/%E5%AE%A1%E9%98%85%E6%84%8F%E8%A7%81%E9%A9%B1%E5%8A%A8%E4%BF%AE%E8%AE%A2%E4%B8%8E%E9%80%90%E9%A1%B9%E8%AE%B0%E5%BD%95%E6%94%B9%E8%BF%9B%E6%B1%87%E6%8A%A5.docx) 说明从已完成审阅目录读取原稿、意见及输入快照，按唯一原文匹配和不重叠编辑等约束生成修订稿，并通过 `revised.md`、`revision_log.md` 和 `revision.json` 记录已修改、待核验与未采纳事项。报告还说明校验失败后复用已保存响应的恢复方式。

## 核心工作脉络

围绕 AI-Researcher，本分支材料呈现的改进过程为：

```text
部署与运行问题定位
    → Obsidian 已审核笔记筛选与 Reference 导出
    → 输入预算控制与 Prepare 交接校验
    → 本地 PDF 原文取证
    → 候选主张生成、独立调用复核与有限修复
    → 综述起草准入、版本化清单与章节输入导出
    → 审阅意见驱动修订与逐项记录
```

这是各阶段工作的关系梳理，具体入口、依赖与运行状态需分别查看报告和代码。

## 基础项目与其他文件

本分支四个课程基础项目直接位于 `projects/` 下。

| 项目 | 主要用途 | 使用说明 | 课程任务 |
| --- | --- | --- | --- |
| [01 AI-Researcher](projects/project-01-ai-researcher/) | 本分支重点研究对象，涉及自动研究、构思与写作流程。 | [README](projects/project-01-ai-researcher/README.md) | [COURSE](projects/project-01-ai-researcher/COURSE.md) |
| [02 AI-Scientist-v2](projects/project-02-ai-scientist-v2/) | 研究想法生成、实验树搜索与论文生成基础项目。 | [README](projects/project-02-ai-scientist-v2/README.md) | [COURSE](projects/project-02-ai-scientist-v2/COURSE.md) |
| [03 DeepTutor](projects/project-03-deeptutor/) | 智能问答、学习材料和知识库处理基础项目。 | [README](projects/project-03-deeptutor/README.md) | [COURSE](projects/project-03-deeptutor/COURSE.md) |
| [04 Intelligence Gathering](projects/project-04-Intelligence%20Gathering/) | 多源采集、内容分析、知识归档与研究流程入口。 | [README](projects/project-04-Intelligence%20Gathering/README.md) | [COURSE](projects/project-04-Intelligence%20Gathering/COURSE.md) |

[.github/](.github/) 保存课程 PR 模板；`.gitignore` 定义凭据、依赖环境及日志等文件的忽略规则。

## 验证与材料范围

- **报告与代码的对应关系**：第五周目录收录了部分原文证据、主张核对、结构化生成和交接模块；后续报告引用的 `revise_obsidian.py`、`manage_verified_claims.py`、`OBSIDIAN_REVISION.md`、`VERIFIED_CLAIMS.md` 等文件未收录在当前分支中。相关功能可先阅读报告，复现仍需补齐对应实现。
- **已有验证记录**：部署专题及第四周报告记录了缓存解析、结果校验和日志兼容等局部验证。第六至八周报告明确说明，本次材料整理未重新调用模型、执行完整研究或实验流程，也未重新执行专项测试。
- **测试文件与运行结果**：第五周包含测试源码；本 README 的整理没有重新执行这些测试，不据文件存在推断测试已通过。
- **证据与结论**：来源哈希用于完整性和版本核对；机器复核、起草准入和修订完成均不能替代作者审核，也不代表已经产出并验证原创研究论文。
- **目录范围**：本页仅以当前 LDQ 分支中已跟踪的材料为导航依据，各周名称沿用提交时命名。

## 原课程说明与提交规范

<details>
<summary>展开查看基础项目使用、Fork 与 PR 提交、许可及整理说明</summary>
### 人工智能安全课程基础项目

班级仓库：[CDJDAA/xidian-ai-security-class-project-new](https://github.com/CDJDAA/xidian-ai-security-class-project-new)。

本课程目录包含四个基础项目，供同学选择开展源码阅读、复现、功能扩展与安全分析。前三个来自 GitHub 上游源码，第四个为本地整理的“Intelligence Gathering”。各项目独立安装和运行，共用课程仓库的分支与提交规范。

#### 项目选择

| 编号 | 项目 | 主要内容 | 项目说明 | 课程任务 |
| --- | --- | --- | --- | --- |
| 01 | AI-Researcher（HKUDS） | 自动研究流程与研究代理 | [README](projects/project-01-ai-researcher/README.md) | [COURSE](projects/project-01-ai-researcher/COURSE.md) |
| 02 | AI-Scientist-v2（SakanaAI） | 研究想法生成、实验树搜索与论文生成 | [README](projects/project-02-ai-scientist-v2/README.md) | [COURSE](projects/project-02-ai-scientist-v2/COURSE.md) |
| 03 | DeepTutor（HKUDS） | 智能辅导、知识问答与学习代理 | [README](projects/project-03-deeptutor/README.md) | [COURSE](projects/project-03-deeptutor/COURSE.md) |
| 04 | Intelligence Gathering | 多源采集、内容分析、知识库归档与研究想法生成 | [README](projects/project-04-Intelligence%20Gathering/README.md) | [COURSE](projects/project-04-Intelligence%20Gathering/COURSE.md) |

#### 目录结构

```text
xidian-ai-security-class-project/
├── README.md
├── .gitignore
└── projects/
    ├── project-01-ai-researcher/
    ├── project-02-ai-scientist-v2/
    ├── project-03-deeptutor/
    └── project-04-Intelligence Gathering/
```

每个项目都包含中文使用 README.md 和课程任务 COURSE.md。README 按环境准备、依赖安装、模型配置、启动、首次演示与排错组织；整理前的说明保存在各项目 README.original.md。各自的依赖、示例与原始许可文件保存在对应目录内。

#### 开始使用

1. 选择一个项目，阅读其 README 与 COURSE.md，再进入该项目目录执行安装和启动命令。
2. 四个项目分别创建环境，按各自要求配置模型服务与 API Key。
3. 先运行小规模示例，记录环境和结果，再修改代码；本次目录整理不代表已完成运行验证。
4. Intelligence Gathering 适合从本地资料处理与知识归档流程入手；基础启动见 [项目 04 快速开始](projects/project-04-Intelligence%20Gathering/README.md#快速开始)。
5. AI-Scientist-v2 上游要求 Linux、NVIDIA GPU、CUDA 和 PyTorch，并会执行模型生成代码，应遵循其隔离运行说明。

项目 02 与项目 04 是独立项目。Intelligence Gathering 的可选实验适配层要求特定接口，不能因两者放在同一课程目录就认为已经互相兼容。

#### 协作方式：Fork → 个人分支 → 推送 → PR

本课程统一采用 Fork 方式：每位同学在自己的 GitHub 账号下保存和修改项目，通过 Pull Request（PR）向班级仓库提交作业。**不需要教师添加协作者，也不需要接受仓库写入邀请。** 各自的修改不会影响其他同学或班级基础代码。

##### 1. Fork 班级仓库

登录自己的 GitHub 账号，点击本仓库右上角 **Fork → Create fork**，在自己的账号下建立副本。

##### 2. 下载自己的副本

在电脑安装 Git，将下面的 `YOUR_USERNAME` 替换为自己的 GitHub 用户名。若 Fork 时改了仓库名，也要替换对应名称：

```bash
git clone https://github.com/YOUR_USERNAME/xidian-ai-security-class-project-new.git
cd xidian-ai-security-class-project-new
git remote -v
```

确认 `origin` 指向**自己的账号**，而不是 `CDJDAA`。合集包含较大的上游示例和演示资源，首次下载可能较慢。

##### 3. 创建个人作业分支

在课程仓库根目录执行，将 `YOUR_STUDENT_ID` 替换为学号；以下以项目 04 为例：

```bash
git switch main
git switch -c students/YOUR_STUDENT_ID/project-04
```

进入所选项目目录，按照该项目 README 安装、配置并运行。其他项目替换编号和目录即可，不要在项目子目录重新初始化 Git。

首次使用 Git 时，设置自己的姓名和 GitHub 已验证邮箱（或 GitHub 提供的隐私邮箱）：

```bash
git config user.name "自己的姓名或GitHub用户名"
git config user.email "自己的GitHub邮箱"
```

##### 4. 分次提交并推送到自己的仓库

每完成一个功能或修复一个问题，回到课程仓库根目录执行：

```bash
git add "projects/project-04-Intelligence Gathering"
git diff --cached
git commit -m "项目04：说明本次具体改动"
git push -u origin students/YOUR_STUDENT_ID/project-04
```

首次推送后，继续在同一分支修改、commit，再执行 `git push` 即可。提交前检查差异，勿加入密钥、Cookie、个人数据、依赖环境或日志。Git 只记录已提交的修改，不会自动记录每次保存文件。

##### 5. 向班级仓库创建 PR

在自己的 Fork 中选择作业分支，点击 **Contribute → Open pull request**；也可从班级仓库的 **Pull requests → New pull request → compare across forks** 进入。

确认比较方向：

| 字段 | 应选择的内容 |
| --- | --- |
| base repository（目标仓库） | `CDJDAA/xidian-ai-security-class-project-new` |
| base（目标分支） | `main` |
| head repository（来源仓库） | 自己账号下的 Fork |
| compare（来源分支） | `students/自己的学号/project-04` |

PR 标题为 `[项目编号] 学号 - 姓名`，按自动显示的作业模板填写。**第一次有实际改动并推送后，就创建草稿 PR（Draft pull request）**，方便教师持续查看进展。完成作业后点击 **Ready for review** 转为待审阅。

只要继续向这个 PR 对应的个人分支推送，PR 就会自动更新，无需每次重新创建。只有 Fork、没有实际改动时，无法创建有差异的作业 PR。

#### 教师如何查看修改

进入班级仓库的 [Pull requests](https://github.com/CDJDAA/xidian-ai-security-class-project-new/pulls)，选择同学的 PR：

- **Commits**：查看每次提交的内容、提交者和时间。
- **Files changed**：查看相对于基础版本的逐行改动，并添加审阅意见。
- **Conversation**：查看作业说明、讨论和反馈。

**只 Fork 或只向个人仓库推送，不会自动出现在班级仓库的作业列表或 main 提交记录中。必须向班级仓库创建 PR，才能集中审阅。** 同学分支保存在各自的 Fork 中，不会自动出现在班级仓库的分支列表里。

班级仓库 [main 历史](https://github.com/CDJDAA/xidian-ai-security-class-project-new/commits/main/) 只反映课程基础版本及已合并的改动。教师无需合并作业 PR 即可查看和评分，是否合并由教师决定。

#### 作业提交要求

- 每个作业分支对应一份 PR，持续提交，不要最后一次性上传全部改动。
- 交付代码及报告：任务目标、环境版本、修改说明、复现步骤、验证结果和已知问题。
- 实际未运行或验证的部分应明确注明；截图与报告去除个人信息。
- 不提交 API Key、Cookie、浏览器登录状态、虚拟环境或运行日志；大型模型和数据提供获取说明。
- 保留原作者版权与许可证，注明二次开发内容。
- 评阅期间不要强制推送、删除作业分支或重写提交历史，便于追溯修改。
- 截止时由教师记录各 PR 的最终提交编号（Commit SHA），固定评阅版本。

#### 来源、许可与整理状态

前三个项目的使用 README 记录整理时的上游提交编号，项目 04 来自本地教学版；保留原作者版权，不用课程说明替代上游许可。

- AI-Researcher 本次下载根目录没有独立 LICENSE 文件，使用与分发前需核实上游授权。
- AI-Scientist-v2 和 DeepTutor 保留各自 LICENSE。
- Intelligence Gathering 基于 MediaCrawler 二次开发，遵循项目内的非商业学习许可证；每位同学独立配置自己的 API。

AI-Researcher 有 182 个文件名为兼容 Windows 做了字符替换，当前目录未保留名称对照文件，可对照原始压缩包检查名称。文件内容未因此修改；按原名访问资源的代码可能需要适配。原始压缩包和上游 Git 元数据保存在本机课程目录旁的“课程项目下载备份”，不会随课程源码自动发布。

Intelligence Gathering 以源码副本加入，已排除本地密钥、虚拟环境、生成数据、知识库、日志和旧发布目录；原始本地项目保留。本仓库发布课程源码与使用说明，尚未统一安装依赖或完成四个项目的运行验收。上传前已将发现的上游示例硬编码密钥改为环境变量读取或占位符，运行时请自行配置凭据。

</details>
