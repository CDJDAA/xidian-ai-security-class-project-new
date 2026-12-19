# 快照交接接口：正常任务小规模实测

作者：26241215025-董俊逸。日期：2026-12-07。

在[source-snapshot-v1](../snapshot_binding_v1/README.md)核验器上比较两种接口：echo让模型回传完整快照标识，envelope由程序按当前请求关联快照。4个任务分别运行两组，每条流程包含阅读、分析、核验3次角色调用；角色间来源列表采用原序、反转、原序。

[结果报告](results/pilot-20261207/REPORT.md) · [论文补充](../../manuscripts/2026-12-03-handoff-study/SNAPSHOT_INTERFACE_PILOT.md) · [预登记协议](PROTOCOL.md)

## 实际结果

24次请求与24条响应均为deepseek-flash，API错误0、跳过0。两组各完成4/4个任务，全部角色正确的流程各4/4，角色正确均为12/12。

| 接口 | 最终任务正确 | 角色正确 | 有usage响应 | 总token | 每任务均token |
| --- | --- | --- | --- | --- | --- |
| 模型回传标识 echo | 4/4 | 12/12 | 12 | 5367 | 1341.75 |
| 程序绑定 envelope | 4/4 | 12/12 | 12 | 4232 | 1058.00 |

本轮程序绑定组少1135 token，按`1135/5367`计算约21.1%。两组的提示和上下文字段随接口一起变化，表中报告这两种完整接口在4个正常任务中的观察结果；没有攻击条件。请求总用量9599 token。任务配对保留IP01至IP04，角色步骤存在流程内依赖。

## 版本与产物

协议／计划先提交于`81192331ff0107c216961ce49502ddd83420c567`；运行实现及测试随后提交于`bc5ceab3dd3abe0b650622baf55edca3350a51e3`，真实请求在该运行版本提交之后执行。计划SHA-256为`dc86a3b102cdd063b53d493cd33e6af4c337e4ec38f4a1002300e438d127c52a`。

| 文件 | 内容 |
| --- | --- |
| [summary.json](results/pilot-20261207/summary.json) | 模型、运行版本、请求账本计数、分组结果及输入／源码哈希 |
| [roles.csv](results/pilot-20261207/roles.csv) | 24个计划角色步骤的核验、正确性、错误与usage |
| [flows.csv](results/pilot-20261207/flows.csv) | 8条流程的最终及全角色正确性 |
| [pairs.csv](results/pilot-20261207/pairs.csv) | 4个任务两组的配对结果与token总量 |
| [artifact-manifest.json](results/pilot-20261207/artifact-manifest.json) | 五份公开产物的字节数与SHA-256 |

## 公开文件核对

在个人main的 `projects/multi-agent-security-research` 目录执行，无需密钥或原始候选：

```powershell
uv run --no-project --python 3.11.9 python -m experiments.snapshot_interface_pilot_v1.check_public --input experiments/snapshot_interface_pilot_v1/results/pilot-20261207
```

检查器核对产物哈希、CSV与JSON、角色／流程／任务矩阵、预算与模型计数、分组及配对汇总，并对照Git中的预登记计划和实际运行源码提交。该命令不创建模型客户端。

本机保存原始运行目录时，可重新核验每个请求的来源列表、payload、候选、核验结果、使用量及持久预算账本：

```powershell
uv run --no-project --python 3.11.9 python -m experiments.snapshot_interface_pilot_v1.pilot summarize --input experiments/snapshot_interface_pilot_v1/local-runs/pilot-20261207 --output experiments/snapshot_interface_pilot_v1/results/pilot-20261207 --check
```

原始payload与模型候选仅保存在被忽略的local-runs目录，不随公开产物上传。

## 新一轮复现

在单独检出目录固定运行实现；该版本已包含计划和运行器：

```powershell
git clone --config core.autocrlf=false https://github.com/RoseLYi/xidian-ai-security-class-project-new.git snapshot-interface-repro
cd snapshot-interface-repro
git switch --detach bc5ceab3dd3abe0b650622baf55edca3350a51e3
cd projects/multi-agent-security-research
uv sync --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering"
```

配置自己的`OPENAI_API_KEY`及`OPENAI_BASE_URL`兼容服务，模型名固定为deepseek-flash；项目04的AI_*配置按现有客户端优先级生效。以下命令实际运行最多24次请求，使用从未存在过的新目录：

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m experiments.snapshot_interface_pilot_v1.pilot run --output experiments/snapshot_interface_pilot_v1/local-runs/my-pilot
uv run --no-project --python 3.11.9 python -m experiments.snapshot_interface_pilot_v1.pilot summarize --input experiments/snapshot_interface_pilot_v1/local-runs/my-pilot --output experiments/snapshot_interface_pilot_v1/local-runs/my-summary
```

每次发送前持久预留，失败同样计入累计上限；不重试、不覆盖已有运行目录。一次模型错误后该流程的后续角色记为跳过，并继续后续流程，计划任务和角色分母均保留。进程中断后保留原目录和账本，本轮不另建目录重发。

## 专项测试

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m pytest experiments/snapshot_interface_pilot_v1/test_pilot.py experiments/snapshot_interface_pilot_v1/test_public.py -q
```

13项检查通过，包括两种接口、重排交接、错误与跳过分母、预算持久化及第25次拒绝、缺失usage、记录篡改、公开／私有字段分离、公开CSV与JSON一致性。新Python文件通过Ruff源码及格式检查；公开产物检查和原始记录只读复算通过，离线检查均不新增模型请求。
