"""#864 integration tests for proximity, stopped state and vehicle memory.

Preserve W-T 47-CT3-40–54 and their original public event assertions. These
scenarios combine FR-266/267/268 with #864's event generation. Independent
#863 component tests live in Level 1 and do not need an event to be emitted.
"""

import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-863"
CASES = json.loads((SAMPLES / "cases.json").read_text())
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-863/events.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)["values"]
MODULE = "company1.derivation.frame_detectors.vehicle_exit_entry"
EVENT_FIELDS = ("event_type", "object_track_id", "event_time", "bounding_box")


class VehicleProximityMismatch(AssertionError):
    """The public vehicle adapter is absent or its event behavior differs."""


pytestmark = pytest.mark.issue(864)


def records(name):
    """Validate every raw frame before looking up the unimplemented adapter."""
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


def new_detector():
    if importlib.util.find_spec(MODULE) is None:
        raise VehicleProximityMismatch(f"{MODULE} is missing")
    factory = getattr(importlib.import_module(MODULE), "create", None)
    if not callable(factory):
        raise VehicleProximityMismatch(f"{MODULE}.create() is missing")
    detector = factory()
    if not callable(getattr(detector, "process", None)):
        raise VehicleProximityMismatch(f"{MODULE}.create().process() is missing")
    return detector


def assert_case(name):
    """Every no-event probe includes a corresponding successful exit control."""
    case = CASES["cases"][name]
    names = [name]
    if control := case.get("control"):
        assert EXPECTED[control], f"{name} needs a positive control"
        names.append(control)
    # Preparing both streams first prevents a missing adapter from hiding a
    # broken control fixture. Fixture errors are not expected failures.
    prepared = [(value, records(value)) for value in names]
    for value, frames in prepared:
        settings = copy.deepcopy(DEFAULTS | CASES["cases"][value]["configuration"])
        settings["version"] = "0" * 16
        detector = new_detector()
        events = []
        for frame in frames:
            emitted = detector.process(frame, settings)
            if not isinstance(emitted, list):
                raise VehicleProximityMismatch(f"{value}: process must return a list")
            events.extend(emitted)
        actual = []
        for event in events:
            if not isinstance(event, dict) or not set(EVENT_FIELDS) <= event.keys():
                raise VehicleProximityMismatch(
                    f"{value}: missing event fields: {event}"
                )
            actual.append({field: event[field] for field in EVENT_FIELDS})
        if actual != EXPECTED[value]:
            raise VehicleProximityMismatch(
                f"{value}: expected {EXPECTED[value]}, got {actual}"
            )


@pytest.mark.parametrize("case", CASES["groups"]["rectangle_corners"])
def test_47_ct3_40_next_to_area_includes_expanded_rectangle_corners(case):
    assert_case(case)


@pytest.mark.parametrize("case", CASES["groups"]["rectangle_sides"])
def test_47_ct3_41_person_centre_outside_each_side_rejects_overlapping_box(case):
    assert_case(case)


@pytest.mark.parametrize("case", CASES["groups"]["vehicle_dimensions"])
def test_47_ct3_42_next_to_margin_scales_with_vehicle_width_and_height(case):
    assert_case(case)


@pytest.mark.parametrize("case", CASES["groups"]["margin_configuration"])
def test_47_ct3_43_next_to_margin_uses_the_configured_fraction(case):
    assert_case(case)


def test_47_ct3_44_person_appearing_next_to_observed_moving_car_gives_no_exit():
    assert_case("case-05-moving")


@pytest.mark.parametrize("case", CASES["groups"]["image_width_movement"])
def test_47_ct3_45_vertical_movement_is_measured_in_image_width_units(case):
    assert_case(case)


def test_47_ct3_46_default_stopped_limit_accepts_below_and_rejects_above():
    assert_case("movement-default-above")


@pytest.mark.parametrize("case", CASES["groups"]["movement_limit_configuration"])
def test_47_ct3_47_configured_movement_limit_is_strict_and_not_hard_coded(case):
    assert_case(case)


def test_47_ct3_48_stopped_state_checks_recent_window_beyond_latest_two_frames():
    assert_case("recent-motion")


def test_47_ct3_49_motion_older_than_the_two_second_window_no_longer_prevents_stop():
    assert_case("old-motion")


@pytest.mark.parametrize("case", CASES["groups"]["movement_window_configuration"])
def test_47_ct3_50_stopped_state_uses_the_configured_movement_window(case):
    assert_case(case)


@pytest.mark.parametrize("case", CASES["groups"]["moving_disappearance"])
def test_47_ct3_51_vehicle_moving_when_last_seen_is_not_remembered_as_stopped(case):
    assert_case(case)


def test_47_ct3_52_missing_stopped_vehicle_is_kept_at_latest_box():
    assert_case("old-box-rejected")


def test_47_ct3_53_stopped_vehicle_is_remembered_before_and_forgotten_after_sixty():
    assert_case("case-12-after-expiry")


@pytest.mark.parametrize("case", CASES["groups"]["memory_configuration"])
def test_47_ct3_54_memory_uses_configured_duration_since_latest_observation(case):
    assert_case(case)
