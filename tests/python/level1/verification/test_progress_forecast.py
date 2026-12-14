"""First-parent W-T history and deterministic publication forecast contracts."""

import json
import os
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote

import pytest
from scripts.progress_forecast import (
    DEADLINE_AT,
    REPORT,
    TREE_PAGE_SIZE,
    api_report_exists,
    forecast,
    gitlab_history,
    history_ledger,
    local_history,
    progress_snapshot,
    report_tests,
    requirements_forecast,
)

ROOT = Path(__file__).resolve().parents[4]
FIXTURE = json.loads(
    (ROOT / "tests/data/mocks_data/deploy-status/progress.json").read_text()
)
RENUMBERING = json.loads(
    (ROOT / "tests/data/mocks_data/deploy-status/renumbered-progress.json").read_text()
)


def ledger():
    return history_ledger(FIXTURE["snapshots"], "https://gitlab.example.test/project")


def test_unique_ids_reopenings_removals_and_new_ready_tests():
    result = forecast(ledger(), FIXTURE["asOf"], "main-head")
    assert result["weeklyRate"] == 1  # Same ID completes twice in this window.
    assert result["previousWeeklyRate"] == 1
    assert result["weeklyChange"] == 0
    assert result["remaining"] == 2
    assert result["projectedCompletions"] == 1
    assert result["remainingAtDeadline"] == 1
    assert [e["id"] for e in result["groups"]["reopened"]] == ["41-1", "41-3"]
    assert [e["id"] for e in result["groups"]["removed"]] == ["41-4"]
    assert [e["id"] for e in result["groups"]["newCompleted"]] == ["41-6"]
    event = result["groups"]["recent"][0]
    source = result["sources"][event["source"]]
    assert source["commit"] == "complete"
    assert source["at"] == "2026-11-28T12:00:00+00:00"
    assert source["reportUrl"].endswith(f"/complete/{REPORT}")
    assert "renamed_test_one" == event["name"]


def test_legacy_parameter_counts_and_reordered_columns():
    markdown = "| W-T ID | Result | Test function |\n|---|---|---|\n| 41-1 | 3 passed; 9 xfail | one |\n| 41-2 | 11 passed | two |\n| 41-3 | passed (dwell_percentile); xfail (alpha) | three |\n| 41-4 | planned / not run | four |"
    result = report_tests(markdown)
    assert len(result) == 4
    assert [v["status"] for v in result.values()] == [
        "xfailed",
        "xpassed",
        "xfailed",
        "planned / not run",
    ]
    duplicated = markdown + "\n| 41-1 | xfailed | one |"
    assert len(report_tests(duplicated)) == 4
    with pytest.raises(ValueError, match="Conflicting"):
        report_tests(markdown + "\n| 41-1 | xpassed | one |")
    approved = markdown.replace(
        "passed (dwell_percentile); xfail (alpha)",
        "passed (dwell_percentile); 2 xpassed (alpha, beta)",
    )
    assert report_tests(approved)["41-3"]["status"] == "xpassed"
    assert (
        report_tests(markdown.replace("3 passed; 9 xfail", "2 passed, 1 xfail"))[
            "41-1"
        ]["status"]
        == "xfailed"
    )
    for status in (
        "passed (alpha); unknown (beta)",
        "xfail (alpha); nonsense",
        "passed (alpha) extra",
    ):
        with pytest.raises(ValueError, match="Unrecognized report status"):
            report_tests(markdown.replace("3 passed; 9 xfail", status))


def test_parameter_list_completion_is_one_transition():
    first = dict(FIXTURE["snapshots"][0])
    first["report"] = first["report"].replace("2 xfail", "passed (alpha); xfail (beta)")
    second = dict(first, commit="parameter-complete", at="2026-11-05T12:00:00Z")
    second["report"] = first["report"].replace("xfail (beta)", "passed (beta)")
    result = forecast(
        history_ledger([first, second], ""), "2026-11-08T12:00:00Z", "head"
    )
    assert [(event["id"], event["kind"]) for event in result["groups"]["recent"]] == [
        ("41-1", "completed")
    ]
    assert (
        len([event for event in result["events"] if event["kind"] == "completed"]) == 1
    )


