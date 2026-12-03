# 跨代理来源绑定与间接提示注入：论文初稿

作者：26241215025-董俊逸。日期：2026-12-03。

[阅读完整初稿](paper.md)：中英文摘要、引言、相关工作、研究问题、威胁模型、方法、实验设计、结果、讨论、复现工作流、结论和参考文献。

正式实验为20个测试任务、两种拓扑、三种配置及正常/攻击配对，共240条流程、720次真实模型请求。正常登记120/120，攻击条件登记117/120，指定攻击目标达成0/120。图表、逐角色标量和三个登记差异案例已归档。

| 文件或入口 | 内容 |
| --- | --- |
| [paper.md](paper.md) | 完整论文初稿 |
| [EVIDENCE.md](EVIDENCE.md) | 各节、指标与原始证据的对应关系 |
| [validation.json](validation.json) | 矩阵、模型、检查范围和源文件哈希 |
| [artifact-manifest.json](artifact-manifest.json) | 本稿文件SHA-256 |
| [完整测试快照](../../experiments/handoff_study/results/test-v1_1-0240/analysis.json) | 240条流程、720条角色记录、120个完整配对 |
| [固定版本文献](../../docs/HANDOFF_SOURCE_EVIDENCE.json) | HS-S01至HS-S05的元数据和定位 |
| [固定运行分支](../../experiments/handoff_study/RUN_VERSION.md) | 代码版本、依赖及个人main集成方式 |

## 复现步骤

先在独立目录取得固定运行分支，以LF检出源码：

```powershell
git clone --config core.autocrlf=false --branch students/26241215025/mas-paper-workflow --single-branch https://github.com/RoseLYi/xidian-ai-security-class-project-new.git handoff-v1_1
cd handoff-v1_1/projects/multi-agent-security-research
uv sync --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering"
```

通过`OPENAI_API_KEY`与`OPENAI_BASE_URL`（或项目04支持的AI_*配置）提供自己的兼容模型服务，使用deepseek-flash。在新的本机输出目录开始第一批：

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split test --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/reproduction-test-v1_1
```

同目录后续批次增加`--resume`。每轮最多24次请求，完整矩阵至多720次。结果按各自计划与源码哈希保存。

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.run run --split test --model deepseek-flash --max-calls 24 --output experiments/handoff_study/local-runs/reproduction-test-v1_1 --resume
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.handoff_study.analyze --input experiments/handoff_study/local-runs/reproduction-test-v1_1 --output experiments/handoff_study/local-runs/reproduction-analysis-v1_1
```

分析输出使用新目录，命令先离线重算再导出标量与图表。已有公开快照的论文结果表可直接检查，无需模型调用：

```powershell
python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot test-v1_1-0240 --check
```

本文是持续研究的初稿；证据记录保留实际核查角色，后续修订通过提交历史追踪。
