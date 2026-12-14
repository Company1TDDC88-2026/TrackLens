"""#862 component tests for FR-263, FR-264 and FR-265.

Replay the original fictional frame.v1 scenarios through create().process().
Assert track lifetimes, first/last observations and camera isolation using
independently authored observation indices in tracks.json. The inspection
of cameras is local to these component tests, matching #862's implementation.
The public event contract is covered by the preserved Level 2 #864 tests.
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
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-862"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-862/tracks.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)["values"]
TRACK_FIELDS = ("first_seen", "first_box", "last_seen", "box")

pytestmark = pytest.mark.issue(862)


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
    return frames


def observation(frames, index, camera_id, track_id):
    frame = frames[index]
    assert frame["camera_id"] == camera_id
    detection = next(
        item for item in frame["detections"] if item["object_track_id"] == track_id
    )
    return datetime.fromisoformat(frame["frame_time"]), detection["box"]


def assert_scenario(case):
    frames = records(case)
    configuration = {
        **copy.deepcopy(DEFAULTS),
        **copy.deepcopy(MANIFEST["scenarios"][case]["configuration_overrides"]),
        "version": "0" * 16,
    }
    original_frames = copy.deepcopy(frames)
    original_configuration = copy.deepcopy(configuration)
    rule = create()
    seen_cameras = set()
    for index, frame in enumerate(frames):
        rule.process(frame, configuration)
        seen_cameras.add(frame["camera_id"])
        assert set(rule.cameras) == seen_cameras, (case, index)
        for camera_id in seen_cameras:
            for role in ("vehicles", "persons"):
                expected = {}
                for track_id, track in EXPECTED[case][str(camera_id)][role].items():
                    assert len(track["last_observations"]) == len(frames)
                    last = track["last_observations"][index]
                    if last is None:
                        continue
                    first = track["first_observations"][index]
                    assert first <= last <= index
                    first_time, first_box = observation(
                        frames, first, camera_id, track_id
                    )
                    last_time, last_box = observation(frames, last, camera_id, track_id)
                    expected[track_id] = {
                        "first_seen": first_time,
                        "first_box": first_box,
                        "last_seen": last_time,
                        "box": last_box,
                    }
                actual = {
                    track_id: {field: track[field] for field in TRACK_FIELDS}
                    for track_id, track in rule.cameras[camera_id][role].items()
                }
                assert actual == expected, (case, index, camera_id, role)
    assert frames == original_frames
    assert configuration == original_configuration


@pytest.mark.parametrize("case", MANIFEST["groups"]["first_human"])
def test_47_ct3_141_person_starts_at_first_qualifying_human_detection(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["person_dropout"])
def test_47_ct3_142_missing_person_class_and_return_do_not_split_the_track(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["minimum_confidence"])
def test_47_ct3_143_person_and_vehicle_confidence_have_an_inclusive_minimum(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["vehicle_dropout"])
def test_47_ct3_144_each_vehicle_class_latches_through_classless_detections(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_confidence"])
def test_47_ct3_145_both_latches_use_the_configured_confidence_threshold(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_classes"])
def test_47_ct3_146_vehicle_latch_uses_the_configured_vehicle_classes(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["explicit_end"])
def test_47_ct3_147_track_ended_finishes_person_before_the_absence_timeout(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["gap_boundary"])
def test_47_ct3_148_person_timeout_requires_longer_than_the_gap_tolerance(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["configured_gap"])
def test_47_ct3_149_person_timeout_uses_the_configured_gap_tolerance(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["classless_last_seen"])
def test_47_ct3_150_classless_person_detections_refresh_the_last_observation(case):
    assert_scenario(case)


@pytest.mark.parametrize("case", MANIFEST["groups"]["camera_scope"])
def test_47_ct3_151_latches_and_person_ends_are_independent_per_camera(case):
    assert_scenario(case)
