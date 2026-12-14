"""#1178 / FR-288: a late-car entry needs a slow start and a real travel.

Call the #832 adapter directly with normalised fictional metadata, as the #867
tests do. Configuration comes from the checked defaults file; individual cases
override only named flat settings. A person track ends in the interior; 30 s
later a new car track starts next to it. During the car's first second
(frame time <= first seen + 1 s) its distance from its first box must stay
within second_entry_max_start_speed x 1 s. The entry fires only at a later
observation that is beyond stopped_movement_limit and at least
second_entry_min_travel from the first box. Each expected entry names the
frame at which it must be emitted. Every negative case has a positive control
so an empty detector cannot pass. Every camera of the fixture gets a saved
enabled file (#1110).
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
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-1178"
RESULTS = ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-1178"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads((RESULTS / "events.json").read_text())
NEXT_TO = json.loads((RESULTS / "next-to.json").read_text())
RULE = "vehicle_exit_entry"
EVENT_FIELDS = (
    "camera_id",
    "event_type",
    "event_time",
    "object_track_id",
    "bounding_box",
)


class LateEntryMismatch(AssertionError):
    """The #1178 late-car entry filters are missing."""


pytestmark = [
    pytest.mark.issue(1178),
]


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
    case = MANIFEST["scenarios"][name]
    frames = []
    for number, row in enumerate(MESSAGES, start=1):
        if row["scenario"] != name:
            continue
        camera = replace(
            load_camera_config(SAMPLES / case["camera"]), camera_id=row["camera_id"]
        )
        kind, record = normalise_frame(
            json.dumps(row["message"]), camera, f"frames.jsonl:{number}"
        )
        assert kind == "frame", (name, number, record)
        frames.append(record)
    assert frames, name
    assert len(frames) == case["frame_count"], name
    return frames


def configuration(adapter, camera_id=1):
    configuration = adapter.configuration(camera_id, ConfigurationStore())
    assert isinstance(configuration, dict), configuration
    return configuration


def assert_scenario(name):
    """Check the scenario and its positive control, then run both."""
    control = MANIFEST["scenarios"][name].get("positive_control")
    names = [name]
    if not EXPECTED[name]["events"]:
        assert control is not None, f"{name} needs a positive control"
    if control is not None:
        assert EXPECTED[control]["events"], (name, control)
        names.append(control)
    prepared = [(value, records(value)) for value in names]
    for value, frames in prepared:
        adapter = vehicle_exit_entry.create()
        settings = {
            **configuration(adapter, frames[0]["camera_id"]),
            **copy.deepcopy(MANIFEST["scenarios"][value]["configuration_overrides"]),
        }
        events, emitted_at = [], []
        for frame in frames:
            emitted = adapter.process(frame, copy.deepcopy(settings))
            assert isinstance(emitted, list), (value, emitted)
            if emitted:
                emitted_at.append(frame["frame_time"])
            events.extend(emitted)
        projected = [
            {
                **{field: event.get(field) for field in EVENT_FIELDS},
                "attributes": {
                    "vehicle_track_id": event.get("attributes", {}).get(
                        "vehicle_track_id"
                    )
                },
            }
            for event in events
        ]
        expected = EXPECTED[value]
        if projected != expected["events"]:
            raise LateEntryMismatch(
                f"{value}: expected {expected['events']!r}, got {projected!r}"
            )
        wanted = [expected["emitted_at"]] if expected["emitted_at"] else []
        if emitted_at != wanted:
            raise LateEntryMismatch(
                f"{value}: expected the entry at {wanted!r}, emitted at {emitted_at!r}"
            )


def test_48_ct3_55_passing_car_gives_no_late_entry():
    assert_scenario("passing-car")


def test_48_ct3_56_car_pulling_out_gives_one_late_entry():
    assert_scenario("car-pulls-out")


def test_48_ct3_57_short_blip_gives_no_late_entry():
    assert_scenario("blip")


@pytest.mark.parametrize("case", ["start-speed-equal", "start-speed-above-then-back"])
def test_48_ct3_58_start_speed_boundary(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", ["travel-equal", "travel-below"])
def test_48_ct3_59_travel_boundary(case):
    assert_scenario(case)


def test_48_ct3_60_no_entry_inside_the_first_second():
    assert_scenario("travel-reached-in-first-second")


@pytest.mark.parametrize("case", ["redetected-still", "redetected-moves"])
def test_48_ct3_61_movement_limit_still_applies(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", ["wide-vertical-start", "wide-vertical-travel"])
def test_48_ct3_62_vertical_moves_scale_by_aspect_ratio(case):
    assert_scenario(case)


def test_48_ct3_65_next_to_uses_the_default_margin_of_0_4():
    """The boundary case is the positive control of the case just outside."""
    adapter = vehicle_exit_entry.create()
    settings = configuration(adapter)
    vehicle_box = MANIFEST["next_to"]["vehicle_box"]
    actual = {
        case: adapter.next_to(person_box, vehicle_box, settings)
        for case, person_box in MANIFEST["next_to"]["person_boxes"].items()
    }

    if actual != NEXT_TO:
        raise LateEntryMismatch(
            f"expected {NEXT_TO} at margin {settings['next_to_margin']}, got {actual}"
        )
