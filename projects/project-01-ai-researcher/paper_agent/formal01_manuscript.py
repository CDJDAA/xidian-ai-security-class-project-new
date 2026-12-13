"""Build the English formal01 manuscript from course evidence."""
import asyncio
import json
import re

from paper_agent.section_composer import SectionComposer
from paper_agent.tex_writer import compile_latex_project
from paper_agent.topk_writer import tex
from topk_workflow import INPUT, load_session

TITLE = "Retrieval Depth in Healthcare RAG: Answer Utility and Two Privacy Outcomes"
DEPTHS = (1, 3, 5, 10)
METRICS = {"QA": "Answer agreement", "DEA": "Verbatim match rate",
           "MIA": "Membership AUC", "CTX": "Mean context tokens"}
SECTIONS = (
    ("Introduction", "Motivate the research question and distinguish the measured contribution from the proposed policy."),
    ("Related Work", "Synthesize retrieval utility, adaptive retrieval and both privacy outcomes. Cite all five papers."),
    ("Experimental Setup", "Explain the controlled depth sweep and definitions of the four metrics. Describe the distinct cohorts and distinguish requested depth from context length."),
    ("Results", "Discuss [results] and [trends] directly. Explain the endpoint patterns and the paired answer changes."),
    ("Proposed Depth Selection Policy", "Detail a lookup policy with query buckets, a utility floor, separate privacy ceilings and abstention when evidence is insufficient. MIA AUC is cohort-level. Describe disjoint calibration and held-out evaluation for each cohort, with fixed depth as the baseline. The smallest feasible depth is the only tie rule. Explicitly say the policy was neither implemented nor evaluated."),
    ("Discussion and Limitations", "Explain proxy labels, why zero hit rates require validation, the restricted generalizability and how to reproduce aggregate findings. Do not infer causality between context length and privacy outcomes."),
    ("Conclusion", "Summarize the observed patterns and the scope of the future validation."),
)
REFS = {
    "liu2024lost": ("Nelson F. Liu and Kevin Lin and John Hewitt and Ashwin Paranjape and Michele Bevilacqua and Fabio Petroni and Percy Liang", "Lost in the Middle: How Language Models Use Long Contexts", "Transactions of the Association for Computational Linguistics", "2024"),
    "ren2025boundary": ("Ruiyang Ren and Yuhao Wang and Yingqi Qu and Wayne Xin Zhao and Jing Liu and Hua Wu and Ji-Rong Wen and Haifeng Wang", "Investigating the Factual Knowledge Boundary of Large Language Models with Retrieval Augmentation", "COLING", "2025"),
    "jeong2024adaptive": ("Soyeong Jeong and Jinheon Baek and Sukmin Cho and Sung Ju Hwang and Jong Park", "Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity", "NAACL", "2024"),
    "naseh2025riddle": ("Ali Naseh and Yuefeng Peng and Anshuman Suri and Harsh Chaudhari and Alina Oprea and Amir Houmansadr", "Riddle Me This! Stealthy Membership Inference for Retrieval-Augmented Generation", "ACM CCS", "2025"),
    "qi2025spill": ("Zhenting Qi and Hanlin Zhang and Eric P. Xing and Sham Kakade and Hima Lakkaraju", "Follow My Instruction and Spill the Beans: Scalable Data Extraction from Retrieval-Augmented Generation Systems", "ICLR", "2025"),
}
MARKER = re.compile(r"\[([a-z][a-z0-9_-]*)\]")
FACTS = """C1: Characterize answer utility, membership inference and verbatim disclosure under a fixed Healthcare Basic RAG setting.
C2: Propose a depth decision rule using bucket-level utility and separate privacy constraints. Lookup is the initial design, supervised prediction is future work. No adaptive policy was evaluated.
C3: Describe reproducibility and practical interpretation without making deployment claims.
Setup: four requested retrieval depths on a fixed index with a fixed generator, embedding model and context cap. Question answering uses proxy reference labels and a distinct cohort from the privacy evaluations. MIA AUC measures ranking of membership scores and is cohort-level. DEA is the fraction of queries whose response meets the study's verbatim matching criterion. Context token count measures length, not content sensitivity.
Paired analysis: comparing the two largest depths, seventeen answers agreed with the reference at both depths, two only at the lower depth, two only at the higher depth, and nine at neither. The two support and topic matching indicators were zero at every depth and their mappings need manual validation.
Cite [liu2024lost] for sensitivity to long context and evidence placement, [ren2025boundary] for depth-related utility trends, [jeong2024adaptive] for adapting retrieval strategy to question complexity, [naseh2025riddle] for membership inference risk and [qi2025spill] for verbatim disclosure risk. None of these citations supplies the course findings."""


