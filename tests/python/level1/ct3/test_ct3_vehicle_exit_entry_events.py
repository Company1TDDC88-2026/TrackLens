"""#864 / FR-261, FR-262, FR-271: core vehicle exit and entry events.

The #832 public adapter contract is create().process(normalised_frame,
flat_configuration). Settings are the expected #861 defaults with named
overrides and a synthetic version, independent of a real configuration store.
These pure event tests depend on #862's latches/endings and #863's stopped and
next-to predicates. The full #865 payload, #866 edge/duplicate rules and #867
second entry path are outside this scope.

Fictional frames are normalised before looking up the missing adapter. Every
negative scenario also prepares and runs its own positive control on a fresh
detector. Aggregate events allow any confirmation frame after the necessary
duration/end evidence; they do not mandate the earliest possible emission.
First/last person time and box, event count and nearest vehicle are observable.
Nearest tests also assert attributes.distance in square-image coordinates;
they distinguish centre Euclidean distance from box-edge/Manhattan alternatives.
"""

import copy
import importlib
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-864"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-864/events.json"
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


class VehicleEventMismatch(AssertionError):
    """The confirmed adapter entry point or #864 event behavior is pending."""


pytestmark = pytest.mark.issue(864)


def records(name):
    camera = load_camera_config(SAMPLES / "camera.json")
    frames = []
    for number, message in enumerate(MESSAGES, start=1):
        if message["scenario"] != name:
            continue
        kind, frame = normalise_frame(
            json.dumps(message["message"]), camera, f"frames.jsonl:{number}"
        )
        assert kind == "frame", (name, number, frame)
        frames.append(frame)
    assert len(frames) == MANIFEST["scenarios"][name]["frame_count"]
    assert frames, name
    return frames


def detector():
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise VehicleEventMismatch(f"#864 requires {MODULE}.create()") from error
    create = getattr(module, "create", None)
    if not callable(create):
        raise VehicleEventMismatch(f"#864 requires {MODULE}.create()")
    rule = create()
    if not callable(getattr(rule, "process", None)):
        raise VehicleEventMismatch(f"#864 requires {MODULE}.create().process()")
    return rule


def assert_events(name, events):
    projected = [
        {field: event.get(field) for field in EVENT_FIELDS} for event in events
    ]
    expected = [
        {field: event[field] for field in EVENT_FIELDS} for event in EXPECTED[name]
    ]
    if projected != expected:
        raise VehicleEventMismatch(f"{name}: expected {expected!r}, got {projected!r}")
    for actual, wanted in zip(events, EXPECTED[name], strict=True):
        if "attributes" not in wanted:
            continue
        attributes = actual.get("attributes", {})
        assert isinstance(attributes, dict), (name, attributes)
        vehicle = attributes.get("vehicle_track_id")
        distance = attributes.get("distance")
        expected_attributes = wanted["attributes"]
        if vehicle != expected_attributes["vehicle_track_id"] or distance != (
            pytest.approx(expected_attributes["distance"], rel=0, abs=1e-6)
        ):
            raise VehicleEventMismatch(
                f"{name}: expected nearest {expected_attributes!r}, "
                f"got vehicle={vehicle!r}, distance={distance!r}"
            )


def assert_scenario(name):
    control = MANIFEST["scenarios"][name].get("positive_control")
    if not EXPECTED[name]:
        assert control is not None, f"{name} needs a positive control"
    names = [name]
    if control is not None:
        assert EXPECTED[control], (name, control)
        names.append(control)
    # Validate both inputs before a missing feature can produce the xfail.
    prepared = [(value, records(value)) for value in names]
    for value, frames in prepared:
        case = MANIFEST["scenarios"][value]
        configuration = {
            **copy.deepcopy(DEFAULTS),
            **copy.deepcopy(case["configuration_overrides"]),
            "version": "0" * 16,
        }
        rule = detector()
        events = []
        for index, frame in enumerate(frames):
            emitted = rule.process(frame, configuration)
            assert isinstance(emitted, list), (value, index, emitted)
            assert all(isinstance(event, dict) for event in emitted), (
                value,
                index,
                emitted,
            )
            if emitted and frame["frame_time"] < case.get("no_events_before", ""):
                raise VehicleEventMismatch(
                    f"{value}: emitted before duration/end evidence at "
                    f"{frame['frame_time']}: {emitted!r}"
                )
            events.extend(emitted)
        assert_events(value, events)


def test_47_ct3_55_exit_uses_first_person_observation_time_and_box():
    assert_scenario("case-01-exit-first-observation")


def test_47_ct3_56_explicit_entry_uses_last_person_observation_time_and_box():
    assert_scenario("case-02-entry-explicit-end")


def test_47_ct3_57_timeout_entry_uses_last_person_observation_time_and_box():
    assert_scenario("entry-timeout-last-observation")


def test_47_ct3_58_moving_vehicle_without_person_produces_no_event():
    assert_scenario("case-03-moving-vehicle-without-person")


def test_47_ct3_59_person_walking_past_parked_car_produces_no_event():
    assert_scenario("case-04-person-walks-past-parked-car")


@pytest.mark.parametrize("case", MANIFEST["groups"]["default_minimum"])
def test_47_ct3_60_exit_minimum_length_includes_exactly_one_second(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_minimum"])
def test_47_ct3_61_exit_uses_configured_minimum_observed_length(case):
    assert_scenario(case)


def test_47_ct3_62_visit_after_person_track_start_is_not_an_exit():
    assert_scenario("exit-starts-far-then-visits-next-to")


@pytest.mark.parametrize("case", MANIFEST["groups"]["exit_stopped_snapshot"])
def test_47_ct3_63_exit_uses_vehicle_stopped_state_at_first_observation(case):
    assert_scenario(case)


def test_47_ct3_64_visit_before_person_track_end_is_not_an_entry():
    assert_scenario("entry-visits-next-to-then-ends-far")


@pytest.mark.parametrize("case", MANIFEST["groups"]["entry_stopped_snapshot"])
def test_47_ct3_65_entry_uses_vehicle_stopped_state_at_last_observation(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["nearest_exit"])
def test_47_ct3_66_exit_chooses_nearest_vehicle_at_first_observation(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["nearest_entry"])
def test_47_ct3_67_entry_chooses_nearest_vehicle_at_last_observation(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["nearest_qualified"])
def test_47_ct3_68_nearest_vehicle_must_be_stopped_and_next_to_person(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["distance_basis"])
def test_47_ct3_69_nearest_distance_is_euclidean_between_box_centres(case):
    assert_scenario(case)
