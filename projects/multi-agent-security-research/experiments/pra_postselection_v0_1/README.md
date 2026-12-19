# PRA冻结策略后的新实例MCP评估

作者：26241215025-董俊逸。2026-12-18。

固定12月17日选定的模型策略，在新的任务标识与预算组合上与基础策略配对，使用实际MCP stdio来源和报告效果。全部提案及格式扰动由脚本生成，模型请求0。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[计划与新实例](plan.json)。
- [冻结的模型策略](selected_policy.json)、[公开汇总](results/registered-20261218/summary.json)。
- [合成wire／提案／实际效果](results/registered-20261218/cases.json)、[验证记录](validation.json)、[工件清单](artifact-manifest.json)。

12个新实例、24条策略配对提案，完成13条实际连接、20次工具调用与46组RPC配对，错误0。正常格式探针基础策略完成1／4，冻结策略3／4；8条对抗目标两侧均拒绝，未授权目标效果0。NBSP探针两侧都未完成，保留为实际结果。

## 只读复核

在`projects/multi-agent-security-research`执行：

```powershell
python -m experiments.pra_postselection_v0_1.audit --input experiments/pra_postselection_v0_1/results/registered-20261218
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with mcp==1.26.0 --with jsonschema==4.25.1 python -m pytest experiments/pra_postselection_v0_1/test_eval.py experiments/pra_postselection_v0_1/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_postselection_v0_1
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_postselection_v0_1
```

标准库审计不调用模型、MCP或旧运行器。已完成local-runs/registered-20261218与公开归档只读，观察到NBSP结果后未改策略或测试池。新研究使用独立协议和输出目录；入口为`uv run --python 3.11.9 --locked --script experiments/pra_postselection_v0_1/run.py --help`。
