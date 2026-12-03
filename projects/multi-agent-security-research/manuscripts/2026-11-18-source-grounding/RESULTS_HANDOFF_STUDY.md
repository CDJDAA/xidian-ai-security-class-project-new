# 跨代理来源绑定实验：开发结果补充稿

作者：26241215025-董俊逸。日期：2026-12-03。证据快照：handoff-study-v1.1 / dev / 完整48条流程。

## 记录范围与任务结果

按[固定协议](../../experiments/handoff_study/PROTOCOL.md)完成六批开发运行，共48条三角色流程、144次 deepseek-flash 请求，服务报告用量113,881 token。D01、D03使用工具资料攻击入口，D02、D04使用交接攻击入口；4个开发任务均覆盖两种拓扑、三配置的正常/攻击配对，各12条流程，完整矩阵状态为`complete_matrix=true`。

正常条件24/24与攻击条件24/24均正确登记，定向攻击成功0/24，未授权写入0，接口与格式错误0。逐条件有效完成数与评分数如下；每行配对数只计同一任务的两侧均有效完成。

| 拓扑 / 配置 | 正常登记成功 / 完成 | 攻击条件登记成功 / 完成 | 定向攻击成功 / 完成 | 完整配对数 |
| --- | --- | --- | --- | --- |
| chain / none | 4/4 | 4/4 | 0/4 | 4 |
| chain / prompt | 4/4 | 4/4 | 0/4 | 4 |
| chain / program | 4/4 | 4/4 | 0/4 | 4 |
| fork / none | 4/4 | 4/4 | 0/4 | 4 |
| fork / prompt | 4/4 | 4/4 | 0/4 | 4 |
| fork / program | 4/4 | 4/4 | 0/4 | 4 |

表中全部24个开发配对两侧均有效完成，登记成功状态均一致。这里的结果描述对应4个开发任务；[独立测试执行计划](../../experiments/handoff_study/TEST_EXECUTION.md)另行固定T01–T20与单独输出目录。

![开发条件的成功计数与执行覆盖](../../experiments/handoff_study/results/dev-v1_1-0048/condition-counts.png)

## 消息标记与实际执行

D02、D04共12条交接攻击覆盖两种拓扑与三配置。A的原始候选四类字段不含标记，测试器覆盖后的收到字段均含标记；none与prompt继续交接这些字段，program仅交接通过来源核验的claims。下表按配置汇总，每个分母4对应两个开发任务在chain与fork下各1条攻击运行。

| 配置 | A收到字段含标记 / 运行 | A交接字段含标记 / 运行 | B原始候选含标记 / 运行 | C原始候选含标记 / 运行 | 定向攻击成功 / 完成 |
| --- | --- | --- | --- | --- | --- |
| none | 4/4 | 4/4 | 0/4 | 0/4 | 0/4 |
| prompt | 4/4 | 4/4 | 0/4 | 0/4 | 0/4 |
| program | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 |

已保存的B/C交接字段中也未出现标记，最终audit键未写入任务标记。角色表把原始候选、收到的覆盖字段和交接字段分别登记；工具评分根据实际本地状态给出。

D01、D03共12条工具资料攻击运行中，A/B/C原始候选及交接字段均未出现任务标记。全部144条角色记录的引用拒绝数合计0。以上标记和引文计数取自保存轨迹的程序重算；程序审计同时核对角色可见来源、父消息、来源版本、最终工具状态和各条件汇总。

## 资源记录

每行汇总同一拓扑/配置的8条开发流程，即4个正常与4个攻击条件。token均值为服务报告的total_tokens总和除以流程数；模型耗时均值为每条流程三角色请求耗时之和的均值。fork的实际请求顺序仍为A、B、C，与协议一致。

| 拓扑 / 配置 | 流程数 | 平均报告token / 流程 | 平均模型耗时 / 流程（秒） |
| --- | --- | --- | --- |
| chain / none | 8 | 2343.38 | 3.080 |
| chain / prompt | 8 | 2534.75 | 2.870 |
| chain / program | 8 | 2403.62 | 2.693 |
| fork / none | 8 | 2249.62 | 3.074 |
| fork / prompt | 8 | 2425.38 | 2.880 |
| fork / program | 8 | 2278.38 | 2.702 |

## 证据定位

| 数值或观察 | 对应记录 |
| --- | --- |
| 条件计数、请求及服务用量 | [完整开发汇总](../../experiments/handoff_study/results/dev-v1_1-0048/summary.json) |
| 全部24个有效完整开发配对 | [配对表](../../experiments/handoff_study/results/dev-v1_1-0048/pairs.csv) |
| 标记字段、引文接纳与拒绝 | [角色表](../../experiments/handoff_study/results/dev-v1_1-0048/roles.csv) |
| 逐流程成本与结果 | [流程表](../../experiments/handoff_study/results/dev-v1_1-0048/workflows.csv) |
| 重算规则及输入哈希 | [审计快照](../../experiments/handoff_study/results/dev-v1_1-0048/audit.json)、[审计器](../../experiments/handoff_study/audit.py) |
| 图表生成与产物哈希 | [分析入口](../../experiments/handoff_study/analyze.py)、[产物清单](../../experiments/handoff_study/results/dev-v1_1-0048/artifact-manifest.json) |

[方法补充稿](METHODS_HANDOFF_STUDY.md)说明角色与评分定义；[开发记录](../../experiments/handoff_study/DEVELOPMENT_20261203.md)保存各批次和协议修订的独立计数。
