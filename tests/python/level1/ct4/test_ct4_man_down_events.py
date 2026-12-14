"""#552, FR-174: Man down events from real state-machine detections (test
issue #603).

Approved internal test contract, in company1.derivation.man_down:
man_down_event(detection) returns the event of data model 01, sections 4.2
and 8, without clip, reviewed_at or image_path, which the loader and API own.
publish(out, events) adds the events to <out>/micro_event/man_down.rule.jsonl,
keeps every line already published and never adds an event_id twice, as the
watcher's snapshots do (section 9.4, ADR 0018 decision 6).

The detections come from ManDownDetector (#549) on the fixture sequences, so
these tests also wait for #549. attributes.ratio is the ratio rounded to two
decimals (data model 01, section 4.2, from #547). The 46-225 integration through the loader and
Query API is in tests/python/level2/ct4/test_ct4_man_down_delivery.py.
"""

import json

import pytest
from tests.python.ct4_support import (
    ROOT,
    SAMPLES,
    contract,
    records,
    run,
)

from company1.store.event_id import event_id

pytestmark = pytest.mark.issue(552)

EVENT_FIELDS = {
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
}


def events(sequence):
    to_event = contract("man_down_event", 552)
    found, _ = run(sequence)
    return [to_event(detection) for _, detection in found]


def published(out):
    path = out / "micro_event" / "man_down.rule.jsonl"
    return path, [json.loads(line) for line in path.read_text().splitlines()]


def test_46_222_detection_maps_to_the_man_down_event():
    (event,) = events("detection_fields")
    first_lying = records("detection_fields")[3]
    version = SAMPLES["configurations"]["a"]["version"]

    assert set(event) - {"related_track_id"} == EVENT_FIELDS - {"related_track_id"}
    assert event.get("related_track_id") is None
    assert event["event_id"] == event_id(
        camera_id=1,
        object_track_id=SAMPLES["tracks"]["a"],
        event_type="man_down",
        detector="rule",
        event_time=first_lying["frame_time"],
        schema_version=first_lying["schema_version"],
        config_version=version,
    )
    assert {
        key: event[key]
        for key in EVENT_FIELDS - {"event_id", "attributes", "related_track_id"}
    } == {
        "camera_id": 1,
        "object_track_id": SAMPLES["tracks"]["a"],
        "event_type": "man_down",
        "event_time": first_lying["frame_time"],
        "class_type": "Human",
        "bounding_box": SAMPLES["boxes"]["lying_first"],
        "zone_id": None,
        "detector": "rule",
        "anomaly": None,
        "schema_version": first_lying["schema_version"],
        "config_version": version,
    }
    assert event["attributes"] == {"ratio": round(0.5, 2)}

    # CT5's handoff examples must agree with the real producer, including ids.
    examples = json.loads(
        (ROOT / "tests/data/expected_results/ct4/events-api.json").read_text()
    )
    image = examples["_image"]
    to_event = contract("man_down_event", 552)
    for name, example in examples.items():
        if name.startswith("_"):
            continue
        box = example["bounding_box"]
        ratio = (box["bottom"] - box["top"]) / (box["right"] - box["left"])
        ratio *= image["height"] / image["width"]
        detection = {
            key: example[key]
            for key in (
                "camera_id",
                "object_track_id",
                "event_time",
                "bounding_box",
                "schema_version",
                "config_version",
            )
        }
        produced = to_event({**detection, "ratio": ratio})
        assert produced == {key: example[key] for key in EVENT_FIELDS}, name
        if example["clip"]["status"] == "ready":
            assert example["clip"]["path"] == f"clips/{produced['event_id']}.mp4"
            assert example["image_path"] == f"clips/{produced['event_id']}.jpg"
        else:
            assert example["clip"] == {
                "status": "pending",
                "path": None,
                "start_time": None,
            }
            assert example["image_path"] is None
        assert (example["reviewed_at"] is not None) == name.startswith("reviewed_")


def test_46_223_each_transition_is_one_event_and_publishing_keeps_both(tmp_path):
    first, second = events("suppressed_then_rearmed")
    assert first["event_id"] != second["event_id"]
    publish = contract("publish", 552)

    publish(tmp_path, [first])
    path, _ = published(tmp_path)
    before = path.read_bytes()
    publish(tmp_path, [first, second])
    publish(tmp_path, [second])
    publish(tmp_path, [first])

    path, lines = published(tmp_path)
    assert [line["event_id"] for line in lines] == [
        first["event_id"],
        second["event_id"],
    ]
    assert path.read_bytes().startswith(before)
    assert lines == [first, second]
    assert sorted(p.name for p in path.parent.iterdir()) == ["man_down.rule.jsonl"]


def test_46_224_new_version_never_rewrites_published_events(tmp_path):
    first, second = events("version_after_event")
    versions = SAMPLES["configurations"]
    assert first["config_version"] == versions["a"]["version"]
    assert second["config_version"] == versions["b"]["version"]
    publish = contract("publish", 552)

    publish(tmp_path, [first])
    path, _ = published(tmp_path)
    before = path.read_bytes()
    publish(tmp_path, [second])

    path, lines = published(tmp_path)
    assert path.read_bytes().startswith(before)
    assert lines == [first, second]
