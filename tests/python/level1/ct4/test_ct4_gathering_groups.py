"""FR-218: overlapping maximal Gathering groups (#873).

Proposed test interface: form_groups takes a single camera's eligible track IDs
mapped to normalized (x, y) centres, plus the radius and minimum group size.
Each returned group exposes its sorted source IDs as track_ids.
"""

import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[3] / "data"
MODULE = "company1.statistics.gathering"
CASE = "overlapping_maximal_groups"


class MissingGatheringGroupFunction(AssertionError):
    """The Gathering grouping entry point has yet to be implemented."""


@pytest.mark.issue(873)
def test_47_ct4_1_returns_both_overlapping_maximal_groups():
    samples = DATA / "samples_data/ct4/gathering_groups.json"
    expected_results = DATA / "expected_results/ct4/gathering_groups.json"
    sample = json.loads(samples.read_text())[CASE]
    expected = json.loads(expected_results.read_text())[CASE]
    positions = {
        track_id: tuple(centre) for track_id, centre in sample["positions"].items()
    }

    try:
        from company1.statistics.gathering import form_groups
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingGatheringGroupFunction(
            f"#873 requires {MODULE}.form_groups"
        ) from error

    groups = form_groups(
        positions, r_gather=sample["r_gather"], n_min_group=sample["n_min_group"]
    )

    # Both triples need a radius of 0.125, while all four need 0.1875.
    assert sorted(list(group.track_ids) for group in groups) == expected
