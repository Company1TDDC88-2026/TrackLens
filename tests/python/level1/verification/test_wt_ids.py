"""Each test ID belongs to one test case (test plan, "Test cases")."""

import re
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
REPORT = "docs/test-report/01-test-report.md"
FIXTURES = ROOT / "tests/data/samples_data/test_ids"
PYTHON_TEST = re.compile(
    r"^\s*(?:async\s+)?def test_(\d{1,2})_(?:(ct\d+|qa)_)?(\d+)_", re.M | re.I
)
UI_TEST = re.compile(
    r"""\btest(?:\.\w+)?\(\s*["'`](\d{1,2})-(?:(CT\d+|QA)-)?(\d+)[ _]""", re.I
)
REPORT_ROW = re.compile(r"^\|\s*(\d{1,2})-(?:(CT\d+|QA)-)?(\d+)\s*\|", re.M | re.I)


def id_of(week, team, number):
    return "-".join(part for part in (week, team.upper(), number) if part)


def id_sources(root):
    yield from ((path, PYTHON_TEST) for path in (root / "tests/python").rglob("*.py"))
    frontend = root / "tests/frontend"
    for folder in [*frontend.glob("level*"), frontend / "status"]:
        yield from ((path, UI_TEST) for path in folder.glob("*.js"))


def shared_ids(root):
    files = defaultdict(set)
    for path, pattern in id_sources(root):
        for parts in pattern.findall(path.read_text()):
            files[id_of(*parts)].add(str(path.relative_to(root)))
    return {wt_id: sorted(paths) for wt_id, paths in files.items() if len(paths) > 1}


def repeated_rows(root):
    rows = defaultdict(int)
    for parts in REPORT_ROW.findall((root / REPORT).read_text()):
        rows[id_of(*parts)] += 1
    return sorted(wt_id for wt_id, count in rows.items() if count > 1)


def test_each_wt_id_is_used_in_one_test_file():
    shared = shared_ids(ROOT)
    assert not shared, f"Test IDs used in more than one test file: {shared}"


def test_each_wt_id_has_at_most_one_report_row():
    repeated = repeated_rows(ROOT)
    assert not repeated, f"Test IDs with more than one report row: {repeated}"


@pytest.mark.issue(1297)
def test_49_qa_26_duplicated_team_and_qa_ids_are_found():
    assert sorted(shared_ids(FIXTURES / "duplicated")) == ["49-CT1-1", "49-QA-1"]
    assert repeated_rows(FIXTURES / "duplicated") == ["49-CT1-1", "49-QA-1"]


@pytest.mark.issue(1297)
def test_49_qa_27_unique_team_and_qa_ids_pass():
    assert shared_ids(FIXTURES / "unique") == {}
    assert repeated_rows(FIXTURES / "unique") == []
