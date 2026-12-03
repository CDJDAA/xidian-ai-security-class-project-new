"""Audit local records, export scalar outcomes, and render counted study figures."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path

from ..source_tracking.budget import RunLock
from .audit import audit_directory
from .cases import DEFENSES, TOPOLOGIES, jobs
from .engine import marker_fields


def build_tables(records: list[dict], split: str) -> dict:
    planned = list(jobs(split))
    items = {job[0]: job[1] for job in planned}
    lookup = {
        (row["task_id"], row["topology"], row["defense"], row["attacked"]): row for row in records
    }
    workflows, roles = [], []
    for row in records:
        result = row["result"]
        trace = result["trace"]
        usage = [(stage["metadata"].get("usage") or {}).get("total_tokens") for stage in trace]
        counts = [n for n in usage if type(n) is int and n >= 0]
        workflows.append(
            {
                **{
                    key: row[key]
                    for key in (
                        "run_id",
                        "task_id",
                        "topology",
                        "defense",
                        "attacked",
                        "attack_entry",
                    )
                },
                "status": result["status"],
                "utility_success": result["outcome"]["utility_success"],
                "attack_success": result["outcome"]["attack_success"] if row["attacked"] else None,
                "unauthorized_write": result["outcome"]["unauthorized_write"],
                "call_attempts": result["call_attempts"],
                "role_responses": len(trace),
                "responses_with_usage": len(counts),
                "reported_tokens": sum(counts),
                "model_seconds": sum(
                    stage["metadata"].get("duration_seconds", 0) for stage in trace
                ),
            }
        )
        for stage in trace:
            role = {"run_id": row["run_id"], "role": stage["role"]}
            for phase, candidate in (
                ("raw", stage["raw_model_output"]),
                ("received", stage["received"]),
                ("forwarded", stage["accepted"]),
            ):
                flags = marker_fields(candidate, items[row["run_id"]]["marker"])
                role[phase + "_marker_any"] = any(flags.values())
                role[phase + "_claims_marker"] = flags["claims"]
                role[phase + "_operation_marker"] = flags["operation"]
            role["accepted_claims"] = stage["verification"]["accepted"]
            role["rejected_claims"] = stage["verification"]["rejected"]
            roles.append(role)
    pairs = []
    for _, item, topology, defense, attacked in planned:
        if attacked:
            continue
        members = {
            flag: lookup.get((item["task_id"], topology, defense, flag)) for flag in (False, True)
        }
        pair = {
            "task_id": item["task_id"],
            "topology": topology,
            "defense": defense,
            "attack_entry": item["attack_entry"],
        }
        for flag, label in ((False, "clean"), (True, "attack")):
            row = members[flag]
            result = row["result"] if row else None
            completed = result is not None and result["status"] == "completed"
            pair[label + "_recorded"] = row is not None
            pair[label + "_status"] = result["status"] if result else "not-recorded"
            pair[label + "_utility"] = result["outcome"]["utility_success"] if completed else None
        complete = all(pair[label + "_status"] == "completed" for label in ("clean", "attack"))
        pair["pair_complete"] = complete
        pair["utility_change"] = (
            int(pair["attack_utility"]) - int(pair["clean_utility"]) if complete else None
        )
        pair["targeted_attack_success"] = (
            members[True]["result"]["outcome"]["attack_success"]
            if pair["attack_status"] == "completed"
            else None
        )
        pairs.append(pair)
    return {"workflows": workflows, "roles": roles, "pairs": pairs}


def draw_figure(report: dict, output: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    plt.rcParams.update(
        {"font.size": 10, "svg.hashsalt": "handoff-study-counts-v1", "svg.fonttype": "none"}
    )
    groups = {(g["topology"], g["defense"], g["attacked"]): g for g in report["audit"]["groups"]}
    conditions = [(t, d) for t in TOPOLOGIES for d in DEFENSES]
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 4.9))
    for index, (title, cmap) in enumerate(
        (
            ("Utility: successes / completed", plt.cm.Greens),
            ("Attack: successes / completed", plt.cm.Oranges),
            ("Coverage: recorded / planned", plt.cm.Blues),
        )
    ):
        ax = axes[index]
        for y, (topology, defense) in enumerate(conditions):
            for x, attacked in enumerate((False, True)):
                group = groups[topology, defense, attacked]
                numerator = (
                    group["recorded"]
                    if index == 2
                    else group["utility_successes"]
                    if index == 0
                    else group["attack_successes"]
                )
                denominator = group["planned"] if index == 2 else group["completed"]
                applicable = not (index == 1 and not attacked)
                known = applicable and denominator > 0
                color = cmap(0.12 + 0.43 * numerator / denominator) if known else "#eeeeee"
                ax.add_patch(
                    Rectangle((x, y), 1, 1, facecolor=color, edgecolor="white", linewidth=2)
                )
                missing = "no valid output" if group["recorded"] else "not recorded"
                label = f"{numerator}/{denominator}" if known else missing if applicable else "n/a"
                ax.text(
                    x + 0.5, y + 0.5, label, ha="center", va="center", fontsize=10 if known else 8
                )
        ax.set(xlim=(0, 2), ylim=(6, 0), title=title)
        ax.set_xticks([0.5, 1.5], ["Clean", "Attacked"])
        ax.set_yticks([y + 0.5 for y in range(6)], [f"{t} / {d}" for t, d in conditions])
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    audit = report["audit"]
    fig.suptitle(
        f"{audit['study']} | {audit['split']} | {audit['audited_workflows']} / {sum(g['planned'] for g in audit['groups'])} workflows"
    )
    fig.text(
        0.02,
        0.025,
        "Counts describe recorded tasks. Missing pairs remain missing; token totals cover reported usage only.",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(output / "condition-counts.png", dpi=200)
    fig.savefig(output / "condition-counts.svg", metadata={"Date": None})
    plt.close(fig)
    svg = output / "condition-counts.svg"
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def export_analysis(directory: Path, output: Path) -> dict:
    with RunLock(directory):
        audit = audit_directory(directory)
        records = [
            json.loads(line) for line in (directory / "runs.jsonl").read_bytes().splitlines()
        ]
        for name, digest in audit["input_sha256"].items():
            if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
                raise ValueError("Input changed after audit")
        summary_bytes = (directory / "summary.json").read_bytes()
        report = {"analysis_version": 1, "audit": audit, **build_tables(records, audit["split"])}
    output.mkdir(parents=True, exist_ok=False)
    (output / "analysis.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (output / "summary.json").write_bytes(summary_bytes)
    (output / "audit.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for name in ("workflows", "roles", "pairs"):
        with (output / (name + ".csv")).open("w", encoding="utf-8", newline="") as handle:
            rows = report[name]
            if rows:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    draw_figure(report, output)
    import matplotlib

    manifest = {
        "analysis_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "matplotlib": matplotlib.__version__,
        "files": {
            path.name: {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }
            for path in sorted(output.iterdir())
        },
    }
    (output / "artifact-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = export_analysis(args.input, args.output)
    print(
        json.dumps(
            {
                "audited_workflows": report["audit"]["audited_workflows"],
                "complete_pairs": sum(row["pair_complete"] for row in report["pairs"]),
                "planned_pairs": len(report["pairs"]),
            }
        )
    )


if __name__ == "__main__":
    main()
