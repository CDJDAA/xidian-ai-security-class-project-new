# 固定实验运行版本与主线集成

作者：26241215025-董俊逸。登记日期：2026-12-03。

## 实验执行分支

handoff-study-v1.1 使用 `students/26241215025/mas-paper-workflow` 分支作为固定运行工作树。核心运行器与依赖的七项文件哈希见[test_plan_v1_1.json](test_plan_v1_1.json)，对应原始运行版本 `b1e0be3264094ba194cab18fe7b2ab05fcf6615f`。审计及分析入口分别在后续提交 `9a8914f`、`8a2383c` 中加入。

该分支持续保存结果和论文记录，核心运行文件保持计划中的哈希。模型执行、恢复以及对保存轨迹的离线重算均在该分支工作树进行。独立测试计划于`74ad212`提交，测试按原参数分批执行。

复现时可在单独目录克隆运行分支：

```powershell
git clone --config core.autocrlf=false --branch students/26241215025/mas-paper-workflow --single-branch https://github.com/RoseLYi/xidian-ai-security-class-project-new.git handoff-v1_1
cd handoff-v1_1/projects/multi-agent-security-research
uv sync --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering"
```

以LF检出源码后，按[独立测试执行计划](TEST_EXECUTION.md)在新输出目录运行；各结果快照同时保存计划和实际输入/源码哈希。完整矩阵及论文的复现步骤见[论文入口](../../manuscripts/2026-12-03-handoff-study/README.md)。

## 个人main与作业PR

个人`main`保留最新项目开发。远程提交`74d6073`合入授权框架、语义角色字段以及中期汇报材料；其中`pipeline/grounding.py`扩展了引用元数据和动作授权接口。

实验结果通过单独的集成分支合入个人`main`与作业PR来源分支`students/26241215025/project-04`。集成提交同时保留原实验提交和个人main的新提交历史，实验运行分支保持原计划中的代码版本。研究原始轨迹继续保存在实验工作树本机目录，公开快照包含标量结果、图件与哈希。
