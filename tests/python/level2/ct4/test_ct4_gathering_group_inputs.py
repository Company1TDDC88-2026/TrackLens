"""#874: the real frame adapter supplies the shared pure grouping contract.

Use CT1's documented create/process/reset/export_state/restore_state methods.
The proposed module location is frame_detectors.gathering. Spy on the shared
form_groups and is_group_eligible entry points proposed by the level 1 tests;
the spies forward to production, so these tests require the real caller wiring.
All frame records are fictional, with normalized boxes matching the normaliser.
"""

import copy
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SAMPLE = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_group_frames.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/gathering_group_frames.json").read_text()
)
CORE = "company1.statistics.gathering"
ADAPTER = "company1.derivation.frame_detectors.gathering"


class MissingGatheringInput(AssertionError):
    """The shared Gathering input implementation is pending."""


def load(name):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        if error.name != name:
            raise
        raise MissingGatheringInput(f"#874 requires {name}") from error


@pytest.fixture
def grouping(monkeypatch, tmp_path):
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    core, module = load(CORE), load(ADAPTER)
    traces = {"positions": [], "first": [], "counts": []}
    for name, trace in [("form_groups", "positions"), ("is_group_eligible", "first")]:
        original = getattr(core, name, None)
        if not callable(original):
            raise MissingGatheringInput(f"#874 requires {CORE}.{name}")

        def spy(positions, *args, _function=original, _trace=trace, **kwargs):
            if _trace == "positions":
                traces["counts"].append(len(positions))
            traces[_trace].append(copy.deepcopy(dict(positions)))
            return _function(positions, *args, **kwargs)

        # Instrument aliases of the shared function without prescribing which
        # module holds the adapter's class or how it imports the function.
        for loaded_name, loaded in list(sys.modules.items()):
            if loaded_name.startswith("company1.") and loaded is not None:
                for attribute, value in list(vars(loaded).items()):
                    if value is original:
                        monkeypatch.setattr(loaded, attribute, spy)
    factory = getattr(module, "create", None)
    if not callable(factory):
        raise MissingGatheringInput(f"#874 requires {ADAPTER}.create")
    return factory(), module, traces


def process(detector, frame):
    before = copy.deepcopy(frame)
    detector.process(frame, copy.deepcopy(SAMPLE["settings"]))
    assert frame == before, "Gathering must not overwrite shared classifications"


def latest_positions(traces):
    return (
        {key: list(value) for key, value in traces["positions"][-1].items()}
        if traces["positions"]
        else {}
    )


pytestmark = [
    pytest.mark.issue(874),
]


@pytest.mark.parametrize("dropout", ["null", "missing"])
def test_47_ct4_18_frame_adapter_reuses_shared_geometry_and_retains_human_class(
    grouping,
    dropout,
):
    detector, _, traces = grouping
    for frame in copy.deepcopy(SAMPLE["frames"]):
        if dropout == "missing":
            for detection in frame["detections"]:
                if detection.get("class_type") is None:
                    detection.pop("class_type", None)
        process(detector, frame)
        assert latest_positions(traces) == (
            EXPECTED["expected_positions"]
            if frame == SAMPLE["frames"][0]
            else EXPECTED["expected_current"]
        )


def test_47_ct4_19_never_human_and_other_cameras_do_not_inherit_eligibility(grouping):
    detector, _, traces = grouping
    process(detector, copy.deepcopy(SAMPLE["frames"][0]))
    for sample in SAMPLE["frames"][2:]:
        traces["positions"].clear()
        frame = copy.deepcopy(sample)
        frame["camera_id"] += 1
        frame["record_id"] += "-other-camera"
        process(detector, frame)
        assert latest_positions(traces) == {}
        traces["positions"].clear()
        frame["camera_id"] -= 1
        frame["record_id"] += "-new-tracks"
        for detection in frame["detections"]:
            detection["object_track_id"] += "-new"
        process(detector, frame)
        # Only the held original tracks are present (FR-377, #1217).
        assert latest_positions(traces) == EXPECTED["expected_positions"]


