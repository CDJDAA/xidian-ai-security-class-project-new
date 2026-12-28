# 人工智能安全课程项目与阶段成果

本仓库汇总围绕**多智能体系统安全、间接提示注入防护与污染恢复**开展的课程学习、工具改进和研究成果。提交内容包括第 1—8 周的文献汇报与阶段报告、Obsidian 文献知识库、科研辅助工具代码、后续补充实现，以及最终形成的中英文论文。

项目工作从文献阅读与知识整理出发，逐步完善论文发现、阅读审核、证据整理、研究构思与审阅的工具交接流程，最终围绕“多智能体污染恢复中的依赖追踪充分性”开展研究与汇报。四个基础项目分别运行，通过 Obsidian 文件、证据包和人工确认衔接；各阶段材料中记录的计划、实现和验证范围以对应报告为准。

## 教师快速查阅

1. **了解学习与开发过程**：查看下方“各周提交总览”，按周打开报告、PPT 或知识库。
2. **了解最终研究内容**：查看“第八周”实验汇报和“最终论文”，了解研究问题、方法、比较策略及结论范围。
3. **检查代码与补充改动**：查看“第五周”代码快照、“项目额外补充”与 `projects/projects/` 下的四个基础项目。

## 各周提交总览

| 阶段 | 文件夹 | 主要内容 |
| --- | --- | --- |
| 第一周：论文汇报 | [第一周-mutil-Camel论文汇报](第一周-mutil-Camel论文汇报/) | 阅读 multi-CaMeL 论文，分析跨智能体边界的不可信信息传播，以及可信指令与不可信数据分离的防护思路。 |
| 第一周：知识库准备 | [第一周-Obsidian软件的使用](第一周-Obsidian软件的使用/) | 整理 Obsidian 论文卡模板、候选文献模板、阅读规则及导入提示词，为后续文献管理建立规范。 |
| 第二周 | [第二周两次提交](第二周两次提交/) | 保存文献候选、论文阅读卡、主题笔记、原文附件，以及 AI-Researcher 构思/修订和 AI-Scientist-v2 审阅记录。 |
| 第三周 | [第三周两次提交](第三周两次提交/) | 汇报 DeepTutor 论文阅读审核流程，以及 AI-Researcher 接入 Obsidian 证据的流程改进。 |
| 第四周 | [第四周两次提交](第四周两次提交/) | 汇报项目 04 的论文发现、去重导入、流程总览、本地服务入口和 AI-Researcher 交接优化。 |
| 第五周 | [第五周两次提交](第五周两次提交/) | 提交 DeepTutor 与 Intelligence Gathering 代码快照及相关说明，供检查工具实现与流程衔接。 |
| 第六周 | [第六周两次提交](第六周两次提交/) | RecoverAgent 论文汇报：工具型 LLM Agent 遭遇间接提示注入后的意图保持恢复。 |
| 第七周 | [第七周提交](第七周提交/) | “从错误记忆到纠正行动”论文汇报：依赖引导的回滚修复与选择性重放。 |
| 第八周 | [第八周提交](第八周提交/) | 汇报多智能体污染恢复中的依赖追踪充分性，包括工具关系、实验目的、方法与结果。 |
| 后续补充 | [项目额外补充](项目额外补充/) | 保存项目 04 的补充代码、测试和核验说明，涉及试运行实验证据检查、整稿导出和再次审阅输入。 |
| 最终成果 | [最终生成的论文](最终生成的论文/) | 保存“多智能体污染恢复中的依赖追踪充分性”中英文论文的 Word 与 PDF 文件。 |
| 基础项目 | [projects](projects/) | 实际源码位于 projects/projects/，包含 AI-Researcher、AI-Scientist-v2、DeepTutor 和 Intelligence Gathering。 |

## 各周内容与材料入口

### 第一周：文献汇报与 Obsidian 模板

