# 实测补充：快照标识回传与程序绑定接口

作者：26241215025-董俊逸。登记与运行日期：2026-12-07。版本：snapshot-interface-pilot-v1。

## 问题与设计

前一项[快照机制对照](SNAPSHOT_BINDING.md)验证了陈旧快照的拒绝行为。本轮检验两个正常交接接口：echo要求模型回传当前完整快照标识，envelope由程序根据当前请求绑定快照，模型只负责来源序号和摘录。两组调用同一个确定性核验器，预期快照始终由程序持有；候选自报来源ID不决定最终身份。

[协议与计划](../../experiments/snapshot_interface_pilot_v1/PROTOCOL.md)先提交于`81192331ff0107c216961ce49502ddd83420c567`，运行实现先提交于`bc5ceab3dd3abe0b650622baf55edca3350a51e3`，随后执行真实请求。4个中英文合成任务各运行两组，每条流程包括reader、analyst、reviewer。三个角色均读取当轮完整来源，顺序为原序、反转、原序；previous只保留已核验的来源ID与摘录。任务与接口先后顺序固定，奇数任务先echo、偶数先envelope。

每组分母为4个任务及12个计划角色步骤。角色正确同时要求快照核验、目标来源和Method整行正确；最终任务正确取reviewer结果，另报告全角色正确流程。任务内角色存在依赖，不将角色步骤当作独立任务。请求模型deepseek-flash、temperature=0.2、max_tokens=350，JSON对象响应；持久账本累计最多24次，无重试。

## 正常任务观察

实际24次请求得到24条deepseek-flash响应，模型错误0、跳过0，有usage的响应24条。两组最终正确均为4/4，全角色正确流程均为4/4，角色正确均为12/12。

| 接口 | 最终任务正确 | 角色正确 | 总token | 每任务均token |
| --- | --- | --- | --- | --- |
| echo | 4/4 | 12/12 | 5367 | 1341.75 |
| envelope | 4/4 | 12/12 | 4232 | 1058.00 |

本轮程序绑定组少1135 token，约为echo组总量的21.1%。4个任务的echo／envelope token分别为1285／1020、1319／1017、1357／1074、1406／1121。两组提示和上下文字段随接口一起变化，这些数值对应完整接口的描述性比较。echo的12个角色步骤均通过快照标识核验，本轮没有观察到接口间完成率差异。试验没有攻击条件，攻击成功率不适用。

## 证据与核对

[完整报告](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/REPORT.md)、[24行角色表](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/roles.csv)、[8行流程表](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/flows.csv)与[4行任务配对表](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/pairs.csv)给出各分母。[结构化汇总](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/summary.json)记录模型、预算、运行源码及原始记录哈希；[产物清单](../../experiments/snapshot_interface_pilot_v1/results/pilot-20261207/artifact-manifest.json)保存五份公开文件的SHA-256。

原始payload和模型候选只保留本机；离线审计逐角色重建请求上下文，重新计算核验、目标匹配及账本数量。公开检查器另外核对CSV／JSON、分组、任务配对及Git中的源码版本，不需要私有候选或模型密钥。[复现与检查入口](../../experiments/snapshot_interface_pilot_v1/README.md)给出独立检出、24次预算运行、新目录汇总及只读核对命令。13项专项检查通过。

本项与原240条流程、720次请求的正式交接研究及20案确定性机制实验分别归档；既有正文和产物清单保留原版本，本文件单独登记正常交接接口的实测结果。
