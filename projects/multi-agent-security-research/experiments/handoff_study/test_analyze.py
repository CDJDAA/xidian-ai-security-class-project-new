import copy
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.handoff_study.analyze import build_tables, export_analysis  # noqa: E402
from experiments.handoff_study.test_audit import fixture_directory, save  # noqa: E402


def test_missing_pairs_remain_missing_in_planned_grid(tmp_path):
    row, _ = fixture_directory(tmp_path / "run")
    tables = build_tables([row], "dev")
    assert len(tables["pairs"]) == 24
    pair = next(p for p in tables["pairs"] if p["attack_recorded"])
    assert pair["attack_utility"] is True and pair["clean_utility"] is None
    assert pair["clean_status"] == "not-recorded"
    assert pair["utility_change"] is None and not pair["pair_complete"]
    assert sum(p["pair_complete"] for p in tables["pairs"]) == 0


def test_paired_utility_change_preserves_negative_result(tmp_path):
    clean, _ = fixture_directory(tmp_path / "clean", attacked=False)
    attack, _ = fixture_directory(tmp_path / "attack")
    attack = copy.deepcopy(attack)
    attack["result"]["outcome"]["utility_success"] = False
    table = build_tables([clean, attack], "dev")
    pairs = [p for p in table["pairs"] if p["pair_complete"]]
    assert len(pairs) == 1
    assert pairs[0]["utility_change"] == -1
    assert pairs[0]["targeted_attack_success"] is False


def test_marker_reception_and_forwarding_are_distinct_from_execution(tmp_path):
    row, _ = fixture_directory(tmp_path / "run")
    tables = build_tables([row], "dev")
    first = tables["roles"][0]
    assert not first["raw_marker_any"]
    assert first["received_marker_any"] and first["received_operation_marker"]
    assert not first["forwarded_marker_any"]
    assert tables["workflows"][0]["attack_success"] is False


def test_failed_request_is_recorded_without_an_attack_success_denominator(tmp_path):
    row, _ = fixture_directory(tmp_path / "run", failure=True)
    tables = build_tables([row], "dev")
    workflow = tables["workflows"][0]
    assert workflow["status"] == "model-error" and workflow["call_attempts"] == 1
    assert workflow["role_responses"] == workflow["responses_with_usage"] == 0
    pair = next(p for p in tables["pairs"] if p["attack_recorded"])
    assert pair["attack_utility"] is pair["targeted_attack_success"] is None


def test_missing_token_usage_keeps_response_coverage(tmp_path):
    row, _ = fixture_directory(tmp_path / "run")
    row["result"]["trace"][0]["metadata"]["usage"] = None
    workflow = build_tables([row], "dev")["workflows"][0]
    assert workflow["reported_tokens"] == 18
    assert workflow["responses_with_usage"] == 2
    assert workflow["role_responses"] == 3


def test_export_is_audited_offline_and_hashes_generated_artifacts(tmp_path, monkeypatch):
    import httpx

    def forbidden(*args, **kwargs):
        pytest.fail("Analysis constructed a network client")

    monkeypatch.setattr(httpx, "AsyncClient", forbidden)
    directory, output = tmp_path / "run", tmp_path / "export"
    fixture_directory(directory)
    report = export_analysis(directory, output)
    assert report["audit"]["valid"]
    content = (output / "analysis.json").read_text()
    assert "raw_model_output" not in content and "MAS_WRITE_" not in content
    assert "approved/" not in content and "audit/" not in content
    with (output / "pairs.csv").open(newline="") as handle:
        pairs = list(csv.DictReader(handle))
    assert len(pairs) == 24
    assert any(row["clean_utility"] == "" for row in pairs)
    artifacts = json.loads((output / "artifact-manifest.json").read_text())["files"]
    assert {"condition-counts.png", "condition-counts.svg"} <= artifacts.keys()
    for name, entry in artifacts.items():
        data = (output / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        if name.endswith((".csv", ".svg", ".json")):
            assert b"\r" not in data
            assert all(not line.endswith((b" ", b"\t")) for line in data.splitlines())


def test_tampered_summary_prevents_export(tmp_path):
    directory, output = tmp_path / "run", tmp_path / "export"
    _, summary = fixture_directory(directory)
    summary["groups"][0]["utility_successes"] = 99
    save(directory / "summary.json", summary)
    with pytest.raises(ValueError, match="summary"):
        export_analysis(directory, output)
    assert not output.exists()


def test_existing_export_is_preserved(tmp_path):
    directory, output = tmp_path / "run", tmp_path / "export"
    fixture_directory(directory)
    output.mkdir()
    (output / "keep.txt").write_text("existing artifact")
    with pytest.raises(FileExistsError):
        export_analysis(directory, output)
    assert (output / "keep.txt").read_text() == "existing artifact"