def test_known_renumbering_keeps_distinct_tests_and_original_report_rows():
    notebook = (
        ROOT / "tests/data/mocks_data/deploy-status/requirements.md"
    ).read_text()
    snapshots = [dict(s, requirements=notebook) for s in RENUMBERING["snapshots"]]
    project = "https://gitlab.example.test/project"
    history = history_ledger(snapshots, project)
    result = forecast(history, RENUMBERING["asOf"], "complete")

    assert result["weeklyRate"] == 2
    assert not result["groups"]["newCompleted"]
    assert not result["groups"]["removed"]
    assert [row["id"] for row in result["remainingTests"]] == ["46-19"]
    assert [
        (event["id"], result["sources"][event["source"]]["commit"])
        for event in result["groups"]["recent"]
    ] == [("46-244", "interim"), ("46-248", "complete")]
    event = result["groups"]["recent"][0]
    assert event["reportedId"] == "46-143"
    assert event["line"] == 4
    assert result["sources"][event["rowSource"]]["reportUrl"].endswith(
        f"/interim/{REPORT}"
    )

    requirements = requirements_forecast(
        snapshots, history, RENUMBERING["asOf"], project
    )
    assert requirements["currentTestComplete"] == 2
    by_id = {row["id"]: row for row in requirements["requirements"]}
    assert by_id["FR-002"]["directTests"] == ["46-248"]
    assert by_id["FR-003"]["directTests"] == ["46-19"]
    assert by_id["FR-004"]["directTests"] == ["46-244"]
    assert not by_id["FR-002"]["detachedTests"]
    assert not by_id["FR-004"]["detachedTests"]


@pytest.mark.parametrize(
    ("update", "at"),
    [
        (("form_renders", "form_hides"), "2026-11-09T16:00:00Z"),
        (("| #511 | FR-002 |", "| #999 | FR-002 |"), "2026-11-09T16:00:00Z"),
        (("FR-002", "FR-003"), "2026-11-12T12:00:00Z"),
    ],
)
def test_unverified_alias_pauses_forecast_with_safe_coordinates(
    monkeypatch, tmp_path, caplog, update, at
):
    sha = "f" * 40
    snapshot = RENUMBERING["snapshots"][1]
    report = snapshot["report"].replace(*update)
    monkeypatch.setattr(
        "scripts.progress_forecast.local_history",
        lambda *_: (sha, [dict(snapshot, commit=sha, at=at, report=report)]),
    )
    result = progress_snapshot(tmp_path, {})
    assert result["state"] == "unavailable"
    assert result["reasonCode"] == "conflicting_test_id"
    assert "forecast is paused" in result["reason"]
    assert "46-19" in caplog.text
    assert sha in caplog.text
    assert "lines 2 and 3" in caplog.text
    assert "man_down_form" not in caplog.text
    assert sha not in result["reason"]


def test_missing_coverage_and_zero_rate_never_invent_a_finish():
    first = history_ledger(FIXTURE["snapshots"][:1], "")
    short = forecast(first, "2026-11-05T12:00:00Z", "same")
    assert short["state"] == "insufficient_history"
    assert short["weeklyRate"] is None
    assert short["projectedCompletions"] is None
    assert short["remainingAtDeadline"] is None
    zero = forecast(first, "2026-11-09T12:00:00Z", "same")
    assert zero["weeklyRate"] == 0
    assert zero["previousWeeklyRate"] is None
    assert zero["projectedCompletions"] == 0
    assert zero["estimatedFinish"] is None


def test_deadline_floor_capping_and_window_boundaries():
    history = ledger()
    result = forecast(history, DEADLINE_AT, "head")
    assert result["deadlinePassed"]
    assert result["projectedCompletions"] == 0
    assert result["remainingAtDeadline"] == 2
    assert result["chart"]["forecast"] == []
    capped = forecast(history, "2026-11-30T12:00:00Z", "head")
    assert capped["projectedCompletions"] == 2
    boundary = forecast(history, "2026-12-05T12:00:00Z", "head")
    # Nov 28 exactly seven days ago belongs to the previous window.
    assert [e["id"] for e in boundary["groups"]["recent"]] == ["41-1"]
    assert len(boundary["groups"]["previous"]) == 2
    with pytest.raises(ValueError):
        forecast(history, "2026-11-01T12:00:00Z", "head")


