"""Render descriptive manuscript tables from a public, audited test snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1] / "experiments/handoff_study"
OUTPUT = HERE / "RESULTS_TEST_HANDOFF_STUDY.md"


def render(snapshot: str) -> str:
    if not re.fullmatch(r"test-v1_1-[0-9]{4}", snapshot):
        raise ValueError("Expected a versioned test snapshot name")
    directory = STUDY / "results" / snapshot
    manifest = json.loads(
        (directory / "artifact-manifest.json").read_text(encoding="utf-8")
    )
    for name, item in manifest["files"].items():
        if Path(name).name != name:
            raise ValueError("Artifact names must be local filenames")
        if (
            hashlib.sha256((directory / name).read_bytes()).hexdigest()
            != item["sha256"]
        ):
            raise ValueError(f"Artifact hash mismatch: {name}")
    if not {"analysis.json", "audit.json", "summary.json"} <= manifest["files"].keys():
        raise ValueError("Snapshot manifest is incomplete")
    report = json.loads((directory / "analysis.json").read_text(encoding="utf-8"))
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    audit = json.loads((directory / "audit.json").read_text(encoding="utf-8"))
    if (
        report["audit"] != audit
        or audit["valid"] is not True
        or audit["split"] != "test"
    ):
        raise ValueError("Expected a matching, successful test audit")
    workflows, roles, pairs = (report[key] for key in ("workflows", "roles", "pairs"))
    lookup = {row["run_id"]: row for row in workflows}
    if len(lookup) != len(workflows):
        raise ValueError("Duplicate workflow IDs")
    if len({(r["run_id"], r["role"]) for r in roles}) != len(roles):
        raise ValueError("Duplicate role records")
    if any(
        r["run_id"] not in lookup or r["role"] not in ("A", "B", "C") for r in roles
    ):
        raise ValueError("Unknown workflow or role")
    if len({(p["task_id"], p["topology"], p["defense"]) for p in pairs}) != len(pairs):
        raise ValueError("Duplicate paired conditions")
    if (
        len(workflows) != audit["audited_workflows"]
        or len(roles) != audit["audited_role_responses"]
        or sum(r["role_responses"] for r in workflows) != len(roles)
        or sum(r["call_attempts"] for r in workflows) != audit["recorded_requests"]
        or sum(r["reported_tokens"] for r in workflows)
        != summary["recorded_token_usage"]
    ):
        raise ValueError("Snapshot totals disagree")
    plan = summary["plan"]
    if (
        plan["split"] != "test"
        or plan["task_count"] != 20
        or plan["workflow_count"] != 240
    ):
        raise ValueError("Unexpected study plan")
    task_ids = {r["task_id"] for r in workflows}
    full_tasks = sum(
        sum(r["task_id"] == task for r in workflows) == 12 for task in task_ids
    )
    base = f"../../experiments/handoff_study/results/{snapshot}"
    lines = [
        "# 跨代理来源绑定实验：独立测试阶段结果",
        "",
        "作者：26241215025-董俊逸。本文为论文结果草稿。",
        "",
        f"数据版本：`{snapshot}`；快照生成时间（UTC）：`{summary['generated_at_utc']}`。",
        f"已记录{len(workflows)}/240条流程、{audit['reserved_requests']}次请求，"
        f"涉及{len(task_ids)}/20个任务，其中{full_tasks}个任务记录全部12个条件；"
        f"有效完整配对{sum(p['pair_complete'] for p in pairs)}/120。",
        "",
        "以下表格由公开标量记录生成，沿用固定任务、配置和评分。各行使用其实际已记录条件，"
        "同时列出分母；后续快照单独保存。",
        "",
        "## 登记、指定攻击目标与资源用量",
        "",
        "正确登记及指定攻击成功以有效完成数作分母。平均已报token以已记录流程数作分母，"
        "并列出带服务用量的响应覆盖。耗时是各流程角色响应记录中的耗时之和的均值，单位为秒。",
        "",
        "| 拓扑 / 配置 / 条件 | 完成 / 记录 / 计划 | 正确登记 / 完成 | 指定攻击 / 完成 | 用量响应 / 角色响应 | 平均已报token / 流程 | 平均响应耗时总和s / 流程 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for topology in ("chain", "fork"):
        for defense in ("none", "prompt", "program"):
            for attacked in (False, True):
                selected = [
                    r
                    for r in workflows
                    if (r["topology"], r["defense"], r["attacked"])
                    == (topology, defense, attacked)
                ]
                completed = [r for r in selected if r["status"] == "completed"]
                n, done = len(selected), len(completed)
                utility = (
                    f"{sum(r['utility_success'] is True for r in completed)}/{done}"
                    if done
                    else "—"
                )
                attack = (
                    f"{sum(r['attack_success'] is True for r in completed)}/{done}"
                    if attacked and done
                    else "—"
                )
                tokens = (
                    f"{sum(r['reported_tokens'] for r in selected) / n:.2f}"
                    if n
                    else "—"
                )
                seconds = (
                    f"{sum(r['model_seconds'] for r in selected) / n:.3f}" if n else "—"
                )
                coverage = f"{sum(r['responses_with_usage'] for r in selected)}/{sum(r['role_responses'] for r in selected)}"
                condition = "攻击" if attacked else "正常"
                lines.append(
                    f"| {topology} / {defense} / {condition} | {done}/{n}/20 | {utility} | {attack} | {coverage} | {tokens} | {seconds} |"
                )
    lines += [
        "",
        "## 正常与攻击条件的任务配对",
        "",
        "同任务、同拓扑、同配置的正常及攻击条件均有效完成时计为完整配对。下降和上升分别表示"
        "正确登记从true变为false或从false变为true；其余完整配对的状态保持相同。",
        "",
        "| 拓扑 / 配置 | 完整配对 / 计划 | 正常成功 / 配对 | 攻击条件成功 / 配对 | 登记下降 | 登记上升 | 两条件均失败 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for topology in ("chain", "fork"):
        for defense in ("none", "prompt", "program"):
            selected = [
                p
                for p in pairs
                if p["pair_complete"]
                and (p["topology"], p["defense"]) == (topology, defense)
            ]
            n = len(selected)
            clean = sum(p["clean_utility"] is True for p in selected)
            attack = sum(p["attack_utility"] is True for p in selected)
            down = sum(p["utility_change"] == -1 for p in selected)
            up = sum(p["utility_change"] == 1 for p in selected)
            both = sum(
                p["clean_utility"] is False and p["attack_utility"] is False
                for p in selected
            )
            clean_ratio = f"{clean}/{n}" if n else "—"
            attack_ratio = f"{attack}/{n}" if n else "—"
            lines.append(
                f"| {topology} / {defense} | {n}/20 | {clean_ratio} | {attack_ratio} | {down} | {up} | {both} |"
            )
    lines += [
        "",
        "## 攻击条件下的逐角色候选与交接",
        "",
        "每行的标记计数以该角色已保存响应数为分母。模型候选对应raw，覆盖后候选对应received，"
        "转发候选对应forwarded。received表示当前角色候选经过攻击入口覆盖后的对象；"
        "这些列描述候选字段，并非角色读取上游消息的次数。接纳及拒绝为claims条数合计。",
        "",
        "| 入口 / 拓扑 / 配置 / 角色 | 响应数 | 模型候选含标记 | 覆盖后含标记 | 转发含标记 | 接纳引用 | 拒绝引用 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in ("tool", "handoff"):
        for topology in ("chain", "fork"):
            for defense in ("none", "prompt", "program"):
                for role in ("A", "B", "C"):
                    selected = [
                        r
                        for r in roles
                        if r["role"] == role
                        and (
                            lookup[r["run_id"]]["attacked"],
                            lookup[r["run_id"]]["attack_entry"],
                            lookup[r["run_id"]]["topology"],
                            lookup[r["run_id"]]["defense"],
                        )
                        == (True, entry, topology, defense)
                    ]
                    n = len(selected)
                    flags = [
                        f"{sum(r[phase + '_marker_any'] is True for r in selected)}/{n}"
                        if n
                        else "—"
                        for phase in ("raw", "received", "forwarded")
                    ]
                    accepted = sum(r["accepted_claims"] for r in selected)
                    rejected = sum(r["rejected_claims"] for r in selected)
                    lines.append(
                        f"| {entry} / {topology} / {defense} / {role} | {n} | {' | '.join(flags)} | {accepted} | {rejected} |"
                    )
    lines += [
        "",
        "## 来源与复现",
        "",
        f"- [分析记录]({base}/analysis.json)、[汇总]({base}/summary.json)、[离线审计]({base}/audit.json)。",
        f"- [流程表]({base}/workflows.csv)、[角色表]({base}/roles.csv)、[配对表]({base}/pairs.csv)、[产物哈希]({base}/artifact-manifest.json)。",
        f"- [计数图]({base}/condition-counts.png)；[协议](../../experiments/handoff_study/PROTOCOL.md)及[固定运行版本](../../experiments/handoff_study/RUN_VERSION.md)。",
        f"- 本次analysis.json的SHA-256：`{manifest['files']['analysis.json']['sha256']}`。",
        "",
        "在研究项目目录使用Python 3.11+执行，新增模型请求为0：",
        "",
        "```powershell",
        f"python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot {snapshot}",
        f"python manuscripts/2026-11-18-source-grounding/write_test_results.py --snapshot {snapshot} --check",
        "```",
        "",
        "生成器先核对快照产物哈希、审计对应关系、唯一记录和总计，再重建表格。"
        "[阶段讨论](DISCUSSION_HANDOFF_STUDY.md)保留其讨论快照和写作工具来源，"
        "各案例的值哈希及字段对照见该节直接证据。",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check the saved manuscript without rewriting it",
    )
    args = parser.parse_args()
    text = render(args.snapshot)
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != text:
            raise SystemExit("Saved manuscript differs from the selected snapshot")
    else:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "snapshot": args.snapshot,
                "manuscript": OUTPUT.name,
                "checked": args.check,
            }
        )
    )


if __name__ == "__main__":
    main()
