"""#1167, FR-204/212: a camera-level event without a track through the event
store, the Query API and the notification feed.

Test contract (test issue #1175), derived from #1167, FR-204 (#746), FR-212
(#754), data model 01 sections 4.2 and 9.3-9.5 and ADR 0022 decision 5; the
developer of #1167 may revise it:

A fictional Suspected camera obstruction event in FR-204's shape (tests/data/
samples_data/ct5/obstruction_delivery.json), with event_id from
company1.store.event_id with no object_track_id, is written to <derived>/
micro_event/camera_obstruction.statistical.jsonl, loaded by the real loader
(company1.store.load.step) and read through the real Query API. The list, the
single event and the feed return it as written: object_track_id stays JSON
null (never "None" or a placeholder), and so do class_type, related_track_id
and anomaly; detector, event_time, the whole-image box and the evidence in
attributes are unchanged. Loading again keeps one row with the same id. The
UI part of FR-214 is tested under #1168. Needs the event store (docker
compose up -d).
"""

import copy
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.store.event_id import event_id  # noqa: E402
from company1.store.load import step  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/obstruction_delivery.json").read_text()
)
TIME = re.compile(DATA["event_time_format"])
WRITTEN = (
    "event_id",
    "camera_id",
    "object_track_id",
    "event_type",
    "event_time",
    "class_type",
    "bounding_box",
    "zone_id",
    "related_track_id",
    "attributes",
    "detector",
    "anomaly",
    "schema_version",
    "config_version",
)


def obstruction():
    event = copy.deepcopy(DATA["event"])
    event["event_id"] = event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type=event["event_type"],
        detector=event["detector"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=event["attributes"]["baseline_id"],
    )
    return event


def write(derived, event):
    folder = derived / "micro_event"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / DATA["file"]).write_text(json.dumps(event) + "\n", encoding="utf-8")


def load(conn, derived, event):
    write(derived, event)
    step(conn, derived, log=lambda _: None)


def assert_as_written(served, written):
    for field in WRITTEN:
        assert served[field] == written[field], field
    assert served["object_track_id"] is None
    assert TIME.fullmatch(served["event_time"])


@pytest.mark.issue(1167)
def test_48_ct5_18_trackless_event_is_loaded_and_served_with_null_track(
    conn, test_url, tmp_path
):
    written = obstruction()
    load(conn, tmp_path / "derived", written)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        listed = client.get("/events", params={"event_type": "camera_obstruction"})
        assert listed.status_code == 200, listed.text
        [served] = listed.json()["events"]
        assert_as_written(served, written)
        response = client.get(f"/events/{written['event_id']}")
        assert response.status_code == 200, response.text
        assert_as_written(response.json(), written)
        assert '"object_track_id":null' in response.text.replace(" ", "")


@pytest.mark.issue(1167)
def test_48_ct5_19_feed_delivers_trackless_event_with_null_track(
    conn, test_url, tmp_path
):
    written = obstruction()
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        cursor = client.get("/events/feed/cursor").json()["cursor"]
        load(conn, tmp_path / "derived", written)

        feed = client.get("/events/feed", params={"after": cursor})
        assert feed.status_code == 200, feed.text
        [served] = feed.json()["events"]
        assert_as_written(served, written)
        assert feed.json()["cursor"] > cursor


@pytest.mark.issue(1167)
def test_48_ct5_20_retry_keeps_same_id_and_one_row(conn, test_url, tmp_path):
    written = obstruction()
    assert obstruction()["event_id"] == written["event_id"]
    derived = tmp_path / "derived"
    load(conn, derived, written)
    # the detector publishes the same snapshot again
    load(conn, derived, obstruction())

    rows = conn.execute(
        "SELECT event_id, object_track_id FROM micro_event WHERE event_type = %s",
        (written["event_type"],),
    ).fetchall()
    assert rows == [(written["event_id"], None)]
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        listed = client.get("/events", params={"event_type": "camera_obstruction"})
        events = listed.json()["events"]
        assert [e["event_id"] for e in events] == [written["event_id"]]
