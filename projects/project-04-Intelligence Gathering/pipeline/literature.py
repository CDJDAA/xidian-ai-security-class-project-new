"""Index a paper bibliography and locate the public BSR abstract."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import unicodedata

import bibtexparser
from pypdf import PdfReader

SOURCE = "wang2024boosting"


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def index(bib):
    refs, identifiers = {}, {}
    for entry in bibtexparser.loads(bib.read_text(encoding="utf-8")).entries:
        key, title = entry["ID"], entry["title"]
        if key in refs or not normalize(title):
            raise ValueError(f"Invalid or duplicate key: {key}")
        ids = ["title:" + normalize(title)]
        if entry.get("doi"):
            ids.append("doi:" + entry["doi"].lower().removeprefix("https://doi.org/"))
        match = re.search(r"arxiv:\s*(\d{4}\.\d+)", entry.get("journal", ""), re.I)
        if match:
            ids.append("arxiv:" + match[1])
        matches = {identifiers[i] for i in ids if i in identifiers}
        if len(matches) > 1:
            raise ValueError(f"Conflicting identifiers: {key}")
        primary = next(iter(matches), key)
        identifiers.update(dict.fromkeys(ids, primary))
        refs[key] = dict(title=title, year=entry.get("year"), primary=primary)
    return refs


def locate(refs, folder):
    for path in sorted(folder.glob("*.pdf")):
        page = PdfReader(path).pages[0].extract_text()
        for key, ref in refs.items():
            if not normalize(page).startswith(normalize(ref["title"])):
                continue
            ref.update(pdf=path.name, page=1)
            if key == SOURCE:
                abstract = re.split(r"\bAbstract\b", page, maxsplit=1)[1]
                abstract = re.split(r"\b1\.\s*Introduction\b", abstract)[0]
                ref["text"] = " ".join(abstract.replace("-\n", "").split())[:1800]
    if not refs[SOURCE].get("text"):
        raise ValueError("Could not verify BSR title and abstract on page 1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ["paper", "pdf-dir", "output"]:
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    refs = index(args.paper / "references.bib")
    locate(refs, args.pdf_dir)
    source = refs[SOURCE]
    if args.online:
        from pipeline.analysis_service import _ai_enrich
        result = asyncio.run(_ai_enrich(source))
        if result.get("analysis_method") != "ai" or not result.get("summary"):
            raise RuntimeError("AI summary unavailable. Check project 04 .env or run offline.")
        source.update(summary=result["summary"], model=os.environ["AI_MODEL"])
    args.output.mkdir(parents=True, exist_ok=True)
    lines = ["# 文献索引", ""]
    for key, ref in refs.items():
        locator = ref["pdf"] + " p.1" if "pdf" in ref else "BibTeX"
        lines.append(f"- [{key}] {ref['title']} ({ref['year']}) · {locator}")
        if "summary" in ref:
            lines.append(f"  - {ref['model']} 摘要　{ref['summary']}")
    (args.output / "literature.md").write_text("\n".join(lines) + "\n")
    (args.output / "literature.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2))
    print(len(refs), "keys,", len({r['primary'] for r in refs.values()}), "works,",
          sum("pdf" in r for r in refs.values()), "PDF matches,", source.get("model", "offline"))


if __name__ == "__main__":
    main()
