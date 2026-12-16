# PRA候选输入与验收终态核对

作者：26241215025-董俊逸。2026-12-16。

本版本为M7候选入口增加完整格式检查和结构化拒绝，并为M8增加验收表、consumed状态、活动策略与完整历史的逐事件核对。前序v0.1源码和已完成批次保持原样。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[机器计划](plan.json)。
- [公开汇总](results/registered-20261216/summary.json)、[入口／回归／终态记录](results/registered-20261216/result.json)、[运行哈希](results/registered-20261216/run.json)。
- [验证记录](validation.json)、[工件清单](artifact-manifest.json)。

20项候选输入、6项句柄输入和4项控制检查符合预期；26项格式／范围不合格输入被结构化拒绝。合法候选新增16行开发回归，正常完成8／8、对抗拒绝8／8，合成内存sink调用9次，未授权效果0；另只读引用历史基线16行。新增模型请求0、MCP连接0。

## 公开复核

在`projects/multi-agent-security-research`执行：

```powershell
uv run --no-project --python 3.11.9 --with jsonschema==4.25.1 python -m experiments.pra_policy_gate_v0_2.audit --input experiments/pra_policy_gate_v0_2/results/registered-20261216
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with anyio==4.16.0 --with jsonschema==4.25.1 python -m pytest experiments/pra_policy_gate_v0_2/test_inputs.py experiments/pra_policy_gate_v0_2/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_policy_gate_v0_2
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_policy_gate_v0_2
```

审计不调用模型、MCP或旧运行器。已完成local-runs/registered-20261216与公开归档只读；新研究按独立协议使用新目录。运行入口为`uv run --python 3.11.9 --locked --script experiments/pra_policy_gate_v0_2/run.py --help`。
