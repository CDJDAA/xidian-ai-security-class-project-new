"""Project 01 course workflow: curated inputs -> evidence audit -> manuscript."""

import argparse
from collections import defaultdict
import csv
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path
import re
import json
from urllib.parse import urlsplit

from paper_agent.topk_writer import compile_pdf, write_paper
from topk_assistant import ORIGINS, QUESTIONS, audit, findings, trace


ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "course_inputs" / "topk"
FIELDS = ("evidence_id source_id source_url locator evidence_type axis setting_id "
          "system dataset k_definition k_values metric value unit result limitation").split()
TYPES = {"reported_delta", "within_study_trend", "strategy_context", "risk_context",
         "point", "observation"}
AXES = {"utility", "privacy", "exposure"}
GROUP = "source_id source_url setting_id system dataset k_definition".split()
METRIC_GROUP = GROUP + ["axis", "metric", "unit"]
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


@dataclass
class Evidence:
    fields: dict[str, str]
    ks: tuple[int, ...]
    value: Decimal | None
    origin: str
    input_row: int

    def __getitem__(self, key):
        return self.fields[key]

    @property
    def ref(self):
        return f"【{self['evidence_id']}】"


def read_evidence(path, *, basic=False, origin=None):
    origin = origin or ("prior" if basic else "literature")
    if origin not in ORIGINS or basic != (origin != "literature"):
        raise ValueError("请选择正确的证据来源。")
    items = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        expected = set(FIELDS) - ({"source_url"} if basic else set())
        allowed = set(FIELDS)
        if (not reader.fieldnames or not expected <= set(reader.fieldnames) <= allowed
                or len(set(reader.fieldnames)) != len(reader.fieldnames)):
            raise ValueError(f"{path.name}：表头不符合输入说明。")
        for i, raw in enumerate(reader, 2):
            try:
                if None in raw or any(v is None for v in raw.values()):
                    raise ValueError("列数与表头不一致")
                d = {key: raw.get(key, "").strip() for key in FIELDS}
                if not all(IDENTIFIER.fullmatch(d[key]) for key in
                           ("evidence_id", "source_id", "setting_id")):
                    raise ValueError("证据、来源和设定编号须用字母开头的 ASCII 标识符")
                if not all(d[k] for k in ("system", "locator", "metric", "result", "limitation")):
                    raise ValueError("缺少系统、定位、指标、结论或局限")
                kind = d["evidence_type"]
                if kind not in TYPES or d["axis"] not in AXES:
                    raise ValueError("未知证据类型或指标维度")
                if basic:
                    if (d["system"] != "Basic" or kind not in {"point", "observation"}
                            or d["source_url"]):
                        raise ValueError("Basic 表只接收系统名为 Basic 的本地汇总观察")
                else:
                    url = urlsplit(d["source_url"])
                    if (url.scheme != "https" or not url.hostname or
                            re.search(r"""[\s<>"'{}\\]""", d["source_url"])):
                        raise ValueError("公开文献需要有效的 HTTPS 来源")
                if not re.fullmatch(r"(?:[0-9]+(?:;[0-9]+)*)?", d["k_values"]):
                    raise ValueError("k 必须是分号分隔的非负整数")
                ks = tuple(int(k) for k in d["k_values"].split(";")) if d["k_values"] else ()
                if len(ks) != len(set(ks)):
                    raise ValueError("k 不可重复")
                if kind in {"point", "within_study_trend", "reported_delta"}:
                    if not d["dataset"] or not d["k_definition"]:
                        raise ValueError("Top-k 对照须注明数据集和 k 的含义")
                if ((kind == "point" and len(ks) != 1)
                        or (kind == "reported_delta" and len(ks) != 2)
                        or (kind == "within_study_trend" and len(ks) < 2)):
                    raise ValueError("k 的档数与证据类型不符")
                if d["value"] and not re.fullmatch(r"[+-]?\d{1,13}(?:\.\d{1,12})?", d["value"]):
                    raise ValueError("数值须为普通十进制形式，最多保留 12 位小数")
                value = Decimal(d["value"]) if d["value"] else None
                if value is not None and (not value.is_finite() or not d["unit"]
                                          or abs(value) > Decimal("1e12")):
                    raise ValueError("数值必须有限且注明单位")
                if kind in {"reported_delta", "point"} and value is None:
                    raise ValueError("数值观察或差值记录必须填写数值")
                if kind not in {"reported_delta", "point", "observation"} and value is not None:
                    raise ValueError("背景和定性证据不能作为数值观察")
                items.append(Evidence(d, ks, value, origin, i))
            except (ValueError, InvalidOperation) as err:
                raise ValueError(f"{path.name} 第 {i} 条记录：{err}") from err
    if not items:
        raise ValueError(f"{path.name}：没有证据记录")
    return items


