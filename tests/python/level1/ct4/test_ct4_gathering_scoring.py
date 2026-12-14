"""FR-230 / FR-231: Gathering's inclusive midrank boundary (#878).

Proposed pure calculation interface: score_group_size receives already selected,
ready baseline sizes, a candidate size, percentile and minimum group size. Its
mapping exposes percentile_rank, group_size_threshold and qualifies. This is a
scoring decision, before learning or publication; runtime gates stay separate.
"""

import importlib
import json
from pathlib import Path

import pytest

from company1.statistics.gathering import score_group, score_group_size

DATA = Path(__file__).resolve().parents[3] / "data"
MODULE = "company1.statistics.gathering"
CASES = json.loads((DATA / "samples_data/ct4/gathering_scoring_cases.json").read_text())
EXPECTED_CASES = json.loads(
    (DATA / "expected_results/ct4/gathering_scoring_cases.json").read_text()
)


class MissingGatheringScoringFunction(AssertionError):
    """The Gathering scoring entry point has yet to be implemented."""


@pytest.mark.issue(878)
def test_47_ct4_4_gathering_midrank_boundary_is_inclusive():
    sample = json.loads((DATA / "samples_data/ct4/gathering_scoring.json").read_text())
    expected = json.loads(
        (DATA / "expected_results/ct4/gathering_scoring.json").read_text()
    )

    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingGatheringScoringFunction(
            f"#878 requires {MODULE}.score_group_size"
        ) from error
    score_group_size = getattr(module, "score_group_size", None)
    if not callable(score_group_size):
        raise MissingGatheringScoringFunction(
            f"#878 requires {MODULE}.score_group_size"
        )

    # Four smaller samples and one tie give (4 + 0.5) / 5 = 0.9.
    for case in expected:
        baseline_sizes = sample["baseline_sizes"].copy()
        score = score_group_size(
            sample["group_size"],
            baseline_sizes,
            gathering_percentile=case["gathering_percentile"],
            n_min_group=sample["n_min_group"],
        )
        assert score["percentile_rank"] == pytest.approx(case["percentile_rank"])
        assert type(score["group_size_threshold"]) is int
        assert score["group_size_threshold"] == case["group_size_threshold"]
        assert score["qualifies"] is case["qualifies"]
        assert baseline_sizes == sample["baseline_sizes"]


@pytest.mark.issue(878)
@pytest.mark.parametrize(
    ("case", "expected"), list(zip(CASES["cases"], EXPECTED_CASES["cases"]))
)
def test_47_ct4_163_gathering_ranks_ties_and_integer_thresholds(case, expected):
    # The issue's examples, and a threshold never below n_min_group.
    score = score_group_size(
        case["group_size"],
        case["baseline_sizes"],
        gathering_percentile=case["gathering_percentile"],
        n_min_group=case["n_min_group"],
    )
    assert score["percentile_rank"] == pytest.approx(expected["percentile_rank"])
    assert type(score["group_size_threshold"]) is int
    assert score["group_size_threshold"] == expected["group_size_threshold"]
    assert score["qualifies"] is expected["qualifies"]


@pytest.mark.issue(878)
@pytest.mark.parametrize("readiness", CASES["readiness"], ids=lambda r: r["name"])
def test_47_ct4_164_gathering_readiness_needs_exactly_n_min_baseline(readiness):
    decision = score_group(
        CASES["group"],
        input="track",
        baseline_id="b1",
        hour=14,
        sizes=readiness["sizes"],
        configuration=CASES["configuration"],
    )
    status = EXPECTED_CASES["readiness"][readiness["name"]]
    assert decision["status"] == status
    assert decision["sample_count"] == len(readiness["sizes"])
    assert decision["qualifies"] is (status == "scored")
    if status == "scored":
        assert decision["percentile_rank"] == pytest.approx(0.9)
        assert decision["group_size_threshold"] == 5
    else:
        assert decision["percentile_rank"] is None
        assert decision["group_size_threshold"] is None


@pytest.mark.issue(878)
def test_47_ct4_165_disabled_gathering_gives_no_score():
    ready = CASES["readiness"][-1]["sizes"]
    disabled = score_group(
        CASES["group"],
        input="frame",
        baseline_id="b1",
        hour=14,
        sizes=ready,
        configuration={**CASES["configuration"], "enabled": False},
    )
    assert disabled["status"] == "disabled"
    assert disabled["qualifies"] is False
    assert disabled["percentile_rank"] is None
    enabled = score_group(
        {**CASES["group"], "camera_id": 2},
        input="frame",
        baseline_id="b2",
        hour=14,
        sizes=ready,
        configuration=CASES["configuration"],
    )
    assert enabled["status"] == "scored"
    assert enabled["qualifies"] is True
