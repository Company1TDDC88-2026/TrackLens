"""#873 / FR-218, FR-221: the remaining pure Gathering group contracts.

Reuse form_groups(positions, *, r_gather, n_min_group) from 47-CT4-1.
The proposed result also exposes common_point, the smallest-circle centre.
Duplicate observations are deduplicated by the adapter before mapping input.
The proposed pure is_group_eligible(first_positions, *, common_point, r_gather)
accepts only the candidate's members and returns a bool. Human qualification,
first-observation retention and camera scoping belong to the caller.
These Python interface additions are for review in this test MR.
"""

import copy
import importlib
import itertools
import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[3] / "data"
SAMPLES = json.loads(
    (DATA / "samples_data/ct4/gathering_group_contract.json").read_text()
)
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_group_contract.json").read_text()
)
MODULE = "company1.statistics.gathering"


class MissingGatheringContract(AssertionError):
    """An entry point for #873 is pending."""


def contract(name):
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingGatheringContract(f"#873 requires {MODULE}.{name}") from error
    function = getattr(module, name, None)
    if not callable(function):
        raise MissingGatheringContract(f"#873 requires {MODULE}.{name}")
    return function


def form(sample, positions=None, radius=None):
    return list(
        contract("form_groups")(
            sample["positions"] if positions is None else positions,
            r_gather=sample["radius"] if radius is None else radius,
            n_min_group=sample["minimum"],
        )
    )


def members(groups):
    return sorted(list(group.track_ids) for group in groups)


pytestmark = [pytest.mark.issue(873)]


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_47_ct4_10_minimum_group_size_counts_distinct_people(count):
    sample = SAMPLES["minimum_size"]
    positions = dict(list(sample["positions"].items())[:count])
    assert members(form(sample, positions)) == (
        EXPECTED["minimum_size"] if count == 3 else []
    )


@pytest.mark.parametrize("offset", [-1 / 1024, 0, 1 / 1024])
def test_47_ct4_11_enclosing_radius_has_an_inclusive_boundary(offset):
    sample = SAMPLES["minimum_size"]
    radius = sample["radius"] + offset
    assert members(form(sample, radius=radius)) == (
        [] if offset < 0 else EXPECTED["minimum_size"]
    )


def test_47_ct4_12_contained_subgroups_are_not_returned():
    assert members(form(SAMPLES["maximal"])) == EXPECTED["maximal"]


def test_47_ct4_13_separate_groups_are_both_returned():
    assert members(form(SAMPLES["separate"])) == EXPECTED["separate"]


def test_47_ct4_14_grouping_uses_smallest_enclosing_circle_centre():
    groups = form(SAMPLES["circle"])
    assert members(groups) == EXPECTED["circle"]["members"]
    assert tuple(groups[0].common_point) == pytest.approx(EXPECTED["circle"]["centre"])


def test_47_ct4_15_all_input_permutations_produce_sorted_identical_groups():
    sample = SAMPLES["maximal"]
    for entries in itertools.permutations(sample["positions"].items()):
        assert members(form(sample, dict(entries))) == EXPECTED["maximal"]
    old = json.loads((DATA / "samples_data/ct4/gathering_groups.json").read_text())[
        "overlapping_maximal_groups"
    ]
    old_sample = {
        "positions": old["positions"],
        "radius": old["r_gather"],
        "minimum": old["n_min_group"],
    }
    old_expected = json.loads(
        (DATA / "expected_results/ct4/gathering_groups.json").read_text()
    )["overlapping_maximal_groups"]
    for entries in itertools.permutations(old["positions"].items()):
        assert members(form(old_sample, dict(entries))) == old_expected


@pytest.mark.parametrize("distinct", [2, 3])
def test_47_ct4_16_distinct_ids_at_one_position_are_counted_separately(distinct):
    sample = SAMPLES["coincident"]
    positions = dict(list(sample["positions"].items())[:distinct])
    assert members(form(sample, positions)) == (
        EXPECTED["coincident"] if distinct == 3 else []
    )


def test_47_ct4_17_grouping_does_not_modify_input_positions():
    sample = copy.deepcopy(SAMPLES["maximal"])
    before = copy.deepcopy(sample)
    form(sample)
    assert sample == before


@pytest.mark.parametrize("case", SAMPLES["evidence"]["initial_cases"])
def test_47_ct4_8_initial_positions_exclude_only_groups_with_every_member_inside(case):
    sample = SAMPLES["evidence"]
    first_positions = copy.deepcopy(sample["initial_cases"][case])
    before = copy.deepcopy(first_positions)
    actual = contract("is_group_eligible")(
        first_positions,
        common_point=sample["centre"],
        r_gather=sample["radius"],
    )
    assert actual is EXPECTED["evidence"][case]
    assert first_positions == before
