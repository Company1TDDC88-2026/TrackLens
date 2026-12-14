"""#1164, FR-196/197/200: Camera obstruction's frame observation windows.
48-CT5-1 to 48-CT5-13 (test issue #1172).

Test contract, derived from #1164, FR-196 (#738), FR-197 (#739), FR-200
(#742), ADR 0021 decision 5 and its runtime contract 2, and ADR 0020
decision 4. The developer of #1164 may revise it:

company1.statistics.camera_obstruction.ObstructionWindows(window_seconds) is
CT5's pure window logic, without I/O. Each camera has its own windows.
- process(record) -> list of the windows this frame closes, each
  {camera_id, start, end, healthy, count}. record is a normalised frame
  record (data model 02, section 12.2). Windows are [k * W, (k + 1) * W) on
  frame_time, counted from 1970-01-01T00:00:00Z, so a frame exactly at a
  window's end belongs to the next one. A window closes with the camera's
  first frame at or after its end; windows without a frame are not
  returned. start and end are written as frame_time is. count is the
  number of distinct object_track_ids in the window's frames, whatever
  their class, 0 for healthy empty frames, and None when the window is
  unhealthy.
- A window is healthy when no two consecutive frames that cover it are
  more than 5 s apart, exactly 5 s being healthy. The last frame before the
  window and the first at or after its end count, so a stretch across a
  boundary makes both windows unhealthy. Coverage starts at the camera's
  first frame and again at the first frame after a gap the reader reports:
  a window that starts before it is incomplete, so unhealthy.
- rejected(camera_id): a frame the normaliser rejected. The open window is
  unhealthy, even with no stretch over 5 s (#1164; ADR 0021 runtime
  contract 2 counts it as no frame).
- gap(camera_id): a gap the frame reader reports (the adapter's
  reset(camera_id, "missing_buffer")). The open window is unhealthy and
  coverage starts again; no window is made up for the missing time.
- input_readiness(camera_id) -> None before the camera's first closed
  window, then "Data unavailable" if its latest closed window is unhealthy
  and "Available" if it is healthy.
- export_state() is JSON; restore_state(state) on a new instance continues
  with the same windows, as if it had never stopped.

The frames are fictional, in tests/data/samples_data/ct5/obstruction_windows.json,
and the windows in tests/data/expected_results/ct5/obstruction_windows.json.
Pending confirmation (K windows in a row) is #1165's. Missing production
code raises MissingObstructionWindows.
"""

import importlib
import importlib.util
import json

import pytest
from tests.python.ct5_support import (
    OBSTRUCTION,
    OBSTRUCTION_EXPECTED,
    obstruction_expected,
    obstruction_timeline,
    obstruction_window_seconds,
)

MODULE = "company1.statistics.camera_obstruction"
KEYS = ("camera_id", "start", "end", "healthy", "count")

pytestmark = [
    pytest.mark.issue(1164),
]


class MissingObstructionWindows(AssertionError):
    """The #1164 window logic of Camera obstruction is not implemented."""


def windows(name):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingObstructionWindows(f"#1164 requires {MODULE}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "ObstructionWindows"):
        raise MissingObstructionWindows(f"#1164 requires {MODULE}.ObstructionWindows")
    return module.ObstructionWindows(obstruction_window_seconds(name))


def deliver(detector, item):
    """Give one timeline item to the detector; the windows a frame closes."""
    if item[0] == "frame":
        return detector.process(item[3])
    getattr(detector, item[0])(item[2])
    return []


def closed(name, items=None, detector=None):
    """The windows the case's items close, each with the seconds of the
    frame that closed it."""
    detector = windows(name) if detector is None else detector
    result = []
    for item in obstruction_timeline(name) if items is None else items:
        for window in deliver(detector, item):
            result.append({key: window[key] for key in KEYS} | {"closed_by": item[1]})
    return result


def test_48_ct5_1_windows_align_to_epoch_multiples_of_w():
    # W = 7 s and the stream starts at origin, which is no multiple of 7 s:
    # the first window starts 6 s before the first frame, so it is incomplete.
    assert closed("alignment") == obstruction_expected("alignment")


def test_48_ct5_2_frame_at_boundary_closes_window_and_counts_in_next():
    assert closed("boundary") == obstruction_expected("boundary")


def test_48_ct5_3_track_counted_once_per_window_across_classes():
    # Track a is seen in five frames, once as a Car; b has no class.
    assert closed("distinct") == obstruction_expected("distinct")


def test_48_ct5_4_healthy_empty_frames_give_count_zero():
    assert closed("empty") == obstruction_expected("empty")


def test_48_ct5_5_gap_of_exactly_five_seconds_is_healthy():
    # Exactly 5 s inside a window (3 s to 8 s) and across a boundary
    # (17 s to 22 s).
    assert closed("five_seconds") == obstruction_expected("five_seconds")


def test_48_ct5_6_gap_over_five_seconds_invalidates_window():
    # 3 s to 8.001 s; the window's track gives no count.
    assert closed("over_five_seconds") == obstruction_expected("over_five_seconds")


def test_48_ct5_7_gap_across_window_boundary_invalidates_window():
    # 17 s to 22.5 s: no gap inside either window is over 5 s, but the
    # stretch to the frame after [10, 20) and from the frame before
    # [20, 30) is.
    assert closed("boundary_gap") == obstruction_expected("boundary_gap")


def test_48_ct5_8_reader_gap_invalidates_without_synthetic_windows():
    # With no stretch over 5 s, the reader's gap alone makes [10, 20)
    # unhealthy. After 46 s without frames, no window is made up for
    # [20, 60) and none counts zero.
    assert closed("reader_gap") == obstruction_expected("reader_gap")
    assert closed("reader_gap_long") == obstruction_expected("reader_gap_long")


def test_48_ct5_9_rejected_frame_invalidates_window():
    assert closed("rejected") == obstruction_expected("rejected")


def test_48_ct5_10_incomplete_coverage_invalidates_first_window():
    # The stream starts 3 s into [0, 10), whose track gives no count.
    assert closed("incomplete") == obstruction_expected("incomplete")


def test_48_ct5_11_invalid_window_exposes_data_unavailable():
    spec = OBSTRUCTION_EXPECTED["readiness"]
    name = spec["case"]
    expected = {seconds: value for seconds, value in spec["after"]}
    detector = windows(name)
    seen = {}
    for item in obstruction_timeline(name):
        deliver(detector, item)
        if item[0] == "frame" and item[1] in expected:
            seen[item[1]] = detector.input_readiness(item[2])
    assert seen == expected


def test_48_ct5_12_cameras_keep_independent_windows():
    # Both cameras see the same track id; only camera 1 has a reader gap.
    assert closed("two_cameras") == obstruction_expected("two_cameras")
    detector = windows("two_cameras")
    closed("two_cameras", detector=detector)
    readiness = {
        camera: detector.input_readiness(int(camera))
        for camera in OBSTRUCTION["cases"]["two_cameras"]["cameras"]
    }
    assert readiness == OBSTRUCTION_EXPECTED["two_cameras_readiness"]


def test_48_ct5_13_restore_continues_with_same_window_boundaries():
    name = "distinct"
    split = OBSTRUCTION["cases"][name]["restore_after"]
    items = obstruction_timeline(name)
    before = [item for item in items if item[1] < split]
    after = [item for item in items if item[1] >= split]

    first = windows(name)
    result = closed(name, before, first)
    state = json.loads(json.dumps(first.export_state()))
    second = windows(name)
    second.restore_state(state)
    result += closed(name, after, second)

    assert result == obstruction_expected(name)
