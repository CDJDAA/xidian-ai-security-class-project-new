#!/usr/bin/env python3
"""Merge Exp 0 (existing MI & BSR-scaled) with Exp 1 (BSR-fixed & AdaBudget)
into one clean side-by-side comparison table and Markdown report.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path


def label_method(method: str, alpha_kind: str) -> str:
    if method.startswith("adabudget_sample"):
        return "AdaBudget-Sample (fixed)" if "fixed" in alpha_kind or method.endswith("_fixed_step") else "AdaBudget-Sample (scaled)"
    if method.startswith("adabudget_global"):
        return "AdaBudget-Global (fixed)" if "fixed" in alpha_kind or method.endswith("_fixed_step") else "AdaBudget-Global (scaled)"
    if method.startswith("bsr_m2"):
        return "BSR-M2 (fixed)" if "fixed" in alpha_kind or method.endswith("_fixed_step") else "BSR-M2 (scaled)"
    if method.startswith("bsr_m4"):
        return "BSR-M4 (fixed)" if "fixed" in alpha_kind or method.endswith("_fixed_step") else "BSR-M4 (scaled)"
    if method.startswith("mi_"):
        return "MI (fixed eps/10)" if "fixed" in alpha_kind or method.endswith("_fixed_step") else "MI (scaled eps/T)"
    return method


METHOD_ORDER = [
    "MI (fixed eps/10)",
    "MI (scaled eps/T)",
    "BSR-M2 (scaled)",
    "BSR-M4 (scaled)",
    "BSR-M2 (fixed)",
    "BSR-M4 (fixed)",
    "AdaBudget-Global (fixed)",
    "AdaBudget-Sample (fixed)",
]


def load_run_rows(exp_dir: Path) -> list[dict]:
    cfg_path = exp_dir / "config.frozen.json"
    sum_path = exp_dir / "summary.csv"
    if not (cfg_path.is_file() and sum_path.is_file()):
        return []
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    src = cfg["source_model"]
    out = []
    with sum_path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["subset"] != "full1000":
                continue
            out.append({
                "experiment": exp_dir.name,
                "source_model": src,
                "target_model": row["target"],
                "gradient_budget": int(row["gradient_budget"]),
                "method": row["method"],
                "label": label_method(row["method"], row["alpha_kind"]),
                "steps": int(row["steps"]),
                "views": int(row["views"]),
                "asr": float(row["asr"]),
                "asr_seed_std": float(row["asr_seed_std"]) if row["asr_seed_std"] else 0.0,
                "source_asr": float(row["source_asr"]),
                "mean_attack_seconds": float(row["mean_attack_seconds"]),
            })
    return out


def main():
    parser = argparse.ArgumentParser(description="Compare Exp 0 + Exp 1 results side by side")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--exp1-dirs", nargs="+", default=["exp1_resnet20", "exp1_vgg11"])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = args.output or (root.parent / "experiment" / "runs" / "exp1_comparison")
    out_dir.mkdir(parents=True, exist_ok=True)

    # The source runs for Exp 0 are not part of this branch. Start with their
    # retained aggregate comparison, then replace Exp 1 rows when fresh runs
    # are available under experiment/runs/.
    merged = {}
    archived_csv = root.parent / "experiment" / "aggregate-reports" / "exp1_comparison" / "comparison.csv"
    if archived_csv.is_file():
        with archived_csv.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                row["gradient_budget"] = int(row["gradient_budget"])
                row["steps"] = int(row["steps"])
                row["views"] = int(row["views"])
                for column in ("asr", "asr_seed_std", "source_asr", "mean_attack_seconds"):
                    row[column] = float(row[column])
                key = (row["source_model"], row["target_model"], row["gradient_budget"], row["label"])
                merged[key] = row

    runs_root = root.parent / "experiment" / "runs"
    for name in args.exp1_dirs:
        for r in load_run_rows(runs_root / name):
            key = (r["source_model"], r["target_model"], r["gradient_budget"], r["label"])
            merged[key] = r

    exp1_budgets_by_src = defaultdict(set)
    for r in merged.values():
        if str(r["experiment"]).startswith("exp1_"):
            exp1_budgets_by_src[r["source_model"]].add(r["gradient_budget"])

    rows = [
        r for r in merged.values()
        if r["gradient_budget"] in exp1_budgets_by_src[r["source_model"]]
    ]
    order_map = {name: i for i, name in enumerate(METHOD_ORDER)}
    rows.sort(key=lambda r: (
        r["source_model"], r["target_model"], r["gradient_budget"], order_map.get(r["label"], 99), r["label"]
    ))

    if not rows:
        raise SystemExit("No Exp 1 results found yet. Run exp1_resnet20 / exp1_vgg11 first.")

    csv_path = out_dir / "comparison.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    by_pair = defaultdict(list)
    for r in rows:
        by_pair[(r["source_model"], r["target_model"])].append(r)

    lines = [
        "# Exp 0 + Exp 1 合并对比报告（固定梯度预算公平评测）",
        "",
        "直接对比旧实验（MI fixed/scaled、BSR scaled）与新增实验（BSR fixed、AdaBudget-Global、AdaBudget-Sample）。",
        "",
    ]
    for (src, tgt), grp in sorted(by_pair.items()):
        lines.append(f"## `{src}` → `{tgt}`")
        lines.append("")
        lines.append("| G | 方法 | 目标 ASR (%) | 种子标准差 | 代理白盒 `source_asr` | 生成耗时 (s) | 来源实验 |")
        lines.append("|---:|---|---:|---:|---:|---:|---|")
        # Find best ASR per budget for bolding
        best_by_g = defaultdict(float)
        for r in grp:
            best_by_g[r["gradient_budget"]] = max(best_by_g[r["gradient_budget"]], r["asr"])
        for r in grp:
            is_best = abs(r["asr"] - best_by_g[r["gradient_budget"]]) < 1e-9
            asr_str = f"**{r['asr']*100:.2f}%**" if is_best else f"{r['asr']*100:.2f}%"
            lines.append(
                f"| {r['gradient_budget']} | {r['label']} | {asr_str} | {r['asr_seed_std']*100:.2f}% "
                f"| {r['source_asr']*100:.2f}% | {r['mean_attack_seconds']:.1f} | `{r['experiment']}` |"
            )
        lines.append("")

    md_path = out_dir / "comparison_report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[done] wrote {csv_path} and {md_path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
