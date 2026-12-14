"""Requirement forecasts use pinned, same-numbering descriptions and report links."""

import json
from pathlib import Path

import pytest
from scripts.progress_forecast import (
    history_ledger,
    report_links,
    report_tests,
    requirement_catalog,
    requirements_forecast,
)

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/mocks_data/deploy-status"
FIXTURE = json.loads((DATA / "progress.json").read_text())
NOTEBOOK = (DATA / "requirements.md").read_text()
PROJECT = "https://gitlab.example.test/project"


def model(rows, at, notebook=NOTEBOOK):
    ledger = history_ledger(rows, PROJECT)
    return requirements_forecast(
        [{**row, "requirements": notebook} for row in rows], ledger, at, PROJECT
    )


def test_links_distinguish_direct_support_ranges_and_one_id():
    assert report_links(
        "FR-002, NFR-004; supports FR-007 to FR-009; Enables IF-001"
    ) == [
        {"id": "FR-002", "kind": "direct"},
        {"id": "FR-007", "kind": "supporting"},
        {"id": "FR-008", "kind": "supporting"},
        {"id": "FR-009", "kind": "supporting"},
        {"id": "IF-001", "kind": "supporting"},
        {"id": "NFR-004", "kind": "direct"},
    ]
    with pytest.raises(ValueError, match="Invalid requirement range"):
        report_links("FR-009 to FR-002")
    row = "| W-T ID | Test | Requirement | Status |\n|---|---|---|---|\n| 41-1 | one | FR-002 | xfailed |"
    with pytest.raises(ValueError, match="Conflicting"):
        report_tests(row + "\n| 41-1 | one | FR-003 | xfailed |")


def test_plural_requirement_header_does_not_drop_completed_requirements():
    before = FIXTURE["snapshots"][2]
    after = {
        **before,
        "commit": "plural-header",
        "at": "2026-11-29T12:00:00Z",
        "report": before["report"].replace("| Requirement |", "| Requirements |"),
    }
    result = model([before, after], after["at"])
    assert result["currentTestComplete"] == 2
    assert [point["completed"] for point in result["chart"]["historical"]] == [2, 2, 2]


def test_only_gitlab_numbered_descriptions_enter_catalog():
    catalog = requirement_catalog(NOTEBOOK, PROJECT, "pinned")
    assert set(catalog) == {"FR-002", "FR-003", "FR-004", "FR-007", "FR-008"}
    assert catalog["FR-007"]["url"].endswith(
        "/pinned/docs/architecture/01-architecture-notebook.md#architecturally-significant-requirements"
    )
    assert (
        requirement_catalog("## FR-007 Assemble event video clip", PROJECT, "pinned")
        == {}
    )


def test_backtest_excludes_future_reopening_and_separates_unplanned():
    earlier = model(FIXTURE["snapshots"][:3], "2026-11-28T12:00:00Z")
    later = model(FIXTURE["snapshots"], FIXTURE["asOf"])

    def by_id(result, key):
        return next(row for row in result["requirements"] if row["id"] == key)

    assert by_id(earlier, "FR-002")["state"] == "test_complete"
    assert by_id(later, "FR-002")["state"] == "incomplete"
    assert by_id(earlier, "FR-003")["state"] == "test_complete"
    assert by_id(later, "FR-003")["state"] == "test_complete"
    assert earlier["catalogSource"]["commit"] == "complete"
    assert later["catalogSource"]["commit"] == "recomplete"
    assert later["weeklyLinkedTestRate"] == 1
    assert later["noDirectTests"] == 1
    assert later["typicalTests"]["sampleSize"] > 0
    assert len(later["projected"]) == later["additionalByDeadline"]


def test_removed_pending_test_cannot_complete_requirement():
    result = model(FIXTURE["snapshots"], FIXTURE["asOf"])
    row = next(row for row in result["requirements"] if row["id"] == "FR-004")
    assert row["directTests"] == ["41-4"]
    assert row["pendingTests"] == ["41-4"]
    assert row["state"] == "incomplete"
    assert row["planState"] == "uncertain"
    assert "FR-004" not in {item["id"] for item in result["projected"]}


def test_catalog_coverage_is_needed_for_full_week():
    rows = [
        {**snapshot, "requirements": NOTEBOOK if index else None}
        for index, snapshot in enumerate(FIXTURE["snapshots"][:3])
    ]
    result = requirements_forecast(
        rows, history_ledger(rows, PROJECT), "2026-11-28T12:00:00Z", PROJECT
    )
    assert result["state"] == "insufficient_data"
    assert result["weeklyLinkedTestRate"] is None
    assert result["additionalByDeadline"] is None
    assert result["chart"]["forecast"] == []


def test_zero_rate_has_explicit_flat_scenario_until_deadline():
    result = model(FIXTURE["snapshots"][:1], "2026-11-09T12:00:00Z")
    assert result["state"] == "available"
    assert result["weeklyLinkedTestRate"] == 0
    assert result["additionalByDeadline"] == 0
    assert [point["completed"] for point in result["chart"]["forecast"]] == [
        result["currentTestComplete"],
        result["currentTestComplete"],
    ]


def test_shared_pending_test_consumes_capacity_once():
    baseline = {
        "commit": "first",
        "at": "2026-11-01T12:00:00Z",
        "report": "| W-T ID | Test | Requirement | Status |\n|---|---|---|---|\n| 41-1 | shared | FR-002, FR-003 | xfailed |\n| 41-2 | ready | FR-004 | xfailed |",
    }
    complete = {
        "commit": "second",
        "at": "2026-11-28T12:00:00Z",
        "report": baseline["report"].replace(
            "| 41-2 | ready | FR-004 | xfailed |", "| 41-2 | ready | FR-004 | xpassed |"
        ),
    }
    result = model([baseline, complete], "2026-12-03T23:00:00Z")
    assert result["weeklyLinkedTestRate"] == 1
    assert result["testCapacity"] == 1
    assert {row["id"] for row in result["projected"]} == {"FR-002", "FR-003"}
    assert sum(row["estimatedTests"] for row in result["projected"]) == 1
    assert result["typicalTests"]["sampleSize"] == 1


@pytest.mark.parametrize("new_link", ["FR-003", "supports FR-002; FR-003"])
def test_reassigned_or_support_only_link_cannot_preserve_test_complete_history(
    new_link,
):
    first = {
        "commit": "direct",
        "at": "2026-11-01T12:00:00Z",
        "report": "| W-T ID | Test | Requirement | Status |\n|---|---|---|---|\n| 41-1 | shared | FR-002, FR-003 | xpassed |",
    }
    second = {
        "commit": "changed-link",
        "at": "2026-11-09T12:00:00Z",
        "report": first["report"].replace("FR-002, FR-003", new_link),
    }
    result = model([first, second], "2026-11-10T12:00:00Z")
    assert [point["completed"] for point in result["chart"]["historical"]] == [2, 1, 1]
    old = next(row for row in result["requirements"] if row["id"] == "FR-002")
    assert old["state"] == "incomplete"
    assert old["detachedTests"] == ["41-1"]
    assert old["planState"] == "uncertain"
    assert old["id"] not in {row["id"] for row in result["projected"]}
