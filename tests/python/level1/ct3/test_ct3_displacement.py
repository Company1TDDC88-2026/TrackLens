"""Tests for #95 CT3: FR-015 Skip tracks with too little displacement.

Written before development; these tests now guard is_scored. Imports of
company1 stay inside the tests, so a missing module fails the test instead of
the whole test run.

is_scored takes a track_completed record (docs/design/02-data-model-statistics.md,
section 3) and the detector config from detector_settings (#93, #525). Net
displacement is the straight-line distance between the box centres of the first
and last path points, in normalised image units; a track that moves exactly
d_min is scored. Logging of skipped tracks and non-person tracks are not tested
here.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
CONFIG = CT3 / "config/displacement.json"


def load(name):
    return json.loads((CT3 / "records/displacement.json").read_text())[name]


@pytest.mark.issue(95)
def test_41_16_track_below_d_min_is_not_scored():
    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import is_scored

    config = detector_settings(CONFIG)

    # centres (0.4, 0.5) to (0.45, 0.5): 0.05, below d_min 0.25
    assert is_scored(load("still"), config) is False


@pytest.mark.issue(95)
def test_41_17_track_at_or_above_d_min_is_scored():
    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import is_scored

    config = detector_settings(CONFIG)

    # centres (0.25, 0.5) to (0.5, 0.5): exactly d_min, which is not below it
    assert is_scored(load("at-d-min"), config) is True
    # centres (0.2, 0.5) to (0.8, 0.5): 0.6
    assert is_scored(load("across"), config) is True


@pytest.mark.issue(95)
def test_41_18_net_displacement_is_first_to_last_not_path_length():
    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import is_scored

    config = detector_settings(CONFIG)

    # centres go from x 0.2 out to 0.8 and back to 0.3: the path is 1.1 long,
    # but only 0.1 from first to last
    assert is_scored(load("out-and-back"), config) is False


@pytest.mark.issue(95)
def test_41_19_single_point_track_is_not_scored():
    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import is_scored

    config = detector_settings(CONFIG)

    # one path point and duration 0, as the camera sometimes sends
    assert is_scored(load("single-point"), config) is False
