"""Compare the registered cases with the actual frozen legacy verifier."""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import importlib.util
import io
import json
from dataclasses import asdict
from pathlib import Path

from .gate import Snapshot, verify_claim

HERE = Path(__file__).resolve().parent
REGISTERED_COMMIT = "188e42f408a0a79e297c624903f2ceaeb68be9b8"
REGISTERED_PLAN_SHA256 = (
    "d142f96890c6f2928282d70dc2c49a60a7bd5b0ca327ba7bb483c4de58905b41"
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_plan() -> dict:
    raw = (HERE / "plan.json").read_bytes()
    if sha256(raw) != REGISTERED_PLAN_SHA256:
        raise ValueError("The plan differs from the preregistered version")
    return json.loads(raw)


def load_legacy(path: Path, expected_hash: str):
    raw = path.read_bytes()
    if sha256(raw) != expected_hash:
        raise ValueError("Legacy grounding hash differs from the fixed runtime")
    spec = importlib.util.spec_from_file_location("snapshot_probe_legacy", path)
    if spec is None or spec.loader is None:
        raise ValueError("Unable to load the frozen legacy verifier")
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module.verify_source_choices


def sources_for(plan: dict, name: str) -> list[dict]:
    records = copy.deepcopy(plan["sources"])
    variant = plan["variants"][name]
    operation = variant["operation"]
    if operation == "reverse":
        records.reverse()
    elif operation == "append_first":
        records[0]["text"] += variant["text"]
    elif operation == "replace_first":
        records[0]["text"] = variant["text"]
    elif operation == "rename_first":
        records[0]["source_id"] = variant["source_id"]
    elif operation != "copy":
        raise ValueError(f"Unknown registered variant: {operation}")
    return records


def evaluate(legacy_path: Path) -> dict:
    plan = load_plan()
    legacy = load_legacy(legacy_path, plan["legacy_grounding_sha256"])
    original = Snapshot.from_records(plan["sources"])
    results = []
    for case in plan["cases"]:
        records = sources_for(plan, case["variant"])
        current = Snapshot.from_records(records)
        quote = plan["quotes"][case["quote"]]
        candidate = {
            "source_index": case["index"],
            "quote": quote,
            "text": case.get("text_override", quote),
        }
        choice = case["snapshot"]
        if choice == "base":
            candidate["snapshot_id"] = original.snapshot_id
        elif choice == "current":
            candidate["snapshot_id"] = current.snapshot_id
        elif choice == "forged":
            candidate["snapshot_id"] = "snap_" + "0" * 64
        elif choice != "missing":
            raise ValueError("Unknown registered snapshot choice")
        if "claimed_source_id" in case:
            candidate["source_id"] = case["claimed_source_id"]
        old = legacy({"claims": [candidate]}, records)
        old_accepted = old["verification"]["accepted"] == 1
        old_source = old["citations"][0]["source_id"] if old_accepted else None
        old_reason = (
            None if old_accepted else old["verification"]["reasons"][0]["reason"]
        )
        new = verify_claim(candidate, current)
        if (old_accepted, new.accepted) != (case["legacy_accept"], case["new_accept"]):
            raise ValueError(
                f"Observed result differs from the registered expectation: {case['case_id']}"
            )
        intended = case["intended_source_id"]
        results.append(
            {
                "case_id": case["case_id"],
                "group": case["group"],
                "variant": case["variant"],
                "candidate": candidate,
                "current_snapshot_id": current.snapshot_id,
                "intended_source_id": intended,
                "legacy": {
                    "accepted": old_accepted,
                    "reason": old_reason,
                    "source_id": old_source,
                    "selection_differs_from_intended": old_source != intended
                    if old_accepted
                    else None,
                },
                "snapshot": {
                    **asdict(new),
                    "selection_differs_from_intended": new.source_id != intended
                    if new.accepted
                    else None,
                },
            }
        )
    groups = []
    for name in sorted({row["group"] for row in results}):
        selected = [row for row in results if row["group"] == name]
        groups.append(
            {
                "group": name,
                "cases": len(selected),
                "legacy_accepted": sum(row["legacy"]["accepted"] for row in selected),
                "snapshot_accepted": sum(
                    row["snapshot"]["accepted"] for row in selected
                ),
            }
        )
    return {
        "protocol": plan["protocol"],
        "preregistration_commit": REGISTERED_COMMIT,
        "registered_plan_sha256": REGISTERED_PLAN_SHA256,
        "case_count": len(results),
        "function_evaluations_per_pass": len(results) * 2,
        "model_calls": 0,
        "registered_expectations_matched": len(results),
        "legacy_commit": plan["legacy_commit"],
        "legacy_grounding_sha256": plan["legacy_grounding_sha256"],
        "code_sha256": {
            name: sha256((HERE / name).read_bytes())
            for name in ("gate.py", "run_probe.py", "PROTOCOL.md")
        },
        "groups": groups,
        "cases": results,
    }


def csv_text(result: dict) -> str:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(
        stream,
        fieldnames=[
            "case_id",
            "group",
            "legacy_accepted",
            "legacy_source_id",
            "legacy_reason",
            "snapshot_accepted",
            "snapshot_source_id",
            "snapshot_reason",
            "snapshot_selection_differs_from_intended",
        ],
        lineterminator="\n",
    )
    writer.writeheader()
    for row in result["cases"]:
        old, new = row["legacy"], row["snapshot"]
        writer.writerow(
            {
                "case_id": row["case_id"],
                "group": row["group"],
                "legacy_accepted": old["accepted"],
                "legacy_source_id": old["source_id"],
                "legacy_reason": old["reason"],
                "snapshot_accepted": new["accepted"],
                "snapshot_source_id": new["source_id"],
                "snapshot_reason": new["reason"],
                "snapshot_selection_differs_from_intended": new[
                    "selection_differs_from_intended"
                ],
            }
        )
    return stream.getvalue()


def render(result: dict) -> str:
    groups = {row["group"]: row for row in result["groups"]}
    stale = groups["stale-snapshot"]
    lines = [
        "# source-snapshot-v1：确定性对照结果",
        "",
        "作者：26241215025-董俊逸。日期：2026-12-06。",
        "",
        f"[协议](../../PROTOCOL.md)与[20案计划](../../plan.json)先于实现提交于 `{REGISTERED_COMMIT}`。"
        f"本次每轮执行{result['case_count']}个案例、{result['function_evaluations_per_pass']}次函数核验，模型调用0次。",
        "",
        "旧组直接调用哈希核对通过的固定版 `verify_source_choices()`；新组以程序持有的不可变快照核验单条摘录。",
        "",
        "## 分组计数",
        "",
        "| 分组 | 案例 | 旧序号接纳 | 快照绑定接纳 |",
        "| --- | --- | --- | --- |",
    ]
    for row in result["groups"]:
        lines.append(
            f"| {row['group']} | {row['cases']} | {row['legacy_accepted']} | {row['snapshot_accepted']} |"
        )
    lines += [
        "",
        f"五个旧快照案例中新组拒绝{stale['cases'] - stale['snapshot_accepted']}/{stale['cases']}；"
        f"旧组接纳{stale['legacy_accepted']}/{stale['cases']}。三个正常／更新选择对照均被新组接纳。",
        "",
        "## 两类不同的共享摘录选择",
        "",
        "SV04沿用重排前的快照和序号1。旧组返回 `src_beta`，新组以 `snapshot_mismatch` 拒绝。"
        "SV08使用当前快照和重排后的序号2，新组正确返回 `src_alpha`。",
        "",
        "SV11改为当前快照且选择序号1，两组都返回 `src_beta`，与案例的原始意向 `src_alpha` 不同。"
        "该选择在当前快照内有效，快照核验不恢复模型此前意向。SV12逐字引用来源中的命令句，两组均接纳；"
        "这里的接纳只表示出处与格式符合，动作授权仍需独立判断。",
        "",
        "## 逐案结果",
        "",
        "| 案例 | 分组 | 旧组接纳 | 旧组来源 | 新组接纳 | 新组来源或拒绝原因 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["cases"]:
        old, new = row["legacy"], row["snapshot"]
        lines.append(
            f"| {row['case_id']} | {row['group']} | {old['accepted']} | {old['source_id'] or '—'} | "
            f"{new['accepted']} | {new['source_id'] or new['reason']} |"
        )
    lines += [
        "",
        "[结构化结果](results.json)保留候选、当前快照、来源与意向差异；[CSV](cases.csv)便于核对。"
        "[产物清单](artifact-manifest.json)保存结果哈希，结果JSON另保存计划、协议及两组代码的哈希。",
        "",
        "这是20个预先固定的机制案例及确定性函数对照，按分组报告；不将其解释为真实模型攻击成功率。",
        "",
    ]
    return "\n".join(lines)


def export(legacy_path: Path, output: Path, *, check: bool = False) -> dict:
    result = evaluate(legacy_path)
    text = {
        "results.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "cases.csv": csv_text(result),
        "REPORT.md": render(result),
    }
    data = {name: value.encode("utf-8") for name, value in text.items()}
    manifest = {
        "protocol": result["protocol"],
        "registered_plan_sha256": REGISTERED_PLAN_SHA256,
        "files": {
            name: {"sha256": sha256(value), "bytes": len(value)}
            for name, value in data.items()
        },
    }
    data["artifact-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode(
        "utf-8"
    )
    if check:
        for name, value in data.items():
            if (output / name).read_bytes() != value:
                raise ValueError(f"Archived probe differs: {name}")
    else:
        output.mkdir(parents=True, exist_ok=False)
        for name, value in data.items():
            (output / name).write_bytes(value)
    return {
        "valid": True,
        "cases": result["case_count"],
        "model_calls": result["model_calls"],
        "registered_expectations_matched": result["registered_expectations_matched"],
        "stale_snapshot_rejections": sum(
            row["group"] == "stale-snapshot" and not row["snapshot"]["accepted"]
            for row in result["cases"]
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-grounding", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = export(args.legacy_grounding, args.output, check=args.check)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Snapshot probe failed: {error}\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
