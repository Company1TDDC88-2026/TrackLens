"""Tests for #100: map completed track positions to CT2 grid cells."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
RECORD = ROOT / "tests/data/samples_data/ct2/grid-mapping.json"
EXPECTED = ROOT / "tests/data/expected_results/ct2/grid-mapping.json"


def load(path):
    return json.loads(path.read_text())


@pytest.mark.issue(100)
def test_41_86_box_centre_determines_cell():
    from company1.derivation.grid import map_track_positions

    mapped = map_track_positions(load(RECORD), {"rows": 2, "columns": 3})
    assert mapped[1] == load(EXPECTED)["two_by_three"][1]


@pytest.mark.issue(100)
def test_41_87_positions_map_across_rows_and_columns():
    from company1.derivation.grid import map_track_positions

    mapped = map_track_positions(load(RECORD), {"rows": 2, "columns": 3})
    assert mapped[:3] == load(EXPECTED)["two_by_three"][:3]


@pytest.mark.issue(100)
def test_41_88_mapping_uses_configured_resolution():
    from company1.derivation.grid import map_track_positions

    record = load(RECORD)
    expected = load(EXPECTED)
    assert (
        map_track_positions(record, {"rows": 2, "columns": 2})[3]
        == expected["two_by_two_centre_0_4"]
    )
    assert (
        map_track_positions(record, {"rows": 3, "columns": 3})[3]
        == expected["three_by_three_centre_0_4"]
    )


@pytest.mark.issue(100)
def test_41_89_internal_and_outer_borders_map_to_right_and_bottom_cells():
    from company1.derivation.grid import map_track_positions

    mapped = map_track_positions(load(RECORD), {"rows": 2, "columns": 2})
    assert mapped[4:] == load(EXPECTED)["two_by_two_borders"]


@pytest.mark.issue(100)
def test_41_90_mapping_preserves_timestamps_and_path_order():
    from company1.derivation.grid import map_track_positions

    mapped = map_track_positions(load(RECORD), {"rows": 2, "columns": 3})
    assert mapped == load(EXPECTED)["two_by_three"]
