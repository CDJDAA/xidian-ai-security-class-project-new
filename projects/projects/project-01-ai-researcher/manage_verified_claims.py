"""Review a claim into a NEW file, or prepare a constrained chapter prompt. No model calls."""
import argparse
import json
from pathlib import Path
from research_agent.verified_claims import record_review, chapter_material

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--claim")
    p.add_argument("--verdict",choices=["supported","partial","insufficient","conflict"])
    p.add_argument("--reviewer")
    p.add_argument("--reason")
    p.add_argument("--scope")
    p.add_argument("--chapter-claims",nargs="+")
    p.add_argument("--bundle",type=Path)
    a=p.parse_args()
    if a.output.exists(): p.error("输出已存在，请选择新文件保留历史")
    value=json.loads(a.catalog.read_text(encoding="utf-8"))
    if a.chapter_claims:
        if not a.bundle: p.error("章节输入必须指定当前证据包 --bundle")
        import hashlib
        text=chapter_material(value,a.chapter_claims,hashlib.sha256(a.bundle.read_bytes()).hexdigest())
    else:
        if not all((a.claim,a.verdict,a.reviewer,a.reason,a.scope)): p.error("逐条核验需提供 claim/verdict/reviewer/reason/scope")
        text=json.dumps(record_review(value,a.claim,a.verdict,a.reviewer,a.reason,a.scope),ensure_ascii=False,indent=2)
    with a.output.open("x",encoding="utf-8") as f: f.write(text)
