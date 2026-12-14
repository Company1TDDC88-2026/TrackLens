"""#549, FR-162 to FR-173, FR-176 and FR-180: the Man down state machine
(test issue #601).

Approved internal test contract: company1.derivation.man_down.ManDownDetector()
with .process(record, configuration), which returns the detections that frame
record completes, and .tracks(camera_id), the object_track_ids it holds state
for. A record is a frame record of data model 02, section 12.2. configuration
is the camera's active configuration: version, enabled, the four settings
under the field names of data model 01, section 5 (#547) and max_gap_seconds (G_max). A detection
has camera_id, object_track_id, event_time (the first lying frame_time),
bounding_box, ratio, config_version and schema_version. A configuration with a
new version clears that camera's state first (FR-180, "How a saved version
takes effect" in data model 01, section 5).

The settings are the issue's fixture values (R_upright 2, R_lying 0.5,
T_upright 2 s, T_lying 3 s, G_max 2 s), not production defaults. Boxes are
binary fractions, so ratios at a threshold are exact. Upright is
ratio >= R_upright and lying ratio <= R_lying (#517, #547); confirmation needs
at least T seconds of frame time (FR-164, FR-165), and a gap must exceed G_max
to break continuity (FR-169).

The sequences and their expected detections are in tests/data. The explicit
missing-callable assertion is TDD red, not behaviour verification.
"""

import gc
import json
import time
import tracemalloc
from datetime import datetime, timedelta

import pytest
from tests.python.ct4_support import (
    ROOT,
    SAMPLES,
    configuration,
    contract,
    expected,
    records,
    run,
    summary,
)

pytestmark = pytest.mark.issue(549)


def check(sequence):
    found, tracks = run(sequence)
    assert summary(found) == expected(sequence)
    for wanted, actual in tracks:
        assert actual == wanted
    return found


@pytest.mark.parametrize(
    "sequence",
    [
        "upright_box_upright",
        "upright_box_above_upright",
        "upright_box_below_upright",
        "upright_box_between",
        "upright_box_on_wide_image",
        "lying_box_lying",
        "lying_box_below_lying",
        "lying_box_above_lying",
        "lying_box_between",
    ],
)
def test_46_251_posture_thresholds_are_inclusive(sequence):
    check(sequence)


@pytest.mark.parametrize("sequence", ["confirm_basic", "upright_one_second"])
def test_46_252_upright_then_lying_fires_at_lying_confirmation(sequence):
    check(sequence)


@pytest.mark.parametrize("sequence", ["lying_only", "short_upright"])
def test_46_253_no_event_without_confirmed_upright(sequence):
    check(sequence)


@pytest.mark.parametrize(
    "sequence",
    [
        "discard_upright_between",
        "discard_upright_opposite",
        "discard_upright_restarts",
        "discard_lying_between",
        "discard_lying_opposite",
    ],
)
def test_46_254_failing_observation_discards_pending_interval(sequence):
    check(sequence)


@pytest.mark.parametrize(
    "sequence", ["frame_time_sparse", "frame_time_irregular", "frame_time_dense"]
)
def test_46_255_durations_use_frame_time(sequence, monkeypatch):
    first = check(sequence)

    # the same frames again, with a processing clock that jumps 997 s per read
    clock = iter(range(0, 10**9, 997))
    for name in ("time", "monotonic", "perf_counter"):
        monkeypatch.setattr(time, name, lambda: float(next(clock)))
    replayed, _ = run(sequence)
    assert replayed == first


@pytest.mark.parametrize(
    "sequence",
    [
        "independent_tracks",
        "independent_tracks_both_fire",
        "independent_cameras",
        "independent_cameras_both_fire",
    ],
)
def test_46_256_state_is_per_camera_and_track(sequence):
    check(sequence)


@pytest.mark.parametrize(
    "sequence",
    [
        "gap_equal_keeps_continuity",
        "gap_greater_resets_then_rearms",
        "gap_clears_pending_lying",
        "gap_clears_pending_upright",
    ],
)
def test_46_257_gap_above_g_max_resets_continuity(sequence):
    check(sequence)


@pytest.mark.parametrize(
    "sequence",
    [
        "invalid_box_does_not_refresh",
        "valid_box_refreshes",
    ],
)
def test_46_258_excluded_boxes_do_not_refresh_continuity(sequence):
    check(sequence)


