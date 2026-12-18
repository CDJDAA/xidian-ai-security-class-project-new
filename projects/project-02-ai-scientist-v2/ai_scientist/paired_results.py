"""Read only the frozen prediction files for the Figure 1 comparison."""
import csv
from collections import defaultdict
import json
from math import isclose
from statistics import mean

TARGET = "cifar10_mobilenetv2_x1_0"
BUDGETS = (20, 80)


def methods(g):
    return f"bsr_m2_g{g}", f"mi_g{g}_fixed_step"


def paired_results(folder):
    config = json.loads((folder / "config.frozen.json").read_text())
    if config["source_model"] != "cifar10_resnet20":
        raise ValueError("Expected ResNet20")
    clean = {}
    seeds = {method: ({"42", "142", "242"} if idx == 0 else {""})
             for g in BUDGETS for idx, method in enumerate(methods(g))}
    predictions = {name: defaultdict(dict) for name in seeds}
    with (folder / "predictions.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            name, seed, image = row["method"], row["seed"], int(row["test_id"])
            if row["target"] != TARGET or name not in seeds:
                continue
            if name not in methods(int(row["gradient_budget"])):
                raise ValueError(f"Budget mismatch: {name}")
            label, base, pred = (int(row[k]) for k in ("label", "clean_prediction", "adversarial_prediction"))
            if not all(0 <= x <= 9 for x in (label, base, pred)):
                raise ValueError("Invalid CIFAR-10 prediction")
            if clean.setdefault(image, (label, base)) != (label, base):
                raise ValueError(f"Inconsistent image {image}")
            votes = predictions[name][image]
            if seed in votes:
                raise ValueError(f"Repeated prediction: {name}, {image}, {seed}")
            votes[seed] = int(pred != label)
    eligible = [i for i, (label, base) in clean.items() if label == base]
    if len(clean) != 1000 or not eligible:
        raise ValueError("Invalid full1000 sample")
    scores = {}
    for name, rows in predictions.items():
        if rows.keys() != clean.keys() or any(votes.keys() != seeds[name] for votes in rows.values()):
            raise ValueError(f"Incomplete sample or seeds: {name}")
        scores[name] = mean(mean(rows[i].values()) for i in eligible)

    with (folder / "comparisons.csv").open(newline="") as stream:
        comparisons = [r for r in csv.DictReader(stream)
                       if r["target"] == TARGET and r["subset"] == "full1000"]
    results = {}
    for g in BUDGETS:
        a, b = methods(g)
        row, = [r for r in comparisons if (r["method_a"], r["method_b"]) == (a, b)]
        values = dict(asr_a=scores[a], asr_b=scores[b], difference_a_minus_b=scores[a] - scores[b])
        counts = dict(gradient_budget=g, sample_count=len(clean), asr_denominator=len(eligible),
                      attack_seed_count_a=len(seeds[a]), attack_seed_count_b=len(seeds[b]))
        if any(int(row[k]) != v for k, v in counts.items()) or any(
                not isclose(float(row[k]), v, abs_tol=1e-12, rel_tol=0) for k, v in values.items()):
            raise ValueError(f"Comparison mismatch at G={g}")
        low, high = float(row["ci95_lower"]), float(row["ci95_upper"])
        if not -1 <= low <= high <= 1:
            raise ValueError("Invalid interval")
        results[str(g)] = dict(**counts, **values, method_a=a, method_b=b,
                               reported_ci95=[low, high], difference_pp=100 * (scores[a] - scores[b]))
    return results
