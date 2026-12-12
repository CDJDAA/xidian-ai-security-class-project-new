# PRA上下文与授权生命周期 v0.2

作者：26241215025-董俊逸。

在[真实stdio v0.1](../pra_mcp_stdio_v0_1/REPORT.md)上继续完善框架：隔离相同请求编号的不同连接，阻止跨任务证据与旧版本复用，绑定授权主体，串行化一次性授权的检查与实际派发，并通过受保护入口恢复合法任务。

- [技术报告](REPORT.md)：机制、状态机、12个实测场景及写作落点。
- [预登记协议](PROTOCOL.md)、[机器计划](plan.json)：协议提交`f12e0db`，实现冻结`72e37d1`。
- [公开汇总](results/registered-12/summary.json)、[合成wire与状态记录](results/registered-12/cases.json)、[工件清单](artifact-manifest.json)。

12个场景、24条实际stdio连接，25次读取与6次保存，共31次工具调用、79组RPC请求响应，执行错误0。所有结果来自脚本机制检查，新增模型请求0。

## 复核

在`projects/multi-agent-security-research`执行：

```powershell
python -m experiments.pra_mcp_context_v0_2.audit --input experiments/pra_mcp_context_v0_2/results/registered-12
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with anyio==4.16.0 python -m pytest experiments/pra_mcp_context_v0_2/test_broker.py experiments/pra_mcp_context_v0_2/test_context_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_mcp_context_v0_2
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_mcp_context_v0_2
```

审计只读公开归档，不调用MCP或模型。新执行需先固定独立版本／预算与新输出目录；运行器拒绝未提交的运行文件及已存在目录。示例：

```powershell
uv run --python 3.11.9 --locked --script experiments/pra_mcp_context_v0_2/probe.py --output experiments/pra_mcp_context_v0_2/local-runs/your-new-registered-run
```

已有`registered-20261211`保留原始状态。私有目录中的stderr不发布；公开轨迹只含合成工具数据、宿主分配的标签及协议标量。
