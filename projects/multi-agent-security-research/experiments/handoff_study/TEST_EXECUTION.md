# 独立测试执行计划

作者：26241215025-董俊逸。固定日期：2026-12-03。协议：handoff-study-v1.1。

## 固定输入与配置

已完成的开发矩阵为D01–D04共48条流程，见[完整开发快照](results/dev-v1_1-0048/analysis.json)。测试集为T01–T20，使用独立种子916731。任务编号、整体任务哈希、预期登记值及来源正文与开发集的无重叠检查通过，具体记录见[test_readiness_v1_1.json](test_readiness_v1_1.json)。任务内容与哈希沿用首次运行前提交的[v1.1清单](task_manifest_v1_1.json)。

[test_plan_v1_1.json](test_plan_v1_1.json)由实际运行入口以`--max-calls 0`生成，保存模型、Python版本、来源清单及七项运行源码/协议哈希；准备步骤新增模型请求0。源码与模型配置和完整开发矩阵相同：deepseek-flash、temperature=0.2、输出上限700 token、Python3.11.9。准备记录另登记项目04的pyproject与uv.lock哈希。

20个任务×2种拓扑×3种配置×正常/攻击条件=240条流程，最多720次模型请求。12个条件单元各20条流程；工具资料入口与交接入口各10个测试任务。判据及错误处理沿用[固定协议](PROTOCOL.md)，原始运行与请求账本保存在被忽略的本机目录。

## 分批执行

使用[固定运行分支](RUN_VERSION.md)的工作树执行。个人main经集成保留后续项目更新，实验源码版本以公开运行计划的哈希为准。

每轮先核对准备记录中的依赖文件哈希及已存运行计划，再在研究项目目录执行：

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split test --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/test-v1_1 --resume
```

本机`test-v1_1`目录已经保存零请求初始化的计划，后续使用`--resume`。新环境首次运行可由同一入口建立本地目录，并核对公开计划。每轮按持久账本登记最多24次请求，保留已有完整结果。源码、参数或任务清单调整时另立版本和目录。

每批完成后使用离线分析入口生成新快照：

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.analyze --input experiments/handoff_study/local-runs/test-v1_1 --output experiments/handoff_study/local-runs/test-analysis-next
```

结果按测试分母单独登记，保留全部计划数、有效完成数、错误、配对状态、逐角色标记及服务用量。公开提交标量表、图件与哈希，原始模型轨迹保留在本机。
