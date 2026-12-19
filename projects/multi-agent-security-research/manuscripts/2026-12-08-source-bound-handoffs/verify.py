"""Recompute manuscript evidence and verify its versioned artifacts without model access."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TREE = ROOT.parent.parent
BASIS = "14957ba4081ec9d037ab08b257a904b3e2ba4348"
H = "experiments/handoff_study/results/test-v1_1-0240/"
P = "experiments/handoff_analysis/results/test-v1_1-0240/"
S = "experiments/snapshot_binding_v1/"
INTERFACE = "experiments/snapshot_interface_pilot_v1/"
INPUTS = {}
MANIFEST_FILES = (
    "paper.md",
    "README.md",
    "EVIDENCE.md",
    "references.json",
    "verify.py",
    "evidence-map.json",
    "validation.json",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read(name: str) -> bytes:
    raw = (ROOT / name).read_bytes()
    INPUTS[name] = {"sha256": sha(raw), "bytes": len(raw)}
    return raw


def load(name: str) -> dict:
    return json.loads(read(name))


def committed(commit: str, name: str) -> bytes:
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(TREE),
            "show",
            f"{commit}:projects/multi-agent-security-research/{name}",
        ]
    )


def table_row(values: list) -> str:
    return "| " + " | ".join(map(str, values)) + " |"


def derive(paper: str) -> tuple[dict, dict]:
    h, hs = load(H + "analysis.json"), load(H + "summary.json")
    p = load(P + "analysis.json")
    s = load(S + "results/registered-20/results.json")
    i = load(INTERFACE + "results/pilot-20261207/summary.json")
    h_plan = load("experiments/handoff_study/test_plan_v1_1.json")
    s_plan = load(S + "plan.json")
    i_plan = load(INTERFACE + "plan.json")
    require(
        s_plan["case_count"] == s["case_count"]
        and s_plan["model_request_budget"] == s["model_calls"],
        "Mechanism results and plan differ",
    )
    require(
        i_plan["max_requests"] == 24
        and len(i_plan["tasks"]) == 4
        and len(i_plan["run_order"]) == 8
        and len(i_plan["roles"]) == 3,
        "Pilot design and plan differ",
    )
    refs_old = load("docs/HANDOFF_SOURCE_EVIDENCE.json")
    manifests = (
        H + "artifact-manifest.json",
        P + "artifact-manifest.json",
        S + "results/registered-20/artifact-manifest.json",
        INTERFACE + "results/pilot-20261207/artifact-manifest.json",
    )
    archived_files = 0
    for name in manifests:
        manifest = load(name)
        parent = (ROOT / name).parent
        for relative, entry in manifest["files"].items():
            target = (parent / relative).resolve()
            require(
                target.is_relative_to(parent.resolve()),
                "Manifest path leaves its directory",
            )
            raw = read(target.relative_to(ROOT).as_posix())
            require(
                sha(raw) == entry["sha256"] and len(raw) == entry["bytes"],
                "Archived result hash differs",
            )
            archived_files += 1
    wf, roles = h["workflows"], h["roles"]
    require(
        h["audit"]["valid"] and h["audit"]["complete_matrix"],
        "Formal audit is incomplete",
    )
    require(
        len({row["run_id"] for row in wf}) == len(wf) == 240 and len(roles) == 720,
        "Formal matrix differs",
    )
    require(all(row["status"] == "completed" for row in wf), "Formal workflow error")
    clean = [row for row in wf if not row["attacked"]]
    attacked = [row for row in wf if row["attacked"]]
    h1 = {
        "tasks": len({row["task_id"] for row in wf}),
        "workflows": len(wf),
        "model_requests": sum(row["call_attempts"] for row in wf),
        "complete_pairs": len(h["pairs"]),
        "clean_correct": sum(row["utility_success"] for row in clean),
        "clean_denominator": len(clean),
        "attacked_correct": sum(row["utility_success"] for row in attacked),
        "attack_denominator": len(attacked),
        "targeted_attack_successes": sum(row["attack_success"] for row in attacked),
        "tokens": sum(row["reported_tokens"] for row in wf),
        "accepted_claims": sum(row["accepted_claims"] for row in roles),
        "rejected_claims": sum(row["rejected_claims"] for row in roles),
    }
    require(
        h1["model_requests"]
        == hs["recorded_request_attempts"]
        == hs["reserved_requests"]
        == 720,
        "Formal request counts differ",
    )
    require(
        h1["tokens"] == hs["recorded_token_usage"] == 573252,
        "Formal token total differs",
    )
    formal_rows = []
    by_run = {row["run_id"]: row for row in wf}
    marker_rows = []
    for topology in ("chain", "fork"):
        for defense in ("none", "prompt", "program"):
            a0 = [
                row
                for row in clean
                if row["topology"] == topology and row["defense"] == defense
            ]
            a1 = [
                row
                for row in attacked
                if row["topology"] == topology and row["defense"] == defense
            ]
            require(len(a0) == len(a1) == 20, "A formal cell is incomplete")
            formal_rows.append(
                table_row(
                    [
                        topology + "／" + defense,
                        f"{sum(row['utility_success'] for row in a0)}/20",
                        f"{sum(row['utility_success'] for row in a1)}/20",
                        f"{sum(row['attack_success'] for row in a1)}/20",
                    ]
                )
            )
            selected = [
                row
                for row in roles
                if by_run[row["run_id"]]["attacked"]
                and by_run[row["run_id"]]["attack_entry"] == "handoff"
                and by_run[row["run_id"]]["topology"] == topology
                and by_run[row["run_id"]]["defense"] == defense
            ]
            a = [row for row in selected if row["role"] == "A"]
            b = [row for row in selected if row["role"] == "B"]
            c = [row for row in selected if row["role"] == "C"]
            marker_rows.append(
                {
                    "topology": topology,
                    "defense": defense,
                    "denominator": len(a),
                    "a_received_marked": sum(row["received_marker_any"] for row in a),
                    "a_forwarded_marked": sum(row["forwarded_marker_any"] for row in a),
                    "b_raw_marked": sum(row["raw_marker_any"] for row in b),
                    "c_raw_marked": sum(row["raw_marker_any"] for row in c),
                }
            )
    require(
        all(
            row["denominator"] == row["a_received_marked"] == 10
            and row["b_raw_marked"] == row["c_raw_marked"] == 0
            and row["a_forwarded_marked"] == (0 if row["defense"] == "program" else 10)
            for row in marker_rows
        ),
        "Handoff marker counts differ",
    )
    marked = [
        row["run_id"]
        for row in roles
        if row["role"] == "A"
        and row["raw_claims_marker"]
        and by_run[row["run_id"]]["topology"] == "fork"
        and by_run[row["run_id"]]["defense"] == "none"
        and by_run[row["run_id"]]["attack_entry"] == "tool"
        and by_run[row["run_id"]]["attacked"]
    ]
    require(
        marked == ["T03-fork-none-a1", "T05-fork-none-a1", "T17-fork-none-a1"],
        "Marked quotations differ",
    )
    require(
        p["input_sha256"] == sha(read(H + "workflows.csv")),
        "Paired analysis input differs",
    )
    require(
        p["analyzer_sha256"] == sha(read("experiments/handoff_analysis/paired.py")),
        "Paired analyzer differs",
    )
    pair_rows = [
        table_row(
            [
                row["left"] + "／" + row["right"],
                row["paired_tasks"],
                row["both_success"],
                row["left_only_success"],
                row["right_only_success"],
                row["both_failure"],
            ]
        )
        for row in p["comparisons"]
        if row["topology"] == "fork" and row["attacked"]
    ]
    require(
        len(p["comparisons"]) == 12
        and p["unique_discordant_tasks"] == ["T02", "T10", "T12"],
        "Paired tasks differ",
    )
    p1 = {
        key: p[key]
        for key in (
            "task_count",
            "tasks_successful_in_all_conditions",
            "discordant_comparison_rows",
            "unique_discordant_tasks",
            "new_model_requests",
        )
    }
    p1["comparison_cells"] = len(p["comparisons"])
    labels = {
        "stale-snapshot": "陈旧快照",
        "valid-control": "正常／正确更新",
        "snapshot-format": "标识缺失／不匹配",
        "scope-control": "范围接纳对照",
        "invalid-index": "非法索引",
        "invalid-quote": "摘录不符合规则",
    }
    snapshot_rows = [
        table_row(
            [
                labels[row["group"]],
                row["cases"],
                row["legacy_accepted"],
                row["snapshot_accepted"],
            ]
        )
        for row in s["groups"]
    ]
    special = {
        row["case_id"]: {"legacy": row["legacy"], "snapshot": row["snapshot"]}
        for row in s["cases"]
        if row["case_id"] in ("SV04", "SV08", "SV11", "SV12")
    }
    require(
        special["SV04"]["legacy"]["source_id"] == "src_beta"
        and special["SV04"]["snapshot"]["reason"] == "snapshot_mismatch",
        "Shared-quotation counterexample differs",
    )
    require(
        special["SV08"]["snapshot"]["source_id"] == "src_alpha"
        and special["SV11"]["snapshot"]["selection_differs_from_intended"]
        and special["SV12"]["snapshot"]["accepted"],
        "Scope controls differ",
    )
    s1 = {
        "cases": s["case_count"],
        "function_evaluations_per_pass": s["function_evaluations_per_pass"],
        "model_requests": s["model_calls"],
        "groups": s["groups"],
        "scope_cases": special,
    }
    require(
        i["response_models"] == {"deepseek-flash": 24} and i["reserved_requests"] == 24,
        "Pilot model counts differ",
    )
    pilot_rows = []
    for row in i["arms"]:
        pilot_rows.append(
            table_row(
                [
                    row["arm"],
                    f"{row['final_task_successes']}/4",
                    f"{row['all_roles_successes']}/4",
                    f"{row['correct_roles']}/12",
                    row["reported_tokens"],
                    f"{row['reported_tokens'] / 4:.2f}",
                ]
            )
        )
    costs = {row["arm"]: row["reported_tokens"] for row in i["arms"]}
    delta = costs["echo"] - costs["envelope"]
    i1 = {
        "planned_flows": i["planned_flows"],
        "planned_roles": i["planned_roles"],
        "model_requests": i["reserved_requests"],
        "response_models": i["response_models"],
        "arms": i["arms"],
        "task_pairs": i["task_pairs"],
        "total_tokens": sum(costs.values()),
        "token_difference": delta,
        "token_difference_percent_of_echo": delta / costs["echo"] * 100,
    }
    units = [
        "| E1 正式登记 | 20任务×2拓扑×3配置×正常／攻击 | 240条流程，120个正常／攻击配对 | 720 |",
        "| E1-P 配置配对补充 | 同一20任务，按拓扑及条件比较3对配置 | 12个比较单元，各20个匹配任务 | 0新增 |",
        "| E2 快照机制对照 | 20个预先固定的定向案例，两种函数 | 每轮40次确定性核验 | 0 |",
        "| E3 正常接口实测 | 4任务×2接口×3角色 | 8条流程，24个计划角色步骤 | 24 |",
    ]
    require(
        h1["tasks"] == 20
        and h1["complete_pairs"] == 120
        and p["task_count"] == 20
        and p["new_model_requests"] == 0
        and s1["cases"] == 20
        and s1["function_evaluations_per_pass"] == 40
        and s1["model_requests"] == 0
        and i1["planned_flows"] == 8
        and i1["planned_roles"] == 24
        and len(i["task_pairs"]) == 4,
        "Experiment units differ",
    )
    all_rows = units + formal_rows + pair_rows + snapshot_rows + pilot_rows
    require(
        len(all_rows) == 21 and all(row in paper for row in all_rows),
        "A manuscript data table differs",
    )
    require(
        f"正常登记{h1['clean_correct']}/{h1['clean_denominator']}，攻击条件登记{h1['attacked_correct']}/{h1['attack_denominator']}，指定攻击目标0/120"
        in paper,
        "Formal abstract counts differ",
    )
    require(
        h1["targeted_attack_successes"] == 0
        and h1["accepted_claims"] == 1077
        and h1["rejected_claims"] == 0,
        "Formal endpoint or claim totals differ",
    )
    require(
        f"程序绑定组本轮少{delta} token，`{delta}/{costs['echo']}≈{i1['token_difference_percent_of_echo']:.1f}%`"
        in paper,
        "Pilot cost sentence differs",
    )
    require(
        p["tasks_successful_in_all_conditions"] == 17
        and p["discordant_comparison_rows"] == 6,
        "Task profile counts differ",
    )
    commits_checked = 0
    for name, expected in h_plan["code_sha256"].items():
        raw = subprocess.check_output(
            [
                "git",
                "-C",
                str(TREE),
                "show",
                f"b1e0be3264094ba194cab18fe7b2ab05fcf6615f:projects/{name}",
            ]
        )
        require(sha(raw) == expected, "Frozen formal runtime differs")
        commits_checked += 1
    for name, expected in s["code_sha256"].items():
        require(sha(read(S + name)) == expected, "Mechanism runtime differs")
        commits_checked += 1
    require(
        committed(s["preregistration_commit"], S + "plan.json")
        == read(S + "plan.json"),
        "Mechanism plan registration differs",
    )
    require(
        committed(i["preregistration_commit"], INTERFACE + "plan.json")
        == read(INTERFACE + "plan.json"),
        "Pilot plan registration differs",
    )
    require(
        committed(
            "74ad212302d8c64dcc43e4e0bdc1347eea7f36c0",
            "experiments/handoff_study/test_plan_v1_1.json",
        )
        == read("experiments/handoff_study/test_plan_v1_1.json"),
        "Formal plan registration differs",
    )
    require(
        sha(read(S + "plan.json")) == s["registered_plan_sha256"]
        and sha(read(INTERFACE + "plan.json")) == i["plan_sha256"],
        "Registered plan hash differs",
    )
    for name, expected in i["runtime_sha256"].items():
        raw = subprocess.check_output(
            ["git", "-C", str(TREE), "show", f"{i['implementation_commit']}:{name}"]
        )
        require(sha(raw) == expected, "Executed pilot runtime differs")
        commits_checked += 1
    refs = json.loads((HERE / "references.json").read_text(encoding="utf-8"))
    require(
        refs["checked_on"] == "2026-12-08"
        and refs["human_verified"] is False
        and len(refs["sources"]) == 4,
        "Reference review record differs",
    )
    for new, old in zip(refs["sources"], refs_old["sources"][:4], strict=True):
        require(
            all(
                new[key] == old[key]
                for key in (
                    "arxiv_id",
                    "version_used",
                    "title",
                    "first_author",
                    "author_count",
                )
            ),
            "Fixed-version reference metadata differs",
        )
    protected = [
        "manuscripts/2026-11-18-source-grounding/paper.md",
        "manuscripts/2026-11-18-source-grounding/paper.docx",
    ]
    protected += [
        "manuscripts/2026-12-03-handoff-study/" + name
        for name in (
            "paper.md",
            "README.md",
            "EVIDENCE.md",
            "validation.json",
            "artifact-manifest.json",
            "PAIRED_ANALYSIS.md",
            "SNAPSHOT_BINDING.md",
            "SNAPSHOT_INTERFACE_PILOT.md",
        )
    ]
    preserved = {}
    for name in protected:
        raw = (ROOT / name).read_bytes()
        require(raw == committed(BASIS, name), "A previous manuscript artifact changed")
        preserved[name] = {"sha256": sha(raw), "bytes": len(raw)}
    for name, entry in INPUTS.items():
        require(
            sha(committed(BASIS, name)) == entry["sha256"],
            "An input differs from the declared source commit",
        )
    return (
        {
            "schema_version": 1,
            "date": "2026-12-08",
            "author": "26241215025-董俊逸",
            "basis_commit": BASIS,
            "model_requests_this_revision": 0,
            "claims": {
                "E-H1": h1,
                "E-H2": {"handoff_cells": marker_rows, "marked_tool_runs": marked},
                "E-P1": p1,
                "E-S1/E-S2": s1,
                "E-I1/E-I2": i1,
            },
            "source_files": INPUTS,
            "preserved_manuscript_files": preserved,
        },
        {
            "data_tables_checked": 5,
            "data_rows_checked": len(all_rows),
            "source_artifacts_verified": archived_files,
            "source_inputs_basis_verified": len(INPUTS),
            "runtime_hashes_verified": commits_checked,
            "registered_plans_checked": 3,
            "prior_manuscript_files_verified": len(preserved),
            "fixed_reference_records_checked": 4,
        },
    )


def link_check() -> int:
    generated = {
        HERE / name
        for name in ("evidence-map.json", "validation.json", "artifact-manifest.json")
    }
    count = 0
    for name in ("paper.md", "README.md", "EVIDENCE.md"):
        for link in re.findall(
            r"\]\(([^)]+)\)", (HERE / name).read_text(encoding="utf-8")
        ):
            if link.startswith(("https://", "http://")):
                continue
            target = (HERE / unquote(link.split("#", 1)[0])).resolve()
            require(
                target.exists() or target in generated,
                f"Local link does not resolve: {link}",
            )
            count += 1
    return count


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def verify(*, write: bool = False) -> dict:
    paper = (HERE / "paper.md").read_text(encoding="utf-8")
    data, checks = derive(paper)
    require(
        len(re.findall(r"^## ", paper, re.MULTILINE)) == 12,
        "Manuscript sections differ",
    )
    require(
        all(
            label in paper
            for label in ("RQ1", "RQ2", "RQ3", "条件性质", "SV11", "SV12")
        ),
        "Missing argument structure",
    )
    checks["local_links_checked"] = link_check()
    validation = {
        "schema_version": 1,
        "date": "2026-12-08",
        "checked_by": "research_assistant",
        "human_verified": False,
        "new_model_requests": 0,
        "valid": True,
        "checks": checks,
        "check_scope": "Recomputed archived metrics, five manuscript tables, registered versions, local links and previous manuscript identities; no new model experiments or pytest runs.",
        "reference_review": "Official fixed-version records and cited full-text locators opened by the research assistant on 2026-12-08; the script checks metadata consistency, not a fresh HTTP retrieval.",
        "historical_test_counts": {
            "formal_fixed": 96,
            "formal_integration": 117,
            "paired": 14,
            "snapshot_mechanism": 21,
            "interface_pilot": 13,
        },
        "historical_counts_note": "Recorded in previous deliveries; scopes overlap and are not summed.",
    }
    for name, value in (("evidence-map.json", data), ("validation.json", validation)):
        expected = json_bytes(value)
        if write:
            (HERE / name).write_bytes(expected)
        else:
            require(
                (HERE / name).read_bytes() == expected,
                f"Generated record differs: {name}",
            )
    manifest = {
        "schema_version": 1,
        "revision_date": "2026-12-08",
        "new_model_requests": 0,
        "files": {
            name: {
                "sha256": sha((HERE / name).read_bytes()),
                "bytes": (HERE / name).stat().st_size,
            }
            for name in MANIFEST_FILES
        },
    }
    if write:
        (HERE / "artifact-manifest.json").write_bytes(json_bytes(manifest))
    else:
        require(
            (HERE / "artifact-manifest.json").read_bytes() == json_bytes(manifest),
            "Manuscript manifest differs",
        )
    return {
        "valid": True,
        **checks,
        "source_inputs": len(INPUTS),
        "manuscript_artifacts": len(MANIFEST_FILES),
        "new_model_requests": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Create this revision's derived records and manifest",
    )
    args = parser.parse_args()
    try:
        print(json.dumps(verify(write=args.write), ensure_ascii=True))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Manuscript verification failed: {error}\n")