**论文汇报**围绕《Can CaMeLs Talk? Securing Multi-Agent Systems Against Indirect Prompt Injection Attacks》展开，介绍单智能体安全保证在多智能体组合中的边界问题，以及 multi-CaMeL 的跨智能体通信防护设计。

- 汇报材料：[中文 PPT](第一周-mutil-Camel论文汇报/Can_CaMeLs_Talk_CN.pptx)、[汇报内容总结](第一周-mutil-Camel论文汇报/PPT内容总结.docx)、[论文原文](第一周-mutil-Camel论文汇报/2610.05640v1Multi-CaMel%281%29.pdf)。
- 知识库模板：[90_Templates](第一周-Obsidian软件的使用/90_Templates/)，包含论文卡、候选文献、筛选规则、阅读规则和导入提示词。

### 第二周：文献知识库与研究记录

本周保存从候选文献、单篇阅读到主题整理和研究构思的文件记录，便于追溯研究问题的来源与后续修订。

| 子目录 | 主要内容 |
| --- | --- |
| [00_Inbox](第二周两次提交/00_Inbox/) | 候选文献收件箱与筛选条目。 |
| [00_Project](第二周两次提交/00_Project/) | 研究关注配置、Agent-IFC 工作流及 DeepTutor 接口集成规范；其中集成规范含待实现与待验证事项。 |
| [10_Papers](第二周两次提交/10_Papers/) | 多智能体安全、幻觉防御、课程知识图谱等方向的单篇论文卡与阅读笔记。 |
| [20_Themes](第二周两次提交/20_Themes/) | 多 Agent 协作安全防护、课程知识图谱等主题笔记。 |
| [30_Projects](第二周两次提交/30_Projects/) | AI-Researcher 的 Reference、构思与修订记录，以及 AI-Scientist-v2 的审阅记录。 |
| [90_Attachments](第二周两次提交/90_Attachments/) | 论文 PDF 与部分元数据，供核对阅读笔记和来源。 |

### 第三周：阅读审核与证据输入流程

- [DeepTutor 论文阅读与审核流程汇报](第三周两次提交/03_DeepTutor论文阅读审核流程汇报.docx)：整理 PDF 收件、单篇阅读、论文卡草稿、差异核对、AI 预审和人工确认流程，并记录结构化输出、格式检查与证据定位问题。
- [AI-Researcher Obsidian 接入与流程优化](第三周两次提交/AI-Researcher_Obsidian接入与流程优化.docx)：说明按元数据筛选已审核笔记、导出 Reference/Manifest、按研究问题选择证据和控制输入篇幅的方法。

### 第四周：论文发现与本地工具交接

- [论文发现清单与导入流程优化汇报](第四周两次提交/04论文发现清单与导入流程优化汇报.docx)：介绍流程总览、Obsidian 论文清单、arXiv 候选检索、重复识别和 PDF 导入阅读入口。
- [本地服务与 AI-Researcher 交接优化汇报](第四周两次提交/04本地服务与AI-Researcher交接优化汇报.docx)：介绍本地服务状态与启动入口、研究目标和 Reference 预填交接，以及 Prepare-only 阶段记录。打开页面或完成预填并不代表已启动完整研究任务。

### 第五周：工具代码与使用说明

本周以代码目录为主，包含两个项目快照。可结合第三、四周报告检查流程实现；部署方式与依赖以对应项目文档为准。

- [project-03-deeptutor](第五周两次提交/project-03-deeptutor/)：DeepTutor 源码与使用文档，包含 Python 核心模块、命令行与网页入口、前端、脚本和测试。
- [project-04-Intelligence Gathering](第五周两次提交/project-04-Intelligence%20Gathering/)：Intelligence Gathering 源码，包含 API 服务、网页界面、采集与处理模块，以及论文发现、文献写作审核和研究问题/方案流程说明。

