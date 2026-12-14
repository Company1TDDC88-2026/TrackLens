"""Real producer/loader/API handoff shared by Gathering integration tests."""

import json

from tests.python.ct4_gathering_event_support import CASE, produce

from company1.derivation.watch import publish
from company1.store.load import step


def deliver(conn, derived, path="frame", **changes):
    event = produce(path, **changes)
    folder = derived / "micro_event"
    folder.mkdir(parents=True, exist_ok=True)
    publish(folder, [event], filename=CASE["files"][path])
    step(conn, derived, log=lambda _: None)
    return event


def assert_evidence(served, event):
    for name in (
        "camera_id",
        "event_type",
        "detector",
        "object_track_id",
        "related_track_id",
        "class_type",
        "schema_version",
        "config_version",
        "bounding_box",
        "attributes",
        "anomaly",
    ):
        assert served[name] == event[name], name
    from datetime import datetime

    assert datetime.fromisoformat(served["event_time"]) == datetime.fromisoformat(
        event["event_time"]
    )


def write_member_records(folder, event, template):
    """Completed fictional records keep the frame identities verbatim."""
    target = folder / str(event["camera_id"]) / "track_completed/v1"
    target.mkdir(parents=True, exist_ok=True)
    values = []
    for index, frame_id in enumerate(event["attributes"]["track_ids"]):
        record = json.loads(json.dumps(template))
        record["camera_id"] = event["camera_id"]
        record["record_id"] += f"-{index}"
        record["payload"]["track_id"] = f"00000000-0000-4002-8000-{index:012d}"
        record["payload"]["frame_track_ids"] = [frame_id]
        values.append(record)
    (target / CASE["records_file"]).write_text(
        "".join(json.dumps(r) + "\n" for r in values)
    )
    return values
