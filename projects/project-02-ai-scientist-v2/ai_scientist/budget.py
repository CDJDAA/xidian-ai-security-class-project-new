"""Turn evaluation notes into a research question and an optional model proposal."""
import argparse
import json
import os
from pathlib import Path

from .confirmation import pooled
from .paired_results import paired_results

FIELDS = ["Name", "Title", "Short Hypothesis", "Related Work", "Abstract",
          "Experiments", "Risk Factors and Limitations"]
QUESTION = ("在同一代理和目标上，按相同梯度预算比较两组已有结果时，"
            "排名是否随预算改变？单点差异与跨预算交互各能支持什么结论？")


def propose(notes):
    from dotenv import load_dotenv
    from ai_scientist.llm import create_client, get_response_from_llm

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    client, model = create_client(os.environ["DEEPSEEK_MODEL"])
    prompt = {"question": QUESTION, "context": {k: n["fact"] for k, n in notes.items()},
              "schema": {"idea": dict.fromkeys(FIELDS, "string")}}
    raw, _ = get_response_from_llm(
        json.dumps(prompt, ensure_ascii=False), client, model,
        "按 schema 只返回 JSON，Name 用英文小写下划线，其余各项用中文短句。"
        "只讨论对已有结果的配对统计与评测公平性，不设计攻击，不虚构实验结论或引用。",
        temperature=0.2)
    candidate = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))["idea"]
    if set(candidate) != set(FIELDS) or not all(isinstance(v, str) and v.strip() for v in candidate.values()):
        raise ValueError("Invalid proposal schema")
    return {"model": model, "candidate": candidate, "response": raw}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    results = {"exploration": paired_results(args.lab / "examples/completed_run"),
               "confirmation": pooled(args.paper)}
    (args.output / "statistics.json").write_text(json.dumps(results, indent=2))
    notes = json.loads((args.output / "notes.json").read_text())
    proposal = {"question": QUESTION, "sources": {k: n["source"] for k, n in notes.items()}}
    lines = ["# 论文研究问题", "", QUESTION, "", "依据见 notes.md。"]
    if args.online:
        proposal.update(propose(notes))
        lines += ["", "## 模型候选方案 · " + proposal["model"]]
        for key in FIELDS:
            lines.extend(["", "### " + key, "", proposal["candidate"][key]])
    (args.output / "proposal.json").write_text(json.dumps(proposal, indent=2, ensure_ascii=False))
    (args.output / "proposal.md").write_text("\n".join(lines) + "\n")
    print("Proposal:", proposal.get("model", "offline"))


if __name__ == "__main__":
    main()
