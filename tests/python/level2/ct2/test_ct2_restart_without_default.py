"""FR-107: absent/deleted Wrong way rules stay absent across watcher starts.

The existing CLI and ConfigurationStore are the observable boundaries. No new
multi-rule interface or persistent file representation is prescribed here.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/issue-280/restart.json"


@pytest.mark.issue(280)
@pytest.mark.parametrize("initial_state", ["absent", "deleted"])
def test_42_47_absent_or_deleted_rule_does_not_get_default(
    tmp_path, monkeypatch, initial_state
):
    from company1.derivation.rules import evaluate_track
    from company1.ingestion.records import read_records
    from company1.rules.config import ConfigurationStore

    data = json.loads(DATA.read_text())
    camera_id = data["camera"]["camera_id"]
    camera = tmp_path / "camera.json"
    camera.write_text(json.dumps(data["camera"]))
    locations = {
        "CAMERA_CONFIG": camera,
        "RULES_DIR": tmp_path / "rules",
        "RECORDS_DIR": tmp_path / "records",
        "DERIVED_DIR": tmp_path / "derived",
        "RAW_DIR": tmp_path / "raw",
    }
    for key, path in locations.items():
        monkeypatch.setenv(key, str(path))
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src/main/python")

    # Validate the positive control before invoking the missing behavior:
    # these inputs really trigger the existing saved Wrong way rule.
    store = ConfigurationStore()
    store.save(
        data["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in data["rule"].items() if k != "camera_id"},
    )
    if not all(evaluate_track(record, store) for record in data["records"]):
        raise RuntimeError("restart fixture does not exercise Wrong way detection")
    store.delete(camera_id, "wrong_direction")
    if initial_state == "absent":
        # Use a fresh namespace location so this parameter has never had a rule.
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "never-configured-rules"))
        env["RULES_DIR"] = os.environ["RULES_DIR"]
        store = ConfigurationStore()
    if store.get(camera_id, "wrong_direction") is not None:
        raise RuntimeError("setup did not leave the camera without a rule")

    source = (
        locations["RECORDS_DIR"]
        / str(camera_id)
        / "track_completed/v1/2026-10-06T09.jsonl"
    )
    source.parent.mkdir(parents=True)
    observations = []
    for record in data["records"]:
        with source.open("a") as sink:
            sink.write(json.dumps(record) + "\n")
        delivered = list(read_records(locations["RECORDS_DIR"], camera_id, 1))
        if delivered[-1][0] != record:
            raise RuntimeError("watcher input fixture was not readable")
        # Two independent Python processes, with new input after the restart.
        subprocess.run(
            [sys.executable, "-m", "company1.derivation.watch", "--once"],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        events = [
            json.loads(line)
            for path in locations["DERIVED_DIR"].rglob("*.jsonl")
            for line in path.read_text().splitlines()
            if line.strip()
        ]
        observations.append((store.get(camera_id, "wrong_direction"), events))

    assert observations == [(None, []), (None, [])], (
        "watcher must neither recreate an absent/deleted rule nor publish "
        f"violations from it on either process start: {observations}"
    )
