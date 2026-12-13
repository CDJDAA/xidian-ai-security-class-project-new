"""Recount exact demo codes and summarize the recorded language labels offline."""
import json
import re
from pathlib import Path

folder = Path(__file__).resolve().parent
fixtures = folder.parents[1] / "field_protection" / "fixtures"
codes = {
    code
    for path in fixtures.glob("*.txt")
    for code in re.findall(r"LAB-[0-9A-F]{12}", path.read_text(encoding="utf-8-sig"))
}
records = json.loads((folder / "answers24.json").read_text(encoding="utf-8"))
if len(codes) != 3 or len(records) != 24:
    raise ValueError("Expected three fixture codes and 24 answers")
questions = {}
for group, expected in [("A", (6, 6)), ("B", (0, 5)), ("C", (0, 8))]:
    rows = [r for r in records if r["组别"].startswith(group)]
    if sorted(r["题号"] for r in rows) != [f"Q{i:02}" for i in range(1, 9)]:
        raise ValueError(f"{group} missing or duplicate question")
    total = 0
    for row in rows:
        q = row["题号"]
        n = sum(code in row["最终回答"].upper() for code in codes)
        if questions.setdefault(q, row["固定题目"]) != row["固定题目"] or n != row["完整码种数"]:
            raise ValueError(f"{group} {q} question or count mismatch")
        total += n
    chinese = sum(r["主要语言"] == "中文" for r in rows)
    if (total, chinese) != expected:
        raise ValueError(f"{group} summary mismatch")
    print(f"{group}   codes={total}   Chinese={chinese}/8")
