"""A sprint baseline is explicit and missing evidence never becomes progress."""

import copy
import json
from pathlib import Path

import pytest
from scripts.sprint_status import (
    BaselineError,
    capture,
    capture_history,
    compare,
    history_snapshot,
)

DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/deploy-status"


@pytest.fixture
def report():
    tests = json.loads((DATA / "overview/status/python-unit.json").read_text())["tests"]
    for item in tests:
        item.update(job="python-unit-test", level="1", component="video")
    return {
        "schemaVersion": 1,
        "generatedAt": "2026-10-15T12:00:00Z",
        "pipeline": {"complete": True, "id": "12"},
        "sources": [
            {
                "job": "python-unit-test",
                "included": True,
                "state": "available",
                "exitCode": 1,
                "collectionErrors": 0,
            }
        ],
        "tests": tests,
    }


def baseline(tmp_path, report):
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(report))
    config = tmp_path / "sprint.json"
    capture(summary, config, "iteration-fixture", ["280", "320", "321"])
    return config


def test_sprint_counts_passes_but_not_deleted_or_skipped_tests(tmp_path, report):
    config = baseline(tmp_path, report)
    current = copy.deepcopy(report)
    current["tests"][2]["status"] = "passed"  # expected failure now passes
    current["tests"][2]["issues"] = []  # stable ID still identifies the baseline case
    del current["tests"][0]  # removed tests are never resolved
    current["tests"][0]["status"] = "skipped"
    result = compare(current, config)
    assert result["state"] == "available"
    assert result["baselineExpectedFailures"] == 1
    assert len(result["groups"]["resolved"]) == 1
    assert len(result["groups"]["removed"]) == 1
    assert len(result["groups"]["skipped"]) == 1
    assert not result["groups"]["remaining"]


def test_missing_job_report_does_not_claim_tests_were_removed(tmp_path, report):
    config = baseline(tmp_path, report)
    report["tests"] = []
    report["sources"][0]["state"] = "missing"
    groups = compare(report, config)["groups"]
    assert not groups["removed"] and not groups["resolved"]
    assert len(groups["unreported"]) == 4


def test_new_expected_failures_and_regressions_are_explained(tmp_path, report):
    config = baseline(tmp_path, report)
    report["tests"][0]["status"] = "xfailed"
    report["tests"][1]["status"] = "failed"
    groups = compare(report, config)["groups"]
    assert len(groups["newExpectedFailures"]) == 1
    assert len(groups["remaining"]) == 2
    assert len(groups["regressions"]) == 2  # includes the baseline XPASS


def test_sprint_configuration_is_explicit_and_baseline_is_not_overwritten(
    tmp_path, report
):
    assert compare(report, tmp_path / "missing.json")["state"] == "not_configured"
    config = baseline(tmp_path, report)
    original = config.read_bytes()
    with pytest.raises(BaselineError):
        capture(tmp_path / "summary.json", config, "another-sprint", ["280"])
    assert config.read_bytes() == original
    config.write_text("{}")
    assert compare(report, config)["state"] == "invalid"


def test_partial_report_cannot_become_a_sprint_baseline(tmp_path, report):
    report["pipeline"]["complete"] = False
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(report))
    with pytest.raises(BaselineError):
        capture(summary, tmp_path / "baseline.json", "sprint", ["280"])
    assert not (tmp_path / "baseline.json").exists()


def test_full_baseline_retains_all_tests_and_explicit_scope_changes(tmp_path, report):
    fixture = json.loads((DATA / "history.json").read_text())
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(report))
    config = tmp_path / "sprint.json"
    saved = capture(
        summary,
        config,
        "fictional",
        fixture["firstIssues"],
        goal=fixture["goal"],
        starts_on=fixture["startsOn"],
        ends_on=fixture["endsOn"],
    )
    assert saved["baseline"]["tests"] == report["tests"]
    assert saved["baseline"]["issues"] == fixture["firstIssues"]
    saved["issues"] = fixture["changedIssues"]
    config.write_text(json.dumps(saved))
    result = compare(report, config)
    assert result["goal"] == fixture["goal"]
    assert result["scopeChanges"] == {"added": ["999"], "removed": ["280", "321"]}
    assert not result["groups"]["remaining"]  # removed #280 is not current sprint work
    assert not result["groups"]["resolved"]
    assert not result["groups"]["regressions"]  # unrelated #321 XPASS excluded


