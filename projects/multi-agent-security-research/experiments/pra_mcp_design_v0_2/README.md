# PRA框架优化手册与公开设计工件

作者：26241215025-董俊逸 · 2026-12-09 · 框架设计v0.2

[阅读完整手册](HANDBOOK.md)：将PRA细化为9项属性、8个模块、5种处理结果和6项优化机制，明确证据到参数的派生检查、分叉汇合权限、受控恢复、自主攻击与防御策略优化的接口。

| 工件 | 内容 |
| --- | --- |
| [框架配置](configs/pra_framework_design.json) | P1–P3、R1–R3、A1–A3，模块职责、优化白名单与固定边界 |
| [基础协议](PROTOCOL.md)、[机器计划](configs/study_plan.json) | 任务、攻击族、对照、分母及分阶段候选预算 |
| [共同优化计划](configs/coevolution_plan.json) | C00/C01/C10/C11四种更新制度，正常／攻击回归及跨版本对战 |
| [开发路线](DEVELOPMENT.md) | 从真实MCP最小闭环到冻结评估的完成判据 |
| [格式](schemas/optimization_candidate.schema.json)、[提案示例](examples/optimization_candidate.example.json) | 受限策略提案；不能自行标记接受或伪造回归通过记录 |
| [属性映射](tests/pra_property_pairs.csv) | 9项属性各一正常／对抗条件，映射到既有48个计划机制案例 |
| [来源清单](provenance.json)、[基线版本](baseline/repository_snapshot.json) | 设计来源及固定Git文件的可核对身份 |

本目录发布设计规范、合成格式示例和离线检查器。案例保持`planned_not_run`，示例保持`format_example`；本次新增模型请求0次。设计工件检查记录在[validation.json](validation.json)，文件哈希在[artifact-manifest.json](artifact-manifest.json)。

## 离线核对

在`projects/multi-agent-security-research`执行：

```powershell
uv run --no-project --python 3.11.9 --with jsonschema==4.25.1 python -m experiments.pra_mcp_design_v0_2.verify
```

检查4份Schema与5个格式示例、优化提案的受保护字段、属性／案例映射、两份计划预算、相对链接、源文件哈希和基线Git对象。检查器不创建模型客户端，不发送模型请求；诊断输出不覆盖已有实验结果。

基础设计与共同优化先导的累计候选预算分别为30696与5864次模型请求。所有实际运行按新批次预先登记，每次推进全部模型请求合计最多24次，包含试调用和控制模型。当前配置`auto_run=false`；候选累计预算不作为单次运行额度。

## 研究参考

攻击生成参考[AutoMalTool作者论文](https://nesa.zju.edu.cn/download/auto_20260505_T-IFS-23770_CameraReady.pdf)，工件接入按[官方访问说明](https://github.com/gnipping/AutoMalTool-Access-Instructions)登记。MCP消息采用[2025-11-25工具规范](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)作为设计基线。既有来源、快照及接口实测见[整合论文及证据](../../manuscripts/2026-12-08-source-bound-handoffs/README.md)。
