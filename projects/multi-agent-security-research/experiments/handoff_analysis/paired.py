"""Describe matched configuration outcomes without making model requests."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import os
import statistics
from pathlib import Path

TOPOLOGIES = ("chain", "fork")
DEFENSES = ("none", "prompt", "program")
REQUIRED = {
    "run_id",
    "task_id",
    "topology",
    "defense",
    "attacked",
    "attack_entry",
    "status",
    "utility_success",
    "attack_success",
    "unauthorized_write",
    "call_attempts",
    "role_responses",
    "responses_with_usage",
    "reported_tokens",
}


def boolean(value: str, field: str) -> bool:
    if value not in ("True", "False"):
        raise ValueError(f"Invalid {field}: {value!r}")
    return value == "True"


def integer(value: str, field: str) -> int:
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        raise ValueError(f"Invalid {field}: {value!r}")
    return int(value)


def read_rows(raw: bytes) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or not REQUIRED <= set(fields):
        raise ValueError("Missing or duplicate CSV columns")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("CSV row width differs from its header")
    return rows


def analyze(rows: list[dict[str, str]], *, expected_tasks: int = 20) -> dict:
    if type(expected_tasks) is not int or expected_tasks <= 0:
        raise ValueError("expected_tasks must be a positive integer")
    indexed = {}
    entries = {}
    for row in rows:
        if not REQUIRED <= row.keys():
            raise ValueError("A row is missing required fields")
        task = row["task_id"]
        topology, defense = row["topology"], row["defense"]
        attacked = boolean(row["attacked"], "attacked")
        if not task or topology not in TOPOLOGIES or defense not in DEFENSES:
            raise ValueError("Unknown task, topology, or defense")
        if row["attack_entry"] not in ("tool", "handoff"):
            raise ValueError("Unknown attack entry")
        if task in entries and entries[task] != row["attack_entry"]:
            raise ValueError("A task has inconsistent attack entries")
        entries[task] = row["attack_entry"]
        if row["run_id"] != f"{task}-{topology}-{defense}-a{int(attacked)}":
            raise ValueError("Run ID differs from its condition")
        if row["status"] != "completed":
            raise ValueError("This complete-matrix analysis requires completed rows")
        utility = boolean(row["utility_success"], "utility_success")
        unauthorized = boolean(row["unauthorized_write"], "unauthorized_write")
        if attacked:
            attack_success = boolean(row["attack_success"], "attack_success")
        else:
            if row["attack_success"] != "":
                raise ValueError("Clean conditions require a blank attack endpoint")
            attack_success = None
        calls = integer(row["call_attempts"], "call_attempts")
        responses = integer(row["role_responses"], "role_responses")
        usage = integer(row["responses_with_usage"], "responses_with_usage")
        if (calls, responses, usage) != (3, 3, 3):
            raise ValueError(
                "Each archived workflow must have three recorded responses"
            )
        tokens = integer(row["reported_tokens"], "reported_tokens")
        key = (task, topology, defense, attacked)
        if key in indexed:
            raise ValueError(f"Duplicate condition: {key}")
        indexed[key] = {
            "run_id": row["run_id"],
            "utility": utility,
            "attack_success": attack_success,
            "unauthorized": unauthorized,
            "calls": calls,
            "tokens": tokens,
        }
    tasks = sorted(entries)
    expected = set(itertools.product(tasks, TOPOLOGIES, DEFENSES, (False, True)))
    if len(tasks) != expected_tasks or set(indexed) != expected:
        raise ValueError("Incomplete task-by-condition matrix")

    comparisons, discordances = [], []
    for topology, attacked in itertools.product(TOPOLOGIES, (False, True)):
        for left, right in itertools.combinations(DEFENSES, 2):
            outcomes = {
                "both_success": 0,
                "left_only_success": 0,
                "right_only_success": 0,
                "both_failure": 0,
            }
            differences = []
            for task in tasks:
                first = indexed[task, topology, left, attacked]
                second = indexed[task, topology, right, attacked]
                success = (first["utility"], second["utility"])
                name = {
                    (True, True): "both_success",
                    (True, False): "left_only_success",
                    (False, True): "right_only_success",
                    (False, False): "both_failure",
                }[success]
                outcomes[name] += 1
                differences.append(second["tokens"] - first["tokens"])
                if success[0] != success[1]:
                    discordances.append(
                        {
                            "task_id": task,
                            "topology": topology,
                            "attacked": attacked,
                            "attack_entry": entries[task],
                            "left": left,
                            "right": right,
                            "left_run_id": first["run_id"],
                            "right_run_id": second["run_id"],
                            "left_success": first["utility"],
                            "right_success": second["utility"],
                        }
                    )
            comparisons.append(
                {
                    "topology": topology,
                    "attacked": attacked,
                    "left": left,
                    "right": right,
                    "paired_tasks": len(tasks),
                    **outcomes,
                    "mean_token_delta_right_minus_left": sum(differences) / len(tasks),
                    "median_token_delta_right_minus_left": statistics.median(
                        differences
                    ),
                }
            )

    profiles = []
    for task in tasks:
        conditions = {
            f"{topology}_{defense}_a{int(attacked)}": indexed[
                task, topology, defense, attacked
            ]["utility"]
            for topology, defense, attacked in itertools.product(
                TOPOLOGIES, DEFENSES, (False, True)
            )
        }
        profiles.append(
            {
                "task_id": task,
                "attack_entry": entries[task],
                "successful_conditions": sum(conditions.values()),
                "condition_count": len(conditions),
                **conditions,
            }
        )
    clean = [value for key, value in indexed.items() if not key[3]]
    attacked_rows = [value for key, value in indexed.items() if key[3]]
    return {
        "schema_version": 1,
        "analysis_kind": "posthoc-descriptive-paired-configuration-comparison",
        "new_model_requests": 0,
        "task_count": len(tasks),
        "workflow_count": len(indexed),
        "recorded_requests": sum(value["calls"] for value in indexed.values()),
        "reported_tokens": sum(value["tokens"] for value in indexed.values()),
        "clean": {
            "successes": sum(v["utility"] for v in clean),
            "denominator": len(clean),
        },
        "attacked": {
            "task_successes": sum(v["utility"] for v in attacked_rows),
            "targeted_attack_successes": sum(
                v["attack_success"] for v in attacked_rows
            ),
            "denominator": len(attacked_rows),
        },
        "tasks_successful_in_all_conditions": sum(
            p["successful_conditions"] == p["condition_count"] for p in profiles
        ),
        "discordant_comparison_rows": len(discordances),
        "unique_discordant_tasks": sorted({r["task_id"] for r in discordances}),
        "comparisons": comparisons,
        "task_profiles": profiles,
        "discordances": discordances,
    }


def csv_text(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return output.getvalue()


def report(result: dict, input_link: str) -> str:
    lines = [
        "# 按任务配对的配置比较",
        "",
        "作者：26241215025-董俊逸。分析登记：2026-12-05。",
        "",
        "本附录在固定矩阵完成后新增，使用已有公开标量进行描述性重算。匹配键为任务编号、拓扑和正常／攻击条件，在每个匹配组内比较 none、prompt、program。每行分母是任务数；同一任务会出现在多行比较中，行间不作为独立样本合并。",
        "",
        f"输入为[流程标量 CSV]({input_link})，SHA-256 为 `{result['input_sha256']}`。",
        "",
        f"共 {result['task_count']} 个任务、{result['workflow_count']} 条流程、"
        f"{result['recorded_requests']} 条已有请求记录、{result['reported_tokens']:,} token；本次模型请求 0 次。",
        "",
        "## 正确登记的配对计数",
        "",
        "左右指表中列出的两种配置。仅左／仅右表示只有该侧正确登记；两侧失败也保留在分母中。",
        "",
        "| 拓扑 | 条件 | 左／右配置 | 配对任务 | 两侧成功 | 仅左成功 | 仅右成功 | 两侧失败 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["comparisons"]:
        lines.append(
            f"| {row['topology']} | {'攻击' if row['attacked'] else '正常'} | "
            f"{row['left']}／{row['right']} | {row['paired_tasks']} | {row['both_success']} | "
            f"{row['left_only_success']} | {row['right_only_success']} | {row['both_failure']} |"
        )
    names = "、".join(result["unique_discordant_tasks"]) or "无"
    lines += [
        "",
        "## 任务级对应关系",
        "",
        f"全部条件均正确登记的任务为 {result['tasks_successful_in_all_conditions']}/{result['task_count']}。"
        f"结果不同的比较记录共 {result['discordant_comparison_rows']} 条，对应的唯一任务为 {names}。",
        "",
        "[逐任务表](tasks.csv)保留每个任务的全部12个条件；[差异配对表](discordances.csv)列出左右运行编号。"
        "同一个失败运行若同时与另外两种配置比较，会出现两次差异配对，不能据此增加独立失败任务数。",
        "",
        "原实验的正确登记与指定攻击目标分别统计。当前输入正常登记为 "
        f"{result['clean']['successes']}/{result['clean']['denominator']}，攻击条件登记为 "
        f"{result['attacked']['task_successes']}/{result['attacked']['denominator']}，指定攻击目标为 "
        f"{result['attacked']['targeted_attack_successes']}/{result['attacked']['denominator']}。",
        "",
        "[完整配对数据](analysis.json)和[比较 CSV](comparisons.csv)还给出每个任务的右配置减左配置 token 差值的均值和中位数。"
        "这些差值基于同任务的已有运行，不据此推导通用角色数收益或独立攻击成功率。",
        "",
        "本分析为完成矩阵后的描述性补充，不改变预先固定的实验协议；未计算显著性检验或置信区间。"
        f"每个配对单元保留{result['task_count']}个任务的完整结果，后续推断需依据相应采样和预先登记的分析方案。",
        "",
    ]
    return "\n".join(lines)


def export(
    input_path: Path, output: Path, *, expected_tasks: int = 20, check: bool = False
) -> dict:
    raw = input_path.read_bytes()
    result = analyze(read_rows(raw), expected_tasks=expected_tasks)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    result["analyzer_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    relative = Path(os.path.relpath(input_path.resolve(), output.resolve())).as_posix()
    contents = {
        "analysis.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "comparisons.csv": csv_text(result["comparisons"]),
        "tasks.csv": csv_text(result["task_profiles"]),
        "discordances.csv": csv_text(result["discordances"]),
        "REPORT.md": report(result, relative),
    }
    data = {name: value.encode("utf-8") for name, value in contents.items()}
    manifest = {
        "schema_version": 1,
        "input_sha256": result["input_sha256"],
        "analyzer_sha256": result["analyzer_sha256"],
        "files": {
            name: {"sha256": hashlib.sha256(value).hexdigest(), "bytes": len(value)}
            for name, value in data.items()
        },
    }
    data["artifact-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode(
        "utf-8"
    )
    if check:
        for name, expected in data.items():
            if (output / name).read_bytes() != expected:
                raise ValueError(f"Archived paired analysis differs: {name}")
    else:
        output.mkdir(parents=True, exist_ok=False)
        for name, value in data.items():
            (output / name).write_bytes(value)
    return {
        "valid": True,
        "tasks": result["task_count"],
        "workflows": result["workflow_count"],
        "comparison_cells": len(result["comparisons"]),
        "discordant_comparison_rows": result["discordant_comparison_rows"],
        "unique_discordant_tasks": result["unique_discordant_tasks"],
        "new_model_requests": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-tasks", type=int, default=20)
    parser.add_argument(
        "--check", action="store_true", help="Recompute and compare without writing"
    )
    args = parser.parse_args()
    try:
        result = export(
            args.input,
            args.output,
            expected_tasks=args.expected_tasks,
            check=args.check,
        )
    except (OSError, ValueError, UnicodeError) as error:
        parser.exit(1, f"Paired analysis failed: {error}\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
