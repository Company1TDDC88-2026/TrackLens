"""Boundary cases for the outcomes proposed in the review of !709."""

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    SETTINGS,
    TRACKS,
    MissingScatter,
    candidate,
    detection,
    fixture,
    iso,
    moment,
    require,
    scoring_settings,
    track_id,
)

from company1.store.event_id import event_id

DECISIONS = fixture("decisions", expected=True)
PENDING = pytest.mark.xfail(
    reason="Scatter detector boundary pending", raises=MissingScatter
)


@pytest.mark.issue(1129)
def test_48_ct4_67_origin_time_on_new_member():
    tracker = require("CandidateTracker")(SETTINGS)
    points = {
        track_id(i): value
        for i, value in enumerate(TRACKS["observations"]["inside"], 1)
    }
    new_points = points | {track_id(4): TRACKS["observations"]["joins"]}
    assert list(tracker.observe(CAMERA, moment(-4), points)) == []
    assert list(tracker.observe(CAMERA, moment(0), points)) == []
    (closed,) = tracker.observe(CAMERA, moment(1), new_points)
    assert closed["moment"] == iso(DECISIONS["1129_join_origin_offset"])
    assert set(closed["track_ids"]) == points.keys()


@pytest.mark.issue(1133)
@pytest.mark.parametrize("axis", ["radius", "time"])
def test_48_ct4_68_repeat_at_exact_limit(axis):
    earlier = candidate()
    current = candidate(seconds=2 if axis == "time" else 1)
    if axis == "radius":
        current["origin"][0] += 0.125
    duplicate = require("is_repeat")
    assert (
        duplicate(current, [earlier], scoring_settings(r_origin=0.125, t_window=2))
        is DECISIONS[f"1133_exact_{axis}_suppresses"]
    )


@pytest.mark.issue(1134)
def test_48_ct4_69_representative_with_smaller_nonaccelerating_member():
    subject = detection(include_smaller=True)
    event = require("scatter_event")(subject)
    representative = track_id(DECISIONS["1134_representative_member"])
    assert event["object_track_id"] == representative
    assert event["attributes"]["track_ids"] == sorted(subject["accelerating_track_ids"])
    assert event["event_id"] == event_id(
        camera_id=subject["camera_id"],
        object_track_id=representative,
        event_type="sudden_scatter",
        detector="statistical",
        event_time=subject["moment"],
        schema_version=subject["schema_version"],
        config_version=subject["config_version"],
        baseline_id=subject["baseline_id"],
    )
