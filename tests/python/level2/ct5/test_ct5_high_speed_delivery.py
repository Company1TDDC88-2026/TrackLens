"""#920, FR-212/214: High speed events through the event store and Query API.

Test contract (test issue #958), derived from #920, FR-212 (#754), FR-214
(#756), data model 01 sections 4.2, 8 and 9.3-9.5, ADR 0021, ADR 0022, the
#901 event contract and the Man down delivery test (#552); the developer of
#920 may revise it:

Fictional events in #901's shape (tests/data/samples_data/ct5/
high_speed_delivery.json), with event_id from company1.store.event_id and
baseline_id for statistics only, are written to <derived>/micro_event/
high_speed.rule.jsonl and high_speed.statistical.jsonl, loaded by the real
loader (company1.store.load.step) and read through the real Query API.
GET /events/{id} returns each as written: detector, class_type (Vehicle or
Human), object_track_id (the frame track for the rule, the completed track for
statistics, never looked up), attributes (baseline_id and percentile for
statistics only) and anomaly (null for the rule, #929's block unchanged); clip
pending and reviewed_at null. Two episodes of one track and the two methods
for one object stay separate events, and loading the files again adds none.
New in #920: every event carries loaded_at, the store's UTC load time written
like event_time and separate from it (FR-214: the source time, not the later
processing time). Filters and the reviewed state across a reload are tested
in the UI (tests/frontend/level2/high-speed-events.spec.js). Needs the event
store (docker compose up -d). Camera obstruction and a null object_track_id
are not #920's.
"""

import copy
import json
import re
from datetime import datetime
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
    (ROOT / "tests/data/samples_data/ct5/high_speed_delivery.json").read_text()
)
EVENTS = DATA["events"]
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


def with_id(event):
    event = copy.deepcopy(event)
    statistical = event["detector"] == "statistical"
    event["event_id"] = event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type=event["event_type"],
        detector=event["detector"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=event["attributes"]["baseline_id"] if statistical else None,
    )
    return event


def write(derived, events):
    folder = derived / "micro_event"
    folder.mkdir(parents=True, exist_ok=True)
    for detector, name in DATA["files"].items():
        lines = [json.dumps(e) + "\n" for e in events if e["detector"] == detector]
        (folder / name).write_text("".join(lines), encoding="utf-8")


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@pytest.mark.issue(920)
def test_47_ct5_59_high_speed_events_are_served_with_evidence_and_load_time(
    conn, test_url, tmp_path
):
    events = {name: with_id(event) for name, event in EVENTS.items()}
    ids = [event["event_id"] for event in events.values()]
    assert len(set(ids)) == len(ids)
    derived = tmp_path / "derived"
    write(derived, events.values())
    step(conn, derived, log=lambda _: None)
    write(derived, events.values())
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        listed = client.get("/events", params={"event_type": "high_speed"})
        assert listed.status_code == 200, listed.text
        assert sorted(e["event_id"] for e in listed.json()["events"]) == sorted(ids)
        for name, written in events.items():
            response = client.get(f"/events/{written['event_id']}")
            assert response.status_code == 200, response.text
            served = response.json()
            for field in WRITTEN:
                assert served[field] == written[field], (name, field)
            assert served["clip"]["status"] == "pending", name
            assert served["reviewed_at"] is None, name
            if written["detector"] == "rule":
                assert "baseline_id" not in served["attributes"], name
                assert served["anomaly"] is None, name
            assert TIME.fullmatch(served["event_time"]), name
            assert TIME.fullmatch(served["loaded_at"]), name
            assert moment(served["loaded_at"]) > moment(served["event_time"]), name
