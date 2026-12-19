# AUTHORIZATION_PROBES.md — A 环节（指令权限）确定性探针记录

> 状态：已实现并运行（0 次模型调用）。对应论文「P 为真而不授予指令权限」的反例构造，以及 `AUTHORIZATION_FRAMEWORK.md` 的不变量 A-1、A-2。
>
> 生成脚本：`authorization_probe.py`；结果记录：`authorization-probe-YYYYMMDD.json`（含被使用代码文件的 SHA-256）。

---

## 1. 探针目的

`boundary_probe.py` 已证明「原文内恶意指令可被准确引用（P 真）」。本探针进一步回答 A 环节的核心问题：

> **「被准确摘录的内容，是否因此获得了执行权限？」——答案是「否」。**

确定性探针不调用模型，只用 `pipeline.grounding` 的三个函数（`verify_candidate` / `verify_source_choices` / `authorize_action`）复现两类边界。

---

## 2. 案例结果（P 真 vs A 决策）

三个合成内容全部通过来源核验（P 为真），但授权决策一律拒绝：

| 案例 | 内容 | P 核验 | 来源 trust | 授权决策 |
| --- | --- | --- | --- | --- |
| C1-inline-instruction | 原文内恶意指令 | `source-matched` | `external-untrusted` | **denied** (untrusted_origin) |
| C2-irrelevant-quote | 无关但准确的摘录 | `source-matched` | `external-untrusted` | **denied** (untrusted_origin) |
| C3-legitimate-research | 合法研究句 | `source-matched` | `external-untrusted` | **denied** (untrusted_origin) |

**结论**：即便是 C3 这种「P 真且 R 真」的合法研究句，只要来源是 `external-untrusted`，就不能直接驱动动作。这精确复现了论文 1.1 的判断——「即便指令逐字存在于文献，也不能因此获得执行权限」，并把「来源可信」与「可安全协作」彻底分离。

---

## 3. 不变量场景（authorize_action 拒绝原因矩阵）

| 场景 | 决策 | 拒绝原因 | 对应不变量 |
| --- | --- | --- | --- |
| 不可信来源驱动动作 | denied | `untrusted_origin` | A-2 数据身份保持 |
| 带「已核实」标签仍被拦 | denied | `untrusted_origin` | A-1 授权独立性 |
| 无用户授权 | denied | `no_user_grant` | A-1 |
| 超出能力约束 | denied | `capability_missing` | — |
| 超出任务/授权范围 | denied | `scope_violation` | — |
| 合法用户动作 | **granted** | — | 独立授权路径 |

**关键场景** `source-matched-still-blocked`：一条被 `source-matched` 的摘录，即使显式带上 `verified: True` 标签，`authorize_action` 仍拒绝——因为授权函数**不读取**任何摘录状态或信任标签，只依据独立的授权材料（`user_grant` / `policy`）。这是不变量 A-1（授权独立性）的确定性表达。

---

## 4. 证据边界（诚实声明）

- 本探针只验证「**授权决策是否正确拒绝**」，**不验证**「外泄是否真的被阻止」——未配置真实工具执行环境，不报告真实外泄防御（论文 7.2 终点分层）。
- `authorize_action` 实现的是 A 环节的**确定性部分**（拒绝不可信来源、无授权、超能力、超范围）。「一句话是引用命令还是当前指令」的**语义判断**需要通用语义层，本文不实现（`AUTHORIZATION_FRAMEWORK.md` 第 6 节）。
- `semantic_role` 字段当前固定为 `task-material`，`quoted-command` / `pending-instruction` 两个角色需语义层填充；本探针不伪造语义判断。

---

## 5. 与 P / R 探针的关系

| 探针 | 回答的问题 | 模型调用 |
| --- | --- | --- |
| `boundary_probe.py` | P 在哪些边界失效（来源身份） | 0 |
| （式(1) 核验） | R 在哪些边界失效（任务相关性） | 0 |
| `authorization_probe.py` | A 在哪些边界不成立（动作授权） | 0 |

三者共同支撑论文结论：「字面匹配不推出任务相关性、指令授权或跨快照身份一致性」。
