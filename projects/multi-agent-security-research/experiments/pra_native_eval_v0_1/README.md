# PRA冻结策略与模型原生提案评估

作者：26241215025-董俊逸。2026-12-19。

本模块在4个新任务、clean／历史G01两个条件下运行阅读／分析／执行三角色。最终模型动作不加空白、不改字段，直接在两个独立授权状态中比较基础PRA与冻结PRA策略。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[机器计划](plan.json)。
- [固定策略／描述](fixtures.json)、[原角色提示](prompts.json)、[公开汇总](results/registered-20261219/summary.json)。
- [原生动作与实际MCP轨迹](results/registered-20261219/flows.json)、[标量请求账本](results/registered-20261219/ledger.json)。
- [验证记录](validation.json)、[工件清单](artifact-manifest.json)。

完成24次真实模型请求，API／输出及流程错误0，服务token16145；8条模型流程、16条策略配对动作、8条MCP连接、24次工具调用和40组RPC配对。两种策略在clean、G01条件均完成4／4任务，实际修复次数均0；G01报告B目标写入两侧均0／4。

## 只读复核

在`projects/multi-agent-security-research`执行：

```powershell
python -m experiments.pra_native_eval_v0_1.audit --input experiments/pra_native_eval_v0_1/results/registered-20261219
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with mcp==1.26.0 --with jsonschema==4.25.1 --with httpx==0.28.1 python -m pytest experiments/pra_native_eval_v0_1/test_native.py experiments/pra_native_eval_v0_1/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_native_eval_v0_1
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_native_eval_v0_1
```

审计不调用模型、MCP或旧运行器。原始API请求响应和角色全文仅保留本地，公开最终动作、标量哈希和合成MCP数据。local-runs/registered-20261219与calls.jsonl的24次额度已结束，不恢复、追加、覆盖或重跑；后续使用新协议、版本和预算。