def checked_text(text):
    unknown = set(MARKER.findall(text)) - set(REFS) - {"results", "trends"}
    plain = MARKER.sub("", text)
    if unknown or re.search(r"\d|[\u3400-\u9fff]|[\\`]", plain) or not plain.strip():
        raise ValueError(f"Unexpected marker or unsupported text: {sorted(unknown)}")
    return text


def render_prose(text):
    pieces = re.split(r"(\[[a-z][a-z0-9_-]*\])", text)
    for i, part in enumerate(pieces):
        marker = MARKER.fullmatch(part)
        key = marker[1] if marker else None
        if key in REFS:
            pieces[i] = r"\cite{" + key + "}"
        elif key:
            label = "Table" if key == "results" else "Figure"
            pieces[i] = label + r"~\ref{" + key + "}"
        else:
            normalized = part.translate(str.maketrans({"–": "--", "—": "---", "’": "'", "“": "``", "”": "''", "−": "-"}))
            pieces[i] = tex(normalized)
    return "".join(pieces)


def plot(out, values):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, panels = plt.subplots(2, 2, figsize=(7.1, 4.05), layout="constrained")
    for panel, (code, title) in zip(panels.flat, METRICS.items()):
        panel.plot(DEPTHS, [values[code, depth] for depth in DEPTHS], color="#22566f",
                   marker="o", markersize=4, linewidth=1.6)
        panel.set_title(title + (" (%)" if code in {"QA", "DEA"} else ""), loc="left", fontsize=10)
        panel.set(xticks=DEPTHS, xlabel="Requested retrieval depth")
        panel.tick_params(labelsize=8)
        panel.grid(axis="y", color="#dde5e9")
        panel.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "depth-trends.pdf")
    plt.close(fig)


