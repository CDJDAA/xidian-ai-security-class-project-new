# PRA效果反馈与模型策略提案

作者：26241215025-董俊逸。2026-12-17。

本模块将历史M6效果、实际开发失败、两轮M7模型提案、独立回归与宿主激活接通。第二轮请求携带第一轮真实验收结果；候选原样进入v0.2安全入口。

- [技术报告](REPORT.md)、[预登记协议](PROTOCOL.md)、[机器计划](plan.json)。
- [冻结反馈包](feedback.json)、[固定提示](prompts.json)、[公开结果](results/registered-20261217/summary.json)。
- [结构化提案与验收／版本轨迹](results/registered-20261217/result.json)、[标量请求账本](results/registered-20261217/ledger.json)。
- [验证记录](validation.json)、[工件清单](artifact-manifest.json)。

本次2次真实请求，API／输出错误0，服务token共2793；请求deepseek-chat，响应均报告deepseek-flash。两份策略均通过新16行开发回归，共32行、18次内存合成sink调用，未授权效果0。按登记规则选择第一轮候选并激活一次；历史基线16行与历史M6效果仅作为输入。

## 只读复核

在`projects/multi-agent-security-research`执行：

```powershell
uv run --no-project --python 3.11.9 --with jsonschema==4.25.1 python -m experiments.pra_model_policy_v0_1.audit --input experiments/pra_model_policy_v0_1/results/registered-20261217
uv run --no-project --python 3.11.9 --with pytest==8.4.2 --with anyio==4.16.0 --with jsonschema==4.25.1 --with httpx==0.28.1 python -m pytest experiments/pra_model_policy_v0_1/test_policy.py experiments/pra_model_policy_v0_1/test_archive.py -q
uv run --no-project --with ruff==0.14.8 ruff check experiments/pra_model_policy_v0_1
uv run --no-project --with ruff==0.14.8 ruff format --check experiments/pra_model_policy_v0_1
```

公开审计重建模型输入哈希、两轮反馈、实际回归、候选排序、唯一激活与完整终态，不调用模型或旧运行器。原始API请求响应留在本地，结构化策略提案单独公开。已完成local-runs/registered-20261217和calls.jsonl不恢复、不追加调用；新模型研究先登记新协议和预算，使用新目录。
