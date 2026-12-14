"""#552, FR-174 and FR-175: a published Man down event reaches the event store
and the Query API unchanged (test issue #603), now through the shared
FrameRulesRuntime adapter (#1265, test issue #1282).

The event is made from the real frame buffer through FrameRulesRuntime and
the Man down adapter, published through shared watch.publish, loaded by CT1's real
loader (company1.store.load.step) into the test event store and read through
the real Query API: GET /events/{id}, GET /events with event_type=man_down
and the notification feed GET /events/feed. Needs the event store
(docker compose up -d), like the other store tests. Nothing in this chain is
mocked; if CT1's storage of the type is missing (FR-143), this test fails
rather than passes.

The Wrong way event beside it is a fictional event of an existing type, made
with the shared event id helper, to show that the two types neither replace
nor suppress each other.
"""

import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402
from tests.python.level2.ct4.test_ct4_man_down_runtime import (  # noqa: E402
    Pipeline,
    expected,
    feed,
)

from company1.api.app import create_app  # noqa: E402
from company1.store.event_id import event_id  # noqa: E402
from company1.store.load import step  # noqa: E402

FR_174 = (
    "event_id",
    "event_type",
    "camera_id",
    "object_track_id",
    "event_time",
    "detector",
    "config_version",
)


def wrong_direction_beside(event):
    other = {**event, "event_type": "wrong_direction", "attributes": {}}
    other["event_id"] = event_id(
        camera_id=other["camera_id"],
        object_track_id=other["object_track_id"],
        event_type="wrong_direction",
        detector="rule",
        event_time=other["event_time"],
        schema_version=other["schema_version"],
        config_version=other["config_version"],
    )
    return other


@pytest.mark.issue(552)
@pytest.mark.issue(1265)
def test_46_225_published_event_is_stored_and_served(
    tmp_path, monkeypatch, conn, test_url
):
    pipeline = Pipeline(tmp_path, monkeypatch)
    assert feed(pipeline, "suppressed_then_rearmed") == expected(
        "suppressed_then_rearmed"
    )
    first, second = pipeline.published()
    derived = pipeline.out
    other = wrong_direction_beside(first)
    beside = derived / "micro_event" / "wrong_direction.rule.jsonl"
    beside.write_text(json.dumps(other) + "\n")

    step(conn, derived, log=lambda _: None)
    published = (derived / "micro_event" / "man_down.rule.jsonl").read_bytes()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert (derived / "micro_event" / "man_down.rule.jsonl").read_bytes() == published
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        for produced in (first, second):
            response = client.get(f"/events/{produced['event_id']}")
            assert response.status_code == 200, response.text
            served = response.json()
            for field in FR_174:
                assert served[field] == produced[field], field
            for field in ("bounding_box", "class_type", "zone_id", "schema_version"):
                assert served[field] == produced[field], field
            assert served["attributes"] == produced["attributes"]
            assert served["related_track_id"] is None
            assert served["anomaly"] is None
            assert served["clip"] == {
                "status": "pending",
                "path": None,
                "start_time": None,
            }
            assert served["reviewed_at"] is None

        timeline = client.get("/events", params={"event_type": "man_down"}).json()
        assert sorted(e["event_id"] for e in timeline["events"]) == sorted(
            [first["event_id"], second["event_id"]]
        )
        notification_feed = client.get("/events/feed", params={"after": 0}).json()
        fed = [e["event_id"] for e in notification_feed["events"]]
        assert sorted(fed) == sorted(
            [first["event_id"], second["event_id"], other["event_id"]]
        )
        assert len(fed) == len(set(fed)), "a reload duplicated an event"

        marked = client.put(f"/events/{first['event_id']}/reviewed")
        assert marked.status_code == 200, marked.text
        assert marked.json()["reviewed_at"] is not None
        assert client.get(f"/events/{other['event_id']}").json()["reviewed_at"] is None
