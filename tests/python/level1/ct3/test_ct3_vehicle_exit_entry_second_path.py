"""#867 / FR-288: a new vehicle drives off from an ended person's position.

Call the #832 adapter directly with normalised fictional metadata. Configuration
comes from the checked #861 defaults; individual cases override only named flat
settings. The last person observation anchors the event time/box, while the
first vehicle observation anchors proximity, wait eligibility and displacement.
Every negative case has a positive control so an empty detector cannot pass.
Only missing entry behavior is xfailed; fixture and adapter-shape errors fail.
The ordinary-entry regression (47-CT3-109) runs normally with #864, even
before the second entry path is implemented. Since #1110 (FR-363) the rule
runs only on cameras with a saved enabled file, so every camera of the
fixture gets one, written directly, and the overrides are no longer checked
by checked_rule (which checks only the saved enabled).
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
from company1.rules.config import ConfigurationStore, load_defaults

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-867"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-867/events.json"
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


class SecondEntryMismatch(AssertionError):
    """The confirmed process entry point or the #867 behavior is missing."""


pytestmark = pytest.mark.issue(867)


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
    assert len(frames) == MANIFEST["scenarios"][name]["frame_count"]
    assert frames, name
    return frames


def prepare(name):
    """Check the scenario and its control before encountering missing behavior."""
    control = MANIFEST["scenarios"][name].get("positive_control")
    if not EXPECTED[name]:
        assert control is not None, f"{name} needs a positive control"
    names = [name]
    if control is not None:
        assert EXPECTED[control], (name, control)
        names.append(control)
    prepared = []
    for value in names:
        case = MANIFEST["scenarios"][value]
        frames = records(value)
        adapter = vehicle_exit_entry.create()
        configuration = adapter.configuration(
            frames[0]["camera_id"], ConfigurationStore()
        )
        assert isinstance(configuration, dict), (value, configuration)
        settings = {**configuration, **copy.deepcopy(case["configuration_overrides"])}
        prepared.append((value, frames, adapter, settings))
    return prepared


def assert_scenario(name):
    for value, frames, adapter, configuration in prepare(name):
        process = getattr(adapter, "process", None)
        if not callable(process):
            raise SecondEntryMismatch("#867 requires create().process(frame, config)")
        events = []
        for index, frame in enumerate(frames):
            emitted = process(frame, configuration)
            assert isinstance(emitted, list), (value, index, emitted)
            assert all(isinstance(event, dict) for event in emitted), (value, emitted)
            if emitted and frame["frame_time"] < MANIFEST["scenarios"][value].get(
                "no_events_before", ""
            ):
                raise SecondEntryMismatch(
                    f"{value}: emitted before displacement/end evidence: {emitted!r}"
                )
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
        if projected != EXPECTED[value]:
            raise SecondEntryMismatch(
                f"{value}: expected {EXPECTED[value]!r}, got {projected!r}"
            )


def test_47_ct3_97_new_car_after_forty_seconds_uses_last_person_observation():
    assert_scenario("case-18-new-car-after-40-seconds")


def test_47_ct3_98_timeout_ended_person_can_match_a_new_moving_car():
    assert_scenario("timeout-ended-person")


@pytest.mark.parametrize("case", MANIFEST["groups"]["default_wait"])
def test_47_ct3_99_default_wait_includes_three_hundred_seconds(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_wait"])
def test_47_ct3_100_entry_wait_uses_configured_value_up_to_six_hundred(case):
    assert_scenario(case)


def test_47_ct3_101_wait_checks_vehicle_start_not_later_movement_confirmation():
    assert_scenario("movement-after-wait-expires")


def test_47_ct3_102_passing_car_cannot_match_at_a_later_observation():
    assert_scenario("case-20-passing-car")


@pytest.mark.parametrize(
    "case", ["next-to-expanded-corner", *MANIFEST["groups"]["outside_next_to"]]
)
def test_47_ct3_103_last_person_centre_must_be_in_expanded_first_vehicle_box(case):
    assert_scenario(case)


@pytest.mark.parametrize(
    "case", ["next-to-margin-raised-control", "next-to-margin-lowered-reject"]
)
def test_47_ct3_104_first_vehicle_next_to_area_uses_configured_margin(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["movement_default"])
def test_47_ct3_105_entry_needs_movement_beyond_default_limit(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["movement_configured"])
def test_47_ct3_106_configured_movement_limit_is_strict(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", ["movement-small-steps", "movement-jitter"])
def test_47_ct3_107_displacement_is_from_first_box_not_steps_or_total_path(case):
    assert_scenario(case)


def test_47_ct3_108_redetected_parked_car_without_movement_gives_no_entry():
    assert_scenario("case-22-redetected-parked-car")


def test_47_ct3_109_ordinary_entry_and_later_drive_off_give_only_one_entry():
    assert_scenario("case-21-first-entry-then-drive-off")


def test_47_ct3_110_two_new_moving_cars_and_repeated_end_give_one_entry():
    assert_scenario("two-new-cars-one-person")


def test_47_ct3_111_ended_person_and_new_vehicle_must_share_camera():
    assert_scenario("different-cameras-no-match")


@pytest.mark.parametrize("case", ["person-still-alive", "person-end-at-edge"])
def test_47_ct3_112_live_person_or_person_ending_at_edge_gives_no_entry(case):
    assert_scenario(case)


def test_47_ct3_113_entry_wait_is_loaded_and_validated_from_defaults(
    monkeypatch, tmp_path
):
    defaults = load_defaults(RULE)
    limits = json.loads(
        (
            ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
        ).read_text()
    )["limits"]["second_entry_wait"]
    path = tmp_path / f"{RULE}.json"
    defaults["second_entry_wait"]["default"] = limits["rejected"]
    path.write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))
    assert vehicle_exit_entry.create().configuration(1, ConfigurationStore()) is None

    configured = MANIFEST["scenarios"]["defaults-file-wait"]["configuration_overrides"]
    defaults["second_entry_wait"]["default"] = configured["second_entry_wait"]
    path.write_text(json.dumps(defaults))
    actual = vehicle_exit_entry.create().configuration(1, ConfigurationStore())
    assert actual["second_entry_wait"] == configured["second_entry_wait"]
    assert_scenario("defaults-file-wait")
