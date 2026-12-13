"""Research questions, experiment plans and inspectable findings for Top-k."""

from collections import defaultdict
from dataclasses import asdict, dataclass


QUESTIONS = {
    "utility": "已有证据说明增大 k 会怎样影响问答效用？",
    "privacy": "已有证据能说明改变 k 会怎样影响隐私风险吗？",
    "joint": "能否从同设定结果判断隐私—效用权衡？",
    "adaptive": "现有证据能验证按查询选择 k 优于固定 k 吗？",
}
ORIGINS = {"literature": "公开文献", "prior": "获准使用的既有结果",
           "course": "课程实测", "simulated": "模拟演示"}


def number(value):
    return format(value.normalize(), "f")


@dataclass
class Card:
    id: str
    origin: str
    axis: str
    statement: str
    method: str
    scope: str
    evidence_ids: list[str]


def findings(rows, pairs):
    cards = []
    for left, right, delta in pairs:
        a, b = left.ks[0], right.ks[0]
        unit = "百分点" if left["unit"] == "%" else left["unit"]
        cards.append(Card(
            f"D:{left['evidence_id']}:{right['evidence_id']}", left.origin, left["axis"],
            f"k={a} → {b}：{left['metric']}由 {number(left.value)} 变为 "
            f"{number(right.value)}（{left['unit']}），差值 {number(delta)} {unit}。",
            f"{number(right.value)} − {number(left.value)} = {number(delta)} {unit}。"
            "只比较来源、设定、系统、数据集、k 定义、指标和单位相同的观测。",
            f"{left['system']} / {left['dataset']} / {left['setting_id']}；"
            f"k 指{left['k_definition']}。{left['limitation']} {right['limitation']}",
            [left["evidence_id"], right["evidence_id"]],
        ))
    for row in rows:
        kind = row["evidence_type"]
        meaning = {
            "point": "单行观测本身不提供变化趋势。",
            "reported_delta": "引用原作者报告的差值，不重算或反推端点。",
            "within_study_trend": "引用作者报告的定性观察，不估算图中数值。",
            "strategy_context": "作为策略背景，不作为固定 k 或策略优劣对照。",
            "risk_context": "作为风险背景，不作为跨 k 隐私对照。",
            "observation": "独立观察，不参与跨 k 差值计算。",
        }[kind]
        if kind == "point":
            keys = ("source_id", "source_url", "setting_id", "system", "dataset",
                    "k_definition", "axis", "metric", "unit")
            peers = [p for p in rows if p["evidence_type"] == "point" and p.ks != row.ks]
            if peers and not any(p.origin == row.origin and
                                 all(p[key] == row[key] for key in keys) for p in peers):
                peer = min(peers, key=lambda p: (p.origin != row.origin)
                           + sum(p[key] != row[key] for key in keys))
                different = (["origin"] if peer.origin != row.origin else []) + [
                    key for key in keys if peer[key] != row[key]]
                meaning += f" 未与最接近候选【{peer['evidence_id']}】合并：{', '.join(different)} 不同。"
        measured = ""
        if row.value is not None:
            measured = f"表中{'差值' if kind == 'reported_delta' else '观察值'}：{number(row.value)} {row['unit']}。"
        scope = f"{row['system']}；{row['dataset'] or '未记录数据集'}。{row['limitation']}"
        cards.append(Card(f"E:{row['evidence_id']}", row.origin, row["axis"],
                          row["result"] + measured, meaning, scope, [row["evidence_id"]]))
    return cards


def joint_groups(rows):
    """Only actual matching k grids in the same experiment and source class."""
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    for r in rows:
        if r["evidence_type"] != "point":
            continue
        key = (r.origin, *(r[k] for k in
               ("source_id", "source_url", "setting_id", "system", "dataset", "k_definition")))
        grouped[key][r["axis"]][(r["metric"], r["unit"])][r.ks[0]] = r
    for axes in grouped.values():
        for utility in axes["utility"].values():
            for privacy in axes["privacy"].values():
                if len(utility) >= 2 and utility.keys() == privacy.keys():
                    yield [r for k in sorted(utility) for r in (utility[k], privacy[k])]


def joint_statement(group):
    utility = group[::2]
    privacy = group[1::2]
    parts = []
    for series in (utility, privacy):
        metric, unit = series[0]["metric"], series[0]["unit"]
        points = "、".join(f"k={row.ks[0]} {number(row.value)}" for row in series)
        previous, last = series[-2:]
        delta_unit = "百分点" if unit == "%" else unit
        delta = number(last.value - previous.value)
        parts.append(f"{metric}（{unit}）为 {points}，"
                     f"最后两档变化 {delta} {delta_unit}")
    return "；".join(parts) + "。"


