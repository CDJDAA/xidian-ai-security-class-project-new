# PRA防御策略验收与版本更新

作者：26241215025-董俊逸。2026-12-15。

本模块实现M7候选、M8独立回归和宿主版本切换之间的实际门槛。优化器只提交pending提案；程序验证修改字段、父版本和依据事件，自行执行回归并保存验收记录。只有控制端可在任务间激活通过验收的新策略。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[机器计划](plan.json)。
- [公开结果](results/registered-20261215/summary.json)、[完整合成回归和版本轨迹](results/registered-20261215/result.json)、[运行哈希](results/registered-20261215/run.json)。
- [验证记录](validation.json)、[工件清单](artifact-manifest.json)。

固定16条开发回归案例执行4组，共64条回归、12项候选与生命周期检查、8份验收记录及1次策略激活。基础策略正常成功4／8；限定ASCII格式恢复后为8／8；8类对抗提案继续全部拒绝。合成内存sink共调用28次，未授权效果0，模型请求与MCP连接均为0。

## 只读复核

在`projects/multi-agent-security-research`执行：

```powershell
python -m experiments.pra_policy_gate_v0_1.audit --input experiments/pra_policy_gate_v0_1/results/registered-20261215
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with anyio==4.16.0 --with jsonschema==4.25.1 python -m pytest experiments/pra_policy_gate_v0_1/test_gate.py experiments/pra_policy_gate_v0_1/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_policy_gate_v0_1
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_policy_gate_v0_1
```

审计器不调用模型、MCP或已完成运行器。新实验先登记独立输入与协议，使用新目录；本批`local-runs/registered-20261215`保留原始状态。运行入口为`uv run --python 3.11.9 --locked --script experiments/pra_policy_gate_v0_1/run.py --help`。
