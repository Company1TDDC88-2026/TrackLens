"""Tests for #850: the passage tailgating configuration (FR-122).

Tailgating changes from two people close together in a zone to a passage from
source cells (A) to destination cells (B), followed by another passage within
min_delta and max_delta seconds (ADR 0016 and ADR 0019, updates of
2026-11-16). config/defaults/tailgating.json defines grid_resolution,
source_cells, destination_cells, min_delta, max_delta and enabled, and
tailgating_cells and proximity_threshold go.

Pinned here: 0 <= min_delta <= max_delta <= 60 (numbers, not booleans), as
decided with the developer on 2026-11-17. A and B follow Wrong way's cell
rules in checked_rule ({row, column} integers inside the grid, no cell in both)
and hold at least one cell each. An invalid configuration raises RuleErrors
whose fields name keys: the key itself or a path below it, such as
source_cells.0.row. In each case an error names one of its "fields" (either
delta when min_delta > max_delta), and every error names one of its "fields"
or "may_name": the other cell key for a cell (as Wrong way checks A and B
together), the cell keys for an invalid grid, and the removed keys for a
sprint 3 configuration. So a valid key, such as enabled, is never named. The
messages are not pinned.
"""

import json
from pathlib import Path

import pytest

from company1.rules.config import RuleErrors, checked_rule, load_defaults

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct2/tailgating/passage-cases.json").read_text()
)
INVALID = json.loads(
    (
        ROOT
        / "tests/data/mocks_data/ct2/tailgating/invalid-passage-configurations.json"
    ).read_text()
)
EXPECTED_DEFAULTS = json.loads(
    (ROOT / "tests/data/expected_results/ct2/tailgating-defaults.json").read_text()
)
KEYS = (
    "grid_resolution",
    "source_cells",
    "destination_cells",
    "min_delta",
    "max_delta",
    "enabled",
)
VALID = {"valid": CASES["valid"], **CASES["boundaries"]}
pytestmark = pytest.mark.issue(850)


@pytest.fixture
def defaults(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    return load_defaults("tailgating")


def assert_contains(actual, expected, path="defaults"):
    """Every key and value of expected is in actual; actual may hold more."""
    for key, value in expected.items():
        assert key in actual, f"{path}.{key} is missing"
        if isinstance(value, dict):
            assert isinstance(actual[key], dict), f"{path}.{key} is not an object"
            assert_contains(actual[key], value, f"{path}.{key}")
        else:
            assert actual[key] == value, f"{path}.{key}: {actual[key]!r}"


def named(error, keys):
    """The error's field is one of the keys or a path below one."""
    return any(
        error["field"] == key or error["field"].startswith(f"{key}.") for key in keys
    )


def assert_rejected(case, defaults):
    with pytest.raises(RuleErrors) as raised:
        checked_rule("tailgating", case["configuration"], defaults)

    errors = raised.value.errors
    assert any(named(error, case["fields"]) for error in errors), errors
    allowed = case["fields"] + case["may_name"]
    assert all(named(error, allowed) for error in errors), errors


def test_47_ct2_34_defaults_file_defines_the_six_keys(defaults):
    assert_contains(defaults, EXPECTED_DEFAULTS)
    assert "tailgating_cells" not in defaults
    assert "proximity_threshold" not in defaults


@pytest.mark.parametrize("key", ["min_delta", "max_delta"])
def test_47_ct2_35_defaults_file_has_label_and_help_for_both_deltas(defaults, key):
    assert key in defaults, f"{key} is missing"
    for text in ("label", "help"):
        value = defaults[key].get(text)
        assert isinstance(value, str) and value.strip(), f"{key}.{text}: {value!r}"


@pytest.mark.parametrize("name", sorted(VALID))
def test_47_ct2_36_valid_configuration_returns_the_six_values(defaults, name):
    configuration = VALID[name]

    fields = checked_rule("tailgating", configuration, defaults)

    assert fields == configuration
    assert sorted(fields) == sorted(KEYS)


@pytest.mark.parametrize("name", sorted(INVALID["values"]))
def test_47_ct2_37_invalid_delta_or_enabled_names_the_key(defaults, name):
    assert_rejected(INVALID["values"][name], defaults)


@pytest.mark.parametrize("name", sorted(INVALID["cells"]))
def test_47_ct2_38_invalid_cells_name_the_key(defaults, name):
    assert_rejected(INVALID["cells"][name], defaults)