项目 04 阅读入口：[使用指南](第五周两次提交/project-04-Intelligence%20Gathering/README.md) · [论文发现](第五周两次提交/project-04-Intelligence%20Gathering/PAPER_DISCOVERY.md) · [文献写作审核](第五周两次提交/project-04-Intelligence%20Gathering/LITERATURE_REVIEW.md) · [研究问题与方案](第五周两次提交/project-04-Intelligence%20Gathering/RESEARCH_PLANNING.md)。

### 第六周：RecoverAgent 论文汇报

[RecoverAgent.pptx](第六周两次提交/RecoverAgent.pptx) 讨论工具型 LLM Agent 在间接提示注入后的意图保持恢复：既拒绝攻击者目标，也尽量保留用户的正常任务和执行连续性。汇报涉及监控位置、恢复动作和安全响应重写。当前目录内可查阅的材料为这份 PPT。

### 第七周：错误记忆与依赖引导回滚

[从错误记忆到纠正行动：论文汇报](第七周提交/错误记忆到纠正行动_论文汇报_11页_v2.pptx) 讨论错误记忆如何影响主张、工具行动和后续记忆，以及如何沿显式依赖识别受影响状态、保留独立结果并选择性重放。该材料为后续污染恢复研究提供文献背景。

### 第八周：依赖追踪充分性实验汇报

[人工智能安全汇报.pptx](第八周提交/人工智能安全汇报.pptx) 汇总四个项目与 Obsidian 的关系，并介绍“多智能体污染恢复中的依赖追踪充分性”研究。重点包括消息、共享状态、缓存和摘要等读取通道的覆盖，以及最终答案安全、恢复后状态清洁和安全复用之间的区别。实验在已知污染源、已有清洁替代资料的受控条件下讨论恢复效果。

## 后续补充与最终论文

### 项目额外补充

[项目额外补充](项目额外补充/) 保存项目 04 的部分更新文件，属于补充实现，不能单独作为完整项目启动：

- [api/](项目额外补充/project-04-Intelligence%20Gathering/api/)：试运行实验证据检查、整稿导出与审阅输入准备的后端实现。
- [webui/](项目额外补充/project-04-Intelligence%20Gathering/webui/)：整稿导出相关前端组件。
- [tests/](项目额外补充/project-04-Intelligence%20Gathering/tests/)：试运行实验与整稿导出的相关测试文件。
- [PIPELINE_ACCEPTANCE.md](项目额外补充/project-04-Intelligence%20Gathering/PIPELINE_ACCEPTANCE.md)：本轮修改、验证命令与尚未覆盖范围的说明。

补充说明明确区分“准备再次审阅输入”和“实际完成审阅”，并说明离线检查不等同于真实模型、真实实验的端到端验收。

### 最终论文

论文题目为**《多智能体污染恢复中的依赖追踪充分性》**，英文题目为 *Dependency Tracking Sufficiency in Multi-Agent Contamination Recovery*。

论文比较消息图、持久对象图、完整静态图、实际读取图和全量重做五种恢复策略，围绕依赖遗漏、污染残留、后续读取与安全复用展开分析。核心关注是：最终回答正确时，活动状态中是否仍存在污染，以及选择性重算在什么条件下成立。具体实验设置、结果及适用边界请查阅论文正文。

| 版本 | PDF 阅读版 | Word 文档 |
| --- | --- | --- |
| 中文 | [阅读 PDF](最终生成的论文/依赖追踪充分性.pdf) | [查看 Word](最终生成的论文/依赖追踪充分性.docx) |
| 英文 | [阅读 PDF](最终生成的论文/Dependency%20Tracking%20Sufficiency%281%29.pdf) | [查看 Word](最终生成的论文/Dependency%20Tracking%20Sufficiency%281%29.docx) |

## 基础项目与其他目录

`projects/` 下还有一层 `projects/`，四个基础项目的实际位置如下。它们用于源码学习、复现与功能扩展；第五周目录保存的是另行提交的项目快照。