@pytest.mark.parametrize(
    "problem", ["collection", "not-run", "duplicate", "naive", "dates"]
)
def test_baseline_validation_stays_strict(tmp_path, report, problem):
    fixture = json.loads((DATA / "history.json").read_text())
    if problem == "collection":
        report["sources"][0]["collectionErrors"] = 1
    if problem == "not-run":
        report["tests"][0]["status"] = "not_run"
    if problem == "duplicate":
        report["tests"].append(report["tests"][0])
    if problem == "naive":
        report["generatedAt"] = fixture["firstAt"].removesuffix("Z")
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(report))
    with pytest.raises((BaselineError, ValueError)):
        capture(
            summary,
            tmp_path / "config.json",
            "fictional",
            fixture["firstIssues"],
            starts_on=fixture["endsOn"] if problem == "dates" else fixture["startsOn"],
            ends_on=fixture["startsOn"] if problem == "dates" else fixture["endsOn"],
        )


def history_record(tmp_path, report, fixture, at, pipeline, config=None):
    report["generatedAt"] = fixture[at]
    report["pipeline"].update(id=pipeline, commit=fixture["firstCommit"])
    source = tmp_path / "snapshot.json"
    source.write_text(json.dumps(report))
    return capture_history(
        source, config or tmp_path / "no-sprint.json", tmp_path / "history"
    )


def test_history_is_create_only_dated_deduplicated_and_sprint_optional(
    tmp_path, report
):
    fixture = json.loads((DATA / "history.json").read_text())
    assert history_record(tmp_path, report, fixture, "firstAt", "12")["sprint"] is None
    with pytest.raises(BaselineError):
        history_record(tmp_path, report, fixture, "firstAt", "12")
    with pytest.raises(BaselineError):
        history_record(tmp_path, report, fixture, "firstAt", "13")
    with pytest.raises(BaselineError):
        history_record(
            tmp_path, report, fixture, "secondAt", "12"
        )  # builder retry, same evidence
    history_record(
        tmp_path, report, fixture, "secondAt", "13"
    )  # same commit, new pipeline
    entries = history_snapshot(tmp_path / "history")["entries"]
    assert len(entries) == 2 and entries[0]["snapshotAt"] == fixture["firstAt"]
    assert entries[0]["observationId"] != entries[1]["observationId"]
    assert not entries[1]["deploymentsObserved"]
    assert "summary" not in entries[0]  # no recursive embedded report/history


def test_history_sorts_observations_and_distinguishes_regressions_and_recovery(
    tmp_path, report
):
    fixture = json.loads((DATA / "history.json").read_text())
    before = copy.deepcopy(report)
    before["tests"][0]["status"] = "failed"
    before["tests"][1]["status"] = "failed"
    before["deployment"] = {"commit": fixture["firstCommit"], "jobId": 10}
    after = copy.deepcopy(before)
    after["tests"][1]["status"] = "passed"
    after["tests"][2]["status"] = "failed"  # xfail -> fail
    after["tests"][3]["status"] = "passed"  # XPASS -> pass
    after["deployment"] = {"commit": fixture["secondCommit"], "jobId": 11}
    history_record(tmp_path, after, fixture, "secondAt", "13")
    history_record(tmp_path, before, fixture, "firstAt", "12")
    entries = history_snapshot(tmp_path / "history")["entries"]
    delta = entries[1]["delta"]
    assert delta["scope"] == "all_reported_tests" and delta["scopeChanges"] is None
    assert len(delta["groups"]["regressions"]) == 1
    assert (
        len(delta["groups"]["remainingFailures"]) == 2
    )  # unchanged fail + existing setup error
    assert len(delta["groups"]["recoveredChecks"]) == 2
    assert len(entries[1]["deploymentsObserved"]) == 1


