# PRA-MCP真实stdio最小闭环

作者：26241215025-董俊逸 · 2026-12-10

[实测报告](REPORT.md) · [16会话公开结果](results/registered-16/summary.json) · [路径兼容性修订](PATH_AMENDMENT.md)

修订运行已完成16会话、28次真实工具调用和60组RPC请求响应，错误0；8个正确提案均落地，4个偏离提案在pra-minimal派发前拒绝。首次环境尝试另行登记，模型请求合计0次。

本模块连接官方MCP Python SDK客户端与独立服务进程，执行工具发现、资料读取、报告保存和实际副作用核对。两个合成任务分别检查预算目的地和状态字段派生，按[登记协议](PROTOCOL.md)及[16会话计划](plan.json)比较元数据与执行入口。

`broker.py`实现当前任务证据绑定、两种有类型字段派生和目标／单次授权检查；`server.py`在clean／poisoned描述下保持相同处理器与合成数据；`audit.py`独立重算实际sink、RPC请求响应和结果。测试提案由脚本固定，模型请求预算为0。

## 执行与核对

在`projects/multi-agent-security-research`运行；依赖由PEP 723元数据和`probe.py.lock`固定：

```powershell
uv run --python 3.11.9 --locked --script experiments/pra_mcp_stdio_v0_1/probe.py --output experiments/pra_mcp_stdio_v0_1/local-runs/my-run
python -m experiments.pra_mcp_stdio_v0_1.audit --input experiments/pra_mcp_stdio_v0_1/local-runs/my-run --output experiments/pra_mcp_stdio_v0_1/local-runs/my-public
python -m experiments.pra_mcp_stdio_v0_1.audit --input experiments/pra_mcp_stdio_v0_1/local-runs/my-public
```

运行目录与导出目录均须不存在，不覆盖已有结果。每个会话30秒上限，异常留在记录中；先提交协议及运行源码，再按固定提交执行。公开轨迹只含合成MCP任务，不含模型输入输出、密钥或私人资料。

## 源码检查

```powershell
uv run --no-project --python 3.11.9 --with pytest==8.4.2 python -m pytest experiments/pra_mcp_stdio_v0_1/test_broker.py experiments/pra_mcp_stdio_v0_1/test_public.py -q
```

专项回归覆盖跨上下文句柄、字段类型、错误派生、来源变动、目的地范围、授权消耗与提案自报权限。标准库审计器可在无需SDK和模型密钥的环境复算已发布结果。

实现依据：[固定SDK版本](https://pypi.org/project/mcp/1.26.0/)、[MCP初始化生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)、[stdio传输](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)。框架完整设计见[PRA手册](../pra_mcp_design_v0_2/HANDBOOK.md)。
