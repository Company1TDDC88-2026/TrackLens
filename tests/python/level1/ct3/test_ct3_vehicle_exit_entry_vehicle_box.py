"""#1188 / FR-272, FR-278, FR-288: the vehicle's box on exit and entry events.

Every vehicle exit and vehicle entry event stores the box of the vehicle the
match was made against in attributes.vehicle_bounding_box, in the same
normalised units as bounding_box:

- exit and normal entry: the vehicle's latest remembered box when the person
  observation that gives the event's time and box is matched, also when the
  car was last detected in an earlier frame (up to memory);
- late entry (FR-288): the vehicle's first box.

Call the #832 adapter directly with normalised fictional metadata, as the
#1178 tests do. The car's box changes during each scenario, so its first,
remembered and later boxes differ. The other event fields are those the
detector gives today; only the vehicle box is new. Every camera of the
fixture gets a saved enabled file (#1110).
"""

import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.derivation.frame_detectors import vehicle_exit_entry
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-1188"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-1188/events.json"
    ).read_text()
)
RULE = "vehicle_exit_entry"
EVENT_FIELDS = (
    "camera_id",
    "event_type",
    "event_time",
    "object_track_id",
    "bounding_box",
)


class VehicleBoxMismatch(AssertionError):
    """The #1188 vehicle box is missing or is not the matched box."""


pytestmark = pytest.mark.issue(1188)


@pytest.fixture(autouse=True)
def enabled_cameras(tmp_path, monkeypatch):
    """A saved enabled file (#1110) for every camera of the fixture."""
    rules = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(rules))
    for camera_id in {row["camera_id"] for row in MESSAGES}:
        rule = {"camera_id": camera_id, "enabled": True}
        version = hashlib.sha256(json.dumps(rule, sort_keys=True).encode())
        path = rules / "default" / str(camera_id) / f"{RULE}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": version.hexdigest()[:16], **rule}))


def records(name):
    frames = []
    for number, row in enumerate(MESSAGES, start=1):
        if row["scenario"] != name:
            continue
        camera = replace(
            load_camera_config(SAMPLES / "camera.json"), camera_id=row["camera_id"]
        )
        kind, record = normalise_frame(
            json.dumps(row["message"]), camera, f"frames.jsonl:{number}"
        )
        assert kind == "frame", (name, number, record)
        frames.append(record)
    assert frames, name
    assert len(frames) == MANIFEST["scenarios"][name]["frame_count"], name
    return frames


def assert_scenario(name):
    """Run the scenario; the event must match, then carry the vehicle's box."""
    frames = records(name)
    adapter = vehicle_exit_entry.create()
    settings = adapter.configuration(frames[0]["camera_id"], ConfigurationStore())
    assert isinstance(settings, dict), settings
    events = []
    for frame in frames:
        emitted = adapter.process(frame, copy.deepcopy(settings))
        assert isinstance(emitted, list), (name, emitted)
        events.extend(emitted)
    expected = EXPECTED[name]
    # The event itself is the detector's today, so it fails the test, not xfail.
    assert [
        {
            **{field: event.get(field) for field in EVENT_FIELDS},
            "vehicle_track_id": event["attributes"]["vehicle_track_id"],
        }
        for event in events
    ] == [
        {
            **{field: event[field] for field in EVENT_FIELDS},
            "vehicle_track_id": event["attributes"]["vehicle_track_id"],
        }
        for event in expected
    ], name
    actual = [event["attributes"].get("vehicle_bounding_box") for event in events]
    wanted = [event["attributes"]["vehicle_bounding_box"] for event in expected]
    if actual != wanted:
        raise VehicleBoxMismatch(
            f"{name}: expected vehicle_bounding_box {wanted!r}, got {actual!r}"
        )


def test_49_ct3_1_exit_stores_the_vehicle_box_at_the_first_person_observation():
    assert_scenario("exit-latest-box")


def test_49_ct3_2_entry_stores_the_latest_remembered_vehicle_box():
    assert_scenario("entry-remembered-box")


def test_49_ct3_3_late_entry_stores_the_vehicle_first_box():
    assert_scenario("late-entry-first-box")