def test_47_ct4_20_duplicate_frame_ids_are_counted_once(grouping):
    detector, _, traces = grouping
    frame = copy.deepcopy(SAMPLE["frames"][0])
    frame["detections"] += copy.deepcopy(frame["detections"])
    process(detector, frame)
    assert latest_positions(traces) == EXPECTED["expected_positions"]
    assert traces["counts"][-1] == len(EXPECTED["expected_positions"])


@pytest.mark.parametrize(
    "clear", ["ended", "missing_buffer", "config_version", "backwards_time"]
)
def test_47_ct4_21_ended_tracks_and_camera_resets_require_human_requalification(
    grouping, clear
):
    detector, _, traces = grouping
    process(detector, copy.deepcopy(SAMPLE["frames"][0]))
    if clear == "ended":
        ended = copy.deepcopy(SAMPLE["frames"][1])
        ended["detections"] = []
        ended["ended_track_ids"] = list(EXPECTED["expected_positions"])
        process(detector, ended)
    else:
        detector.reset(SAMPLE["frames"][0]["camera_id"], clear)
    traces["positions"].clear()
    process(detector, copy.deepcopy(SAMPLE["frames"][2]))
    assert latest_positions(traces) == {}
    process(
        detector,
        copy.deepcopy(
            SAMPLE["frames"][3] | {"detections": SAMPLE["frames"][1]["detections"]}
        ),
    )
    assert latest_positions(traces) == EXPECTED["expected_current"]
    assert traces["first"]
    assert {key: list(value) for key, value in traces["first"][-1].items()} == EXPECTED[
        "expected_current"
    ]


def test_47_ct4_22_restart_preserves_human_latch_and_first_observation_evidence(
    grouping,
):
    detector, module, traces = grouping
    for frame in copy.deepcopy(SAMPLE["frames"][:2]):
        process(detector, frame)
    restored = module.create()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    traces["positions"].clear()
    traces["first"].clear()
    reentry = copy.deepcopy(SAMPLE["frames"][2:])
    reentry[0]["detections"] = []
    for frame in reentry:
        process(restored, frame)
    assert latest_positions(traces) == EXPECTED["expected_current"]
    assert traces["first"], (
        "The restored caller must check FR-221 through the shared predicate"
    )
    assert {key: list(value) for key, value in traces["first"][-1].items()} == EXPECTED[
        "expected_positions"
    ]


def test_47_ct4_23_absent_human_tracks_are_held_at_their_last_position(
    grouping,
):
    detector, _, traces = grouping
    process(detector, copy.deepcopy(SAMPLE["frames"][0]))
    frame = copy.deepcopy(SAMPLE["frames"][1])
    frame["detections"] = []
    traces["positions"].clear()
    process(detector, frame)
    # FR-377 (#1217): held until the track ends or the camera resets.
    assert latest_positions(traces) == EXPECTED["expected_positions"]


def test_47_ct4_24_resetting_one_camera_preserves_the_other_camera_latch(grouping):
    detector, _, traces = grouping
    process(detector, copy.deepcopy(SAMPLE["frames"][0]))
    other = copy.deepcopy(SAMPLE["frames"][0])
    other["camera_id"] += 1
    other["record_id"] += "-other-camera"
    process(detector, other)
    detector.reset(other["camera_id"], "missing_buffer")
    traces["positions"].clear()
    process(detector, copy.deepcopy(SAMPLE["frames"][2]))
    assert latest_positions(traces) == EXPECTED["expected_current"]


def test_47_ct4_25_first_position_starts_at_first_valid_human_qualification(grouping):
    detector, _, traces = grouping
    unqualified = copy.deepcopy(SAMPLE["frames"][0])
    for detection in unqualified["detections"]:
        detection["class_type"] = None
    process(detector, unqualified)
    for frame in copy.deepcopy(SAMPLE["frames"][1:3]):
        process(detector, frame)
    assert traces["first"], "The caller must evaluate FR-221 after Human qualification"
    assert {key: list(value) for key, value in traces["first"][-1].items()} == EXPECTED[
        "expected_current"
    ]
