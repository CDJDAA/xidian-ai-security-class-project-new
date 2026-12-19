# 知识库检索闭环使用说明

本目录的两个脚本把「六轴字段」从框架说明变成可检索的结构化数据，并提供查询入口，形成「查询 → 检索 → 定位原文 → 回写更新」的闭环。

- `add_six_axis.py`：把 `frameworks/TAXONOMY.md` 定义的六个记录轴写进 `papers/catalog.json` 每篇的 `six_axis` 字段。
- `search_kb.py`：按六轴、主题标签、范围、优先级、关键词、ID 检索文献，并定位到阅读卡片与原始来源。

## 六个记录轴

| 轴 | JSON 键 | 含义 |
| --- | --- | --- |
| 系统结构 | `system_structure` | 中心化/层级/点对点，静态/动态拓扑 |
| 攻击入口 | `attack_surface` | 用户输入、检索、工具、代理消息、共享记忆、注册发现 |
| 攻击者能力 | `attacker_capability` | 控制对象、身份数、写入范围、轮次、预算 |
| 失效机制 | `failure_mechanism` | 指令升级、身份冒充、委派越权、投毒、资源耗尽、串谋 |
| 安全后果 | `security_consequence` | 外传、越权写入、目标劫持、错误共识、阻塞 |
| 防御与证据 | `defense_evidence` | 控制层、保证边界、评测条件、效用代价、复现状态 |

取值约定（来自 `TAXONOMY.md`，不可互换）：
- `未报告`：原文未提供该项信息。
- `未核查`：整理者尚未检查。
- `不适用`：该项与研究对象无关。

## 检索命令

在 `projects/multi-agent-security-research` 目录执行：

```bash
# 按六轴某轴的子串匹配
python experiments/source_tracking/scripts/search_kb.py --axis attack_surface 记忆
python experiments/source_tracking/scripts/search_kb.py --axis failure_mechanism 串谋

# 按主题标签（group）
python experiments/source_tracking/scripts/search_kb.py --group defense

# 按范围（scope）
python experiments/source_tracking/scripts/search_kb.py --scope direct-mas

# 按优先级（priority）
python experiments/source_tracking/scripts/search_kb.py --priority core

# 全文关键词（title/summary/question/limit/short）
python experiments/source_tracking/scripts/search_kb.py --keyword 提示注入

# 按 ID 精确查询
python experiments/source_tracking/scripts/search_kb.py --id P25

# 查看某轴有哪些可选取值（帮助写查询词）
python experiments/source_tracking/scripts/search_kb.py --list-axis attack_surface

# 输出 JSON 供程序消费
python experiments/source_tracking/scripts/search_kb.py --axis attack_surface 记忆 --json
```

多个条件可叠加，命中的是同时满足全部条件的条目；六轴与关键词匹配大小写不敏感。

## 检索闭环：从查询到回写

1. **查询**：用上面的命令定位候选文献。
2. **定位原文**：命中结果会给出 `阅读卡片`（`papers/notes/*.md`，若有）与 `原始来源`（`url` / `code`）。没有阅读卡片的条目，回到原始来源核验。
3. **精读**：按 `templates/PAPER_NOTE.md` 填写阅读卡片，区分「作者报告 / 整理者解读 / 独立验证」三层。
4. **回写更新**：
   - 修正/补充六轴：编辑 `scripts/add_six_axis.py` 的 `SIX_AXIS` 映射后重跑，或直接编辑 `catalog.json`。
   - 补充阅读卡片：在 `papers/notes/` 新建 `PXX-*.md`，并把 `catalog.json` 对应条目的 `note_path` 指向它。
   - 提升核查状态：把 `review_status` 从 `metadata-and-abstract-checked` 提升为 `full-text-reviewed` / `artifact-inspected` / `reproduced`（见 `frameworks/LITERATURE_REVIEW.md` 的评价证据强度表）。

## 检索与事实核验的边界

检索脚本只做字符串匹配，不判断内容真伪。「命中」不等于「该文献支持你的结论」。每条结论仍须回到原始来源核对，并遵循 `frameworks/LITERATURE_REVIEW.md` 的证据强度分级——摘要核查不能标为全文精读，读过代码不能标为复现。
