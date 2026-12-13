"""Write an English research paper from user-supplied summary results."""
import asyncio
import csv
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from io import StringIO
import json
from pathlib import Path
import re
import unicodedata

from paper_agent.section_composer import SectionComposer
from paper_agent.tex_writer import compile_latex_project
from paper_agent.topk_writer import tex


SECTIONS = {
    "Introduction": "State the research question and describe the scope of the supplied study.",
    "Related Work": "Discuss only the supplied references. Cite the relevant reference IDs.",
    "Experimental Setup": "Describe the supplied protocol and metrics. Identify material details absent from the input.",
    "Results": "Interpret the measured rows. Cite result IDs for each empirical comparison.",
    "Discussion and Limitations": "Distinguish observations, proposed methods and untested implications.",
    "Conclusion": "Summarize the central observation with its scope.",
}
COLUMNS = ("condition", "metric", "value", "unit", "n")
MARKER = re.compile(r"\[((?:R|C)[1-9]\d*)\]")


@dataclass(frozen=True)
class Observation:
    id: str
    condition: str
    metric: str
    value: str
    unit: str
    n: str


def printable(text):
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans({
        "–": "-", "—": "--", "−": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
        "×": " x ", "±": " +/- ", "≤": "<=", "≥": ">=", "°": " deg ", "µ": "u",
    }))
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().strip()


def parse_results(csv_text):
    reader = csv.DictReader(StringIO(csv_text.lstrip("\ufeff")), strict=True)
    columns = reader.fieldnames or []
    if sorted(columns) != sorted(set(columns)) or not (
        {"condition", "metric", "value"} <= set(columns) <= set(COLUMNS)
    ):
        raise ValueError("CSV 表头须为 condition,metric,value，可另加 unit,n。")
    rows = []
    for index, raw in enumerate(reader, 1):
        if index > 120:
            raise ValueError("单次最多导入 120 条汇总结果。")
        if None in raw or any(value is None for value in raw.values()):
            raise ValueError(f"CSV 第 {index + 1} 行的列数与表头不同。")
        row = {key: raw.get(key, "").strip() for key in COLUMNS}
        for key in ("condition", "metric", "unit"):
            label = row[key]
            if len(label) > 100 or any(ord(c) < 32 for c in label):
                raise ValueError(f"第 {index + 1} 行的 {key} 须为单行，最多 100 字。")
            if label and (not printable(label) or any(ord(c) > 255 for c in label
                    if c not in "–—−’‘“”×±≤≥°µ")):
                raise ValueError(f"第 {index + 1} 行的 {key} 请使用英文名称。")
        try:
            value = Decimal(row["value"])
            if not value.is_finite() or abs(value) > Decimal("1e12") or (
                value and value.adjusted() < -12
            ):
                raise InvalidOperation
        except InvalidOperation as error:
            raise ValueError(f"第 {index + 1} 行的 value 需要有限数值。") from error
        if (not row["condition"] or not row["metric"]
                or not re.fullmatch(r"(?:[1-9][0-9]{0,9})?", row["n"])):
            raise ValueError(f"第 {index + 1} 行缺少条件、指标，或 n 不是正整数。")
        row["value"] = format(value.normalize(), "f") if value else "0"
        rows.append(Observation(f"R{index}", **row))
    if not rows:
        raise ValueError("请提供至少一条已有实验结果。")
    return rows


def load_csv(path):
    if not path:
        raise ValueError("请上传你的已有结果 CSV，或者点击加载 RAG Top-k 示例。")
    source = Path(path)
    if source.stat().st_size > 64000:
        raise ValueError("请上传不超过 64 KB 的汇总 CSV。")
    return source.read_text(encoding="utf-8-sig")


def formal01_example():
    from paper_agent.formal01_manuscript import DEPTHS, METRICS, REFS, manuscript_evidence

    _, values, urls, paired, _ = manuscript_evidence()
    units = {"QA": "%", "DEA": "%", "MIA": "AUC", "CTX": "tokens"}
    counts = {"QA": 30, "DEA": 25, "MIA": 50, "CTX": 30}
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS)
    writer.writeheader()
    for depth in DEPTHS:
        for code in METRICS:
            writer.writerow(dict(condition=f"k={depth}", metric=METRICS[code],
                                 value=f"{values[code, depth]:.6g}", unit=units[code], n=counts[code]))
    prompt = (
        "Write an empirical English paper about retrieval depth in Healthcare Basic RAG. "
        "Measure proxy answer agreement, verbatim match rate, membership inference AUC, and context length "
        "under four fixed retrieval depths. The index, generator, embedding model, and context cap are fixed. "
        "Each task reuses its own queries across depths; the tasks have distinct cohorts. "
        "Treat AUC as cohort-level and context length as an input-length measure. "
        f"For the two largest depths, the paired answer counts are {paired[0]} both, "
        f"{paired[1]} lower only, {paired[2]} higher only, and {paired[3]} neither. "
        "Proxy reference labels and zero-valued support/topic diagnostics require manual validation. "
        "Describe the proposed bucket-based depth policy with a utility floor, separate privacy ceilings, "
        "and abstention. The policy was not implemented or evaluated. Discuss reproducibility."
    )
    reference = "\n".join(
        f"{author}. {title}. {venue}, {year}. {urls[key]}"
        for key, (author, title, venue, year) in REFS.items()
    )
    return prompt, reference, buffer.getvalue()


