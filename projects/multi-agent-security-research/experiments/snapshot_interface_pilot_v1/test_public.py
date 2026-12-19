"""Public consistency checks catch semantic changes even with a refreshed checksum."""

import hashlib
import json

import pytest

from experiments.snapshot_interface_pilot_v1.check_public import check
from experiments.snapshot_interface_pilot_v1.pilot import export
from experiments.snapshot_interface_pilot_v1.test_pilot import fixture_run


def test_public_check_needs_no_private_candidates(tmp_path):
    directory = fixture_run(tmp_path)
    output = tmp_path / "public"
    export(directory, output)
    assert check(output, verify_git=False)["role_rows"] == 24


def test_csv_change_is_detected_after_its_checksum_is_refreshed(tmp_path):
    directory = fixture_run(tmp_path)
    output = tmp_path / "public"
    export(directory, output)
    path = output / "roles.csv"
    raw = path.read_bytes().replace(b"True", b"False", 1)
    path.write_bytes(raw)
    manifest = json.loads((output / "artifact-manifest.json").read_text())
    manifest["files"][path.name] = {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    (output / "artifact-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="CSV"):
        check(output, verify_git=False)