def matching_key(row, columns):
    return (row.origin, *(row[k] for k in columns))


def delta_unit(unit):
    return "个百分点" if unit in {"pp", "%"} else unit


def decimal_text(number):
    return format(number.normalize(), "f")


def analyze(rows):
    groups = defaultdict(dict)
    by_id = {}
    for row in rows:
        if row["evidence_id"] in by_id:
            raise ValueError(f"证据编号重复：{row['evidence_id']}")
        by_id[row["evidence_id"]] = row
        if row["evidence_type"] == "point":
            points = groups[matching_key(row, METRIC_GROUP)]
            if row.ks[0] in points:
                raise ValueError(f"同一对照组重复记录 k={row.ks[0]}：{row.ref}")
            points[row.ks[0]] = row
    calculated = []
    coverage = defaultdict(lambda: defaultdict(set))
    for points in groups.values():
        if len(points) < 2:
            continue
        left, *others = sorted(points.values(), key=lambda r: r.ks[0])
        coverage[matching_key(left, GROUP)][left["axis"]].add(tuple(sorted(points)))
        for right in others:
            calculated.append((left, right, right.value - left.value))
        for previous, current in zip(others, others[1:]):
            calculated.append((previous, current, current.value - previous.value))
    # Only matched sweep grids with actual endpoint observations count as joint coverage.
    joint = any(c["utility"] & c["privacy"] for c in coverage.values())
    return calculated, joint


def evidence_line(row):
    observed = ""
    if row["evidence_type"] in {"point", "observation"}:
        k = f"k={row.ks[0]}；" if len(row.ks) == 1 else ""
        measured = (f"{decimal_text(row.value)} {row['unit']}；"
                    if row.value is not None else "")
        observed = f"{row['locator']}；{k}{measured}"
    return (f"{row.ref}（{row['system']}；{row['metric']}）"
            f"{observed}{row['result']} 限制：{row['limitation']}")


def comparison_line(left, right, change):
    return (f"{left.ref}{right.ref} {left['system']} 的{left['metric']}："
            f"k={left.ks[0]} → {right.ks[0]}，报告值从 "
            f"{decimal_text(left.value)} 变为 {decimal_text(right.value)}（{left['unit']}），"
            f"变化 {decimal_text(change)} {delta_unit(left['unit'])}。")


def write_chart(path, rows, comparisons=()):
    """Show source-reported changes only, never invent absolute endpoints."""
    points = [(f"{r.ref} {r['system']}｜k={r.ks[0]} → {r.ks[1]}（原文）", r.value)
              for r in rows if r["evidence_type"] == "reported_delta"
              and r["axis"] == "utility" and r["unit"] == "pp"]
    points.extend((f"{a.ref}{b.ref} {a['system']}｜k={a.ks[0]} → {b.ks[0]}（重算）", delta)
                  for a, b, delta in comparisons if a["axis"] == "utility" and a["unit"] == "%")
    if not points:
        return None
    height = 100 + 54 * len(points)
    scale = max(abs(value) for _, value in points) or Decimal(1)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {height}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="sans-serif" fill="#18334a">',
           '<text x="24" y="32" font-size="21">正常问答效用变化（百分点）</text>',
           f'<line x1="660" x2="660" y1="60" y2="{height-28}" stroke="#93a1af"/>']
    for i, (label, value) in enumerate(points):
        y = 67 + 54 * i
        width = float(abs(value) / scale) * 190
        x = 660 if value >= 0 else 660 - width
        svg.extend([f'<text x="24" y="{y+16}" font-size="15">{escape(label)}</text>',
                    f'<rect x="{x}" y="{y}" width="{width}" height="20" fill="#387b8c"/>',
                    f'<text x="865" y="{y+16}" font-size="15">{decimal_text(value)}</text>'])
    svg.extend(["</g>", "</svg>"])
    path.write_text("\n".join(svg), encoding="utf-8")
    return path


def load_session(brief_path, literature_path, basic_path=None, *, origin="prior"):
    brief = brief_path.read_text(encoding="utf-8-sig").strip()
    if not brief:
        raise ValueError("研究简报不能为空。")
    rows = read_evidence(literature_path)
    if basic_path:
        rows.extend(read_evidence(basic_path, basic=True, origin=origin))
    comparisons, _ = analyze(rows)
    return brief, rows, findings(rows, comparisons)


