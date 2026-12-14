"""The nightly report keeps every suite visible and only allowlisted fields (#420)."""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest
from scripts import nightly_report
from scripts.nightly_report import (
    MAX_METRICS,
    append_history,
    collect,
    expected_suites,
    markdown,
    nfr_statements,
    sanitize_nightly,
    wt_id,
)

pytestmark = pytest.mark.issue(420)

DATA = Path(__file__).resolve().parents[4] / "tests/data"
MOCKS = DATA / "mocks_data/nightly"
EXPECTED = DATA / "expected_results/nightly"
SPECIFICATION = DATA / "samples_data/nightly/nfr-specification.md"
LIMIT = json.loads((DATA / "samples_data/nightly/measurement-limit.json").read_text())
ENV = {
    "CI_PIPELINE_ID": "261000",
    "CI_PIPELINE_URL": "https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/261000",
    "CI_COMMIT_SHA": "0123456789abcdef0123456789abcdef01234567",
}
NOW = "2026-11-05T02:25:00+00:00"


def report():
    return collect(MOCKS, ["capacity", "fuzz", "latency", "smoke"], ENV, now=NOW)


def test_report_matches_the_reviewed_result():
    assert report() == json.loads((EXPECTED / "nightly.json").read_text())


def test_markdown_lists_measures_and_suites_without_results():
    assert markdown(report()) == (EXPECTED / "quality-report.md").read_text()


def test_suites_are_the_nightly_test_folders(tmp_path):
    for name in ("smoke", "latency", "__pycache__", ".cache"):
        (tmp_path / name).mkdir()
    (tmp_path / "README.md").write_text("Not a suite")
    assert expected_suites(tmp_path) == ["latency", "smoke"]


def test_script_writes_both_reports(tmp_path, monkeypatch):
    reports, tests = tmp_path / "reports", tmp_path / "tests"
    (tests / "smoke").mkdir(parents=True)
    (tests / "latency").mkdir()
    reports.mkdir()
    shutil.copy(MOCKS / "smoke.json", reports)
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    argv = ["nightly_report.py", "--reports", str(reports), "--tests", str(tests)]
    monkeypatch.setattr(sys, "argv", argv)
    nightly_report.main()
    written = json.loads((reports / "nightly.json").read_text())
    assert [(row["suite"], row["state"]) for row in written["suites"]] == [
        ("latency", "missing"),
        ("smoke", "available"),
    ]
    assert (
        "| Pipeline | Nightly pipeline ran | 1 |"
        in (reports / "quality-report.md").read_text()
    )


@pytest.mark.parametrize(
    "path,value",
    [
        (("pipeline", "url"), "javascript:alert(1)"),
        (("pipeline", "id"), "../1"),
        (("pipeline", "commit"), "main"),
        (("suites", 0, "state"), "passed"),
        (("suites", 0, "measuredAt"), "2026-11-05T02:00:00"),
        (("metrics", 0, "value"), True),
        (("metrics", 0, "value"), "0.62"),
        (("metrics", 0, "met"), "yes"),
        (("metrics", 0, "name"), ""),
        (("metrics", 0, "requirement"), "x" * 201),
        (("metrics",), [{}] * (MAX_METRICS + 1)),
    ],
)
def test_sanitizer_rejects_unsafe_or_mistyped_fields(path, value):
    raw = copy.deepcopy(report())
    target = raw
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises((ValueError, KeyError, TypeError)):
        sanitize_nightly(raw)


def test_sanitizer_drops_unknown_fields():
    raw = copy.deepcopy(report())
    raw["extra"] = "<script>"
    raw["pipeline"]["token"] = "secret"
    raw["metrics"][0]["html"] = "<b>"
    assert sanitize_nightly(raw) == report()


@pytest.mark.issue(1073)
def test_47_qa_1_metrics_keep_group_wt_and_explanations():
    metrics = {row["name"]: row for row in report()["metrics"]}
    p95 = metrics["Notification latency p95"]
    assert (p95["group"], p95["wt"]) == ("Notification latency", "47-1")
    assert p95["what"].startswith("95 %") and p95["why"].startswith("If p95")
    # The smoke report predates #1073 and has none of the optional fields.
    ran = metrics["Nightly pipeline ran"]
    assert [ran[key] for key in ("group", "wt", "what", "why")] == [None] * 4
    raw = copy.deepcopy(report())
    raw["metrics"][0]["why"] = "x" * 400
    assert sanitize_nightly(raw)["metrics"][0]["why"] == "x" * 400
    raw["metrics"][0]["why"] = "x" * 401
    with pytest.raises(ValueError):
        sanitize_nightly(raw)
    assert [wt_id(name) for name in ("test_47_1_a", "test_47_qa_3_b", "test_x")] == [
        "47-1",
        "47-QA-3",
        None,
    ]


@pytest.mark.issue(1191)
def test_48_qa_1_nfr_statements_take_the_first_paragraph():
    # NFR-002 is measured but has no heading; NFR-003 has one but is not measured.
    assert nfr_statements(SPECIFICATION.read_text(), report()) == {
        "NFR-001": "WHEN a test event is detected, the system SHALL show its "
        "notification within 1 second."
    }


