"""Tests for #94 CT3: FR-014 Compute track heading from first and last position.

track_heading takes a track_completed record
(docs/design/02-data-model-statistics.md, section 3). The angle convention
(degrees in [0, 360), 0 = right, 90 = up the image) and position = box centre
come from section 2 of that document. A track with a single point, or with
the same first and last position, has no heading (section 2), so
track_heading returns None. Non-person tracks and short tracks (FR-015) are
not tested here.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
RECORDS = ROOT / "tests/data/samples_data/ct3/records/heading.json"


def load(name):
    return json.loads(RECORDS.read_text())[name]


@pytest.mark.issue(94)
def test_41_13_heading_follows_mvp_angle_convention():
    from company1.statistics.direction import track_heading

    # image y points down, so a track moving up the image has a falling y
    assert track_heading(load("right")) == pytest.approx(0)
    assert track_heading(load("up")) == pytest.approx(90)
    assert track_heading(load("left")) == pytest.approx(180)
    assert track_heading(load("down")) == pytest.approx(270)
    assert track_heading(load("up-right")) == pytest.approx(45)


@pytest.mark.issue(94)
def test_41_14_only_first_and_last_position_count():
    from company1.statistics.direction import track_heading

    # the middle points go right, then down-left, then up-left; only the
    # first and last centres, (0.2, 0.8) to (0.6, 0.4), decide the heading
    assert track_heading(load("zigzag")) == pytest.approx(45)


@pytest.mark.issue(94)
def test_41_15_position_is_bounding_box_centre():
    from company1.statistics.direction import track_heading

    # the box grows, so its centre moves straight right while the top-left
    # corner moves up-right (about 37) and the bottom centre down-right
    # (about 331)
    assert track_heading(load("growing-box")) == pytest.approx(0)


@pytest.mark.issue(94)
def test_41_152_single_point_track_has_no_heading():
    from company1.statistics.direction import track_heading

    assert track_heading(load("single-point")) is None


@pytest.mark.issue(94)
def test_41_153_same_start_and_end_has_no_heading():
    from company1.statistics.direction import track_heading

    # the track moves right and back again, so the line from the first to
    # the last centre, (0.2, 0.5) to (0.2, 0.5), has no direction
    assert track_heading(load("same-start-and-end")) is None
