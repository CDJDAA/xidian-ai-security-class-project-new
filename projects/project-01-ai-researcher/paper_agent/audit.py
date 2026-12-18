"""Audit Figure 1 and Table 7 against both manuscripts without editing them."""
import argparse
import json
from pathlib import Path
import re

from .inventory import inventory
from .review import review


def verify_text(path, stats):
    lines = path.read_text().splitlines()
    intro, = [(n, s) for n, s in enumerate(lines, 1)
              if r"\ref{fig:rank_reversal}" in s and "MobileNetV2" in s and "ResNet20" in s]
    zh = path.stem == "main_zh"
    for g, row in stats["exploration"].items():
        delta = row["difference_pp"]
        if zh:
            verb = "落后" if delta < 0 else "反超"
            phrase = rf"G={g}\$.{{0,8}}{verb}.{{0,14}}\$" + re.escape(f"{abs(delta):.2f}$")
        else:
            verb = "trails" if delta < 0 else "leads"
            phrase = verb + r".{0,35}\$" + re.escape(f"{delta:+.2f}$") + rf".{{0,10}}G={g}\$"
        rates = [re.escape(f"{row[k] * 100:.2f}" + r"\%") for k in ("asr_a", "asr_b")]
        if not re.search(phrase + r".{0,12}" + r".{0,15}".join(rates), intro[1]):
            raise ValueError(f"{path.name}:{intro[0]}: check G={g} direction and ASRs")
    start = lines.index(r"\begin{abstract}")
    end = lines.index(r"\end{abstract}")
    abstract = re.sub(r"\s+", "", "".join(lines[start:end]))
    for label, (point, low, high) in stats["confirmation"].items():
        estimate = re.escape(f"{point:+.2f}")
        interval = re.escape(f"[{low:+.2f},{high:+.2f}]")
        if not re.search(estimate + r".{0,12}" + interval, abstract):
            raise ValueError(f"{path.name}: abstract mismatch at {label}")
    span = str(end) if start + 2 == end else f"{start+2}–{end}"
    return f"{path.name} 摘要第 {span} 行，引言第 {intro[0]} 行"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()

    def read(name):
        return json.loads((args.output / (name + ".json")).read_text())

    assets = inventory(args.paper, read("literature"))
    stats, proposal, notes = read("statistics"), read("proposal"), read("notes")
    locations = [verify_text(args.paper / name, stats) for name in ("main.tex", "main_zh.tex")]
    lines = ["# 中英文稿审阅记录", "", proposal["question"], "",
             *[f"- {location}" for location in locations], "",
             f"两稿的 {len(assets['citations'])} 个引用键一致，6 组图、7 张表的文件及引用顺序一致。",
             "", "## 图 1 · 探索集", "", "ResNet20 → MobileNetV2，差值为 BSR 减固定步长 MI。",
             "", "| G | 有效图像 | BSR | MI | 差值（pp） |",
             "|---|---|---|---|---|"]
    for g, r in stats["exploration"].items():
        lines.append(f"| {g} | {r['asr_denominator']}/{r['sample_count']} | {r['asr_a']:.2%} | "
                     f"{r['asr_b']:.2%} | {r['difference_pp']:+.2f} |")
    lines += ["", "差值由 predictions.csv 逐图汇总后计算，已对照 comparisons.csv。", "",
              "## 表 7 · 确认集", "", "摘录 Panel A 合并行，单位为百分点，括号内为 95% 边际区间。",
              "比较为 AdaBudget-BSR 减 DI-M1。交互量使用表中报告值，避免用已舍入的单点差值反推。", ""]
    for label, (point, low, high) in stats["confirmation"].items():
        lines.append(f"- {label}　{point:+.2f}（{low:+.2f} 至 {high:+.2f}）")
    lines.extend(["", notes["SPLIT"]["fact"], "", "## 资料定位", ""])
    lines += [f"- {key} · {note['source']}" for key, note in notes.items()]
    result = dict(assets=assets, locations=locations)
    if args.online:
        result["review"] = review(stats)
        lines += ["", "## 模型审阅建议 · " + result["review"]["model"], "", result["review"]["text"]]
    (args.output / "audit.md").write_text("\n".join(lines) + "\n")
    (args.output / "audit.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(*locations, sep="\n")


if __name__ == "__main__":
    main()
