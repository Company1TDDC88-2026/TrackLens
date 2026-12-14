"""#864 integration of #862 / FR-263, FR-264, FR-265 with entry/exit events.

Cases 9, 10 and 11 use the confirmed #832 public adapter contract:
create().process(normalised_frame, flat_configuration) returns events.
Configuration comes from the #861 expected defaults, with named overrides
and a fixed version, so these pure tests do not require its defaults file.

Level 1 tests verify #862 track state directly. This integration oracle
therefore depends explicitly on #863's stopped/next-to predicates and #864's
exit/entry events. Vehicles have a stationary history longer than the stopped
window; boxes are clearly next to the vehicle or far from it and away from edges.
Exit tracks last over 1 s. Entry-only tracks start far away, then end near.
Only the event fields needed to observe these contracts are asserted.

The fixtures are fictional frame.v1 messages, normalised before adapter
lookup so the missing feature cannot hide malformed input. Expected output
is grouped by input frame to distinguish equality from a strict gap timeout.
Every all-empty negative scenario runs a qualifying positive control in the
same test invocation, so an adapter returning no events cannot pass it.
"""

import copy
import importlib
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-862"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-862/events.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)["values"]
MODULE = "company1.derivation.frame_detectors.vehicle_exit_entry"
EVENT_FIELDS = (
    "camera_id",
    "event_type",
    "event_time",
    "object_track_id",
    "bounding_box",
)


class VehicleTrackMismatch(AssertionError):
    """A confirmed adapter entry point or #864 event behavior is pending."""


pytestmark = pytest.mark.issue(864)


def records(case):
    cameras = {
        camera_id: load_camera_config(SAMPLES / f"camera_{camera_id}.json")
        for camera_id in (1, 2)
    }
    frames = []
    for number, message in enumerate(MESSAGES, start=1):
        if message["scenario"] != case:
            continue
        camera_id = message["camera_id"]
        kind, frame = normalise_frame(
            json.dumps(message["message"]),
            cameras[camera_id],
            f"{camera_id}/frames.jsonl:{number}",
        )
        assert kind == "frame", frame
        frames.append(frame)
    assert len(frames) == MANIFEST["scenarios"][case]["frame_count"]
    assert len(frames) == len(EXPECTED[case])
    return frames


def detector():
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise VehicleTrackMismatch(f"#864 requires {MODULE}.create()") from error
    create = getattr(module, "create", None)
    if not callable(create):
        raise VehicleTrackMismatch(f"#864 requires {MODULE}.create()")
    rule = create()
    if not callable(getattr(rule, "process", None)):
        raise VehicleTrackMismatch(f"#864 requires {MODULE}.create().process()")
    return rule


def assert_scenario(case):
    control = MANIFEST["scenarios"][case].get("positive_control")
    if control is not None:
        assert any(EXPECTED[control]), control
    cases = [case] if control is None else [case, control]
    runs = [(name, records(name)) for name in cases]
    for name, frames in runs:
        configuration = {
            **copy.deepcopy(DEFAULTS),
            **copy.deepcopy(MANIFEST["scenarios"][name]["configuration_overrides"]),
            "version": "0" * 16,
        }
        rule = detector()
        for index, (frame, expected) in enumerate(
            zip(frames, EXPECTED[name], strict=True)
        ):
            actual = rule.process(frame, configuration)
            assert isinstance(actual, list), (name, index, actual)
            assert all(isinstance(event, dict) for event in actual), (
                name,
                index,
                actual,
            )
            projected = [
                {field: event.get(field) for field in EVENT_FIELDS} for event in actual
            ]
            if projected != expected:
                raise VehicleTrackMismatch(
                    f"{name}, frame {index} at {frame['frame_time']}: "
                    f"expected {expected!r}, got {projected!r}"
                )


@pytest.mark.parametrize("case", MANIFEST["groups"]["first_human"])
def test_47_ct3_29_person_starts_at_first_qualifying_human_detection(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["person_dropout"])
def test_47_ct3_30_missing_person_class_and_return_do_not_split_the_track(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["minimum_confidence"])
def test_47_ct3_31_person_and_vehicle_confidence_have_an_inclusive_minimum(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["vehicle_dropout"])
def test_47_ct3_32_each_vehicle_class_latches_through_classless_detections(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_confidence"])
def test_47_ct3_33_both_latches_use_the_configured_confidence_threshold(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_classes"])
def test_47_ct3_34_vehicle_latch_uses_the_configured_vehicle_classes(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["explicit_end"])
def test_47_ct3_35_track_ended_finishes_person_before_the_absence_timeout(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["gap_boundary"])
def test_47_ct3_36_person_timeout_requires_longer_than_the_gap_tolerance(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_gap"])
def test_47_ct3_37_person_timeout_uses_the_configured_gap_tolerance(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["classless_last_seen"])
def test_47_ct3_38_classless_person_detections_refresh_the_last_observation(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["camera_scope"])
def test_47_ct3_39_latches_and_person_ends_are_independent_per_camera(case):
    assert_scenario(case)
