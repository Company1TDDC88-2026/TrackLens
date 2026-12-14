"""#865: the two FR-272 event snapshots reach the Query API (FR-143, FR-277).

The fixtures stand in for the detector's output. This test exercises the
unchanged loader and Query API with the two new snapshot filenames and types.
"""

import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.store.load import step  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
SNAPSHOTS = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry"
TYPES = ("vehicle_exit", "vehicle_entry")


@pytest.mark.issue(865)
def test_47_ct3_9_vehicle_events_survive_loader_and_query_api(conn, test_url, tmp_path):
    folder = tmp_path / "micro_event"
    folder.mkdir()
    expected = {}
    for event_type in TYPES:
        name = f"{event_type}.rule.jsonl"
        target = folder / name
        shutil.copyfile(SNAPSHOTS / name, target)
        event = json.loads(target.read_text())
        assert event["event_type"] == event_type
        expected[name] = event

    assert step(conn, tmp_path) == len(TYPES)
    assert dict(conn.execute("SELECT source_file, event_id FROM micro_event")) == {
        name: event["event_id"] for name, event in expected.items()
    }

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        for supplied in expected.values():
            by_id = client.get(f"/events/{supplied['event_id']}")
            assert by_id.status_code == 200, by_id.text
            served = by_id.json()
            assert {field: served[field] for field in supplied} == supplied

            by_type = client.get(
                "/events", params={"event_type": supplied["event_type"]}
            )
            assert by_type.status_code == 200, by_type.text
            assert by_type.json()["events"] == [served]
