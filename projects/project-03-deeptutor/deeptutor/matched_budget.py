"""Retrieve protocol evidence locally and optionally explain it via DeepTutor."""
import argparse
import asyncio
import json
from pathlib import Path
import re

# Keep the source text local. Only the short study cards are sent for explanation.
CARDS = {
    "ASR": ("attack success rate", "干净预测正确样本集合", "样本内对种子取均值",
            "如何选择分母和汇总单位？", "每个目标只统计干净预测正确的图像。先在图像内平均种子，再求目标 ASR，最后对目标等权平均。"),
    "G": ("gradient budget", "静态配置", "墙钟时间单独列示",
          "预算相同能否推出耗时相同？", "G 是单样本模型与视图的梯度计数。墙钟时间还受设备、模型与批处理效率影响。"),
    "SPLIT": ("held-out set", "Exp~5、Exp~9", "独立新抽样",
              "三次分析是否独立抽样？", "探索集与确认集不重叠。Exp 5、9、10 复用同一确认集。"),
    "CI": ("paired bootstrap interval", "共享图像索引", "边际区间",
           "置信区间按什么单位配对？", "使用共享图像索引做配对自助抽样，报告未校正的边际 95% 区间。"),
}


def retrieve(paper, output):
    refs = json.loads((output / "literature.json").read_text())
    bsr = refs["wang2024boosting"]
    notes = {"BSR": dict(term="block shuffle and rotation", question="BSR 的题录依据是什么？",
                          fact=bsr["title"], source=f"wang2024boosting · {bsr['pdf']} p.{bsr['page']}",
                          evidence=bsr["text"])}
    lines = (paper / "main_zh.tex").read_text().splitlines()
    for key, (term, first, second, question, fact) in CARDS.items():
        matches = [(n, line) for n, line in enumerate(lines, 1)
                   if first in line and second in line and not line.lstrip().startswith("%")]
        if len(matches) != 1:
            raise ValueError(f"{key}: expected one matching source, found {len(matches)}")
        number, line = matches[0]
        notes[key] = dict(term=term, question=question, fact=fact,
                          source=f"main_zh.tex:{number}", evidence=line)
    return notes


async def explain(notes):
    from deeptutor.services.config.model_catalog import ModelCatalogService
    from deeptutor.services.llm.factory import complete

    service = ModelCatalogService(Path("data/user/settings/model_catalog.json"))
    catalog = service.load()
    profile = service.get_active_profile(catalog, "llm")
    model = service.get_active_model(catalog, "llm")["model"]
    facts = {k: [v["question"], v["fact"]] for k, v in notes.items()}
    answer = await complete(json.dumps(facts, ensure_ascii=False),
                            system_prompt="输入按编号给出问题与依据。仅依据各自的依据，用中文简答，"
                            "输出同样编号为键、答案字符串为值的 JSON 对象，无其他文字。",
                            model=model, api_key=profile["api_key"], binding=profile["binding"],
                            base_url=profile["base_url"], max_retries=1, temperature=0.1)
    answers = json.loads(re.sub(r"^```(?:json)?|```$", "", answer.strip()))
    if answers.keys() != facts.keys() or not all(isinstance(a, str) and a.strip() for a in answers.values()):
        raise ValueError("Unexpected answer keys or values")
    for k, value in notes.items():
        value.update(answer=answers[k], model=model)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    notes = retrieve(args.paper, args.output)
    if args.online:
        asyncio.run(explain(notes))
    lines = ["# 评测口径与问答"]
    for key, note in notes.items():
        lines.extend(["", f"## {key} · {note['term']}", "", note["question"], "",
                      note["fact"], "", f"出处　{note['source']}"])
        if "answer" in note:
            lines += ["", f"{note['model']}　{note['answer']}"]
    (args.output / "notes.md").write_text("\n".join(lines) + "\n")
    (args.output / "notes.json").write_text(json.dumps(notes, ensure_ascii=False, indent=2))
    print(len(notes), "study cards,", notes["ASR"].get("model", "offline"))


if __name__ == "__main__":
    main()
