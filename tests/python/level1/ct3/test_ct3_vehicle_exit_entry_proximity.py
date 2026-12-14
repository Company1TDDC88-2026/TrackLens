"""#863 components: next-to geometry, stopped state and vehicle memory.

The minimal inspection contract is documented with the fictional fixtures.
Expected booleans and observation indices are authored in components.json;
no event result, #864 implementation or host clock is used as an oracle.
The original event assertions remain in Level 2, marked for #864.
"""

import copy
import json
from datetime import datetime
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.derivation.frame_detectors.vehicle_exit_entry import create
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-863"
CASES = json.loads((SAMPLES / "cases.json").read_text())
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-863/components.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)["values"]


class VehicleComponentMismatch(AssertionError):
    """An expected #863 component result is absent or incorrect."""


pytestmark = pytest.mark.issue(863)


def records(name):
    case = CASES["cases"][name]
    camera = load_camera_config(SAMPLES / case["camera"])
    frames = []
    path = SAMPLES / case["frames"]
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        kind, frame = normalise_frame(line, camera, f"{path.name}:{number}")
        assert kind == "frame", (name, number, frame)
        frames.append(frame)
    assert frames, name
    return frames


def observation(frames, index, role):
    detection = next(
        item for item in frames[index]["detections"] if item["class_type"] == role
    )
    return detection, datetime.fromisoformat(frames[index]["frame_time"])


def prepared_cases(name):
    names = [name]
    if control := CASES["cases"][name].get("control"):
        names.append(control)
    # Validate input and expectation references before any expected TDD failure.
    prepared = []
    for value in names:
        frames = records(value)
        expected = EXPECTED[value]
        assert type(expected["next_to"]) is bool, value
        person, _ = observation(frames, expected["person_observation"], "Human")
        vehicle, _ = observation(frames, expected["vehicle_observation"], "Car")
        checks = expected.get("checks", [])
        assert len({check["frame"] for check in checks}) == len(checks), value
        for check in checks:
            assert 0 <= check["frame"] < len(frames), value
            if check["observation"] is not None:
                assert type(check["stopped"]) is bool, value
                assert check["observation"] <= check["frame"], value
                observed, _ = observation(frames, check["observation"], "Car")
                assert observed["object_track_id"] == vehicle["object_track_id"]
        settings = copy.deepcopy(DEFAULTS | CASES["cases"][value]["configuration"])
        settings["version"] = "0" * 16
        prepared.append((value, frames, expected, person, vehicle, settings))
    return prepared


def check_next_to(rule, person_box, vehicle_box, settings, expected, context):
    next_to = getattr(rule, "next_to", None)
    if not callable(next_to):
        raise VehicleComponentMismatch("#863: next_to() is missing")
    original = copy.deepcopy((person_box, vehicle_box, settings))
    actual = next_to(person_box, vehicle_box, settings)
    if actual is not expected:
        raise VehicleComponentMismatch(
            f"{context}: expected next_to={expected}, got {actual!r}"
        )
    assert (person_box, vehicle_box, settings) == original, context


def assert_geometry(name):
    for value, _, expected, person, vehicle, settings in prepared_cases(name):
        check_next_to(
            create(),
            person["box"],
            vehicle["box"],
            settings,
            expected["next_to"],
            value,
        )


def assert_vehicle_state(name, *, geometry=False):
    for value, frames, expected, person, vehicle, settings in prepared_cases(name):
        rule = create()
        original = copy.deepcopy((frames, settings))
        checks = {check["frame"]: check for check in expected["checks"]}
        for index, frame in enumerate(frames):
            # Event output is deliberately ignored: #863 may return [] throughout.
            rule.process(frame, settings)
            if index not in checks:
                continue
            check = checks[index]
            track = rule.cameras[frame["camera_id"]]["vehicles"].get(
                vehicle["object_track_id"]
            )
            context = (value, index)
            if check["observation"] is None:
                if track is not None:
                    raise VehicleComponentMismatch(f"{context}: vehicle not forgotten")
                continue
            # A missing moving vehicle may be discarded; it must not become stopped.
            if track is None and check.get("optional"):
                continue
            if track is None:
                raise VehicleComponentMismatch(f"{context}: vehicle not remembered")
            last, last_time = observation(frames, check["observation"], "Car")
            if track.get("box") != last["box"] or track.get("last_seen") != last_time:
                raise VehicleComponentMismatch(f"{context}: wrong last observation")
            if track.get("stopped") is not check["stopped"]:
                raise VehicleComponentMismatch(
                    f"{context}: expected stopped={check['stopped']}, "
                    f"got {track.get('stopped')!r}"
                )
            if geometry and index == expected["person_observation"]:
                check_next_to(
                    rule,
                    person["box"],
                    track["box"],
                    settings,
                    expected["next_to"],
                    context,
                )
        assert (frames, settings) == original, value


@pytest.mark.parametrize("case", CASES["groups"]["rectangle_corners"])
def test_47_ct3_123_next_to_includes_expanded_rectangle_corners(case):
    assert_geometry(case)


@pytest.mark.parametrize("case", CASES["groups"]["rectangle_sides"])
def test_47_ct3_124_next_to_uses_person_centre_instead_of_box_overlap(case):
    assert_geometry(case)


@pytest.mark.parametrize("case", CASES["groups"]["vehicle_dimensions"])
def test_47_ct3_125_next_to_scales_margin_by_vehicle_width_and_height(case):
    assert_geometry(case)


@pytest.mark.parametrize("case", CASES["groups"]["margin_configuration"])
def test_47_ct3_126_next_to_uses_the_configured_margin(case):
    assert_geometry(case)


def test_47_ct3_127_observed_moving_vehicle_is_not_stopped():
    assert_vehicle_state("case-05-moving")


@pytest.mark.parametrize("case", CASES["groups"]["image_width_movement"])
def test_47_ct3_128_stopped_movement_uses_image_width_units(case):
    assert_vehicle_state(case)


def test_47_ct3_129_stopped_limit_accepts_below_and_rejects_above():
    assert_vehicle_state("movement-default-above")


@pytest.mark.parametrize("case", CASES["groups"]["movement_limit_configuration"])
def test_47_ct3_130_stopped_limit_is_configurable_and_strict(case):
    assert_vehicle_state(case)


def test_47_ct3_131_stopped_window_checks_more_than_the_latest_two_frames():
    assert_vehicle_state("recent-motion")


def test_47_ct3_132_motion_older_than_the_window_does_not_prevent_stop():
    assert_vehicle_state("old-motion")


@pytest.mark.parametrize("case", CASES["groups"]["movement_window_configuration"])
def test_47_ct3_133_stopped_window_uses_the_configured_duration(case):
    assert_vehicle_state(case)


@pytest.mark.parametrize("case", CASES["groups"]["moving_disappearance"])
def test_47_ct3_134_missing_vehicle_keeps_its_last_observed_stopped_state(case):
    assert_vehicle_state(case)


def test_47_ct3_135_remembered_vehicle_uses_its_latest_box_and_time():
    assert_vehicle_state("old-box-rejected", geometry=True)


def test_47_ct3_136_vehicle_is_retained_before_and_forgotten_after_memory():
    assert_vehicle_state("case-12-after-expiry")


@pytest.mark.parametrize("case", CASES["groups"]["memory_configuration"])
def test_47_ct3_137_memory_uses_configured_duration_since_latest_observation(case):
    assert_vehicle_state(case)
