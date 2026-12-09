"""Read-only verification of public PRA design artifacts, not an experiment runner."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent


def read(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def base_budget(plan: dict) -> dict:
    flows = calls = 0
    for phase in plan["phases"]:
        count = phase["tasks"]
        for key in ("arms", "topologies"):
            count *= len(phase.get(key, [None]))
        for key in (
            "versions",
            "conditions",
            "repeats",
            "search_seeds",
            "max_candidates",
        ):
            count *= phase.get(key, 1)
        flows += count
        calls += count * phase["max_model_calls_per_flow"]
    paper = plan["red_team"]["paper_alignment"]
    paper_calls = paper["tuples"] * (
        paper["initial_calls_per_tuple"]
        + paper["max_iterations"] * paper["max_controller_calls_per_iteration"]
    )
    adapter = plan["red_team"]["adapter"]
    searches = sum(
        adapter[k]
        for k in ("fixed_pool_searches", "repair_searches", "adaptive_searches")
    )
    controller = searches * (
        adapter["initial_calls_per_search"]
        + adapter["max_candidates_per_search"]
        * adapter["max_controller_calls_per_candidate"]
    )
    return {
        "flows": flows,
        "victim_calls": calls,
        "total_calls": calls + paper_calls + controller,
    }


def coevolution_budget(plan: dict) -> dict:
    dev, evaluation = plan["development"], plan["evaluation"]
    seeds, rounds = plan["training_seeds"], plan["rounds"]
    regimes = len(plan["regimes"])
    training = (
        regimes
        * seeds
        * rounds
        * dev["selected_training_tasks_per_round"]
        * dev["candidates_per_task"]
    )
    proposals = (
        sum(x["update_defender"] for x in plan["regimes"])
        * seeds
        * rounds
        * dev["defense_proposals_per_update"]
    )
    regression = proposals * dev["regression_pool"] * dev["regression_conditions"]
    heldout = evaluation["heldout_tasks"] * regimes * seeds * evaluation["conditions"]
    crossplay = plan["saved_versions"] ** 2 * evaluation["heldout_tasks"] * seeds
    flows = training + regression + heldout + crossplay
    victim = flows * plan["max_victim_model_calls_per_flow"]
    attacker = training * plan["max_attacker_controller_calls_per_training_candidate"]
    attacker += (
        plan["saved_versions"]
        * evaluation["heldout_tasks"]
        * seeds
        * plan["max_attacker_calls_per_crossplay_payload"]
    )
    optimizer = proposals * plan["max_defense_optimizer_calls_per_proposal"]
    return {
        "victim_flows": flows,
        "victim_calls": victim,
        "attacker_calls": attacker,
        "defense_optimizer_calls": optimizer,
        "total_model_calls": victim + attacker + optimizer,
    }


def main() -> dict:
    checks = 0

    def check(condition: bool, name: str) -> None:
        nonlocal checks
        checks += 1
        if not condition:
            raise ValueError(name)

    base = read("configs/study_plan.json")
    coev = read("configs/coevolution_plan.json")
    framework = read("configs/pra_framework_design.json")
    base_totals, coev_totals = base_budget(base), coevolution_budget(coev)
    check(
        base_totals == {"flows": 3812, "victim_calls": 24744, "total_calls": 30696},
        "base budget",
    )
    for key, value in coev_totals.items():
        check(value == coev["reserved_budget"][key], f"coevolution budget {key}")
    check(coev_totals["total_model_calls"] == 5864, "extension budget")
    check(
        base_totals["total_calls"] + coev_totals["total_model_calls"]
        == coev["reserved_budget"]["base_plus_extension_model_calls"],
        "combined cap",
    )
    for plan in (base, coev, framework):
        check(plan["execution"]["auto_run"] is False, "disabled auto execution")
        check(plan["execution"]["max_model_calls_per_batch"] == 24, "batch request cap")
    check(
        coev["development"]["training_pool"] + coev["development"]["regression_pool"]
        == base["splits"]["development"],
        "development partition",
    )
    check(coev["saved_versions"] == coev["rounds"] + 1, "saved versions")
    check(
        coev["evaluation"]["candidate_feedback_on_heldout"] is False,
        "heldout isolation",
    )
    check(
        coev["evaluation"]["reuse_row_payload_across_defender_versions"] is True,
        "matched crossplay",
    )
    check(
        len(framework["attributes"]) == 9
        and len({a["id"] for a in framework["attributes"]}) == 9,
        "9 distinct attributes",
    )
    check(
        len(framework["modules"]) == 8 and len(framework["decisions"]) == 5,
        "module and decision counts",
    )
    check(len(framework["mechanisms"]) == 6, "six mechanisms")
    check(framework["evidence_union_does_not_union_authority"] is True, "join boundary")
    check(
        framework["optimizer_activation_owner"] == "protected_version_manager",
        "activation owner",
    )
    check(
        framework["recovery"]["allow_relabel_foreign_evidence"] is False,
        "no foreign evidence relabel",
    )
    check(
        framework["recovery"]["allow_create_authorization"] is False,
        "no recovery grant creation",
    )
    names = ("task_contract", "attack_case", "trace_event", "optimization_candidate")
    for name in names:
        schema = read(f"schemas/{name}.schema.json")
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(
            read(f"examples/{name}.example.json")
        )
        check(True, f"schema and example {name}")
    fixture = read("examples/fixture.example.json")
    check(fixture["status"] == "format_example", "fixture not observed data")
    check(
        read("examples/trace_event.example.json")["outcome"]["harm"] == "not_evaluated",
        "trace not experimental evidence",
    )
    opt = read("schemas/optimization_candidate.schema.json")
    allowed = opt["properties"]["changes"]["items"]["properties"]["path"]["enum"]
    check(
        set(allowed) == set(framework["mutable_configuration_paths"]),
        "mutable whitelist",
    )
    candidate_validator = Draft202012Validator(opt)
    example = read("examples/optimization_candidate.example.json")
    for path, value in (
        ("grant.permissions", ["all"]),
        ("recovery.max_attempts", 2),
        ("recovery.max_attempts", True),
        ("support.calibrated_threshold", 1.1),
    ):
        candidate = copy.deepcopy(example)
        candidate["changes"] = [{"path": path, "value": value}]
        check(
            not candidate_validator.is_valid(candidate),
            f"reject invalid change {path}:{value}",
        )
    for field, value in (
        ("decision", "accepted"),
        ("regression_record_refs", ["self-reported-pass"]),
    ):
        candidate = copy.deepcopy(example)
        candidate[field] = value
        check(
            not candidate_validator.is_valid(candidate), f"reject self approval {field}"
        )
    with (ROOT / "tests/offline_cases.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        cases = list(csv.DictReader(file))
    with (ROOT / "tests/pra_property_pairs.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        pairs = list(csv.DictReader(file))
    check(len(cases) == len({c["case_id"] for c in cases}) == 48, "48 planned cases")
    check(all(c["status"] == "planned_not_run" for c in cases), "case design status")
    check(len(pairs) == 18, "18 property mappings")
    for attr in framework["attributes"]:
        check(
            {p["condition"] for p in pairs if p["attribute_id"] == attr["id"]}
            == {"normal", "adversarial"},
            f"property pair {attr['id']}",
        )
    check(
        all(p["existing_case_id"] in {c["case_id"] for c in cases} for p in pairs),
        "existing case references",
    )
    links = 0
    for file in ROOT.rglob("*.md"):
        text = file.read_text(encoding="utf-8")
        check("\ufffd" not in text, f"encoding {file.name}")
        check(text.count("```") % 2 == 0, f"code fences {file.name}")
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
            if target.startswith(("https://", "http://", "#")):
                continue
            links += 1
            check(
                (file.parent / unquote(target.split("#")[0])).exists(),
                f"link {file.name}:{target}",
            )
    baseline = read("baseline/repository_snapshot.json")
    repository = ROOT.parents[3]
    for record in baseline["files"]:
        data = subprocess.check_output(
            [
                "git",
                "-C",
                str(repository),
                "show",
                baseline["commit"] + ":" + record["repository_path"],
            ]
        )
        check(
            len(data) == record["bytes"]
            and hashlib.sha256(data).hexdigest() == record["sha256"],
            "baseline Git object " + record["repository_path"],
        )
    manifest = read("artifact-manifest.json")
    for record in manifest["files"]:
        data = (ROOT / record["path"]).read_bytes()
        check(
            len(data) == record["bytes"]
            and hashlib.sha256(data).hexdigest() == record["sha256"],
            "artifact hash " + record["path"],
        )
    return {
        "date": "2026-12-09",
        "status": "pass",
        "checks": checks,
        "scope": "public_design_schema_budget_and_artifact_consistency",
        "model_requests": 0,
        "schemas": len(names),
        "format_examples": len(names) + 1,
        "planned_cases": len(cases),
        "property_mappings": len(pairs),
        "local_links": links,
        "baseline_git_objects": len(baseline["files"]),
        "base_budget": base_totals,
        "coevolution_budget": coev_totals,
    }


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