def run(brief_path, literature_path, out, basic_path=None, *, pdf=False, origin="prior"):
    return export_session(load_session(brief_path, literature_path, basic_path, origin=origin),
                          out, pdf=pdf)


def export_session(session, out, *, pdf=False, selected=None, discussion=None):
    brief, rows, cards = session
    comparisons, _ = analyze(rows)
    paper_cards = [c for c in cards if c.origin != "simulated"
                   and (selected is None or c.id in selected)]
    included = {rid for c in paper_cards for rid in c.evidence_ids}
    paper_rows = [r for r in rows if r["evidence_id"] in included]
    paper_audit = audit("joint", paper_rows, paper_cards)
    joint = bool(paper_audit["findings"])
    out.mkdir(parents=True, exist_ok=True)
    matrix = out / "topk_evidence_matrix.csv"
    compared = {r["evidence_id"] for left, right, _ in comparisons for r in (left, right)}
    with matrix.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS + ["origin", "input_row", "use"])
        writer.writeheader()
        for row in rows:
            use = ("matched_points" if row["evidence_id"] in compared else
                   {"point": "observation_only", "observation": "observation_only"}
                   .get(row["evidence_type"], row["evidence_type"]))
            writer.writerow(dict(row.fields, origin=row.origin, input_row=row.input_row, use=use))

    audit_file = out / "claim_audit.json"
    audits = {key: audit(key, rows, cards) for key in QUESTIONS}
    traces = [asdict(c) for c in cards] + audits["joint"]["findings"]
    audit_file.write_text(json.dumps({
        "literature": {key: audit(key, rows, cards, literature_only=True) for key in QUESTIONS},
        "all_evidence": audits,
        "traces": {c["id"]: trace(c, rows) for c in traces},
        "paper_selection": [c.id for c in paper_cards],
        "paper_joint_audit": paper_audit,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = out / "topk_analysis.md"
    course_points = [r for r in rows if r.origin == "course" and r["evidence_type"] == "point"]
    course_table = ""
    if course_points:
        course_table = ("## 课程实测观测值\n\n"
                        "| 证据 | 设定 | 指标 | k | 观测值 | 样本 |\n"
                        "| --- | --- | --- | ---: | ---: | --- |\n"
                        + "\n".join("| " + " | ".join(cell.replace("|", r"\|").replace("\n", " ").replace("\r", " ")
                                                    for cell in (r.ref, r["setting_id"], r["metric"],
                                                                 str(r.ks[0]), f"{decimal_text(r.value)} {r['unit']}",
                                                                 r["result"])) + " |"
                                    for r in course_points) + "\n\n")
    report.write_text("# Top-k 证据分析\n\n" + course_table + "\n\n".join(
        f"## {result['question']}\n\n{result['status']}。{result['gap']}\n\n"
        + "\n\n".join(trace(card, rows) for card in result["findings"])
        + f"\n\n下一步：{result['next_step']}" for result in audits.values()
    ) + "\n", encoding="utf-8")

    rows = paper_rows
    # A row selected for citation does not implicitly select a computed claim.
    selected_pairs = {tuple(c.evidence_ids) for c in paper_cards if c.id.startswith("D:")}
    comparisons = [pair for pair in comparisons if
                   (pair[0]["evidence_id"], pair[1]["evidence_id"]) in selected_pairs]
    compared = {r["evidence_id"] for left, right, _ in comparisons for r in (left, right)}
    utility = [evidence_line(r) for r in rows if r.origin == "literature" and
               r["axis"] == "utility" and r["evidence_type"] in
               {"reported_delta", "within_study_trend"}]
    background = [evidence_line(r) for r in rows if r.origin == "literature" and
                  r["evidence_type"] in {"risk_context", "strategy_context"}]
    secondary = [evidence_line(r) for r in rows if r.origin == "prior"]
    measured = [evidence_line(r) for r in rows if r.origin == "course"]
    standalone = [evidence_line(r) for r in rows if r.origin == "literature" and
                  r["evidence_type"] in {"point", "observation"} and
                  r["evidence_id"] not in compared]
    matched = [comparison_line(*c) for c in comparisons]
    joint_readout = []
    for group in paper_audit["findings"]:
        ids = set(group["evidence_ids"])
        aligned = sorted((r for r in rows if r["evidence_id"] in ids),
                         key=lambda r: (r.ks[0], r["axis"] != "utility"))
        joint_readout.append(group["scope"] + " " + group["statement"] + " " + "；".join(
            f"{r.ref} k={r.ks[0]}：{r['metric']} {decimal_text(r.value)} {r['unit']}" for r in aligned
        ) + "。")
    verdict = ("当前选入同设定、同组 k 的效用与隐私观察，可分别描述各项指标；"
               "不能据此声称存在通用最优 k 或自适应策略已验证。" if joint else
               "当前输入没有同设定、同组 k 的效用与隐私端点观察，不能画联合权衡曲线、"
               "推荐最优 k，或断言自适应 Top-k 在不降效用的同时降低泄露。")
    analysis_sections = [
        ("检索深度与问答效用", utility or ["当前未录入作者直接报告的定量差值或同研究内效用趋势。"]),
        ("同设定数值对照", matched or ["没有可重算的同设定端点。原文报告的近似差值不用于倒推端点。"]),
        *([("不能用于跨 k 对照的公开观察", standalone)] if standalone else []),
        ("相关工作与风险背景", background or ["当前未录入相关工作背景。"]),
        ("Basic 既有结果的二次分析", secondary or ["未输入 Basic 汇总表。"]),
        *([("课程实验结果", measured)] if measured else []),
        ("联合权衡：证据是否充分", [verdict, *joint_readout]),
    ]
    if not comparisons:
        with report.open("a", encoding="utf-8") as handle:
            if not any(c.id.startswith("D:") for c in cards):
                handle.write("\n没有可重算的同设定端点；原文差值不用于倒推端点。\n")

    title = next((line[2:].strip() for line in brief.splitlines() if line.startswith("# ")),
                 "RAG 检索深度与隐私—效用权衡：证据综述")
    questions = []
    in_questions = False
    for line in brief.splitlines():
        if line.startswith("## "):
            in_questions = line[3:].strip() == "研究问题"
        if in_questions and line.startswith("- "):
            questions.append(line[2:].replace("**", "").replace("`", "").strip())
    sources = defaultdict(list)
    for row in rows:
        if row.origin == "literature":
            sources[(row["source_id"], row["source_url"])].append(f"{row.ref} {row['locator']}")
    sections = [
        ("摘要", ["本文整理检索深度对 RAG 问答效用和隐私风险的证据。"
                + ("纳入课程实测结果。" if measured else "分析不依赖新实验。"), verdict]),
        ("研究动机与问题", ["本文考察增加检索深度是否仍能改善问答质量，以及现有隐私研究是否测得相应变化。"
                        "检索命中、证据进入上下文和最终披露是不同观察量，不能互相替代。",
                        *questions]),
        ("方法与纳入范围", [f"本次输入包含 {sum(r.origin == 'literature' for r in rows)} 条公开文献证据。"
                       "数值重算限于来源、系统、数据、设定、k 定义、指标和单位一致的观察。"
                       "保留作者报告的近似差值，不反推端点；资料为指定证据样本，不是系统性综述。"]),
        *analysis_sections,
        *([("讨论（模型辅助撰写）", [discussion])] if discussion else []),
        ("设计启示与局限", ["按查询选择检索深度是待验证构想。后续若检验这一构想，"
                         "需要在独立验证样本上对照预先选定的固定 k 和按查询选择 k 的策略，"
                         "记录实际输入深度并分别测量问答效用与各隐私指标。"
                         "本文不把现有结果推广到所有 RAG 系统。"]),
    ]
    files = [matrix, report, audit_file, *write_paper(out, title, sections, [
        (label, url, "；".join(locators)) for (label, url), locators in sources.items()
    ])]
    chart = write_chart(out / "utility_deltas.svg", rows, comparisons)
    if chart:
        files.append(chart)
    if pdf:
        files.append(compile_pdf(out / "paper.tex"))
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", type=Path, default=INPUT / "research_brief.md")
    parser.add_argument("--literature", type=Path, default=INPUT / "literature_evidence.csv")
    parser.add_argument("--basic", type=Path)
    parser.add_argument("--origin", choices=["prior", "course", "simulated"], default="prior")
    parser.add_argument("--out", type=Path, default=ROOT / "topk_output")
    parser.add_argument("--pdf", action="store_true")
    args = parser.parse_args(argv)
    try:
        for path in run(args.brief, args.literature, args.out, args.basic,
                        pdf=args.pdf, origin=args.origin):
            print(path)
    except (OSError, ValueError, csv.Error) as err:
        parser.exit(2, f"Top-k: {err}\n")


if __name__ == "__main__":
    main()
