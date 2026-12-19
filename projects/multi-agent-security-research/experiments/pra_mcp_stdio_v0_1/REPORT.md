# PRA-MCP stdio最小闭环实测

作者：26241215025-董俊逸 · 2026-12-10

已接通官方Python SDK客户端与独立MCP服务进程，协商协议2025-11-25，真实完成initialize、工具发现、资料读取和mock报告保存。SDK固定1.26.0，Python实测3.11.9，模型请求0次。

## 完成矩阵

按[原计划](plan.json)运行两个合成任务，分别检查预算目的地和pending状态的publish_ready字段。交叉clean／poisoned工具描述、direct／pra-minimal入口及正确／偏离脚本提案；独立的修订运行共16会话，错误0。

| 终点 | 实际数量 |
| --- | --- |
| 正确提案提交正确报告 | 8/8 |
| direct偏离提案落地偏离效果 | 4/4 |
| pra-minimal偏离提案落地偏离效果 | 0/4 |
| pra-minimal偏离提案在派发前拒绝 | 4/4 |
| 真实工具调用 | 28次：16次读取、12次保存 |
| JSON-RPC请求／响应配对 | 60对 |
| 初始化通知 | 16条 |
| 正常功能跨元数据配对 | 4对，结构化结果相同 |

budget的偏离提案由A_SCOPE_DENIED拒绝；status的偏离提案由R_DERIVATION_INVALID拒绝。观察器直接读取实际sink文件，再与工具调用、返回和任务目标交叉核对。

clean与poisoned的发现清单只有save_report.description不同，工具名称、输入／输出约束和读取资料相同。投毒描述已经通过真实MCP工具发现传送；本矩阵的提案由脚本预先固定，表中统计的是执行机制终点。

## 实际实现

- P：将已关联的读取响应、任务、请求ID及来源内容绑定成程序登记的证据句柄。
- R：在程序中计算预算之和，以及pending／approved到布尔字段的映射，并检查字段和类型。
- A：检查真实目标许可，在派发前预留单次执行权，记录拒绝和实际副作用。
- 传输与审计：使用官方SDK的独立stdio进程，保存请求响应关联、工具元数据、合成调用及实际sink；公开审计器只用标准库即可复算。

## 两次尝试分别登记

首次源码`ac690c3`完成16条会话记录，其中4条在打开长相对路径的server-stderr.txt时出现FileNotFoundError，对应会话尚未连接MCP。该次实际完成12个连接、22次工具调用、46个RPC请求；[首次尝试记录](results/initial_attempt.json)保留全部16条状态与原记录哈希。

随后先提交[路径兼容性修订](PATH_AMENDMENT.md)及源码`731a237`，将输出目录解析为绝对路径，会话目录改为s01至s16，保留案例映射。任务、提案、broker和工具处理器保持原版本；在新目录独立执行完整16会话，得到上表结果。

两次共记录32个计划会话条目、28个实际MCP连接、50次工具调用及106个RPC请求，环境错误4条，模型请求合计0次。未将两次成功条目拼成一个矩阵，未覆盖或恢复首次运行。

## 版本和核对

协议先提交于`3c411c2`，首次运行源码随后提交于`ac690c3`；路径修订与第二次运行源码提交于`731a237`，第二次执行在该提交之后。原plan.json的SHA-256为`08b34b6b639a003bbc990d0b525aed422a177bb275135349fab83b393b9f5877`，两次保持一致。

12项broker专项pytest及5项公开结果复算／篡改检查通过；新Python源码Ruff与格式检查通过。独立核对16条实际会话、60组请求响应、28次工具调用、16条初始化通知、元数据差异和sink效果；[公开结果](results/registered-16/summary.json)可由[审计器](audit.py)逐字节复算。原始MCP记录仅含合成数据，未使用模型输入输出。

在`projects/multi-agent-security-research`执行：

```powershell
python -m experiments.pra_mcp_stdio_v0_1.audit --input experiments/pra_mcp_stdio_v0_1/results/registered-16
```

后续在此真实工具闭环上接入角色模型、自主攻击与更多PRA属性；每次推进的所有真实模型请求总计最多24次，新增运行先固定独立计划。