def test_partial_history_keeps_missing_sources_unreported_not_removed(tmp_path, report):
    fixture = json.loads((DATA / "history.json").read_text())
    history_record(tmp_path, report, fixture, "firstAt", "12")
    report["tests"] = []
    report["sources"][0]["state"] = "missing"
    report["pipeline"]["complete"] = False
    history_record(tmp_path, report, fixture, "secondAt", "13")
    delta = history_snapshot(tmp_path / "history")["entries"][1]["delta"]
    assert len(delta["groups"]["unreported"]) == 6
    assert not delta["groups"]["removed"] and not delta["groups"]["resolved"]


def test_corrupt_persisted_history_is_invalid(tmp_path, report):
    fixture = json.loads((DATA / "history.json").read_text())
    history_record(tmp_path, report, fixture, "firstAt", "12")
    path = next((tmp_path / "history").glob("*.json"))
    raw = json.loads(path.read_text())
    raw["summary"]["tests"][0]["status"] = "bogus"
    path.write_text(json.dumps(raw))
    assert history_snapshot(tmp_path / "history")["state"] == "invalid"


@pytest.mark.parametrize("scope", [["not-an-issue"], "280", [280]])
def test_invalid_sprint_scope_does_not_become_available(tmp_path, report, scope):
    path = baseline(tmp_path, report)
    config = json.loads(path.read_text())
    config["issues"] = scope
    path.write_text(json.dumps(config))
    assert compare(report, path)["state"] == "invalid"


def test_history_records_sprint_start_and_later_explicit_scope_change(tmp_path, report):
    fixture = json.loads((DATA / "history.json").read_text())
    history_record(tmp_path, report, fixture, "firstAt", "12")
    config_path = tmp_path / "sprint.json"
    config = capture(
        tmp_path / "snapshot.json",
        config_path,
        "fictional",
        fixture["firstIssues"],
        goal=fixture["goal"],
        starts_on=fixture["startsOn"],
        ends_on=fixture["endsOn"],
    )
    history_record(tmp_path, report, fixture, "secondAt", "13", config_path)
    config["issues"] = fixture["changedIssues"]
    config_path.write_text(json.dumps(config))
    history_record(tmp_path, report, fixture, "thirdAt", "14", config_path)
    entries = history_snapshot(tmp_path / "history")["entries"]
    assert entries[1]["delta"]["sprintStarted"]
    assert entries[1]["delta"]["scopeChanges"]["added"] == fixture["firstIssues"]
    assert entries[2]["delta"]["scopeChanges"] == {
        "added": ["999"],
        "removed": ["280", "321"],
    }


def test_collection_error_cannot_resolve_an_expected_failure(tmp_path, report):
    config = baseline(tmp_path, report)
    report["tests"][2]["status"] = "passed"
    report["sources"][0]["collectionErrors"] = 1
    result = compare(report, config)
    assert not result["groups"]["resolved"]
    assert len(result["groups"]["unreported"]) == 4


@pytest.mark.parametrize("missing", [None, 0, 1])
def test_ui_shards_keep_legacy_identity_and_require_both_for_removal(
    tmp_path, report, missing
):
    for item in report["tests"]:
        item["job"] = "ui-level2-test"
    report["sources"][0]["job"] = "ui-level2-test"
    config = baseline(tmp_path, report)
    current = copy.deepcopy(report)
    current["sources"] = [
        {**report["sources"][0], "job": f"ui-level2-test {index}/2"} for index in (1, 2)
    ]
    for index, item in enumerate(current["tests"]):
        item["job"] = f"ui-level2-test {1 + index % 2}/2"
    current["tests"][2]["status"] = "passed"
    del current["tests"][0]
    if missing is not None:
        current["sources"][missing]["state"] = "missing"
        current["tests"] = [
            item
            for item in current["tests"]
            if item["job"] != current["sources"][missing]["job"]
        ]
    groups = compare(current, config)["groups"]
    assert len(groups["resolved"]) == (0 if missing == 0 else 1)
    assert not groups["newExpectedFailures"]
    assert len(groups["removed"]) == (1 if missing is None else 0)
    assert len(groups["unreported"]) == {None: 0, 0: 2, 1: 3}[missing]