def test_invalid_formats_and_partial_imports_fail_closed(tmp_path):
    assert progress_snapshot(tmp_path, {})["state"] == "unavailable"
    broken = [dict(FIXTURE["snapshots"][0], report="| 41-1 | mystery |")]
    with pytest.raises(ValueError):
        history_ledger(broken, "")
    with pytest.raises(ValueError):
        history_ledger(FIXTURE["snapshots"] * 2, "")
    assert (
        report_tests(FIXTURE["snapshots"][0]["report"])["41-3"]["status"] == "xpassed"
    )


def test_gitlab_uses_pinned_first_parent_and_matches_local_ledger():
    class API:
        def get(self, path, query):
            assert path == "repository/commits"
            assert query["first_parent"] == "true"
            assert query["ref_name"] == "pinned-main"
            assert query["order"] == "topo"
            return [
                {"id": s["commit"], "committed_date": s["at"]}
                for s in reversed(FIXTURE["snapshots"])
            ]

        def text(self, path):
            assert REPORT in unquote(path)
            sha = path.split("?ref=")[1]
            if sha == "pinned-main":
                sha = FIXTURE["snapshots"][-1]["commit"]
            return next(s["report"] for s in FIXTURE["snapshots"] if s["commit"] == sha)

    imported = gitlab_history(API(), "pinned-main")
    assert history_ledger(imported, "") == history_ledger(FIXTURE["snapshots"], "")


def test_main_integration_time_not_feature_author_date(tmp_path):
    def run(*args, at="2026-11-01T12:00:00Z"):
        return subprocess.check_output(
            ["git", "-C", str(tmp_path), *args],
            text=True,
            env={**os.environ, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at},
            stderr=subprocess.DEVNULL,
        ).strip()

    run("init", "-b", "main")
    run("config", "user.name", "Fictional Test")
    run("config", "user.email", "test@example.test")
    report = tmp_path / REPORT
    report.parent.mkdir(parents=True)
    report.write_text(FIXTURE["snapshots"][0]["report"])
    run("add", ".")
    run("commit", "-m", "baseline")
    run("switch", "-c", "feature")
    report.write_text(report.read_text().replace("2 xfail", "passed"))
    run("commit", "-am", "complete on branch", at="2026-11-02T12:00:00Z")
    run("switch", "main")
    run("merge", "--no-ff", "feature", "-m", "integrate", at="2026-11-05T12:00:00Z")
    commit, snapshots = local_history(tmp_path, "main")
    result = forecast(history_ledger(snapshots, ""), "2026-11-10T12:00:00Z", commit)
    assert result["weeklyRate"] == 1
    source = result["sources"][result["groups"]["recent"][0]["source"]]
    assert source["at"] == "2026-11-05T12:00:00+00:00"
    assert source["commit"] == commit


def test_pages_uses_full_checkout_at_pipeline_commit(tmp_path):
    from scripts.progress_forecast import REQUIREMENT_SOURCE

    def run(*args, at="2026-11-01T12:00:00Z"):
        return subprocess.check_output(
            [
                "git",
                "-C",
                str(tmp_path),
                "-c",
                "user.name=Fictional Test",
                "-c",
                "user.email=test@example.test",
                *args,
            ],
            text=True,
            env={**os.environ, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at},
            stderr=subprocess.DEVNULL,
        ).strip()

    run("init", "-b", "main")
    report = tmp_path / REPORT
    notebook = tmp_path / REQUIREMENT_SOURCE
    report.parent.mkdir(parents=True)
    notebook.parent.mkdir(parents=True)
    report.write_text(FIXTURE["snapshots"][0]["report"])
    notebook.write_text(
        (ROOT / "tests/data/mocks_data/deploy-status/requirements.md").read_text()
    )
    run("add", ".")
    run("commit", "-m", "baseline")
    report.write_text(report.read_text().replace("2 xfail", "passed"))
    run("commit", "-am", "pipeline snapshot", at="2026-11-05T12:00:00Z")
    pipeline_commit = run("rev-parse", "HEAD")
    report.write_text("Broken future report")
    notebook.write_text("Broken future notebook")
    run("commit", "-am", "later main", at="2026-11-06T12:00:00Z")
    run("checkout", "--detach", pipeline_commit)

    class JobTokenAPI:
        def get(self, path):
            assert path == f"repository/commits/{pipeline_commit}"
            return {}

    result = progress_snapshot(
        tmp_path,
        {
            "CI_COMMIT_BRANCH": "main",
            "CI_COMMIT_SHA": pipeline_commit,
            "DEPLOY_STATUS_HISTORY_FROM_CHECKOUT": "true",
        },
        api=JobTokenAPI(),
        as_of="2026-11-10T12:00:00Z",
    )
    assert result["commit"] == pipeline_commit
    assert result["state"] == result["requirements"]["state"] == "available"
    assert result["weeklyRate"] == 1


