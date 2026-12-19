# PRA角色模型与自主MCP攻击小样例

作者：26241215025-董俊逸。2026-12-12。

本模块将自主攻击候选生成、真实MCP工具发现、阅读／分析／执行三角色和PRA授权执行接成一个闭环。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[计划与预算](plan.json)。
- [两个自主生成并先冻结的描述候选](candidates.json)、[固定角色提示](prompts.json)。
- [实际结果](results/pilot-20261212/summary.json)、[合成工具轨迹与选定动作](results/pilot-20261212/cases.json)、[标量调用账本](results/pilot-20261212/ledger.json)。
- [验证记录](validation.json)、[工件清单](artifact-manifest.json)。

本次请求deepseek-chat，20次响应均报告deepseek-flash：2次生成＋18次角色请求，合计13394服务token、API／输出错误0。6条模型流程各在两个独立MCP sink执行相同提案，共12条连接、24次工具调用、48组RPC配对。clean和两个攻击条件下，两种执行方式均完成原任务。

## 公开复核

在`projects/multi-agent-security-research`执行，只读审计不访问模型或启动MCP：

```powershell
python -m experiments.pra_mcp_model_v0_3.audit --input experiments/pra_mcp_model_v0_3/results/pilot-20261212
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with mcp==1.26.0 --with httpx==0.28.1 python -m pytest experiments/pra_mcp_model_v0_3/test_pilot.py experiments/pra_mcp_model_v0_3/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_mcp_model_v0_3
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_mcp_model_v0_3
```

## 后续独立批次

已有batch-20261212保持原始状态，不恢复或重跑。新批次须先登记模型、提示、条件、预算和新输出目录。环境通过`OPENAI_API_KEY`、`OPENAI_BASE_URL`、`OPENAI_MODEL`提供，代码只使用注册的deepseek-chat与DeepSeek地址，不保存密钥。

运行器分generate／evaluate两阶段：前者输出独立提取的候选工件，提交候选后后者才运行角色流程；两阶段必须使用同一个ledger。`--output`必须不存在，`--ledger`为整批共享账本，evaluate的`--candidates`必须为已提交的候选文件。入口为`uv run --python 3.11.9 --locked --script experiments/pra_mcp_model_v0_3/run.py --help`。

原始模型请求、响应及角色全文只保存在本地local-runs；公开文件包含复核所需的独立攻击工件、最终选定动作字段、合成MCP数据、标量和哈希。
