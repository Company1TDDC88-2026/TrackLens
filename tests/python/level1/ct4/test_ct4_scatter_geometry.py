"""Shared Scatter candidate lifetime and path speed evidence.

The adapter names are proposals until CT4 settles the internal signatures.
All assertions exercise production callables and compare independent fixtures.
"""

from itertools import permutations

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    IMAGE,
    SETTINGS,
    TRACK_RESULTS,
    TRACKS,
    iso,
    moment,
    record,
    require,
    track_id,
)


def members(points):
    return {track_id(index): point for index, point in enumerate(points, 1)}


@pytest.mark.issue(1129)
def test_48_ct4_26_fixed_origin_and_membership():
    tracker_cls = require("CandidateTracker")
    observations = TRACKS["observations"]
    initial = members(observations["inside"])
    moved = members(observations["moved"])
    departed = moved | {track_id(1): observations["one_outside"]}
    joined = moved | {track_id(4): observations["joins"]}
    for order in permutations(initial):
        tracker = tracker_cls(SETTINGS | {"r_origin": 0.0625})
        assert (
            list(
                tracker.observe(
                    CAMERA, moment(-1), {key: initial[key] for key in order[:2]}
                )
            )
            == []
        )
        assert (
            list(
                tracker.observe(CAMERA, moment(0), {key: initial[key] for key in order})
            )
            == []
        )
        assert list(tracker.observe(CAMERA, moment(6), moved)) == []
        (first,) = tracker.observe(CAMERA, moment(7), departed)
        assert tuple(first["origin"]) == pytest.approx(TRACK_RESULTS["origin"])
        assert first["moment"] == iso(6)
        assert list(first["track_ids"]) == sorted(initial)
        assert list(tracker.observe(CAMERA, moment(8), initial)) == []
        assert list(tracker.observe(CAMERA, moment(12), moved)) == []
        (second,) = tracker.observe(CAMERA, moment(13), joined)
        assert tuple(second["origin"]) == pytest.approx(TRACK_RESULTS["origin"])
        assert list(second["track_ids"]) == sorted(initial)


@pytest.mark.issue(1129)
@pytest.mark.parametrize("duration,expected", [(1.999999, 0), (2, 1)])
def test_48_ct4_27_minimum_intact_duration(duration, expected):
    tracker = require("CandidateTracker")(SETTINGS)
    initial = members(TRACKS["observations"]["inside"])
    assert list(tracker.observe(CAMERA, moment(-duration), initial)) == []
    assert list(tracker.observe(CAMERA, moment(), initial)) == []
    closed = list(tracker.observe(CAMERA, moment(1), {}))
    assert len(closed) == expected
    if expected:
        assert closed[0]["moment"] == iso()


def check_speeds(name):
    speeds = require("path_speeds")
    sample = TRACKS["speed_cases"][name]
    actual = speeds(
        record(15, sample["path"])["payload"]["path"], moment(), sample["window"], IMAGE
    )
    assert (
        actual["before"],
        actual["after"],
        actual["after_duration"],
    ) == pytest.approx(TRACK_RESULTS["speeds"][name])


@pytest.mark.issue(1130)
@pytest.mark.parametrize("name", ["clip-both-edges-and-origin", "short-after"])
def test_48_ct4_29_clipped_speed_windows(name):
    check_speeds(name)


@pytest.mark.issue(1130)
@pytest.mark.parametrize(
    "name",
    [
        "five-seconds",
        "more-than-five-seconds",
        "long-gap-across-origin",
        "vertical-wide-image",
    ],
)
def test_48_ct4_30_gap_and_aspect_ratio(name):
    check_speeds(name)


@pytest.mark.issue(1130)
@pytest.mark.parametrize(
    "name",
    [
        "exact-window-edges",
        "internal-gap-with-movement",
        "ends-at-origin",
        "ends-before-origin",
        "single-point",
    ],
)
def test_48_ct4_75_speed_window_boundaries(name):
    check_speeds(name)