def night(pipeline):
    raw = copy.deepcopy(report())
    raw["pipeline"]["id"] = str(pipeline)
    return raw


@pytest.mark.issue(1073)
def test_47_qa_2_history_adds_tonight_and_keeps_sixty_nights():
    first = append_history(report(), None)
    assert first["history"][0] | {"metrics": first["history"][0]["metrics"][:1]} == {
        "measuredAt": NOW,
        "pipeline": ENV["CI_PIPELINE_ID"],
        "commit": ENV["CI_COMMIT_SHA"],
        "metrics": [
            {
                "suite": "latency",
                "name": "Notification latency p95",
                "value": 0.62,
                "met": True,
            }
        ],
    }
    assert len(first["history"][0]["metrics"]) == len(report()["metrics"])
    assert append_history(report(), first)["history"] == first["history"]
    nights = first
    for pipeline in range(300000, 300070):
        nights = append_history(night(pipeline), nights)
    assert [row["pipeline"] for row in nights["history"]] == [
        str(pipeline) for pipeline in range(300010, 300070)
    ]
    assert sanitize_nightly(nights) == nights


@pytest.mark.issue(1073)
@pytest.mark.parametrize(
    "path,value",
    [
        (("history", 0, "measuredAt"), "2026-11-05T02:00:00"),
        (("history", 0, "measuredAt"), None),
        (("history", 0, "pipeline"), "../1"),
        (("history", 0, "commit"), "main"),
        (("history", 0, "metrics", 0, "value"), "0.62"),
        (("history", 0, "metrics", 0, "met"), "yes"),
        (("history", 0, "metrics", 0, "name"), ""),
        (("history",), "not a list"),
        (("history",), [None]),
    ],
)
def test_47_qa_3_unusable_history_is_dropped_but_the_night_kept(path, value):
    raw = append_history(report(), None)
    target = raw
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert sanitize_nightly(raw) == report()


@pytest.mark.issue(1073)
def test_47_qa_8_more_than_sixty_nights_is_dropped_but_the_night_kept():
    raw = append_history(report(), None)
    raw["history"] = raw["history"] * 61
    assert sanitize_nightly(raw) == report()


def limit_case(reports, case):
    """Write the case's suite reports; each suite's size is a share of MAX_METRICS."""
    sizes = {suite: round(share * MAX_METRICS) for suite, share in case.items()}
    for suite, size in sizes.items():
        metrics = [
            LIMIT["measurement"] | {"name": f"{LIMIT['measurement']['name']} {n}"}
            for n in range(size)
        ]
        report = {"schemaVersion": 1, "suite": suite, "measuredAt": LIMIT["measuredAt"]}
        (reports / f"{suite}.json").write_text(
            json.dumps(report | {"metrics": metrics})
        )
    return sizes


@pytest.mark.issue(1307)
def test_49_qa_45_report_exactly_at_the_limit_is_published_whole(tmp_path):
    sizes = limit_case(tmp_path, LIMIT["cases"]["at_limit"])
    result = collect(tmp_path, list(sizes), ENV, now=NOW)
    assert len(result["metrics"]) == sum(sizes.values()) == MAX_METRICS
    assert {row["state"] for row in result["suites"]} == {"available"}
    assert sanitize_nightly(result) == result


@pytest.mark.issue(1307)
def test_49_qa_46_suite_over_the_limit_is_left_out_and_marked(tmp_path):
    # alpha fits, beta would go over the limit, gamma still fits after beta.
    sizes = limit_case(tmp_path, LIMIT["cases"]["over_limit"])
    result = collect(tmp_path, list(sizes), ENV, now=NOW)
    assert [(row["suite"], row["state"]) for row in result["suites"]] == [
        ("alpha", "available"),
        ("beta", "too_many"),
        ("gamma", "available"),
    ]
    assert result["suites"][1]["measuredAt"] == LIMIT["measuredAt"]
    assert [row["suite"] for row in result["metrics"]] == ["alpha"] * sizes["alpha"] + [
        "gamma"
    ] * sizes["gamma"]
    assert len(result["metrics"]) <= MAX_METRICS
    assert collect(tmp_path, list(sizes), ENV, now=NOW) == result
    assert "Suites without results (too_many): beta" in markdown(result)


@pytest.mark.issue(1307)
def test_49_qa_47_history_night_at_the_new_limit_is_kept(tmp_path):
    sizes = limit_case(tmp_path, LIMIT["cases"]["at_limit"])
    nights = None
    for pipeline in range(300000, 300060):
        tonight = collect(
            tmp_path, list(sizes), ENV | {"CI_PIPELINE_ID": str(pipeline)}
        )
        nights = append_history(tonight, nights)
    assert [len(row["metrics"]) for row in nights["history"]] == [MAX_METRICS] * 60
    assert sanitize_nightly(nights) == nights
    nights["history"][0]["metrics"].append(nights["history"][0]["metrics"][0])
    assert sanitize_nightly(nights)["history"] == []
