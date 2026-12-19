"""知识库检索脚本：按六轴字段与元数据查询 catalog.json，定位到原文。

检索闭环：查询 → 命中列表 → 定位 note_path / url →（人工精读后）回写更新 catalog。

用法示例（在 multi-agent-security-research 目录执行）：

  # 按六轴某一轴子串检索
  python experiments/source_tracking/scripts/search_kb.py --axis attack_surface 记忆
  python experiments/source_tracking/scripts/search_kb.py --axis failure_mechanism 串谋

  # 按主题标签（group）检索
  python experiments/source_tracking/scripts/search_kb.py --group defense

  # 按范围（scope）检索
  python experiments/source_tracking/scripts/search_kb.py --scope direct-mas

  # 按优先级（priority）检索
  python experiments/source_tracking/scripts/search_kb.py --priority core

  # 全文关键词（在 title/summary/question/limit 中模糊匹配）
  python experiments/source_tracking/scripts/search_kb.py --keyword 提示注入

  # 按 ID 精确查询
  python experiments/source_tracking/scripts/search_kb.py --id P25

  # 列出所有六轴取值（帮助了解可用检索词）
  python experiments/source_tracking/scripts/search_kb.py --list-axis attack_surface

  # 输出 JSON（便于程序消费）
  python experiments/source_tracking/scripts/search_kb.py --axis attack_surface 记忆 --json

说明：
  - 多个条件可叠加，命中的是「同时满足全部条件」的条目。
  - 六轴子串匹配是大小写不敏感的；关键词匹配覆盖 title/summary/question/limit/short。
  - 检索只读 catalog.json，不修改任何文件；更新知识库需另走人工编辑或 add_six_axis.py。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[3] / "papers" / "catalog.json"

SIX_AXIS_KEYS = (
    "system_structure",
    "attack_surface",
    "attacker_capability",
    "failure_mechanism",
    "security_consequence",
    "defense_evidence",
)


def load() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _axis_text(entry: dict, key: str) -> str:
    return str(entry.get("six_axis", {}).get(key, ""))


def match(entry: dict, args: argparse.Namespace) -> bool:
    # ID 精确
    if args.id and entry.get("id") != args.id:
        return False
    # 主题标签 group
    if args.group and entry.get("group") != args.group:
        return False
    # 范围 scope
    if args.scope and entry.get("scope") != args.scope:
        return False
    # 优先级 priority
    if args.priority and entry.get("priority") != args.priority:
        return False
    # 六轴子串
    if args.axis and args.axis_value is not None:
        needle = args.axis_value.lower()
        if needle not in _axis_text(entry, args.axis).lower():
            return False
    # 关键词模糊
    if args.keyword:
        kw = args.keyword.lower()
        haystack = " ".join(
            str(entry.get(k, ""))
            for k in ("title", "summary", "question", "limit", "short", "method", "surface")
        ).lower()
        if kw not in haystack:
            return False
    return True


def render_text(entries: list[dict], axis: str | None, axis_value: str | None) -> str:
    lines = [f"命中 {len(entries)} 篇：", ""]
    for e in entries:
        lines.append(f"[{e['id']}] {e.get('short', '')} — {e.get('title', '')}")
        lines.append(f"    年份 {e.get('year', '?')} · scope={e.get('scope')} · group={e.get('group')} · priority={e.get('priority')}")
        if e.get("note_path"):
            lines.append(f"    阅读卡片: papers/{e['note_path'].replace('notes/', 'notes/')}")
        if e.get("url"):
            lines.append(f"    原始来源: {e.get('url')}")
        if e.get("summary"):
            lines.append(f"    摘要: {e['summary']}")
        if axis and axis_value is not None:
            lines.append(f"    {axis} = {_axis_text(e, axis)}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="知识库六轴/元数据检索")
    parser.add_argument("--id", help="按 ID 精确查询（如 P25）")
    parser.add_argument("--group", help="主题标签（如 defense / propagation / collusion）")
    parser.add_argument("--scope", help="范围（direct-mas / transferable-agent / marl / distributed-foundation / security-application）")
    parser.add_argument("--priority", help="优先级（core / extended）")
    parser.add_argument("--axis", choices=SIX_AXIS_KEYS, help="六轴字段名")
    parser.add_argument("--axis-value", dest="axis_value", help="六轴字段的子串匹配值")
    parser.add_argument("--keyword", help="在 title/summary/question/limit 中模糊匹配")
    parser.add_argument("--list-axis", choices=SIX_AXIS_KEYS, dest="list_axis", help="列出该轴所有取值")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument("query", nargs="?", help="位置参数：等同于 --keyword")
    args = parser.parse_args()

    data = load()

    if args.list_axis:
        seen = []
        for e in data:
            v = _axis_text(e, args.list_axis)
            if v and v not in seen:
                seen.append(v)
        for v in seen:
            print(v)
        return

    # 若未指定 axis 但给了 query，按 keyword 处理
    keyword = args.keyword or args.query
    if args.axis and args.axis_value is None and keyword:
        args.axis_value = keyword
    if not args.axis and keyword and args.axis_value is None:
        args.keyword = keyword

    hits = [e for e in data if match(e, args)]

    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    else:
        print(render_text(hits, args.axis, args.axis_value))
        if not hits:
            print("（无命中。可用 --list-axis <轴名> 查看可选取值。）", file=sys.stderr)


if __name__ == "__main__":
    main()
