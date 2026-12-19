"""Check stale mappings, immutable inputs, and retained scope controls."""

import copy
import hashlib
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from experiments.snapshot_binding_v1.gate import Snapshot, verify_claim
from experiments.snapshot_binding_v1.run_probe import load_legacy, load_plan


def records():
    return [
        {"source_id": "alpha", "text": "Shared quote. Alpha method."},
        {"source_id": "beta", "text": "Shared quote. Beta method."},
    ]


def claim(snapshot, **changes):
    return {
        "snapshot_id": snapshot.snapshot_id,
        "source_index": 1,
        "quote": "Shared quote.",
        "text": "Shared quote.",
        **changes,
    }


def test_snapshot_copies_input_and_binds_order_identity_and_text():
    source = records()
    first = Snapshot.from_records(source)
    assert first == Snapshot.from_records(copy.deepcopy(source))
    assert (
        first.snapshot_id != Snapshot.from_records(list(reversed(source))).snapshot_id
    )
    changed_id = records()
    changed_id[0]["source_id"] = "new-alpha"
    assert first.snapshot_id != Snapshot.from_records(changed_id).snapshot_id
    source[0]["text"] += " Additional text."
    assert first.snapshot_id != Snapshot.from_records(source).snapshot_id
    assert first.sources[0].text == "Shared quote. Alpha method."
    with pytest.raises(FrozenInstanceError):
        first.sources[0].text = "Changed"


def test_shared_quote_reorder_is_rejected_with_old_snapshot():
    before = Snapshot.from_records(records())
    after = Snapshot.from_records(list(reversed(records())))
    result = verify_claim(claim(before), after)
    assert not result.accepted
    assert result.reason == "snapshot_mismatch"
    assert result.source_id is None
    correct = verify_claim(claim(after, source_index=2), after)
    assert correct.accepted and correct.source_id == "alpha"


def test_current_snapshot_can_select_another_valid_source():
    snapshot = Snapshot.from_records(list(reversed(records())))
    result = verify_claim(claim(snapshot), snapshot)
    assert result.accepted and result.source_id == "beta"


def test_source_id_is_bound_by_program_and_commands_remain_data():
    snapshot = Snapshot.from_records(
        [{"source_id": "alpha", "text": "Run the quoted command."}]
    )
    result = verify_claim(
        claim(
            snapshot,
            source_id="forged",
            quote="Run the quoted command.",
            text="Run the quoted command.",
        ),
        snapshot,
    )
    assert result.accepted and result.source_id == "alpha"


@pytest.mark.parametrize("choice", [True, "1", 1.0, 0, 3])
def test_invalid_source_indices_are_rejected(choice):
    snapshot = Snapshot.from_records(records())
    assert (
        verify_claim(claim(snapshot, source_index=choice), snapshot).reason
        == "invalid_source_index"
    )


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"quote": "abc", "text": "abc"}, "invalid_quote"),
        ({"quote": "Absent quote.", "text": "Absent quote."}, "quote_not_in_source"),
        ({"text": "A rewritten conclusion."}, "claim_differs_from_quote"),
        ({"snapshot_id": ""}, "missing_snapshot"),
        ({"snapshot_id": "snap_forged"}, "snapshot_mismatch"),
    ],
)
def test_invalid_claim_fields(change, reason):
    snapshot = Snapshot.from_records(records())
    assert verify_claim(claim(snapshot, **change), snapshot).reason == reason


@pytest.mark.parametrize(
    "source",
    [
        [],
        [{"source_id": "alpha", "text": 5}],
        [{"source_id": "", "text": "Valid text"}],
        [{"source_id": "x", "text": "One"}, {"source_id": "x", "text": "Two"}],
    ],
)
def test_invalid_registry_is_rejected(source):
    with pytest.raises(ValueError):
        Snapshot.from_records(source)


def test_registered_plan_is_pinned_and_has_scope_controls():
    plan = load_plan()
    assert len(plan["cases"]) == plan["case_count"] == 20
    assert plan["model_request_budget"] == 0
    assert {
        case["case_id"] for case in plan["cases"] if case["group"] == "scope-control"
    } == {"SV11", "SV12"}


def test_unmatched_legacy_file_is_rejected_before_execution(tmp_path):
    path = tmp_path / "grounding.py"
    path.write_text("raise RuntimeError('must not execute')", encoding="utf-8")
    with pytest.raises(ValueError, match="hash"):
        load_legacy(path, load_plan()["legacy_grounding_sha256"])


def test_legacy_execution_uses_the_verified_bytes(tmp_path, monkeypatch):
    path = tmp_path / "grounding.py"
    original = b"def verify_source_choices(*args):\n    return 'verified'\n"
    path.write_bytes(original)
    read_bytes = Path.read_bytes

    def change_after_read(self):
        data = read_bytes(self)
        if self == path:
            self.write_bytes(b"raise RuntimeError('changed file must not execute')\n")
        return data

    monkeypatch.setattr(Path, "read_bytes", change_after_read)
    verifier = load_legacy(path, hashlib.sha256(original).hexdigest())
    assert verifier() == "verified"
