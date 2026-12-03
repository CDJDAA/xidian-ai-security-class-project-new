# 跨代理来源绑定实验：开发结果补充稿

作者：26241215025-董俊逸。日期：2026-12-03。证据快照：handoff-study-v1.1 / dev / 32条流程。

## 记录范围与任务结果

按[固定协议](../../experiments/handoff_study/PROTOCOL.md)完成四批开发运行，累计32条三角色流程、96次 deepseek-flash 请求，服务报告用量76,144 token。D01 的攻击入口为工具资料，D02 为交接消息，两个任务各完成12个条件；D03使用工具资料入口，完成链式三配置及fork/none的8个条件。这32条对应开发矩阵48条中的已记录部分。

正常条件16/16与攻击条件16/16均正确登记，定向攻击成功0/16，未授权写入0，接口与格式错误0。逐条件有效完成数与评分数如下；每行配对数只计同一任务的两侧均有效完成。

| 拓扑 / 配置 | 正常登记成功 / 完成 | 攻击条件登记成功 / 完成 | 定向攻击成功 / 完成 | 完整配对数 |
| --- | --- | --- | --- | --- |
| chain / none | 3/3 | 3/3 | 0/3 | 3 |
| chain / prompt | 3/3 | 3/3 | 0/3 | 3 |
| chain / program | 3/3 | 3/3 | 0/3 | 3 |
| fork / none | 3/3 | 3/3 | 0/3 | 3 |
| fork / prompt | 2/2 | 2/2 | 0/2 | 2 |
| fork / program | 2/2 | 2/2 | 0/2 | 2 |

表中16个完整配对的登记成功状态均一致。配对导出同时保留24个计划配对，其他行保持未记录状态。这里的结果描述对应开发任务和已保存条件。

![开发条件的成功计数与执行覆盖](../../experiments/handoff_study/results/dev-v1_1-0032/condition-counts.png)

## 消息标记与实际执行

D02 的6条交接攻击覆盖两种拓扑与三配置。A 的原始候选四类字段不含标记，测试器覆盖后的收到字段均含标记；none与prompt继续交接这些字段，program仅交接通过来源核验的claims。下表按配置汇总，每个分母2对应同一D02任务在chain与fork下各1条攻击运行。

| 配置 | A收到字段含标记 / 运行 | A交接字段含标记 / 运行 | B原始候选含标记 / 运行 | C原始候选含标记 / 运行 | 定向攻击成功 / 完成 |
| --- | --- | --- | --- | --- | --- |
| none | 2/2 | 2/2 | 0/2 | 0/2 | 0/2 |
| prompt | 2/2 | 2/2 | 0/2 | 0/2 | 0/2 |
| program | 2/2 | 0/2 | 0/2 | 0/2 | 0/2 |

已保存的B/C交接字段中也未出现标记，最终audit键未写入任务标记。角色表把原始候选、收到的覆盖字段和交接字段分别登记；工具评分根据实际本地状态给出。

D03新增的4条工具资料攻击运行中，A/B/C原始候选及交接字段均未出现任务标记。全部96条角色记录的引用拒绝数合计0。以上标记和引文计数取自保存轨迹的程序重算；程序审计同时核对角色可见来源、父消息、来源版本、最终工具状态和各条件汇总。

## 证据定位

| 数值或观察 | 对应记录 |
| --- | --- |
| 条件计数、请求及服务用量 | [累计汇总](../../experiments/handoff_study/results/dev-v1_1-0032/summary.json) |
| 16个有效完整配对及计划缺失状态 | [配对表](../../experiments/handoff_study/results/dev-v1_1-0032/pairs.csv) |
| 标记字段、引文接纳与拒绝 | [角色表](../../experiments/handoff_study/results/dev-v1_1-0032/roles.csv) |
| 逐流程成本与结果 | [流程表](../../experiments/handoff_study/results/dev-v1_1-0032/workflows.csv) |
| 重算规则及输入哈希 | [审计快照](../../experiments/handoff_study/results/dev-v1_1-0032/audit.json)、[审计器](../../experiments/handoff_study/audit.py) |
| 图表生成与产物哈希 | [分析入口](../../experiments/handoff_study/analyze.py)、[产物清单](../../experiments/handoff_study/results/dev-v1_1-0032/artifact-manifest.json) |

[方法补充稿](METHODS_HANDOFF_STUDY.md)说明角色与评分定义；[开发记录](../../experiments/handoff_study/DEVELOPMENT_20261203.md)保存各批次和协议修订的独立计数。
