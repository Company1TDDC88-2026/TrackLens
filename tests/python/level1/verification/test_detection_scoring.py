"""W-T 49-QA-30–32: the matching and counting of the nightly detection suite
(#1197, tests/python/nightly/detection/scoring.py). W-T 49-QA-37–38: its
binomial interval and likely-cause rule for the statistical checks (#1198).
W-T 49-QA-43–44: pooling seed files that are partial or missing (#1308).

They check the suite's own code on fictional events
(tests/data/samples_data/nightly/detection-scoring.json) and seed files
(statistical-seeds.json), so they run only in
the nightly pipeline (--run-nightly), as W-T 49-QA-5–9 do for the generator.
"""

import copy
import json
from pathlib import Path

import pytest
from tests.python.nightly.detection import scoring
from tests.python.nightly.statistical import test_nightly_statistical as statistical

pytestmark = [pytest.mark.issue(1197), pytest.mark.nightly]

ROOT = Path(__file__).resolve().parents[4]
EVENTS = json.loads(
    (ROOT / "tests/data/samples_data/nightly/detection-scoring.json").read_text()
)
EXPECTED, FOUND = EVENTS["expected"], EVENTS["found"]
SEEDS = json.loads(
    (ROOT / "tests/data/samples_data/nightly/statistical-seeds.json").read_text()
)
CHECKS = json.loads(
    (ROOT / "tests/data/expected_results/nightly/statistical-checks.json").read_text()
)


def found(name, **changes):
    return copy.deepcopy(FOUND[name]) | changes


@pytest.mark.parametrize("field", scoring.IDENTITY)
def test_49_qa_30_event_matches_on_camera_track_type_and_detector(field):
    expected = EXPECTED["dwell"]
    assert scoring.match([expected], [found("dwell")]) == (
        [(expected, found("dwell"))],
        [],
        [],
    )
    other = found("dwell", **{field: EVENTS["changed"][field]})
    assert scoring.match([expected], [other]) == ([], [expected], [other])
    # one found event matches one expected event at most
    hits, misses, false_alarms = scoring.match([expected, expected], [found("dwell")])
    assert (len(hits), misses, false_alarms) == (1, [expected], [])


@pytest.mark.parametrize("side", ["inside", "outside"])
def test_49_qa_31_group_event_matches_within_5_s_of_its_window(side):
    expected = EXPECTED["gathering"]
    for event_time in EVENTS["window_edges"][side]:
        event = found("gathering", event_time=event_time)
        hits, _, _ = scoring.match([expected], [event])
        assert bool(hits) == (side == "inside"), event_time
    # a group event matches whatever track it names, but not another camera
    assert scoring.match([expected], [found("gathering", camera_id=2)])[0] == []


def test_49_qa_32_counts_precision_and_recall_per_detector():
    dwell, gathering = EXPECTED["dwell"], EXPECTED["gathering"]
    spare = found("dwell", object_track_id=EVENTS["changed"]["object_track_id"])
    counts = scoring.count(
        [dwell, gathering], [found("dwell"), spare], detectors=["man_down (rule)"]
    )
    assert counts == {
        "gathering (statistical)": {
            "hits": 0,
            "false_alarms": 0,
            "misses": 1,
            "precision": None,
            "recall": 0.0,
        },
        "long_dwell (rule)": {
            "hits": 1,
            "false_alarms": 1,
            "misses": 0,
            "precision": 0.5,
            "recall": 1.0,
        },
        "man_down (rule)": {
            "hits": 0,
            "false_alarms": 0,
            "misses": 0,
            "precision": None,
            "recall": None,
        },
    }
    summed = scoring.total(counts, scoring.count([dwell], [found("dwell")]))
    assert summed["long_dwell (rule)"] == {
        "hits": 2,
        "false_alarms": 1,
        "misses": 0,
        "precision": 2 / 3,
        "recall": 1.0,
    }


@pytest.mark.issue(1198)
def test_49_qa_37_binomial_interval_holds_the_central_counts():
    for case in CHECKS["intervals"]:
        interval = scoring.binomial_interval(case["n"], case["p"], case["level"])
        assert list(interval) == case["interval"], case["why"]
    # a higher rate moves the interval up, a higher level widens it
    intervals = [scoring.binomial_interval(1000, i / 100) for i in range(1, 100)]
    assert intervals == sorted(intervals)
    assert all(low <= high for low, high in intervals)
    for p in (0.005, 0.02, 0.5):
        narrow, wide = (
            scoring.binomial_interval(1000, p, level) for level in (0.9, 0.99)
        )
        assert wide[0] <= narrow[0] <= narrow[1] <= wide[1]


@pytest.mark.issue(1198)
@pytest.mark.parametrize("a, b, c, cause", CHECKS["causes"])
def test_49_qa_38_cause_names_the_first_failed_check(a, b, c, cause):
    assert scoring.cause(a, b, c) == cause


@pytest.mark.issue(1308)
def test_49_qa_43_pool_names_missing_seeds_and_parts():
    complete, partial = SEEDS["complete"], SEEDS["partial"]
    # a seed file from before #1308 has no missing parts
    assert statistical.missing_text([complete], [1]) == ""
    pooled = statistical.pool([complete, partial])
    assert statistical.missing_text([complete, partial], [1, 2, 3]) == (
        "seed 3 (no seed file); seed 2: recall 3.0 (time budget)"
    )
    dwell = pooled["long_dwell"]
    assert (dwell["C"]["count"], dwell["C"]["units"]) == (3 + 6, 100 + 200)
    assert dwell["A"]["value"] == 0.02  # the worst seed
    # a size only one seed measured sums that seed only
    assert dwell["recall"]["1.5"] == {"hits": 1 + 2, "expected": 2 + 4}
    assert dwell["recall"]["3.0"] == {"hits": 1, "expected": 2}
    assert pooled["sudden_scatter"]["B"] is None
    assert pooled["sudden_scatter"]["recall"] is None

    # no seed file at all: every check is None, and every seed is named
    empty = statistical.pool([])
    for name, (_, _, _, injectable) in statistical.DETECTORS.items():
        assert (empty[name]["A"], empty[name]["B"], empty[name]["C"]) == (None,) * 3
        sizes = {size: None for size in map(str, statistical.SIZES)}
        assert empty[name]["recall"] == (sizes if injectable else None)
    assert statistical.missing_text([], [1, 2]) == (
        "seed 1 (no seed file); seed 2 (no seed file)"
    )


@pytest.mark.issue(1308)
def test_49_qa_44_unfinished_seed_file_lists_every_part_as_not_run(tmp_path):
    path = tmp_path / "statistical-seed-1.json"
    statistical.save(path, statistical.unfinished(1))
    written = json.loads(path.read_text())
    assert written["missing"] == dict.fromkeys(statistical.PARTS, "not run")
    assert statistical.missing_text([written], [1]) == (
        "seed 1: A, C, B, recall 1.5, recall 2.0, recall 3.0 (not run)"
    )
    assert {d["cause"] for d in written["detectors"].values()} == {"none"}