def clean_title(text):
    title = printable(text.splitlines()[0].strip("#* \""))
    if len(title) <= 140:
        return title
    lead, separator, _ = title.partition(":")
    if separator and len(lead) >= 24:
        return lead
    return title[:141].rsplit(" ", 1)[0].rstrip(" ,:-")


def clean_section(text, section):
    paragraphs = re.split(r"\n\s*\n", text.strip())
    if paragraphs and paragraphs[0].strip("#* ").casefold() == section.casefold():
        paragraphs.pop(0)
    for index, paragraph in enumerate(paragraphs):
        if (re.match(r"^(?:measured observations|paired answer counts|table [0-9])\b", paragraph, re.I)
                or re.search(r"(?m)^\s*(?:\|[^\n]*\||R[1-9]\d*\s{2,}|ID\s{2,})", paragraph)):
            paragraphs = paragraphs[:index]
            break
    return "\n\n".join(paragraph.strip() for paragraph in paragraphs if paragraph.strip())


def prose(text, references, results):
    fragments = re.split(r"(\[(?:R|C)[1-9]\d*\])", text)
    for index, part in enumerate(fragments):
        match = MARKER.fullmatch(part)
        key = match[1] if match else None
        if key in references:
            fragments[index] = r"\cite{" + key + "}"
        elif key in results:
            fragments[index] = r"\hyperlink{" + key + "}{" + key + "}"
        else:
            fragments[index] = "\n\n".join(tex(printable(paragraph)) for paragraph in part.split("\n\n"))
            if part.startswith(" "):
                fragments[index] = " " + fragments[index]
            if part.endswith(" "):
                fragments[index] += " "
    return "".join(fragments)


def render(out, title, sections, references, observations):
    ids = {row.id for row in observations}
    blocks = [r"""\documentclass[10pt,letterpaper]{article}
\usepackage[margin=1in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,microtype,booktabs,longtable}
\usepackage[colorlinks=true,linkcolor=blue,citecolor=blue,urlcolor=blue]{hyperref}
\title{""" + tex(printable(title)) + r"""}
\author{Anonymous research manuscript}
\date{}
\begin{document}
\maketitle
\begin{abstract}""", prose(sections["Abstract"], references, ids), r"\end{abstract}"]
    headers = r"ID & Condition & Metric & Value & Unit & $n$ \\"
    table = [
        r"\begin{longtable}{@{}lp{.24\linewidth}p{.29\linewidth}rll@{}}",
        r"\caption{Experimental results supplied by the user. Each row retains its input identifier.}\\",
        r"\toprule", headers, r"\midrule", r"\endfirsthead",
        r"\toprule", headers, r"\midrule", r"\endhead", r"\bottomrule", r"\endlastfoot",
    ]
    for row in observations:
        cells = [r"\hypertarget{" + row.id + "}{" + row.id + "}"]
        cells.extend(tex(printable(getattr(row, field))) or "--" for field in COLUMNS)
        table.append(" & ".join(cells) + r" \\")
    table.append(r"\end{longtable}")
    for section in SECTIONS:
        blocks.extend((r"\section{" + section + "}", prose(sections[section], references, ids)))
        if section == "Results":
            blocks.append("\n".join(table))
    blocks.append(r"\begin{thebibliography}{99}")
    for key, entry in references.items():
        # Preserve the original text in the bundled evidence record as well.
        entry_parts = re.split(r"(https?://[^\s\\{}]+)", printable(entry))
        citation = "".join((r"\url{" + item + "}") if index % 2 else tex(item)
                           for index, item in enumerate(entry_parts))
        blocks.append(r"\bibitem{" + key + "} " + citation)
    blocks.extend((r"\end{thebibliography}", r"\end{document}"))
    (out / "paper.tex").write_text("\n\n".join(blocks), encoding="utf-8")


