"""#970 / #888: real producer files through PostgreSQL and the Query API."""

import json
from pathlib import Path

import pytest
from tests.python.ct4_gathering_delivery_support import (
    assert_evidence,
    deliver,
    write_member_records,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.ingestion.records import read_records  # noqa: E402
from company1.store.load import step  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
DELIVERY = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_delivery.json").read_text()
)
pytestmark = pytest.mark.issue(888)


@pytest.mark.parametrize("path", ["frame", "track"])
def test_47_ct4_143_producer_to_api_feed(conn, test_url, tmp_path, path):
    event = deliver(conn, tmp_path, path)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path / "clips")) as client:
        response = client.get(f"/events/{event['event_id']}")
        assert response.status_code == 200, response.text
        assert_evidence(response.json(), event)
        for endpoint, params in (
            ("/events", {"event_type": "gathering"}),
            ("/events/feed", {"after": 0}),
        ):
            response = client.get(endpoint, params=params)
            assert response.status_code == 200, response.text
            matching = [
                e
                for e in response.json()["events"]
                if e["event_id"] == event["event_id"]
            ]
            assert len(matching) == 1
            assert_evidence(matching[0], event)


def test_47_ct4_144_repeated_load_deduplication(conn, test_url, tmp_path):
    events = [deliver(conn, tmp_path, path) for path in ("frame", "track")]
    original = {
        p.name: p.read_bytes() for p in (tmp_path / "micro_event").glob("*.jsonl")
    }
    for _ in range(2):
        conn.execute("TRUNCATE load_progress")
        assert step(conn, tmp_path, log=lambda _: None) == 0
    assert {
        p.name: p.read_bytes() for p in (tmp_path / "micro_event").glob("*.jsonl")
    } == original
    assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == len(events)
    with TestClient(create_app(dsn=test_url)) as client:
        feed = client.get("/events/feed", params={"after": 0}).json()["events"]
        assert sorted(e["event_id"] for e in feed) == sorted(
            e["event_id"] for e in events
        )


def test_47_ct4_145_frame_members_resolve_later(conn, test_url, tmp_path):
    event = deliver(conn, tmp_path)
    records = tmp_path / "records"
    assert not records.exists()
    with TestClient(create_app(dsn=test_url)) as client:
        before = client.get(f"/events/{event['event_id']}").json()
        assert_evidence(before, event)
        completed = write_member_records(records, event, DELIVERY["completed_record"])
        actual = [r for r, _ in read_records(records, event["camera_id"], 1)]
        resolved = {
            frame_id: r["payload"]["track_id"]
            for r in actual
            for frame_id in r["payload"].get("frame_track_ids", [])
        }
        assert set(resolved) == set(event["attributes"]["track_ids"])
        assert len(set(resolved.values())) == len(completed)
        after = client.get(f"/events/{event['event_id']}").json()
        assert after == before, "later track completion rewrote group evidence"


@pytest.mark.parametrize("status", ["pending", "partial", "unavailable"])
def test_47_ct4_147_media_states_preserve_metadata(conn, test_url, tmp_path, status):
    event = deliver(conn, tmp_path)
    media = DELIVERY["media"][status]
    conn.execute(
        "UPDATE micro_event SET clip_status=%s, clip_path=%s, image_path=%s WHERE event_id=%s",
        (status, media["clip_path"], media["image_path"], event["event_id"]),
    )
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path / "clips")) as client:
        response = client.get(f"/events/{event['event_id']}")
        assert response.status_code == 200
        body = response.json()
        assert_evidence(body, event)
        assert body["clip"]["status"] == status
        assert body["clip"]["path"] == media["clip_path"]
        assert body["image_path"] == media["image_path"]
        assert any(
            e["event_id"] == event["event_id"]
            for e in client.get("/events/feed", params={"after": 0}).json()["events"]
        )