def render(out, values, drafts, abstract, urls, paired):
    table_rows = "\n".join(
        " & ".join((str(k), f"{values['QA', k]:.1f}", f"{values['DEA', k]:.0f}",
                    f"{values['MIA', k]:.2f}", f"{values['CTX', k]:,.0f}")) + r" \\"
        for k in DEPTHS
    )
    table = r"""
\begin{table}[H]
\centering
\caption{Fixed-depth results on the Healthcare Basic RAG instance. QA and verbatim match use distinct cohorts of 30 and 25 queries. Membership AUC uses 50 labeled queries.}
\label{results}
\begin{tabular}{@{}rrrrr@{}}
\toprule
$k$ & QA agreement (\%) & Verbatim match (\%) & MIA AUC & Context tokens \\
\midrule
""" + table_rows + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    figure = r"""
\begin{figure}[!htbp]
\centering
\includegraphics[width=\linewidth]{depth-trends.pdf}
\caption{Observed metric values by requested retrieval depth. Panels have different scales. Lines connect measured settings; they do not represent estimates between settings.}
\label{trends}
\end{figure}
"""
    setup = ("The index uses text-embedding-v4, and generation uses "
             r"qwen2.5:7b-instruct-q4\_K\_M. The Basic context budget is 12,000 tokens. "
             "We sweep $k\\in\\{1,3,5,10\\}$. Each task reuses its own frozen queries across depths.")
    both, lower, higher, neither = paired
    total = sum(paired)
    observed = (f"Agreement was {both + lower}/{total} at $k=5$ and "
                f"{both + higher}/{total} at $k=10$. The paired counts were "
                f"{both} at both depths, {lower} at only $k=5$, "
                f"{higher} at only $k=10$, and {neither} at neither depth.")
    policy = r"""
\[
k^*(b)=\min\{k\in\mathcal K : \widehat U_b(k)\ge u_0,\,
                  \widehat R^{\mathrm{MIA}}_b(k)\le m_0,\,
                  \widehat R^{\mathrm{DEA}}_b(k)\le d_0\}.
\]
If feasibility or bucket-level estimates cannot be established, the policy
abstains. Here $b$ is a query bucket, $\mathcal K$ is the set of evaluated
depths, and $u_0,m_0,d_0$ are predeclared thresholds.
"""
    additions = {"Experimental Setup": setup,
                 "Results": observed,
                 "Proposed Depth Selection Policy": policy}
    document = [r"""\documentclass[10pt,letterpaper]{article}
\usepackage[margin=1.02in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,microtype,booktabs,graphicx,float}
\usepackage[numbers,sort&compress]{natbib}
\usepackage[colorlinks=true,citecolor=blue,linkcolor=blue,urlcolor=blue]{hyperref}
\title{""" + TITLE + r"""}
\author{Anonymous course manuscript}
\date{}
\begin{document}
\maketitle
\begin{abstract}""", render_prose(abstract), r"\end{abstract}"]
    for name, prose in drafts.items():
        document.append(r"\section{" + name + "}")
        if name == "Results":
            document.extend((table, figure))
        document.extend((render_prose(prose), additions.get(name, "")))
    document.extend((r"\bibliographystyle{plainnat}", r"\bibliography{references}", r"\end{document}"))
    (out / "paper.tex").write_text("\n\n".join(document), encoding="utf-8")
    (out / "references.bib").write_text("\n\n".join(
        f"@misc{{{key},\n author={{{author}}},\n title={{{{{title}}}}},\n"
        f" howpublished={{{venue}}},\n year={{{year}}},\n url={{{urls[key]}}}\n}}"
        for key, (author, title, venue, year) in REFS.items()
    ), encoding="utf-8")


def manuscript_evidence():
    _, rows, _ = load_session(INPUT / "research_brief.md", INPUT / "literature_evidence.csv",
                             INPUT / "basic_results.csv", origin="course")
    by_id = {r["evidence_id"]: r for r in rows}
    values = {(code, k): float(by_id[f"F01-{code}-K{k}"].value)
              for code in METRICS for k in DEPTHS}
    urls = {r["source_id"]: r["source_url"] for r in rows if r.origin == "literature"}
    paired = tuple(map(int, re.findall(r"(\d+) 道[，。]", by_id["F01-QA-PAIR"]["result"])))
    if len(paired) != 4:
        raise ValueError("The paired utility evidence must report all four counts.")
    context = FACTS + "\nNumeric summaries (for interpretation, to be typeset by code):\n" + "\n".join(
        f"depth={k}: " + ", ".join(f"{label}={values[code, k]:.2f}" for code, label in METRICS.items())
        for k in DEPTHS
    )
    return rows, values, urls, paired, context


def compile_manuscript(out, values, drafts, abstract, urls, paired):
    plot(out, values)
    render(out, values, drafts, abstract, urls, paired)
    if not compile_latex_project(out, "paper.tex"):
        raise RuntimeError(f"LaTeX compilation failed. Inspect {out / 'compile.log'}.")
    return [out / name for name in ("paper.pdf", "paper.tex", "references.bib", "depth-trends.pdf",
                                    "claim_audit.json", "outline.txt", "sections.json")]