@pytest.mark.issue(659)
@pytest.mark.parametrize(
    "sequence",
    ["two_people_lose_one_class", "qualified_class_change_at_gap_boundary"],
)
def test_46_451_qualified_tracks_keep_posture_evidence(sequence):
    check(sequence)


@pytest.mark.issue(659)
@pytest.mark.parametrize(
    "sequence",
    [
        "qualification_is_not_shared_or_retroactive",
        "invalid_geometry_cannot_qualify_or_refresh",
    ],
)
def test_46_452_qualification_requires_own_valid_human_observation(sequence):
    check(sequence)


@pytest.mark.issue(659)
@pytest.mark.parametrize(
    "boundary",
    ["track_ended", "stale_gap", "disabled", "version_change", "time_rollback"],
)
def test_46_453_reused_track_must_qualify_after_a_reset(boundary):
    check(f"qualification_cleared_by_{boundary}")


@pytest.mark.parametrize(
    "sequence",
    [
        "step_back_clears_camera",
        "repeated_record_is_ignored",
        "replayed_files_are_ignored",
    ],
)
def test_46_259_step_back_breaks_continuity_and_repeats_are_ignored(sequence):
    check(sequence)
    if sequence == "replayed_files_are_ignored":
        check_duplicate_history_memory()


def check_duplicate_history_memory():
    simulation = json.loads(
        (ROOT / "tests/data/simulations_data/ct4/duplicate-stream.json").read_text()
    )
    detector = contract("ManDownDetector", 549)()
    settings = configuration("a")
    template = records(simulation["sequence"])[0]
    template["detections"] = []
    origin = datetime.fromisoformat(template["frame_time"])

    def feed(start, stop):
        for index in range(start, stop):
            file_index, line = divmod(index, simulation["lines_per_file"])
            moment = origin + timedelta(
                seconds=file_index * simulation["file_interval_seconds"]
            )
            frame = template.copy()
            frame["record_id"] = f"{index:016x}"
            frame["raw_ref"] = (
                f"{frame['camera_id']}/{moment:%Y%m%dT%H%M%S.%fZ}.jsonl:{line + 1}"
            )
            assert detector.process(frame, settings) == []

    tracemalloc.start()
    try:
        warmup = simulation["warmup_frames"]
        feed(0, warmup)
        gc.collect()
        before = tracemalloc.get_traced_memory()[0]
        feed(warmup, warmup + simulation["additional_frames"])
        gc.collect()
        growth = tracemalloc.get_traced_memory()[0] - before
    finally:
        tracemalloc.stop()
    assert growth < simulation["memory_growth_limit_bytes"]


@pytest.mark.parametrize(
    "sequence",
    [
        "track_ended_removes_state",
        "many_ended_tracks_are_removed",
        "many_stale_tracks_are_removed",
        "stale_track_returns_reset",
    ],
)
def test_46_260_ended_and_stale_tracks_are_removed(sequence):
    check(sequence)


@pytest.mark.parametrize(
    "sequence", ["suppressed_then_rearmed", "short_upright_does_not_rearm"]
)
def test_46_261_repeats_suppressed_until_upright_again(sequence):
    check(sequence)


def test_46_262_disabled_camera_gives_no_events():
    check("disabled_camera")


@pytest.mark.parametrize(
    "sequence",
    [
        "version_during_pending_lying",
        "version_after_confirmed_upright",
        "version_after_event",
        "version_leaves_other_cameras",
        "same_version_again_keeps_state",
    ],
)
def test_46_263_new_version_clears_the_cameras_state(sequence):
    check(sequence)


def test_46_213_detection_carries_camera_track_time_box_and_version():
    detector = contract("ManDownDetector", 549)()
    frames = records("detection_fields")
    found, _ = run("detection_fields", detector)
    assert summary(found) == expected("detection_fields")
    (_, result) = found[0]
    first_lying = frames[3]
    assert result["camera_id"] == 1
    assert result["object_track_id"] == SAMPLES["tracks"]["a"]
    assert result["event_time"] == first_lying["frame_time"]
    assert result["bounding_box"] == SAMPLES["boxes"]["lying_first"]
    assert result["ratio"] == pytest.approx(0.5)
    assert result["config_version"] == SAMPLES["configurations"]["a"]["version"]
    assert result["schema_version"] == first_lying["schema_version"]