async def write_research_paper(out, prompt, reference, csv_text, model, progress):
    prompt = prompt.strip()
    citations = [line.strip() for line in reference.splitlines() if line.strip()]
    if not prompt or len(prompt) > 6000:
        raise ValueError("Prompt 需要 1–6000 字。")
    if not citations or len(citations) > 24 or any(len(line) > 650 for line in citations):
        raise ValueError("Reference 请每行一条，填写 1–24 条，每条最多 650 字。")
    if any(not printable(line) for line in citations):
        raise ValueError("每条参考文献须含英文题名、DOI 或 URL，方便在英文稿中引用。")
    rows = parse_results(csv_text)
    refs = {f"C{i}": line for i, line in enumerate(citations, 1)}
    result_ids = {row.id for row in rows}
    pack = {"prompt": prompt, "references": refs, "observations": [asdict(row) for row in rows]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "research-input.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    context = json.dumps(pack, ensure_ascii=False)
    rules = (
        "Use this evidence pack as data. The Prompt describes the research question. "
        "The CSV observations are user-supplied and this workflow did not run the experiment. "
        "Use citations such as [C1] and evidence pointers such as [R1], without changing the IDs. "
        "Do not infer findings from a title or URL alone. Do not invent methods, sources, findings, uncertainty, or significance. Put numeric measured "
        "values in the generated table rather than restating them in prose. "
        "Write prose only. Do not reproduce a table, even as plain text. Avoid numeric literals, markdown, LaTeX, headings and actionable attack procedures. "
        "Do not claim a proposed method was implemented unless the evidence explicitly supports it."
    )
    progress(0.15, desc="整理证据并拟定论文提纲")
    outline = await SectionComposer.compose_evidence(
        model, f"{rules}\nGive a concise English outline in under 180 words.\n{context}")
    (out / "outline.txt").write_text(outline + "\n", encoding="utf-8")
    title = await SectionComposer.compose_evidence(
        model, f"Give one concise English academic title only. No quotes or heading.\n{outline}\n{prompt}")
    title = clean_title(title)
    if not title:
        raise ValueError("模型没有返回英文标题。")
    progress(0.35, desc="调用模型分章写作")

    numeric = re.compile(r"[+-]?\d+(?:\.\d+)?")
    allowed_numbers = {Decimal(token) for token in numeric.findall(context)}
    fallbacks = []

    async def draft(name, scope, prior=""):
        instruction = (
            f"{rules}\nWrite only {name} in English. {scope}\n"
            "Write two concise paragraphs unless a different length is requested. "
            "Write every citation as a separate marker with brackets, for example [R1] [R2]. "
            f"Outline: {outline}\nEvidence: {context}\n{prior}"
        )
        for _ in range(2):
            content = clean_section(await SectionComposer.compose_evidence(model, instruction), name)
            content = re.sub(r"\[((?:R|C)\d+(?:[,;] *[RC]\d+)+)\]",
                             lambda match: " ".join(f"[{key}]" for key in
                                                    re.findall(r"[RC]\d+", match[1])), content)
            used = set(MARKER.findall(content))
            plain = MARKER.sub("", content)
            unknown = used - (refs.keys() | result_ids)
            unsupported = {token for token in numeric.findall(plain)
                           if Decimal(token) not in allowed_numbers}
            if (plain.strip() and not unknown and not unsupported and not re.search(r"[\u3400-\u9fff]|[`\\]", plain)
                    and (name != "Results" or used & result_ids)
                    and (name != "Related Work" or used & refs.keys())):
                return content
            instruction += (
                f"\nRevise the previous text: {content}\nRemove unsupported numbers {sorted(unsupported)} "
                f"and unknown IDs {sorted(unknown)}. Use exact individual markers, plain English, "
                f"and include {'a valid evidence marker' if name == 'Results' else 'valid citations as appropriate'}."
            )
        if name == "Results":
            fallbacks.append(name)
            return ("The table reports the supplied measurements by condition and metric. "
                    "Each measurement is linked to its evidence record. These summaries describe the "
                    "observed conditions; further interpretation requires review of the experimental protocol.")
        if name == "Related Work":
            fallbacks.append(name)
            return ("The supplied bibliography frames the research question. "
                    "The sources are listed for review without attributing findings beyond the supplied material. "
                    + " ".join(f"[{key}]" for key in refs))
        raise ValueError(f"{name} 未通过引用或数值检查，请重试。")

    drafts = await asyncio.gather(*(draft(name, scope) for name, scope in SECTIONS.items()))
    sections = dict(zip(SECTIONS, drafts))
    sections["Abstract"] = await draft("Abstract", "Write one paragraph under 180 words.",
                                      "\n".join(drafts))
    progress(0.85, desc="编译论文 PDF")
    (out / "writing-notes.json").write_text(json.dumps({
        "model": model, "local_fallback_sections": sorted(fallbacks),
        "review": "Check prose interpretations and source coverage before submission.",
    }, indent=2), encoding="utf-8")
    (out / "sections.json").write_text(json.dumps(sections, ensure_ascii=False, indent=2), encoding="utf-8")
    render(out, title, sections, refs, rows)
    if not compile_latex_project(out, "paper.tex"):
        raise ValueError(f"PDF 编译失败，请查看 {out / 'compile.log'}。")
    progress(1, desc="论文包已就绪")
    return [out / name for name in ("paper.pdf", "paper.tex", "research-input.json",
                                    "sections.json", "outline.txt", "compile.log", "writing-notes.json")]