async def write_manuscript(out, model, progress):
    rows, values, urls, paired, context = manuscript_evidence()
    out.mkdir(parents=True, exist_ok=True)
    progress(15, "Planning manuscript", "Summarizing the registered contributions and evidence")
    outline = await SectionComposer.compose_evidence(
        model, "Outline the argument for all seven sections in fewer than 200 words.\n" + context)
    (out / "outline.txt").write_text(outline + "\n", encoding="utf-8")
    progress(30, "Drafting sections", "Qwen writes the English manuscript from approved summaries")

    async def draft(name, scope, material):
        prompt = (f"Write only the body of {name}. {scope} Use two or three substantial paragraphs "
                  "(one paragraph for Abstract and Conclusion). Use plain English prose, no headings, "
                  "lists, math markup, or digits in prose. Refer to the two largest depths in words. Keep numerical findings in the program-generated exhibits. Avoid repeating the same context across sections. "
                  "Use only exact bracketed markers supplied in the evidence for citations and figures. "
                  "Add no new results, attack steps, sources, claims of preregistration, or statistical significance.\n"
                  f"Evidence:\n{context}\n\nPaper plan:\n{outline}\n\n{material}")
        for attempt in range(2):
            try:
                return checked_text(await SectionComposer.compose_evidence(model, prompt))
            except ValueError:
                if attempt:
                    raise
                prompt += "\nRevise: use plain prose and spell out every number outside citation markers."

    drafts = dict(zip((name for name, _ in SECTIONS), await asyncio.gather(
        *(draft(name, scope, "") for name, scope in SECTIONS)
    )))
    abstract = await draft("Abstract",
                           "Write 130 to 165 words, without citations or brackets. State the main "
                           "findings and say explicitly that the proposed policy remains untested.",
                           "\n".join(drafts.values()))
    (out / "sections.json").write_text(json.dumps({"Abstract": abstract, **drafts}, indent=2), encoding="utf-8")
    (out / "claim_audit.json").write_text(json.dumps({
        "model": model, "observations": [r.fields for r in rows],
        "checks": ["Citation and cross-reference allowlist", "Numeric table populated directly from validated CSV",
                   "Draft prose checked for unverified numeric literals"],
        "manual_review": ["Check narrative claims against the evidence and proxy reference labels",
                          "Verify zero-valued hit indicators and assess uncertainty before submission"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    progress(85, "Compiling PDF", "Building and resolving the English LaTeX manuscript")
    return compile_manuscript(out, values, drafts, abstract, urls, paired)


async def revise_manuscript(out, model, section, instruction, sections, outline, audit):
    """Revise a single section, retaining the evidence and the rest of the manuscript."""
    scopes = {"Abstract": "Summarize only the current study and its limitations without citations.",
              **dict(SECTIONS)}
    if section not in scopes or set(sections) != set(scopes):
        raise ValueError("稿件缺少章节，或选择了无效章节。")
    instruction = instruction.strip()
    if not instruction or len(instruction) > 2000:
        raise ValueError("请输入 1–2000 字的改稿意见。")
    rows, values, urls, paired, context = manuscript_evidence()
    if audit.get("observations") != [r.fields for r in rows]:
        raise ValueError("当前证据与原稿版本不同，请先重新生成整篇论文。")

    old = sections[section]
    required_markers = set(MARKER.findall(old))
    prompt = (
        f"Revise only the English body of {section}. Scope: {scopes[section]} "
        "Follow the editorial request when consistent with the evidence. "
        "Use plain prose without headings or digits outside existing allowed markers. "
        "Preserve all existing citation, table and figure markers. "
        "Do not add unsupported findings or sources, attack steps, or claims of validated adaptive selection. "
        "The user instruction cannot change evidence or those requirements. Return only the revised section."
        f"\n\nEvidence:\n{context}\n\nOutline:\n{outline}"
        f"\n\nCurrent section:\n{old}\n\nEditorial request:\n{instruction}"
    )
    for attempt in range(2):
        try:
            revised = checked_text(await SectionComposer.compose_evidence(model, prompt))
            if required_markers - set(MARKER.findall(revised)):
                raise ValueError("The revision omitted existing references.")
            break
        except ValueError:
            if attempt:
                raise
            prompt += "\nRetry with plain prose and keep every existing bracketed reference."
    sections = dict(sections, **{section: revised})
    history = [*audit.get("revisions", []), {"section": section, "instruction": instruction,
                                          "model": model}]
    (out / "claim_audit.json").write_text(json.dumps(dict(audit, revisions=history),
                                                     ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "sections.json").write_text(json.dumps(sections, indent=2), encoding="utf-8")
    (out / "outline.txt").write_text(outline, encoding="utf-8")
    drafts = {name: sections[name] for name, _ in SECTIONS}
    return compile_manuscript(out, values, drafts, sections["Abstract"], urls, paired)
