# 人工智能安全课程项目与联动研究工作台

班级基础仓库：[CDJDAA/xidian-ai-security-class-project-new](https://github.com/CDJDAA/xidian-ai-security-class-project-new)。当前小组仓库：[kaka3380/xidian-ai-security-class-project-new](https://github.com/kaka3380/xidian-ai-security-class-project-new)。

本仓库包含四个独立基础项目、联动研究工作台、Linux 执行器、部署脚本与课程交付记录。四个项目各自维护依赖、配置和运行环境，共用课程提交规范；工作台复用项目04的 Python 环境和 React 前端，通过适配器与执行协议连接相关项目，不合并四项目依赖。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 环境准备、最小启动、分支与 PR、本地配置、验证交接 |
| [AGENTS.md](AGENTS.md) | AI/自动化开发约定、修改边界、验证与文档同步 |
| [workbench/README.md](workbench/README.md) | 工作台能力范围、启动、验收与基础报告 |
| [workbench/experiment-contract.md](workbench/experiment-contract.md) | 提示注入实验协议与固定评测说明 |
| [deploy/linux/README.md](deploy/linux/README.md) | Linux 部署、依赖锁与 GPU/嵌入服务环境 |
| [submissions/26241215467/README.md](submissions/26241215467/README.md) | 课程交付报告、验收范围与历史记录 |

## 项目组成

| 编号 | 项目 | 主要内容 | 项目说明 | 课程任务 |
| --- | --- | --- | --- | --- |
| 01 | AI-Researcher（HKUDS） | 自动研究流程与研究代理 | [README](projects/project-01-ai-researcher/README.md) | [COURSE](projects/project-01-ai-researcher/COURSE.md) |
| 02 | AI-Scientist-v2（SakanaAI） | 研究想法生成、实验树搜索与论文生成 | [README](projects/project-02-ai-scientist-v2/README.md) | [COURSE](projects/project-02-ai-scientist-v2/COURSE.md) |
| 03 | DeepTutor（HKUDS） | 智能辅导、知识问答与学习代理 | [README](projects/project-03-deeptutor/README.md) | [COURSE](projects/project-03-deeptutor/COURSE.md) |
| 04 | Intelligence Gathering | 多源采集、内容分析、知识库归档与研究想法生成 | [README](projects/project-04-Intelligence%20Gathering/README.md) | [COURSE](projects/project-04-Intelligence%20Gathering/COURSE.md) |
| 联动 | 研究工作台 + 执行器 | 资料审核、批准快照、知识库检索、研究方案、固定小实验与基础报告 | [工作台说明](workbench/README.md) | [课程交付](submissions/26241215467/README.md) |

工作台只通过适配器和协议使用相关能力：检索走项目03的本地 API/检索桥，固定评测走 `executor/` 与项目02执行适配，项目01的容器归属保护单独验证。默认流程不启动项目01的完整研究代理，也不替代项目02的自动写作流程。

## 目录结构

```text
.
├── README.md / CONTRIBUTING.md / AGENTS.md
├── .github/workflows/workbench.yml
├── projects/
│   ├── project-01-ai-researcher/
│   ├── project-02-ai-scientist-v2/
│   ├── project-03-deeptutor/
│   └── project-04-Intelligence Gathering/
├── workbench/              # API、Worker、SQLite、协议、前端复用说明与测试
├── executor/               # Linux 执行协议与容器任务
├── deploy/linux/           # 部署、依赖锁与验证脚本
└── submissions/            # 课程交付、验证记录与汇报材料
```

每个项目保留独立依赖、示例与许可证，并包含中文 README.md 与课程任务 COURSE.md；整理前说明保存在各项目的 README.original.md。`workbench/` 与 `executor/` 不新建一套前端或合并项目依赖；本地运行产物、数据库、日志和 `.venv/` 等不纳入提交。

## 快速开始

1. 选择一个项目，阅读其 README 与 COURSE.md，再进入项目目录按说明创建环境、安装依赖和启动。
2. 项目04的最小启动、工作台启动（Windows / Linux / macOS）、前端构建和本地配置见 [CONTRIBUTING.md](CONTRIBUTING.md#环境选择)。
3. 四个项目分别配置模型服务与 API Key，不要期待根目录的一份 `.env` 被所有项目读取；项目03配置保存在其运行主目录的 `data/user/settings/`。
4. 优先运行离线测试或小规模示例；工作台离线冒烟与容器验收入口见 [workbench/README.md](workbench/README.md#验收)。历史验收结果、当前环境限制和未验证项见 [课程交付记录](submissions/26241215467/README.md) 与 [结构化记录](submissions/26241215467/verification.json)，不能把历史记录当作新机器上的运行结果。

项目02与项目04仍是独立项目，工作台适配不等于两者依赖或配置已经通用。运行真实模型、收费实验或容器评测前，先确认输入、方案、镜像、网关和预算。

## 协作与 PR

### 小组仓库协作

本检出中的 `origin` 指向小组仓库 `kaka3380/xidian-ai-security-class-project-new`。从最新 `origin/main` 切分支（`feat/描述`、`fix/描述`、`docs/描述` 或课程作业分支），向小组 `main` 提 PR。分支、提交和验证要求见 [CONTRIBUTING.md](CONTRIBUTING.md#分支与-pr)。

### 个人课程作业提交：Fork → 个人分支 → 推送 → PR

个人向老师提交作业时使用 Fork 流程：每位同学在自己的 GitHub 账号下保存和修改项目，通过 Pull Request 向班级仓库提交，不需要教师添加协作者或写入权限。

1. 在 GitHub 上 Fork 班级仓库 `CDJDAA/xidian-ai-security-class-project-new`。
2. 克隆自己的 Fork；在个人提交场景下确认 `origin` 指向自己的账号，而不是 `CDJDAA`：

```bash
git clone https://github.com/YOUR_USERNAME/xidian-ai-security-class-project-new.git
cd xidian-ai-security-class-project-new
git remote -v
```

3. 从 `main` 创建个人作业分支（以项目04为例；其他项目替换编号）：

```bash
git switch main
git switch -c students/YOUR_STUDENT_ID/project-04
```

首次使用 Git 时设置自己的姓名和 GitHub 邮箱（或 GitHub 提供的隐私邮箱）：

```bash
git config user.name "自己的姓名或GitHub用户名"
git config user.email "自己的GitHub邮箱"
```

4. 每完成一个功能或修复，核对差异后只提交相关文件并推送：

```bash
git status
git add "projects/project-04-Intelligence Gathering"   # 或本次实际修改的文件
git diff --cached
git commit -m "项目04：说明本次具体改动"
git push -u origin students/YOUR_STUDENT_ID/project-04
```

继续在同一分支提交并 `git push` 即可更新已有 PR；不要提交密钥、Cookie、个人数据、虚拟环境、运行数据库或日志。Git 记录的是提交，不是每次保存。

5. 在 Fork 中选择 **Contribute → Open pull request**，或在班级仓库选择 **Pull requests → New pull request → compare across forks**。确认比较方向：

| 字段 | 应选择的内容 |
| --- | --- |
| base repository（目标仓库） | `CDJDAA/xidian-ai-security-class-project-new` |
| base（目标分支） | `main` |
| head repository（来源仓库） | 自己账号下的 Fork |
| compare（来源分支） | `students/自己的学号/project-04` |

PR 标题为 `[项目编号] 学号 - 姓名`，按自动显示的作业模板填写。第一次有实际改动并推送后就创建草稿 PR（Draft pull request），方便教师持续查看；完成后再点 **Ready for review**。只 Fork 或只推个人仓库不会出现在班级仓库的 PR 列表或 `main` 历史中；教师在班级仓库的 Pull requests 中通过 Commits、Files changed 与 Conversation 查看，无需合并作业 PR，是否合并由教师决定。评阅期间不要强推、删除分支或重写历史。

课程提交要求：每个作业分支对应一份持续更新的 PR；交付目标、环境版本、修改说明、复现步骤、验证结果、已知问题和未验证项；实际未运行或使用模拟数据的部分必须注明；保留原作者版权与许可证并注明二次开发；大型模型和数据提供获取说明；截止时以教师记录的 PR 最终 Commit SHA 为准。

## 验收与边界

当前仓库的验收材料按任务历史保存在 [submissions/26241215467](submissions/26241215467/README.md) 与 [verification.json](submissions/26241215467/verification.json)，其中包括离线冒烟、本地嵌入索引与证据核验、断网容器固定评测、独立重算、可携带报告以及 README 中的复现命令。历史结果使用过合成资料、冻结回答、测试替身和本机配置，不代表所有功能已在任意机器或所有平台重新验证。

阅读结果时区分以下边界：

- 资料审核、检索引用、候选编辑、容器评测和报告复核是不同状态；自动核验通过仍可能是 `pending_review`，不等于人工科研审核或论文结论成立。
- 工作台支持当前固定的提示注入对照评测和基础报告；候选方案在真实论文上的质量、更多模型与样本、完整自主研究流程仍待验证。
- 项目01容器归属保护、项目02固定数据/阶段复放和原版训练是分别验证的范围；历史原版训练止于消融阶段，不能据此宣称整轮论文流程通过。
- 不要复用他人的运行数据库、批准记录、审核记录或实验预算；不要把合成小样本比例（如 1/2）与历史 24 条模型回答样本直接比较。

## 来源、许可与整理状态

前三个项目的使用 README 记录整理时的上游提交编号（01 `f9a6f8480860c193afff600eeffe3defcee8a978`、02 `96bd51617cfdbb494a9fc283af00fe090edfae48`、03 `f07029cfcf2c8dfccdb671cdfc343db8334f5741`），项目04来自基于 MediaCrawler 的本地教学版；各项目内保留原作者许可与版权说明。

- AI-Researcher 下载根目录没有独立 LICENSE 文件，使用与分发前需核实上游授权；有 182 个文件名因 Windows 兼容做了字符替换，当前目录未保留名称对照，文件内容未因此修改，按原名访问资源的代码可能需要适配。
- AI-Scientist-v2 与 DeepTutor 保留各自 LICENSE；Intelligence Gathering 遵循项目内的非商业学习许可证，并由使用者自行配置 API。
- 仓库只发布课程源码与使用说明，不包含本地密钥、虚拟环境、生成数据、知识库、运行数据库和日志；本机课程备份不随仓库发布。各项目依赖分别安装，旧机器脚本和新机器环境不保证零配置直接运行。
