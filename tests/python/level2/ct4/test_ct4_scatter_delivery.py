"""#1138 / FR-327: Scatter producer, loader, PostgreSQL and Query API."""

import pytest
from tests.python.ct4_gathering_delivery_support import assert_evidence
from tests.python.ct4_scatter_support import (
    EVENT_FILE,
    TYPE,
    detection,
    produce,
    require,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.derivation.watch import publish  # noqa: E402
from company1.store.load import step  # noqa: E402


@pytest.mark.issue(1138)
def test_48_ct4_49_produced_event_reaches_detail_and_feed(conn, test_url, tmp_path):
    with TestClient(create_app(dsn=test_url)) as client:
        cursor = client.get("/events/feed/cursor").json()["cursor"]
        assert (
            client.get("/events/feed", params={"after": cursor}).json()["events"] == []
        )
        event = produce()
        folder = tmp_path / "micro_event"
        folder.mkdir()
        publish(folder, [event], filename=EVENT_FILE)
        assert (folder / EVENT_FILE).is_file()
        assert step(conn, tmp_path, log=lambda _: None) == 1
        conn.execute("TRUNCATE load_progress")
        assert step(conn, tmp_path, log=lambda _: None) == 0

        detail = client.get(f"/events/{event['event_id']}")
        assert detail.status_code == 200, detail.text
        assert_evidence(detail.json(), event)
        for endpoint, params in (
            ("/events", {"event_type": TYPE}),
            ("/events/feed", {"after": cursor, "event_type": TYPE}),
        ):
            response = client.get(endpoint, params=params)
            assert response.status_code == 200, response.text
            (found,) = response.json()["events"]
            assert found["event_id"] == event["event_id"]
            assert_evidence(found, event)


@pytest.mark.issue(1138)
def test_48_ct4_88_groups_sharing_smallest_member_stay_separate(
    conn, test_url, tmp_path
):
    """The smallest member represents its group, not one person's event."""
    first = produce()
    later = detection(60)
    smaller = sorted(later["accelerating_track_ids"])[:2]
    later["accelerating_track_ids"] = smaller
    later["anomaly"]["value"] = len(smaller)
    second = require("scatter_event")(later)
    assert first["object_track_id"] == second["object_track_id"]
    assert first["attributes"]["track_ids"] != second["attributes"]["track_ids"]
    with TestClient(create_app(dsn=test_url)) as client:
        cursor = client.get("/events/feed/cursor").json()["cursor"]
        folder = tmp_path / "micro_event"
        folder.mkdir()
        publish(folder, [first, second], filename=EVENT_FILE)
        assert step(conn, tmp_path, log=lambda _: None) == 2
        for endpoint, params in (
            ("/events", {"event_type": TYPE}),
            ("/events/feed", {"after": cursor, "event_type": TYPE}),
        ):
            response = client.get(endpoint, params=params)
            assert response.status_code == 200, response.text
            served = {e["event_id"]: e for e in response.json()["events"]}
            assert set(served) == {first["event_id"], second["event_id"]}
            for event in (first, second):
                found = served[event["event_id"]]
                assert_evidence(found, event)
                members = found["attributes"]["track_ids"]
                assert len(members) > 1
                assert found["object_track_id"] == min(members)
                assert found["related_track_id"] is None