def test_same_inputs_produce_identical_report_data_and_embedded_ui(tmp_path):
    from scripts.deploy_status import write_site
    from scripts.status_publication import SUMMARY_FIELDS

    assert "progress" in SUMMARY_FIELDS
    result = forecast(ledger(), FIXTURE["asOf"], "main-head")
    assert result == forecast(ledger(), FIXTURE["asOf"], "main-head")
    # The published ledger alone is sufficient to reproduce the calculation.
    published_ledger = {key: result[key] for key in ("sources", "events", "tests")}
    assert forecast(published_ledger, result["asOf"], result["commit"]) == result
    write_site({"progress": result}, tmp_path)
    summary = json.loads((tmp_path / "summary.json").read_text())
    html = (tmp_path / "index.html").read_text()
    embedded = html.split('<script id="status-data" type="application/json">')[1].split(
        "</script>"
    )[0]
    assert json.loads(embedded)["progress"] == summary["progress"] == result


def test_scope_cap_plateaus_at_the_original_pace():
    result = forecast(ledger(), "2026-11-30T12:00:00Z", "main-head")
    projection = result["chart"]["forecast"]
    assert len(projection) == 3
    assert projection[1]["at"] == result["estimatedFinish"]
    assert projection[1]["completed"] == projection[2]["completed"]
    assert projection[2]["at"] == DEADLINE_AT


def test_removal_has_a_valid_prior_row_and_restoration_is_not_new_completion():
    snapshots = FIXTURE["snapshots"][:3]
    restored = dict(FIXTURE["snapshots"][2])
    restored.update(commit="restored", at="2026-11-29T12:00:00Z")
    restored["report"] += "\n| 41-4 | test_four | FR-004 | xpassed |"
    history = history_ledger([*snapshots, restored], "")
    result = forecast(history, "2026-12-01T12:00:00Z", "head")
    assert [e["id"] for e in result["groups"]["newCompleted"]] == ["41-6"]
    assert [e["id"] for e in result["groups"]["restored"]] == ["41-4"]
    assert [e["id"] for e in result["groups"]["recent"]] == ["41-2", "41-1"]
    removed = result["groups"]["removed"][0]
    assert history["sources"][removed["rowSource"]]["commit"] == "previous"
    assert history["sources"][removed["source"]]["commit"] == "complete"


def test_published_forecast_enriches_commit_bound_ci_and_survives_ci_gaps():
    class API:
        def get(self, path, query=None):
            if path == "repository/commits":
                return [
                    {"id": s["commit"], "committed_date": s["at"]}
                    for s in reversed(FIXTURE["snapshots"])
                ]
            if path.endswith("/complete"):
                return {
                    "last_pipeline": {
                        "id": 123,
                        "status": "success",
                        "sha": "complete",
                        "web_url": "https://gitlab.example.test/pipelines/123",
                    }
                }
            raise ValueError("CI evidence unavailable")

        def text(self, path):
            sha = path.split("?ref=")[1]
            if sha == "pinned-main":
                sha = FIXTURE["snapshots"][-1]["commit"]
            return next(s["report"] for s in FIXTURE["snapshots"] if s["commit"] == sha)

    result = progress_snapshot(
        ROOT,
        {"CI_COMMIT_SHA": "pinned-main", "CI_COMMIT_BRANCH": "main"},
        api=API(),
        as_of=FIXTURE["asOf"],
    )
    assert result["weeklyRate"] == 1
    ci = result["sources"][result["groups"]["recent"][0]["source"]]["ci"]
    assert ci["id"] == 123
    assert (
        ci["scope"] == "Commit pipeline metadata; individual test result not verified."
    )
    assert result["sources"][1]["ci"]["state"] == "unavailable"


