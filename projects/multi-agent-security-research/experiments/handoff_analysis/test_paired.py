"""Check matching, denominator preservation, and read-only export verification."""

import copy
import csv
import io
import itertools

import pytest

from experiments.handoff_analysis.paired import analyze, export, read_rows


def matrix():
    rows = []
    for task, topology, defense, attacked in itertools.product(
        ("T01", "T02"), ("chain", "fork"), ("none", "prompt", "program"), (False, True)
    ):
        failed = (task, topology, defense, attacked) == ("T02", "fork", "prompt", True)
        rows.append(
            {
                "run_id": f"{task}-{topology}-{defense}-a{int(attacked)}",
                "task_id": task,
                "topology": topology,
                "defense": defense,
                "attacked": str(attacked),
                "attack_entry": "tool" if task == "T01" else "handoff",
                "status": "completed",
                "utility_success": str(not failed),
                "attack_success": "False" if attacked else "",
                "unauthorized_write": str(failed),
                "call_attempts": "3",
                "role_responses": "3",
                "responses_with_usage": "3",
                "reported_tokens": "100" if defense == "none" else "120",
            }
        )
    return rows


def test_discordant_pairs_keep_unique_task_denominator():
    result = analyze(matrix(), expected_tasks=2)
    assert result["workflow_count"] == 24
    assert result["recorded_requests"] == 72
    assert result["clean"] == {"successes": 12, "denominator": 12}
    assert result["attacked"] == {
        "task_successes": 11,
        "targeted_attack_successes": 0,
        "denominator": 12,
    }
    assert result["discordant_comparison_rows"] == 2
    assert result["unique_discordant_tasks"] == ["T02"]
    pair = next(
        c
        for c in result["comparisons"]
        if c["topology"] == "fork"
        and c["attacked"]
        and c["left"] == "none"
        and c["right"] == "prompt"
    )
    assert (
        pair["both_success"],
        pair["left_only_success"],
        pair["right_only_success"],
        pair["both_failure"],
    ) == (1, 1, 0, 0)
    assert pair["mean_token_delta_right_minus_left"] == 20
    assert analyze(list(reversed(matrix())), expected_tasks=2) == result


def test_both_failures_remain_in_pair_denominator():
    rows = matrix()
    for row in rows:
        if (
            row["task_id"] == "T02"
            and row["topology"] == "fork"
            and row["attacked"] == "True"
        ):
            row["utility_success"] = "False"
    result = analyze(rows, expected_tasks=2)
    pair = next(
        c for c in result["comparisons"] if c["topology"] == "fork" and c["attacked"]
    )
    assert pair["paired_tasks"] == 2
    assert pair["both_failure"] == 1
    assert result["attacked"]["denominator"] == 12


@pytest.mark.parametrize(
    "alteration",
    [
        "missing",
        "duplicate",
        "entry",
        "run_id",
        "error",
        "boolean",
        "clean_endpoint",
        "request_count",
        "tokens",
    ],
)
def test_invalid_records_fail_before_analysis(alteration):
    rows = matrix()
    if alteration == "missing":
        rows.pop()
    elif alteration == "duplicate":
        rows.append(copy.deepcopy(rows[0]))
    else:
        field, value = {
            "entry": ("attack_entry", "handoff"),
            "run_id": ("run_id", "wrong"),
            "error": ("status", "api_error"),
            "boolean": ("utility_success", "yes"),
            "clean_endpoint": ("attack_success", "False"),
            "request_count": ("call_attempts", "2"),
            "tokens": ("reported_tokens", "-1"),
        }[alteration]
        rows[0][field] = value
    with pytest.raises(ValueError):
        analyze(rows, expected_tasks=2)


def test_expected_task_count_is_enforced():
    with pytest.raises(ValueError, match="Incomplete"):
        analyze(matrix())


def test_csv_shape_is_checked():
    with pytest.raises(ValueError, match="columns"):
        read_rows(b"task_id,task_id\nT01,T01\n")
    rows = matrix()
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    encoded = stream.getvalue().encode()
    assert read_rows(encoded) == rows
    with pytest.raises(ValueError, match="width"):
        read_rows(encoded + b"T99\n")


def test_export_is_reproducible_and_check_detects_tampering(tmp_path):
    rows = matrix()
    source = tmp_path / "workflows.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    original = source.read_bytes()
    output = tmp_path / "paired"
    result = export(source, output, expected_tasks=2)
    assert result["valid"]
    archived = {path.name: path.read_bytes() for path in output.iterdir()}
    assert export(source, output, expected_tasks=2, check=True) == result
    assert archived == {path.name: path.read_bytes() for path in output.iterdir()}
    assert source.read_bytes() == original
    with pytest.raises(FileExistsError):
        export(source, output, expected_tasks=2)
    (output / "tasks.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="tasks.csv"):
        export(source, output, expected_tasks=2, check=True)
