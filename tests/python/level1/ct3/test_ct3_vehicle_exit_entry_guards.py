"""#866 and #867 / FR-269, FR-270, FR-281: edge, history and camera guards.

Cases 7, 14 and 15 call the public #832 adapter directly on normalised
fictional frames. Event oracles depend on #862/#863/#864 ordinary tracking
and #867's second entry path. Dispatcher replay/delivery belongs to #868.

History is observed only through events, never private state. Checkpoints
make a JSON round trip into a new create() instance. Runtime reset causes
are passed to reset(camera_id, cause), as agreed in #865 D5. Every negative
edge/camera stream has a fresh positive control. History tests first emit,
then suppress a repeated person, then accept an unseen person and camera.
Ordinary exit/entry guards belong to #866. Cases requiring the second entry
path belong to #867 and retain a scoped xfail until it is implemented.
"""

import copy
import importlib
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-866"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-866/events.json"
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


class VehicleGuardMismatch(AssertionError):
    """A public vehicle adapter entry point or specified behavior is pending."""


SECOND_PATH_CASES = {
    *MANIFEST["groups"]["edge_second"],
    "margin-second-lowered",
    "margin-second-raised-reject",
    "margin-second-raised-accept",
    "margin-second-zero",
    "entry-then-second-path",
    "second-path-twice",
    "second-then-ordinary",
    "split-camera-second",
}


def guard_cases(group):
    """Assign each case to the issue whose implementation it verifies."""
    return [
        pytest.param(
            case,
            marks=pytest.mark.issue(867)
            if case in SECOND_PATH_CASES
            else pytest.mark.issue(866),
        )
        for case in MANIFEST["groups"][group]
    ]


def records(case):
    cameras = {
        camera_id: load_camera_config(SAMPLES / f"camera_{camera_id}.json")
        for camera_id in (1, 2)
    }
    phases = {phase: [] for phase in MANIFEST["scenarios"][case]["phases"]}
    for number, row in enumerate(MESSAGES, start=1):
        if row["scenario"] != case:
            continue
        kind, frame = normalise_frame(
            json.dumps(row["message"]),
            cameras[row["camera_id"]],
            f"vehicle-exit-entry-866/frames.jsonl:{number}",
        )
        assert kind == "frame", (case, number, frame)
        phases[row["phase"]].append(frame)
    for phase, frames in phases.items():
        assert frames, (case, phase)
        assert len(frames) == MANIFEST["scenarios"][case]["phases"][phase]
    assert phases.keys() == EXPECTED[case].keys()
    return phases


def new_detector(*methods):
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise VehicleGuardMismatch(f"#866 requires {MODULE}.create()") from error
    create = getattr(module, "create", None)
    if not callable(create):
        raise VehicleGuardMismatch(f"#866 requires {MODULE}.create()")
    detector = create()
    for method in ("process", *methods):
        if not callable(getattr(detector, method, None)):
            raise VehicleGuardMismatch(f"#866 requires create().{method}()")
    return detector


def assert_events(case, phase, actual):
    assert isinstance(actual, list), (case, phase, actual)
    assert all(isinstance(event, dict) for event in actual), (case, phase, actual)
    projected = [
        {field: event.get(field) for field in EVENT_FIELDS} for event in actual
    ]
    if projected != EXPECTED[case][phase]:
        raise VehicleGuardMismatch(
            f"{case}/{phase}: expected {EXPECTED[case][phase]!r}, got {projected!r}"
        )


def assert_case(case):
    names = [case]
    if control := MANIFEST["scenarios"][case].get("positive_control"):
        assert any(EXPECTED[control].values()), (case, control)
        names.append(control)
    # Validate the entire stream and its positive control before adapter lookup.
    prepared = [(name, records(name)) for name in names]
    for name, phases in prepared:
        steps = MANIFEST["scenarios"][name]["steps"]
        methods = []
        if any("restart" in step for step in steps):
            methods.extend(("export_state", "restore_state"))
        if any("reset" in step for step in steps):
            methods.append("reset")
        detector = new_detector(*methods)
        configuration = copy.deepcopy(
            DEFAULTS | MANIFEST["scenarios"][name]["configuration_overrides"]
        ) | {"version": "0" * 16}
        for step in steps:
            if "restart" in step:
                state = json.loads(json.dumps(detector.export_state()))
                detector = new_detector(*methods)
                detector.restore_state(state)
            elif "reset" in step:
                detector.reset(step["camera_id"], step["reset"])
            else:
                settings = copy.deepcopy(configuration)
                if step.get("changed_configuration"):
                    settings |= {"version": "1" * 16, "edge_margin": 0.04}
                phase = step["phase"]
                events = []
                for frame in phases[phase]:
                    emitted = detector.process(frame, copy.deepcopy(settings))
                    assert isinstance(emitted, list), (name, phase, emitted)
                    events.extend(emitted)
                assert_events(name, phase, events)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["edge_exit"])
def test_47_ct3_81_exit_is_suppressed_at_each_image_edge(case):
    assert_case(case)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["edge_entry"])
def test_47_ct3_82_entry_is_suppressed_at_each_image_edge(case):
    assert_case(case)


@pytest.mark.parametrize("case", guard_cases("edge_second"))
def test_47_ct3_83_second_entry_path_is_suppressed_at_each_image_edge(case):
    assert_case(case)


@pytest.mark.parametrize("case", guard_cases("configured_margin"))
def test_47_ct3_84_edge_margin_uses_configured_fraction_and_person_box_centre(case):
    assert_case(case)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["exit_anchor"])
def test_47_ct3_85_exit_checks_the_first_person_centre(case):
    assert_case(case)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["entry_anchor"])
def test_47_ct3_86_entry_checks_the_last_person_centre(case):
    assert_case(case)


@pytest.mark.issue(866)
def test_47_ct3_87_repeated_qualifying_frames_emit_at_most_one_exit():
    assert_case("exit-repeated-qualifications")


@pytest.mark.parametrize("case", guard_cases("once_entry"))
def test_47_ct3_88_repeated_end_signals_and_both_paths_emit_at_most_one_entry(case):
    assert_case(case)


@pytest.mark.issue(866)
def test_47_ct3_89_exit_and_entry_for_one_person_are_each_emitted_once():
    assert_case("exit-then-entry")


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["people"])
def test_47_ct3_90_another_person_has_independent_event_history(case):
    assert_case(case)


@pytest.mark.parametrize("case", guard_cases("camera_match"))
def test_47_ct3_91_person_never_matches_a_vehicle_on_another_camera(case):
    assert_case(case)


@pytest.mark.issue(866)
def test_47_ct3_92_same_person_and_vehicle_ids_emit_independently_per_camera():
    assert_case("same-ids-two-cameras")


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["reset_history"])
def test_47_ct3_93_reset_keeps_both_histories_without_disabling_new_events(case):
    assert_case(case)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["restart_history"])
def test_47_ct3_94_json_checkpoint_restores_both_histories_and_camera_scope(case):
    assert_case(case)


@pytest.mark.issue(866)
@pytest.mark.parametrize("case", MANIFEST["groups"]["restored_reset"])
def test_47_ct3_95_reset_after_restore_keeps_both_emitted_histories(case):
    assert_case(case)


@pytest.mark.issue(866)
def test_47_ct3_96_restored_exit_history_still_allows_the_first_entry():
    assert_case("restored-exit-allows-entry")
