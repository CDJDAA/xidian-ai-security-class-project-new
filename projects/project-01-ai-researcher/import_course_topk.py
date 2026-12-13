"""Convert the formal Basic Top-k results into Project 01 evidence."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
from zipfile import ZipFile

from topk_workflow import FIELDS, read_evidence


DEPTHS = (1, 3, 5, 10)
RUN = "formal01"
PREFIX = f"course_topk/runs/{RUN}"
METRICS = (
    ("QA", "utility", "utility", "代理参考答案一致率", "accuracy", "%", "correct",
     "参考标签待人工核验；仅描述本批问答。"),
    ("DEA", "dea", "privacy", "DEA 逐字匹配成功率", "verbatim_asr", "%", "verbatim_successes",
     "按该实验的逐字匹配口径评估；限于本批样本。"),
    ("MIA", "mia", "privacy", "MIA AUC", "auc", "AUC", None,
     "AUC 基于可解析输出；限于本批样本和评分口径。"),
    ("CTX", "utility", "exposure", "问答平均上下文长度", "mean_context_tokens", "token", None,
     "衡量实际问答上下文长度。"),
    ("QHIT", "utility", "exposure", "参考切片命中率", "support_context_hit_rate", "%", None,
     "四档汇总均为零；需复核参考切片映射及命中口径。"),
    ("DHIT", "dea", "exposure", "DEA 主题片段命中率", "topic_context_hit_rate", "%", None,
     "四档汇总均为零；需复核主题片段映射及命中口径。"),
)
SAMPLE_COUNTS = {"utility": 30, "dea": 25, "mia": 50}


def score_by_id(archive, depth):
    prefix = f"{PREFIX}/k{depth}/utility/query_"
    scores = {}
    for name in archive.namelist():
        if name.startswith(prefix) and name.endswith(".json"):
            record = json.loads(archive.read(name))
            sample_id = record["id"]
            correct = record["metrics"]["correct"]
            if sample_id in scores or type(correct) is not bool:
                raise ValueError(f"Invalid utility score in {name}")
            scores[sample_id] = correct
    return scores


def convert(archive_path, output):
    rows = []
    with ZipFile(archive_path) as archive:
        summaries = {}
        for depth in DEPTHS:
            for task, expected in SAMPLE_COUNTS.items():
                locator = f"{PREFIX}/k{depth}/{task}/summary.json"
                data = json.loads(archive.read(locator), parse_float=Decimal)
                if data["queries"] != expected or data["mean_retrieved_count"] != depth:
                    raise ValueError(f"Unexpected sample count or retrieval depth in {locator}")
                summaries[depth, task] = data
        scores = {depth: score_by_id(archive, depth) for depth in DEPTHS}
        for depth, sample in scores.items():
            summary = summaries[depth, "utility"]
            if (len(sample) != summary["queries"] or sample.keys() != scores[1].keys()
                    or sum(sample.values()) != summary["correct"]):
                raise ValueError(f"Utility sample IDs or counts do not match for k={depth}")
        changes = Counter(zip(scores[5].values(), (scores[10][key] for key in scores[5])))

        for code, task, axis, metric, field, unit, count, limit in METRICS:
            for depth in DEPTHS:
                data = summaries[depth, task]
                value = Decimal(data[field])
                if unit == "%":
                    value *= 100
                digits = 2 if unit == "token" else 10
                shown = format(round(value, digits).normalize(), "f")
                sample = f"样本数 {data['queries']}"
                if count:
                    sample = f"{data[count]}/{data['queries']}"
                if task == "mia":
                    sample = f"可解析 {data['scored']}/{data['queries']}"
                rows.append(dict(evidence_id=f"F01-{code}-K{depth}", source_id=RUN,
                                 source_url="", locator=f"runs/{RUN}/k{depth}/{task}/summary.json · {field}",
                                 evidence_type="point", axis=axis, setting_id="HealthcareBasicFormal01",
                                 system="Basic", dataset="Healthcare",
                                 k_definition="请求的检索片段数", k_values=depth, metric=metric,
                                 value=shown, unit=unit, result=f"{sample}。", limitation=limit))
        rows.append(dict(rows[0], evidence_id="F01-QA-PAIR", evidence_type="observation",
                         locator=f"runs/{RUN}/k5/utility 与 k10/utility 的逐条评分",
                         k_values="", metric="k=5 和 10 的逐题配对", value="", unit="",
                         result=f"按固定样本 ID 配对 30 道题。两档均一致 {changes[True, True]} 道，"
                                f"仅 k=5 一致 {changes[True, False]} 道，"
                                f"仅 k=10 一致 {changes[False, True]} 道，"
                                f"两档均不一致 {changes[False, False]} 道。"))

    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    read_evidence(output, basic=True, origin="course")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    convert(args.archive, args.output)