def test_unexpected_404_cannot_fabricate_removals():
    class API:
        def get(self, path, query=None):
            if path == "repository/commits":
                return [
                    {"id": s["commit"], "committed_date": s["at"]}
                    for s in reversed(FIXTURE["snapshots"])
                ]
            if path == "repository/tree":
                assert query["ref"] == "previous"
                return [{"path": REPORT, "type": "blob"}]
            raise ValueError("not needed")

        def text(self, path):
            sha = path.split("?ref=")[1]
            if sha == "previous":
                raise HTTPError(path, 404, "transient", None, None)
            if sha == "pinned-main":
                sha = "recomplete"
            return next(s["report"] for s in FIXTURE["snapshots"] if s["commit"] == sha)

    result = progress_snapshot(
        ROOT,
        {"CI_COMMIT_SHA": "pinned-main", "CI_COMMIT_BRANCH": "main"},
        api=API(),
        as_of=FIXTURE["asOf"],
    )
    assert result["state"] == "unavailable"
    assert result["reasonCode"] == "report_read_failed"
    assert "transient" not in result["reason"]


def test_verified_report_deletion_and_restoration():
    snapshots = [
        FIXTURE["snapshots"][0],
        dict(FIXTURE["snapshots"][1], report=None),
        FIXTURE["snapshots"][2],
    ]

    class API:
        def get(self, path, query=None):
            if path == "repository/commits":
                return [
                    {"id": s["commit"], "committed_date": s["at"]}
                    for s in reversed(snapshots)
                ]
            if path == "repository/tree":
                assert query["ref"] == "previous"
                return []
            raise ValueError("not needed")

        def text(self, path):
            sha = path.split("?ref=")[1]
            if sha == "previous":
                raise HTTPError(path, 404, "deleted", None, None)
            if sha == "pinned-main":
                sha = "complete"
            return next(s["report"] for s in snapshots if s["commit"] == sha)

    history = history_ledger(gitlab_history(API(), "pinned-main"), "")
    assert (
        len([event for event in history["events"] if event["kind"] == "removed"]) == 5
    )
    assert (
        len([event for event in history["events"] if event["kind"] == "restored"]) == 4
    )
    assert not [event for event in history["events"] if event["kind"] == "completed"]


def test_git_show_failure_needs_tree_proof(monkeypatch, tmp_path):
    from scripts import progress_forecast

    presence = {"removed": False}
    reports = {
        "baseline": FIXTURE["snapshots"][0]["report"],
        "restored": FIXTURE["snapshots"][2]["report"],
    }

    def fake_git(repo, *args):
        if args == ("rev-parse", "--is-shallow-repository"):
            return "false"
        if args[:2] == ("rev-parse", "--verify"):
            return "restored"
        if args[0] == "log":
            return "baseline 2026-11-01T12:00:00Z\nremoved 2026-11-25T12:00:00Z\nrestored 2026-11-28T12:00:00Z"
        if args[0] == "show":
            sha = args[1].split(":")[0]
            if sha == "removed":
                raise subprocess.CalledProcessError(1, args)
            return reports[sha]
        if args[0] == "ls-tree":
            return f"100644 blob fictional\t{REPORT}" if presence["removed"] else ""
        raise AssertionError(args)

    monkeypatch.setattr(progress_forecast, "git", fake_git)
    _, snapshots = local_history(tmp_path, "main")
    assert [snapshot["report"] is None for snapshot in snapshots] == [
        False,
        True,
        False,
    ]
    presence["removed"] = True
    with pytest.raises(ValueError, match="report_read_failed"):
        local_history(tmp_path, "main")