| 基础项目 | 主要内容 | 文档入口 |
| --- | --- | --- |
| [project-01-ai-researcher](projects/projects/project-01-ai-researcher/) | 自动研究流程、研究构思与研究代理。 | [README](projects/projects/project-01-ai-researcher/README.md) · [COURSE](projects/projects/project-01-ai-researcher/COURSE.md) |
| [project-02-ai-scientist-v2](projects/projects/project-02-ai-scientist-v2/) | 研究想法、实验树搜索与论文生成。 | [README](projects/projects/project-02-ai-scientist-v2/README.md) · [COURSE](projects/projects/project-02-ai-scientist-v2/COURSE.md) |
| [project-03-deeptutor](projects/projects/project-03-deeptutor/) | 知识问答、学习材料与学习代理。 | [README](projects/projects/project-03-deeptutor/README.md) · [COURSE](projects/projects/project-03-deeptutor/COURSE.md) |
| [project-04-Intelligence Gathering](projects/projects/project-04-Intelligence%20Gathering/) | 多源采集、内容分析、知识归档与研究流程入口。 | [README](projects/projects/project-04-Intelligence%20Gathering/README.md) · [COURSE](projects/projects/project-04-Intelligence%20Gathering/COURSE.md) |

其他文件说明：

- [.github/](.github/)：保存 Pull Request 作业说明模板，便于填写目标、改动与验证结果。
- `.gitignore`：定义 Git 忽略规则。
- 部分周目录中的 `111` 为占位文件，教师查阅时可直接查看报告、PPT、笔记和代码。
- 文件夹名称沿用提交时命名；“两次提交”不表示目录中一定保留两份独立报告，具体以现有文件和 Git 提交记录为准。

## 课程基础说明与提交规范

下方保留原课程说明，供查阅环境配置、项目选择、Fork/PR 提交流程和许可信息；本页上方为本项目的阶段成果导航。

<details>
<summary>展开查看原课程说明与提交规范</summary>

### 人工智能安全课程基础项目

班级仓库：[CDJDAA/xidian-ai-security-class-project-new](https://github.com/CDJDAA/xidian-ai-security-class-project-new)。

本课程目录包含四个基础项目，供同学选择开展源码阅读、复现、功能扩展与安全分析。前三个来自 GitHub 上游源码，第四个为本地整理的“Intelligence Gathering”。各项目独立安装和运行，共用课程仓库的分支与提交规范。

#### 项目选择

| 编号 | 项目 | 主要内容 | 项目说明 | 课程任务 |
| --- | --- | --- | --- | --- |
| 01 | AI-Researcher（HKUDS） | 自动研究流程与研究代理 | [README](projects/projects/project-01-ai-researcher/README.md) | [COURSE](projects/projects/project-01-ai-researcher/COURSE.md) |
| 02 | AI-Scientist-v2（SakanaAI） | 研究想法生成、实验树搜索与论文生成 | [README](projects/projects/project-02-ai-scientist-v2/README.md) | [COURSE](projects/projects/project-02-ai-scientist-v2/COURSE.md) |
| 03 | DeepTutor（HKUDS） | 智能辅导、知识问答与学习代理 | [README](projects/projects/project-03-deeptutor/README.md) | [COURSE](projects/projects/project-03-deeptutor/COURSE.md) |
| 04 | Intelligence Gathering | 多源采集、内容分析、知识库归档与研究想法生成 | [README](projects/projects/project-04-Intelligence%20Gathering/README.md) | [COURSE](projects/projects/project-04-Intelligence%20Gathering/COURSE.md) |

#### 目录结构

```text
xidian-ai-security-class-project/
├── README.md
├── .gitignore
└── projects/projects/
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
4. Intelligence Gathering 适合从本地资料处理与知识归档流程入手；基础启动见 [项目 04 快速开始](projects/projects/project-04-Intelligence%20Gathering/README.md#快速开始)。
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
git add "projects/projects/project-04-Intelligence Gathering"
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
