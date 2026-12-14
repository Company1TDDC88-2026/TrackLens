"""Development overview: preserve outcomes and evidence without invented success."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from scripts.deploy_status import (
    API_ERRORS,
    GitLab,
    api_snapshot,
    artifact_jobs,
    build,
    check_publication,
    playwright_tests,
    summarize,
)

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/mocks_data/deploy-status"


@pytest.fixture
def exported(tmp_path):
    output = tmp_path / "outcomes.json"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pytest,sys; from tests.ci.status_report import StatusReporter; "
            "sys.exit(pytest.main(sys.argv[2:], plugins=[StatusReporter(sys.argv[1])]))",
            str(output),
            str(DATA / "outcomes.py"),
            "-c",
            str(ROOT / "pyproject.toml"),
            "--noconftest",
            "-q",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    return json.loads(output.read_text())


def test_reporter_preserves_xfail_strict_xpass_and_parameter_ids(exported):
    tests = {t["id"].split("::")[-1]: t for t in exported["tests"]}
    assert tests["test_expected_failure"]["status"] == "xfailed"
    assert tests["test_expected_failure"]["issues"] == ["320"]
    assert tests["test_unexpected_pass"]["status"] == "xpassed"
    assert tests["test_parameters[1]"]["status"] == "passed"
    assert tests["test_parameters[2]"]["status"] == "passed"
    assert tests["test_not_implemented"]["status"] == "xfailed"
    assert tests["test_skip"]["status"] == "skipped"
    assert tests["test_failure"]["status"] == "failed"
    assert tests["test_setup_error"]["status"] == "error"
    assert tests["test_teardown_error"]["status"] == "error"
    assert "fictional private" not in json.dumps(exported)
    assert "fictional captured" not in json.dumps(exported)


def test_playwright_retries_count_once_and_expected_status_is_preserved():
    tests = playwright_tests(json.loads((DATA / "playwright.json").read_text()))
    assert [t["status"] for t in tests] == [
        "xfailed",
        "passed",
        "xpassed",
        "skipped",
        "not_run",
    ]
    assert tests[0]["issues"] == ["320"]
    assert tests[1]["flaky"] and tests[1]["attempts"] == 2


def test_vitest_report_is_visible_with_issue_ids_and_actual_outcomes(tmp_path):
    report = tmp_path / "ui-fast/junit.xml"
    report.parent.mkdir()
    report.write_bytes((DATA / "vitest.xml").read_bytes())
    summary = summarize(tmp_path, {})
    source = next(s for s in summary["sources"] if s["job"] == "ui-fast-test")
    assert source["state"] == "available"
    assert source["level"] == "1"
    records = summary["tests"]
    assert [t["status"] for t in records] == ["passed", "failed", "skipped"]
    assert records[0]["issues"] == ["106"]
    assert records[0]["component"] == "frontend"
    assert records[1]["reason"] == "unexpected draft state"
    assert records[2]["attempts"] == 0


@pytest.mark.parametrize(
    "data",
    ["<testsuites>", '<testsuites tests="0" failures="0" errors="0"/>'],
)
def test_invalid_or_empty_vitest_report_is_not_available(tmp_path, data):
    report = tmp_path / "ui-fast/junit.xml"
    report.parent.mkdir()
    report.write_text(data)
    summary = summarize(tmp_path, {})
    source = next(s for s in summary["sources"] if s["job"] == "ui-fast-test")
    assert source["state"] == "invalid"
    assert source["counts"] is None
    assert not summary["pipeline"]["reportsComplete"]


def test_missing_reports_are_unknown_not_zero(tmp_path):
    summary = summarize(tmp_path, {})
    assert summary["counts"] is None
    assert not summary["pipeline"]["complete"]
    assert all(s["state"] == "missing" for s in summary["sources"])
    assert summary["disabledLevels"] == ["4"]


def test_issue_reruns_are_not_in_totals_and_wrong_pipeline_is_rejected(
    tmp_path, exported
):
    (tmp_path / "status").mkdir()
    exported.update(pipelineId="12", commit="abc")
    for name in ("python-unit", "python-issue", "python-level2"):
        (tmp_path / "status" / f"{name}.json").write_text(json.dumps(exported))
    env = {"CI_PIPELINE_ID": "12", "CI_COMMIT_SHA": "abc"}
    summary = summarize(tmp_path, env)
    assert sum(summary["counts"].values()) == 2 * len(exported["tests"])
    assert len(summary["issueChecks"]) == len(exported["tests"])
    exported["pipelineId"] = "11"
    (tmp_path / "status/python-unit.json").write_text(json.dumps(exported))
    summary = summarize(tmp_path, env)
    assert summary["sources"][0]["state"] == "invalid"
    assert sum(summary["counts"].values()) == len(exported["tests"])


def test_page_escapes_embedded_test_data_and_runs_without_fetch(tmp_path, exported):
    reports = tmp_path / "reports/status"
    reports.mkdir(parents=True)
    exported["tests"][0]["reason"] = "</script><script>alert('test')</script>"
    (reports / "python-unit.json").write_text(json.dumps(exported))
    output = tmp_path / "site"
    summary = build(reports.parent, output, {})
    html = (output / "index.html").read_text()
    assert "</script><script>alert" not in html
    assert "\\u003c/script\\u003e" in html
    assert "__STATUS_DATA__" not in html
    assert json.loads((output / "summary.json").read_text()) == summary
    assert "fetch(" not in (output / "app.js").read_text()


def test_api_denial_keeps_reports_and_excludes_credentials(monkeypatch):
    def denied(*args, **kwargs):
        raise OSError("fictional secret must not leak")

    monkeypatch.setattr(GitLab, "get", denied)
    jobs, deployment, notices = api_snapshot({})
    assert jobs == [] and deployment is None and len(notices) == 2
    assert "fictional secret" not in json.dumps(notices)


def test_deployment_digest_comes_from_deployed_pipeline_and_latest_job(monkeypatch):
    def get(self, path, query=None):
        if path == "pipelines/12/jobs":
            return [
                {"id": 1, "name": "build", "status": "failed"},
                {"id": 2, "name": "build", "status": "success"},
            ]
        if path == "deployments":
            return [
                {
                    "sha": "old-deployed-commit",
                    "environment": {},
                    "deployable": {"pipeline": {"id": 8}},
                }
            ]
        if path == "pipelines/8/jobs":
            return [{"id": 77, "name": "build", "status": "success"}]
        assert path == "jobs/77/artifacts/build-metadata.json"
        return {"containerimage.digest": "sha256:deployed"}

    monkeypatch.setattr(GitLab, "get", get)
    jobs, deployment, notices = api_snapshot({"CI_PIPELINE_ID": "12"})
    assert len(jobs) == 1 and jobs[0]["status"] == "success"
    assert deployment["commit"] == "old-deployed-commit"
    assert deployment["imageRef"] == "sha256:deployed"
    assert not notices


@pytest.mark.parametrize("latest", [11, 12, 13])
def test_publication_rejects_stale_snapshots(monkeypatch, latest):
    monkeypatch.setattr(GitLab, "get", lambda *a, **k: [{"id": latest}])
    env = {"CI_PIPELINE_ID": "12", "CI_DEFAULT_BRANCH": "main"}
    if latest == 12:
        check_publication(env)
    else:
        with pytest.raises(ValueError):
            check_publication(env)


@pytest.mark.parametrize("include_retried", [False, True])
def test_job_api_paginates(monkeypatch, include_retried):
    pages = []

    def get(self, path, query=None):
        assert path == "pipelines/12/jobs"
        assert query.get("include_retried") == ("true" if include_retried else None)
        pages.append(query["page"])
        return [{"id": 1}] * 100 if query["page"] == 1 else [{"id": 2}]

    monkeypatch.setattr(GitLab, "get", get)
    assert len(GitLab({}).jobs("12", include_retried=include_retried)) == 101
    assert pages == [1, 2]


@pytest.mark.parametrize("raw", ["invalid JSON", '{"suites":[null]}'])
@pytest.mark.parametrize("shard", [1, 2])
def test_corrupt_ui_reports_remain_visible_without_breaking_page(tmp_path, raw, shard):
    report = tmp_path / f"ui/shard-{shard}/ui-results.json"
    report.parent.mkdir(parents=True)
    report.write_text(raw)
    summary = summarize(tmp_path, {})
    assert summary["sources"][2 + shard]["state"] == "invalid"
    assert summary["counts"] is None


@pytest.fixture
def ui_shards(tmp_path):
    report = json.loads((DATA / "playwright.json").read_text())
    specs = report["suites"][0]["specs"]
    for index, selected in enumerate((specs[:2], specs[2:]), 1):
        report["suites"][0]["specs"] = selected
        target = tmp_path / f"ui/shard-{index}/ui-results.json"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps(report))
    return tmp_path


def test_ui_shards_aggregate_once_and_keep_individual_job_outcomes(ui_shards):
    jobs = [
        {"id": 11, "name": "ui-level2-test 1/2", "status": "success"},
        {"id": 12, "name": "ui-level2-test 2/2", "status": "failed"},
    ]
    summary = summarize(ui_shards, {}, jobs=jobs)
    expected = playwright_tests(json.loads((DATA / "playwright.json").read_text()))
    assert {t["id"] for t in summary["tests"]} == {t["id"] for t in expected}
    assert len(summary["tests"]) == len(expected)
    assert summary["counts"] == {
        status: sum(t["status"] == status for t in expected)
        for status in summary["counts"]
    }
    assert summary["tests"][1]["flaky"]
    assert summary["tests"][1]["attempts"] == 2
    sources = [s for s in summary["sources"] if s["job"].startswith("ui-level2-test")]
    assert [s["state"] for s in sources] == ["available", "available"]
    assert [s["jobStatus"] for s in sources] == ["success", "failed"]


def test_overlapping_ui_shards_are_invalid_and_never_count_twice(ui_shards):
    first = ui_shards / "ui/shard-1/ui-results.json"
    (ui_shards / "ui/shard-2/ui-results.json").write_bytes(first.read_bytes())
    summary = summarize(ui_shards, {})
    assert len(summary["tests"]) == 2
    assert summary["sources"][3]["state"] == "available"
    assert summary["sources"][4]["state"] == "invalid"
    assert not summary["pipeline"]["complete"]


def test_local_full_ui_report_remains_supported(tmp_path):
    (tmp_path / "ui-results.json").write_bytes((DATA / "playwright.json").read_bytes())
    summary = summarize(tmp_path, {})
    sources = [s for s in summary["sources"] if s["job"].startswith("ui-level2-test")]
    assert len(sources) == 1
    assert sources[0]["job"] == "ui-level2-test"
    assert sources[0]["state"] == "available"
    assert len(summary["tests"]) == 5


@pytest.mark.parametrize("env", [{"CI": "true"}, {"CI_PIPELINE_ID": "12"}])
def test_ci_never_substitutes_a_full_report_for_both_mandatory_shards(tmp_path, env):
    (tmp_path / "ui-results.json").write_bytes((DATA / "playwright.json").read_bytes())
    summary = summarize(tmp_path, env)
    sources = [s for s in summary["sources"] if s["job"].startswith("ui-level2-test")]
    assert [s["job"] for s in sources] == [
        "ui-level2-test 1/2",
        "ui-level2-test 2/2",
    ]
    assert all(s["state"] == "missing" for s in sources)
    assert summary["counts"] is None
    assert not summary["pipeline"]["complete"]


@pytest.mark.parametrize("missing", [1, 2])
def test_either_ui_shard_is_required_for_complete_evidence(ui_shards, missing):
    import shutil

    for name in ("python-unit", "python-level2", "python-level3"):
        target = ui_shards / f"status/{name}.json"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(DATA / "overview/status/python-unit.json", target)
    shutil.copyfile(DATA / "playwright.json", ui_shards / "deployed-ui-results.json")
    (ui_shards / "ui-fast").mkdir()
    shutil.copyfile(DATA / "vitest.xml", ui_shards / "ui-fast/junit.xml")
    assert summarize(ui_shards, {})["pipeline"]["complete"]
    (ui_shards / f"ui/shard-{missing}/ui-results.json").unlink()
    summary = summarize(ui_shards, {})
    assert not summary["pipeline"]["complete"]
    sources = [s for s in summary["sources"] if s["job"].startswith("ui-level2-test")]
    assert sources[missing - 1]["state"] == "missing"
    assert sources[2 - missing]["state"] == "available"


def test_expected_failure_does_not_hide_browser_timeout():
    report = json.loads((DATA / "playwright.json").read_text())
    test = report["suites"][0]["specs"][0]["tests"][0]
    test["results"] = [{"status": "timedOut"}]
    assert playwright_tests(report)[0]["status"] == "failed"


def test_job_artifacts_survive_api_denial_and_reject_other_pipelines(tmp_path):
    jobs = tmp_path / "status/jobs"
    jobs.mkdir(parents=True)
    for job_id, pipeline, status in (
        (1, "12", "failed"),
        (2, "12", "success"),
        (3, "11", "failed"),
    ):
        (jobs / f"{job_id}.txt").write_text(
            f"pipelineId={pipeline}\ncommit=abc\nid={job_id}\n"
            f"name=build\nstage=build\nstatus={status}\nweb_url=https://example.test/job\n"
        )
    env = {"CI_PIPELINE_ID": "12", "CI_COMMIT_SHA": "abc"}
    assert artifact_jobs(tmp_path, env)[0]["id"] == 2
    summary = summarize(tmp_path, env)
    assert summary["pipeline"]["jobs"][0]["status"] == "success"


def test_coverage_reports_counters_and_rejects_foreign_evidence(tmp_path):
    import shutil

    from scripts.deployment_details import coverage_snapshot

    assert coverage_snapshot(tmp_path, {})["state"] == "missing"
    shutil.copytree(DATA / "overview/coverage", tmp_path / "coverage")
    result = coverage_snapshot(tmp_path, {})
    assert result["lines"] == {"covered": 80, "total": 100, "percent": 80.0}
    assert result["branches"]["percent"] == 50.0
    assert coverage_snapshot(tmp_path, {"CI_COMMIT_SHA": "other"})["state"] == "invalid"
    assert (
        coverage_snapshot(tmp_path, {"CI_PIPELINE_ID": "other"})["state"] == "invalid"
    )
    xml = tmp_path / "coverage/cobertura.xml"
    xml.write_text(xml.read_text().replace('lines-covered="80"', 'lines-covered="101"'))
    assert coverage_snapshot(tmp_path, {})["state"] == "invalid"


def test_zero_coverage_is_distinct_from_absent_instrumentation(tmp_path):
    import shutil

    from scripts.deployment_details import coverage_snapshot

    shutil.copytree(DATA / "overview/coverage", tmp_path / "coverage")
    xml = tmp_path / "coverage/cobertura.xml"
    xml.write_text(
        xml.read_text()
        .replace('lines-covered="80"', 'lines-covered="0"')
        .replace(
            'branches-covered="10" branches-valid="20"',
            'branches-covered="0" branches-valid="0"',
        )
    )
    result = coverage_snapshot(tmp_path, {})
    assert result["lines"]["percent"] == 0
    assert result["branches"]["percent"] is None
    metadata = tmp_path / "coverage/metadata.json"
    raw = json.loads(metadata.read_text())
    raw["job"] = "python-issue-test"
    metadata.write_text(json.dumps(raw))
    assert coverage_snapshot(tmp_path, {})["state"] == "invalid"


def test_health_requires_actual_authenticated_check_evidence():
    from scripts.deployment_details import operational_snapshot

    class API:
        def text(self, path):
            assert path == "jobs/10/trace"
            return "deploy.sh: https://staging.example.test asks for the password, http redirects to https, and /health answers behind it\nfictional-secret"

        def get(self, path, query=None):
            if path == "issues":
                return [
                    {
                        "iid": 123,
                        "title": "Example bug",
                        "web_url": "https://example.test/123",
                        "description": "fictional-secret",
                    }
                ]
            return [
                {
                    "iid": 99,
                    "title": "Example MR",
                    "web_url": "https://example.test/99",
                    "state": "merged",
                    "description": "fictional-secret",
                }
            ]

    deployment = {
        "jobId": 10,
        "commit": "abc",
        "environment": "staging",
        "url": "https://staging.example.test",
        "finishedAt": "2026-10-16T10:00:00+00:00",
    }
    result = operational_snapshot(API(), deployment, (OSError,))
    assert result["health"]["state"] == "passed"
    assert result["health"]["checkedAt"] == deployment["finishedAt"]
    assert result["health"]["checks"]["api"]["state"] == "passed"
    assert result["health"]["checks"]["api"]["provenance"]["commit"] == "abc"
    assert result["issues"][0]["iid"] == 123
    assert result["mergeRequests"][0]["iid"] == 99
    assert "fictional-secret" not in json.dumps(result)
    deployment["url"] = "https://another.example.test"
    assert (
        operational_snapshot(API(), deployment, (OSError,))["health"]["state"]
        == "unavailable"
    )


def test_operational_api_failure_remains_unknown():
    from scripts.deployment_details import operational_snapshot

    class Denied:
        def get(self, *args, **kwargs):
            raise OSError("fictional-secret")

        text = get

    result = operational_snapshot(Denied(), {"jobId": 1, "commit": "abc"}, (OSError,))
    assert result == {
        "health": {
            "state": "unavailable",
            "checkedAt": None,
            "checks": result["health"]["checks"],
        },
        "issues": None,
        "mergeRequests": [],
    }
    assert all(c["state"] == "unknown" for c in result["health"]["checks"].values())


def test_additive_contract_preserves_legacy_reports_and_unknown_metadata(tmp_path):
    summary = build(
        DATA / "overview", tmp_path, {}, feature_config=tmp_path / "missing.json"
    )
    assert summary["schemaVersion"] == 1
    assert summary["counts"]["passed"] == 2
    assert summary["features"]["state"] == "unknown"
    assert summary["features"]["items"] == []
    assert summary["history"]["state"] == "unknown"
    assert summary["history"]["entries"] == []
    assert summary["sprint"]["state"] == "not_configured"
    assert summary["sprint"]["evidence"]["state"] == "unknown"
    assert summary["issueMetadata"]["state"] == "unknown"
    assert [i["iid"] for i in summary["issueMetadata"]["items"]] == [
        "280",
        "320",
        "321",
    ]
    for issue in summary["issueMetadata"]["items"]:
        assert all(
            issue[key] is None for key in ("title", "impact", "owner", "nextStep")
        )
        assert issue["metadata"]["provenance"]["source"] is None
        assert issue["testSources"] == ["status/python-unit.json"]
    for test in summary["tests"]:
        assert test["provenance"] == {
            "source": "status/python-unit.json",
            "observedAt": None,
            "commit": None,
            "environment": None,
        }


def test_reporter_adds_measurement_time_without_requiring_it_in_older_reports(exported):
    measured = datetime.fromisoformat(exported["generatedAt"])
    assert measured.tzinfo is not None
    assert measured.utcoffset().total_seconds() == 0


def test_report_provenance_does_not_invent_time_or_commit(tmp_path):
    raw = json.loads((DATA / "overview/status/python-unit.json").read_text())
    fixture = json.loads((DATA / "evidence.json").read_text())
    report = tmp_path / "status/python-unit.json"
    report.parent.mkdir()
    raw.update(commit=fixture["pipelineCommit"], generatedAt=fixture["validTime"])
    for timestamp in [fixture["validTime"], *fixture["invalidTimes"]]:
        raw["generatedAt"] = timestamp
        report.write_text(json.dumps(raw))
        result = summarize(tmp_path, {"CI_COMMIT_SHA": fixture["pipelineCommit"]})
        assert result["sources"][0]["state"] == "available"
        assert result["tests"][0]["provenance"]["observedAt"] == (
            timestamp if timestamp == fixture["validTime"] else None
        )
        assert result["tests"][0]["provenance"]["commit"] == fixture["pipelineCommit"]
        assert result["tests"][0]["provenance"]["environment"] is None


def test_playwright_report_time_is_optional_and_never_inherits_pipeline_commit(
    tmp_path,
):
    raw = json.loads((DATA / "playwright.json").read_text())
    fixture = json.loads((DATA / "evidence.json").read_text())
    report = tmp_path / "deployed-ui-results.json"
    for timestamp in [fixture["validTime"], *fixture["invalidTimes"]]:
        raw["stats"] = {"startTime": timestamp}
        report.write_text(json.dumps(raw))
        result = summarize(tmp_path, {"CI_COMMIT_SHA": fixture["pipelineCommit"]})
        assert result["sources"][-1]["state"] == "available"
        assert sum(result["counts"].values()) == 5
        assert result["tests"][0]["provenance"] == {
            "source": "deployed-ui-results.json",
            "observedAt": timestamp if timestamp == fixture["validTime"] else None,
            "commit": None,
            "environment": None,
        }


def test_historical_health_keeps_its_own_deployed_version_and_valid_time():
    from scripts.deployment_details import health_checks

    fixture = json.loads((DATA / "evidence.json").read_text())
    deployment = fixture["deployment"]
    checks = health_checks(deployment, verified=True)
    for check in checks.values():
        assert check["state"] == "passed"
        assert check["scope"] == "deployment"
        assert check["provenance"] == {
            "source": "jobs/10/trace",
            "observedAt": deployment["finishedAt"],
            "commit": deployment["commit"],
            "environment": "staging",
        }
        assert check["provenance"]["commit"] != fixture["pipelineCommit"]
    for timestamp in fixture["invalidTimes"]:
        invalid = {**deployment, "finishedAt": timestamp}
        assert all(
            c["state"] == "unknown" for c in health_checks(invalid, True).values()
        )
    for field, value in (
        ("commit", None),
        ("environment", None),
        ("environment", "other"),
    ):
        invalid = {**deployment, field: value}
        assert all(
            c["state"] == "unknown" for c in health_checks(invalid, True).values()
        )
    assert all(c["state"] == "unknown" for c in health_checks(deployment).values())


def test_issue_metadata_is_optional_allowlisted_and_failure_isolated(tmp_path):
    from scripts.deployment_details import issue_snapshot

    fixture = json.loads((DATA / "issues.json").read_text())
    summary = build(DATA / "overview", tmp_path, {})

    class API:
        def get(self, path, query):
            assert path == "issues"
            assert query["iids[]"] == ["280", "320", "321"]
            assert query["state"] == "all" and query["scope"] == "all"
            return list(fixture["rows"].values())

    result = issue_snapshot(summary["tests"], API(), API_ERRORS)
    assert result["state"] == "partial"
    issues = {item["iid"]: item for item in result["items"]}
    assert issues["280"]["title"] == fixture["rows"]["280"]["title"]
    assert issues["280"]["owner"] == "@example-owner"
    assert issues["280"]["issueState"] == "closed"
    assert issues["280"]["impact"] is None
    assert issues["280"]["nextStep"] is None
    context = issues["280"]["metadata"]["provenance"]
    assert context["source"].startswith("issues?iids%5B%5D=280")
    assert datetime.fromisoformat(context["observedAt"]).tzinfo is not None
    assert context["commit"] is None and context["environment"] is None
    assert issues["320"]["owner"] is None
    assert issues["321"]["metadata"]["state"] == "unknown"
    assert issues["321"]["title"] is None and issues["321"]["issueState"] is None
    assert issues["321"]["metadata"]["provenance"]["observedAt"] is None
    assert "fictional-secret" not in json.dumps(result)


def test_reviewed_annotations_keep_config_version_separate_from_planning_source(
    tmp_path,
):
    from scripts.deployment_details import annotate_issues

    fixture = json.loads((DATA / "issues.json").read_text())
    summary = build(DATA / "overview", tmp_path / "site", {})
    path = tmp_path / "annotations.json"
    path.write_text(
        json.dumps({"schemaVersion": 1, "issueAnnotations": fixture["annotations"]})
    )
    commit = json.loads((DATA / "publication.json").read_text())["commits"]["100"]
    annotate_issues(summary["issueMetadata"], path, tmp_path, commit)
    item = next(
        item for item in summary["issueMetadata"]["items"] if item["iid"] == "320"
    )
    assert item["nextStep"] == fixture["annotations"][0]["nextStep"]
    assert item["metadata"]["state"] == "unknown"
    assert item["annotation"]["provenance"]["commit"] == commit
    assert item["annotation"]["evidenceSource"]["commit"] == "1111111"
    assert (
        item["annotation"]["evidenceSource"]["source"]
        == fixture["annotations"][0]["source"]
    )
    assert summary["issueMetadata"]["annotations"]["state"] == "available"


@pytest.mark.parametrize(
    "problem", ["duplicate", "future", "naive", "empty", "commit", "type"]
)
def test_invalid_annotations_leave_tests_and_metadata_visible(tmp_path, problem):
    from scripts.deployment_details import annotate_issues

    fixture = json.loads((DATA / "issues.json").read_text())
    rows = fixture["annotations"]
    if problem == "duplicate":
        rows.append(dict(rows[0]))
    elif problem == "future":
        rows[0]["observedAt"] = "2999-01-01T00:00:00+00:00"
    elif problem == "naive":
        rows[0]["observedAt"] = "2026-10-16T10:00:00"
    elif problem == "empty":
        rows[0].update(impact=None, nextStep=None)
    elif problem == "commit":
        rows[0]["commit"] = "main"
    else:
        rows[0]["nextStep"] = []
    path = tmp_path / "annotations.json"
    path.write_text(json.dumps({"schemaVersion": 1, "issueAnnotations": rows}))
    summary = build(DATA / "overview", tmp_path / "site", {})
    before = json.dumps(summary["tests"])
    annotate_issues(summary["issueMetadata"], path, tmp_path)
    assert summary["issueMetadata"]["annotations"]["state"] == "invalid"
    assert all(
        item["impact"] is None and item["nextStep"] is None
        for item in summary["issueMetadata"]["items"]
    )
    assert json.dumps(summary["tests"]) == before


def test_wrong_issue_response_stays_unknown(tmp_path):
    from scripts.deployment_details import issue_snapshot

    fixture = json.loads((DATA / "issues.json").read_text())
    tests = build(DATA / "overview", tmp_path, {})["tests"]

    class API:
        def get(self, path, query):
            return [fixture["rows"]["280"], {"iid": 9999, "title": "Unrequested"}]

    result = issue_snapshot(tests, API(), API_ERRORS)
    assert result["state"] == "partial"
    assert [i["metadata"]["state"] for i in result["items"]] == [
        "available",
        "unknown",
        "unknown",
    ]


@pytest.mark.parametrize("denied", [401, 403, "timeout"])
def test_issue_metadata_denial_and_timeout_stop_after_one_batch(denied):
    from urllib.error import HTTPError

    from scripts.deployment_details import issue_snapshot

    fixture = json.loads((DATA / "issues.json").read_text())
    ids = [str(number) for number in range(100, fixture["batchTestIssueEnd"])]
    tests = [{"issues": ids, "provenance": {"source": "fictional.json"}}]
    calls = []

    class API:
        def get(self, path, query):
            calls.append(query)
            if denied == "timeout":
                raise TimeoutError("fictional-secret")
            raise HTTPError(
                "https://example.test", denied, "fictional-secret", {}, None
            )

    result = issue_snapshot(tests, API(), API_ERRORS)
    assert len(calls) == 1
    assert len(result["items"]) == len(ids)
    assert all(i["metadata"]["state"] == "unknown" for i in result["items"])
    assert "stopped" in result["items"][-1]["metadata"]["reason"]
    assert "fictional-secret" not in json.dumps(result)


def test_issue_metadata_batches_preserve_other_chunk_and_bound_requests():
    from scripts.deployment_details import issue_snapshot

    fixture = json.loads((DATA / "issues.json").read_text())
    ids = [str(number) for number in range(100, fixture["batchTestIssueEnd"])]
    tests = [{"issues": ids, "provenance": {"source": "fictional.json"}}]
    calls = []

    class API:
        def get(self, path, query):
            calls.append(query)
            assert len(query["iids[]"]) == 50 and query["per_page"] == 100
            if len(calls) == 1:
                raise OSError("fictional chunk failure")
            return [{**fixture["rows"]["280"], "iid": iid} for iid in query["iids[]"]]

    result = issue_snapshot(tests, API(), API_ERRORS)
    assert len(calls) == 3
    assert result["state"] == "partial"
    states = [i["metadata"]["state"] for i in result["items"]]
    assert states[:50] == ["unknown"] * 50
    assert states[50:150] == ["available"] * 100
    assert states[150:] == ["unknown"] * (len(ids) - 150)
    assert "budget exhausted" in result["items"][-1]["metadata"]["reason"]


@pytest.mark.parametrize("context", ["mr", "main"])
def test_docs_only_reports_are_deliberately_omitted_not_missing(tmp_path, context):
    from scripts.sprint_status import BaselineError, capture

    env = {
        "APPLICATION_CHECKS": "not_required",
        "CI_DEFAULT_BRANCH": "main",
        "CI_PIPELINE_SOURCE": "merge_request_event" if context == "mr" else "push",
        "CI_COMMIT_BRANCH": "" if context == "mr" else "main",
        "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "main" if context == "mr" else "",
    }
    summary = summarize(tmp_path, env)
    assert all(source["state"] == "not_required" for source in summary["sources"])
    assert all(source["reason"] for source in summary["sources"])
    assert summary["counts"] is None
    assert summary["pipeline"]["reportsComplete"]
    assert not summary["pipeline"]["complete"]
    snapshot = tmp_path / "summary.json"
    snapshot.write_text(json.dumps(summary))
    with pytest.raises(BaselineError, match="complete report"):
        capture(snapshot, tmp_path / "baseline.json", "Fictional sprint", ["123"])


def test_application_pipeline_never_excuses_missing_required_reports(tmp_path):
    env = {
        "APPLICATION_CHECKS": "required",
        "CI_DEFAULT_BRANCH": "main",
        "CI_COMMIT_BRANCH": "main",
        "CI_PIPELINE_SOURCE": "push",
    }
    summary = summarize(tmp_path, env)
    assert all(
        source["state"] == "missing"
        for source in summary["sources"]
        if source["included"]
    )
    assert not summary["pipeline"]["reportsComplete"]
    assert not summary["pipeline"]["complete"]


def test_feature_push_omits_level3_but_missing_level2_stays_missing(tmp_path):
    env = {
        "APPLICATION_CHECKS": "required",
        "CI_DEFAULT_BRANCH": "main",
        "CI_COMMIT_BRANCH": "ci/example",
        "CI_PIPELINE_SOURCE": "push",
    }
    summary = summarize(tmp_path, env)
    assert all(
        source["state"] == "not_required"
        for source in summary["sources"]
        if source["job"] in ("integration-test", "python-issue-test")
    )
    assert all(
        source["state"] == "missing"
        for source in summary["sources"]
        if source["level"] == "2"
    )
    assert not summary["pipeline"]["complete"]


def test_change_outside_the_ui_omits_frontend_test_sources(tmp_path):
    env = {
        "APPLICATION_CHECKS": "required",
        "UI_CHECKS": "not_required",
        "CI_DEFAULT_BRANCH": "main",
        "CI_COMMIT_BRANCH": "main",
        "CI_PIPELINE_SOURCE": "push",
    }
    summary = summarize(tmp_path, env)
    states = {source["job"]: source["state"] for source in summary["sources"]}
    assert states["ui-level2-test 1/2"] == states["ui-level2-test 2/2"]
    assert states["ui-level2-test 1/2"] == "not_required"
    assert states["ui-fast-test"] == "not_required"
    assert states["python-level2-test"] == "missing"
    assert not summary["pipeline"]["complete"]


def test_fast_only_changes_omit_both_browser_sources(tmp_path):
    env = {"APPLICATION_CHECKS": "required", "UI_BROWSER_CHECKS": "not_required"}
    summary = summarize(tmp_path, env)
    states = {source["job"]: source["state"] for source in summary["sources"]}
    assert (
        states["ui-level2-test 1/2"] == states["ui-level2-test 2/2"] == "not_required"
    )
    assert states["ui-fast-test"] == "missing"


@pytest.mark.parametrize("status", ["success", "failed", "canceled"])
def test_selected_ui_requires_the_first_shard_report(tmp_path, status):
    selected = tmp_path / "ui"
    selected.mkdir()
    (selected / "test-list.txt").touch()
    (selected / "playwright-only").touch()
    jobs = [
        {"id": 1, "name": "ui-fast-test", "status": status},
        {"id": 2, "name": "ui-level2-test 2/2", "status": status},
    ]
    summary = summarize(tmp_path, {}, jobs=jobs)
    states = {source["job"]: source["state"] for source in summary["sources"]}
    expected = "not_required" if status == "success" else "missing"
    assert states["ui-fast-test"] == states["ui-level2-test 2/2"] == expected
    assert states["ui-level2-test 1/2"] == "missing"
    assert not summary["pipeline"]["complete"]


def test_omission_does_not_hide_evidence_of_a_job_that_ran(tmp_path):
    summary = summarize(
        tmp_path,
        {"APPLICATION_CHECKS": "not_required"},
        jobs=[{"id": 1, "name": "python-unit-test", "status": "failed"}],
    )
    source = next(s for s in summary["sources"] if s["job"] == "python-unit-test")
    assert source["state"] == "missing"
    assert source["jobStatus"] == "failed"
    assert not summary["pipeline"]["reportsComplete"]