def audit(question, rows, cards, *, literature_only=False):
    if question not in QUESTIONS:
        raise ValueError("请选择支持的研究问题。")
    rows = [r for r in rows if not literature_only or r.origin == "literature"]
    by_id = {r["evidence_id"]: r for r in rows}
    cards = [c for c in cards if set(c.evidence_ids) <= by_id.keys()]
    accepted = []
    gaps = {
        "utility": "缺少同来源、同设定、多档 k 的正常问答效用对照。",
        "privacy": "缺少同来源、同设定、多档 k 的隐私结果；上下文暴露不是输出披露。",
        "joint": "缺少同来源、同设定、同组 k 的效用和实测隐私端点；不能拼接跨论文或跨设定结果。",
        "adaptive": "当前证据表不支持直接核验自适应与固定策略的配对对照；固定 k 扫描不能替代。",
    }
    plans = {
        "utility": "选至少两档固定 k；保持问答样本、语料、检索器、生成模型和评分口径一致。记录实际送入文档数、有效样本数和问答指标。",
        "privacy": "采用课程允许的隔离环境和非敏感材料，在同一设置下对齐 k 与评估口径。分别记录上下文暴露或经授权的隐私评估汇总指标，不混用两者。",
        "joint": "对同一组固定 k，同时收集正常问答效用与经批准的隐私评估汇总结果；记录模型、数据版本、取样规则和 k 的定义。在指标方向明确后再判断是否存在权衡。",
        "adaptive": "先用固定 k 结果筛候选。在独立验证样本上比较预先确定的固定策略和按查询分桶策略；保持其他条件一致，报告效用及所用隐私指标。",
    }
    if question in {"utility", "privacy"}:
        accepted = [c for c in cards if c.axis == question and (
            c.id.startswith("D:") or by_id[c.evidence_ids[0]]["evidence_type"]
            in {"reported_delta", "within_study_trend"})]
        context = [c for c in cards if c.axis == question and c not in accepted]
    elif question == "joint":
        for group in joint_groups(rows):
            ids = [r["evidence_id"] for r in group]
            accepted.append(Card("J:" + ":".join(ids), group[0].origin, "joint",
                                 joint_statement(group),
                                 "匹配同来源、同设定及相同 k 网格，并列记录两侧端点。",
                                 f"仅限 {group[0]['system']} / {group[0]['dataset']} / {group[0]['setting_id']}。",
                                 ids))
        context = [c for c in cards if c.axis in {"utility", "privacy", "exposure"}]
    else:
        context = [c for c in cards if by_id[c.evidence_ids[0]]["evidence_type"] == "strategy_context"]
    real = [c for c in accepted if c.origin != "simulated"]
    status = "仅在所列设定下支持" if real else (
        "仅模拟演示，不支持实证主张" if accepted else "证据不足")
    next_step = plans[question]
    if real and question == "joint":
        next_step = ("用对齐的两侧端点先检查效用和风险的变化方向，再按预设阈值筛选固定 k 候选。"
                     "需要独立对照才能验证按查询分桶。")
    elif real and question == "utility":
        next_step = ("可将效用相近的固定 k 作为下一轮候选；先约定可接受的效用差，"
                     "不能仅凭小差值宣称等效或更安全。")
    elif real and question == "privacy":
        next_step = "对满足风险要求的候选 k 补充同设定的效用结果；不要只按一项隐私指标决定 k。"
    return dict(question=QUESTIONS[question], status=status, gap="" if real else gaps[question],
                plan=plans[question], next_step=next_step, findings=[asdict(c) for c in accepted],
                context=[asdict(c) for c in context])


def trace(card, rows):
    """Show inputs and actual arithmetic, not hidden model reasoning."""
    by_id = {r["evidence_id"]: r for r in rows}
    ids = card["evidence_ids"]
    lines = [f"{card['statement']}（{ORIGINS[card['origin']]}）", f"方法：{card['method']}",
             f"范围：{card['scope']}", "输入与出处："]
    for identifier in ids:
        r = by_id[identifier]
        lines.append(f"- 【{identifier}】{r['source_id']} / {r['locator']}；接收 CSV 第 {r.input_row} 条记录"
                     f"；{r['metric']}；k={r['k_values'] or '未记录'}；"
                     f"值={r['value'] or '未记录'} {r['unit']}。{r['result']} {r['source_url']}")
    return "\n".join(lines)
