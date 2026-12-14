"""Tests for the functions behind #675 CT1-FR097-01 (47-CT1-1 to 47-CT1-5),
GET /cameras/{camera_id}/baselines/{feature}/distribution, which level2/api/
test_baseline_distribution.py tests through the API.

#675 is implemented; none of these tests is marked xfail.
company1.statistics.dwell has
  dwell_pool(baseline, hour, settings) -> (hours, sorted stays, fallback), and
  dwell_cutoff(sorted stays, dwell_percentile) -> (cutoff_s, inclusive),
and company1.statistics.direction has
  flagged_bin(baseline, index, alpha) -> bool.
score_dwell and detect_wrong_way use the same pool, rank and flag, so each
test checks the function against the detector itself. The baselines are
tests/data/samples_data/ct1/baseline-distribution/cases.json, in UTC. Imports
of company1 stay inside the tests, so a missing function fails the test
instead of the whole test run.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct1/baseline-distribution/cases.json").read_text()
)
SAVED = (
    json.loads(
        (ROOT / "tests/data/samples_data/ct3/config/statistics/1.json").read_text()
    )
    | CASES["settings"]
)
DAY = "2026-11-04"


def settings(**values):
    from company1.statistics.settings import statistics_settings

    return statistics_settings(SAVED | values)


def dwell_baseline(durations):
    from company1.statistics.dwell import DwellBaseline

    hourly = [sorted(durations.get(str(hour), [])) for hour in range(24)]
    return DwellBaseline(
        id="fictional-dwell",
        camera_id=1,
        dataset_id="fictional",
        schema_version=1,
        timezone="UTC",
        n=sum(map(len, hourly)),
        counts=list(map(len, hourly)),
        durations=hourly,
        period_start=None,
        period_end=None,
        built_at=None,
    )


def track(start, end, first, last, number=0):
    """A camera 1 Human track from first to last, boxes of 0.1 image units."""

    def box(x, y):
        return {"left": x, "top": y, "right": x + 0.1, "bottom": y + 0.1}

    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": f"fictional-{number}",
        "camera_id": 1,
        "payload": {
            "track_id": f"00000000-0000-4000-8000-{number:012d}",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "class_type": "Human",
            "path": [
                {"t": start.isoformat(), "box": box(*first)},
                {"t": end.isoformat(), "box": box(*last)},
            ],
        },
    }


def stay(hour, seconds):
    start = datetime.fromisoformat(f"{DAY}T{hour:02d}:10:00+00:00")
    return track(start, start + timedelta(seconds=seconds), (0.4, 0.4), (0.4, 0.4))


def flagged_stay(durations, hour, seconds, dwell_percentile):
    from company1.statistics.dwell import score_dwell

    record = stay(hour, seconds)
    config = settings(dwell_percentile=dwell_percentile)
    return score_dwell(record, dwell_baseline(durations), config) is not None


def cutoff(durations, hour, dwell_percentile):
    from company1.statistics.dwell import dwell_cutoff, dwell_pool

    config = settings(dwell_percentile=dwell_percentile)
    _, values, _ = dwell_pool(dwell_baseline(durations), hour, config)
    return dwell_cutoff(values, dwell_percentile)


@pytest.mark.issue(675)
def test_47_ct1_1_cutoff_without_a_tie_matches_score_dwell():
    durations = CASES["dwell_durations"]
    assert cutoff(durations, 10, 0.8) == (50, True)
    assert flagged_stay(durations, 10, 50, 0.8)
    assert flagged_stay(durations, 10, 50.5, 0.8)
    assert not flagged_stay(durations, 10, 47.5, 0.8)  # between 45 and 50


@pytest.mark.issue(675)
def test_47_ct1_2_cutoff_on_a_tie_is_not_inclusive():
    durations = CASES["dwell_durations"]
    assert cutoff(durations, 10, 0.55) == (35, False)
    assert not flagged_stay(durations, 10, 35, 0.55)
    assert flagged_stay(durations, 10, 35.5, 0.55)
    assert not flagged_stay(durations, 10, 30, 0.55)


@pytest.mark.issue(675)
def test_47_ct1_3_pool_falls_back_to_the_whole_day_like_score_dwell():
    from company1.statistics.dwell import dwell_pool, score_dwell

    baseline = dwell_baseline(CASES["dwell_durations"])
    for hour, fallback in ((3, True), (10, False)):
        hours, values, applied = dwell_pool(baseline, hour, settings())
        assert applied is fallback
        anomaly = score_dwell(stay(hour, 10_000), baseline, settings())["anomaly"]
        assert hours == anomaly["hours_pooled"]
        assert applied is anomaly["fallback_applied"]
        assert len(values) == anomaly["baseline_sample_count"]
    assert dwell_pool(baseline, 3, settings())[0] == list(range(24))


@pytest.mark.issue(675)
def test_47_ct1_4_equal_stays_and_an_empty_pool():
    from company1.statistics.dwell import dwell_cutoff

    durations = CASES["equal_durations"]
    assert cutoff(durations, 5, 0.8) == (30, False)
    assert not flagged_stay(durations, 5, 30, 0.8)
    assert flagged_stay(durations, 5, 30.5, 0.8)
    assert dwell_cutoff([], 0.8) == (None, None)


@pytest.mark.issue(675)
def test_47_ct1_5_flagged_bin_matches_detect_wrong_way_at_share_equal_alpha():
    from company1.statistics.direction import (
        Baseline,
        detect_wrong_way,
        direction_bin,
        flagged_bin,
        track_heading,
    )

    counts = CASES["direction_counts"]
    baseline = Baseline(
        id="fictional-direction",
        camera_id=1,
        dataset_id="fictional",
        schema_version=1,
        k=len(counts),
        n=sum(counts),
        counts=counts,
        built_at=datetime.fromisoformat(f"{DAY}T23:00:00+00:00"),
    )
    start = datetime.fromisoformat(f"{DAY}T10:00:00+00:00")
    end = start + timedelta(seconds=2)
    # bin 2 holds 10 of 100 tracks: share 0.1, not below alpha 0.1, so not
    # flagged; bin 3 holds 5: share 0.05, flagged. Headings about 108 and 162 deg.
    for number, last in enumerate([(0.35, 0.15), (0.15, 0.35)]):
        record = track(start, end, (0.45, 0.45), last, number)
        index = direction_bin(track_heading(record), baseline.k)
        assert index == number + 2
        flagged = bool(detect_wrong_way(record, baseline, settings(alpha=0.1)))
        assert flagged_bin(baseline, index, 0.1) is flagged
    assert flagged_bin(baseline, 2, 0.1) is False
    assert flagged_bin(baseline, 3, 0.1) is True