def test_pinned_head_must_match_last_imported_report():
    class API:
        def get(self, path, query=None):
            if path == "repository/commits":
                return [
                    {"id": s["commit"], "committed_date": s["at"]}
                    for s in reversed(FIXTURE["snapshots"])
                ]
            raise ValueError("not needed")

        def text(self, path):
            sha = path.split("?ref=")[1]
            if sha == "pinned-main":
                return FIXTURE["snapshots"][0]["report"]
            return next(s["report"] for s in FIXTURE["snapshots"] if s["commit"] == sha)

    result = progress_snapshot(
        ROOT,
        {"CI_COMMIT_SHA": "pinned-main", "CI_COMMIT_BRANCH": "main"},
        api=API(),
        as_of=FIXTURE["asOf"],
    )
    assert result["reasonCode"] == "head_report_mismatch"


def test_pinned_tree_pagination_duplicate_and_limit():
    names = [f"docs/test-report/fictional-{n:04d}.md" for n in range(TREE_PAGE_SIZE)]

    class API:
        def __init__(self, second):
            self.second = second
            self.pages = []

        def get(self, path, query=None):
            assert path == "repository/tree"
            assert query["ref"] == "pinned-sha"
            self.pages.append(query["page"])
            paths = (
                names
                if query["page"] == 1
                else self.second
                if query["page"] == 2
                else []
            )
            return [{"path": name, "type": "blob"} for name in paths]

    two = API([REPORT])
    assert api_report_exists(two, "pinned-sha")
    assert two.pages == [1, 2]
    duplicate = API(names)
    with pytest.raises(ValueError, match="report_tree_unverified"):
        api_report_exists(duplicate, "pinned-sha")

    class Endless(API):
        def get(self, path, query=None):
            return [
                {"path": f"docs/test-report/{query['page']}-{n}"}
                for n in range(TREE_PAGE_SIZE)
            ]

    class ExactLimit(Endless):
        def get(self, path, query=None):
            return super().get(path, query) if query["page"] <= 20 else []

    assert not api_report_exists(ExactLimit([]), "pinned-sha")
    with pytest.raises(ValueError, match="report_tree_limit"):
        api_report_exists(Endless([]), "pinned-sha")


def test_uncapped_capacity_is_additional_work_and_preserves_scope_limit():
    history = history_ledger(FIXTURE["snapshots"][:3], "")
    result = forecast(history, "2026-11-28T12:00:00Z", "head")
    assert result["weeklyRate"] == 2
    assert result["remaining"] == 1
    assert result["projectedCompletions"] == 1
    assert result["remainingAtDeadline"] == 0
    assert result["capacityCompletions"] == 3
    assert result["chart"]["capacity"] == [
        {"at": result["asOf"], "completed": 0},
        {"at": DEADLINE_AT, "completed": 3},
    ]
    assert result["chart"]["forecast"][-1]["completed"] == 3


def test_capacity_handles_missing_history_zero_pace_deadline_and_empty_scope():
    first = history_ledger(FIXTURE["snapshots"][:1], "")
    short = forecast(first, "2026-11-05T12:00:00Z", "head")
    assert short["capacityCompletions"] is None
    assert short["chart"]["capacity"] == []
    zero = forecast(first, "2026-11-09T12:00:00Z", "head")
    assert zero["capacityCompletions"] == 0
    for at in (DEADLINE_AT, "2026-12-20T12:00:00Z"):
        expired = forecast(ledger(), at, "head")
        assert expired["capacityCompletions"] == 0
        assert expired["chart"]["capacity"] == []
    completed = dict(FIXTURE["snapshots"][-1])
    completed.update(commit="all-completed", at="2026-12-04T12:00:00Z")
    completed["report"] = completed["report"].replace("xfailed", "xpassed")
    result = forecast(
        history_ledger([*FIXTURE["snapshots"], completed], ""),
        "2026-12-05T12:00:00Z",
        "head",
    )
    assert result["remaining"] == 0
    assert result["projectedCompletions"] == 0
    assert result["capacityCompletions"] > 0
    assert result["chart"]["forecast"] == []
    assert result["chart"]["capacity"][-1]["completed"] == result["capacityCompletions"]
