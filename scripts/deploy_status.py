"""Build the development overview from this pipeline's artifacts (stdlib only)."""

import argparse
import json
import os
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from xml.etree import ElementTree

try:
    from scripts.deployment_details import (
        annotate_issues,
        coverage_snapshot,
        evidence,
        feature_snapshot,
        health_checks,
        issue_snapshot,
        operational_snapshot,
        owners,
        provenance,
        system_snapshot,
    )
    from scripts.operational_status import load_health
    from scripts.progress_forecast import progress_snapshot
    from scripts.sprint_status import (
        STATUSES,
        BaselineError,
        capture,
        capture_history,
        compare,
        history_snapshot,
        logical_job,
    )
    from scripts.status_transport import read_bytes, read_json
except ModuleNotFoundError:
    from deployment_details import (
        annotate_issues,
        coverage_snapshot,
        evidence,
        feature_snapshot,
        health_checks,
        issue_snapshot,
        operational_snapshot,
        owners,
        provenance,
        system_snapshot,
    )
    from operational_status import load_health
    from progress_forecast import progress_snapshot
    from sprint_status import (
        STATUSES,
        BaselineError,
        capture,
        capture_history,
        compare,
        history_snapshot,
        logical_job,
    )
    from status_transport import read_bytes, read_json

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ("python-unit-test", "1", "status/python-unit.json", "pytest", True),
    ("python-issue-test", "1", "status/python-issue.json", "pytest", False),
    ("python-level2-test", "2", "status/python-level2.json", "pytest", True),
    ("ui-level2-test 1/2", "2", "ui/shard-1/ui-results.json", "playwright", True),
    ("ui-level2-test 2/2", "2", "ui/shard-2/ui-results.json", "playwright", True),
    ("ui-fast-test", "1", "ui-fast/junit.xml", "vitest", True),
    ("integration-test", "3", "status/python-level3.json", "pytest", True),
    ("integration-test", "3", "deployed-ui-results.json", "playwright", True),
)


def counts(tests):
    return {status: sum(t["status"] == status for t in tests) for status in STATUSES}


def component(test_id):
    match = re.search(r"level\d/([^/]+)", test_id)
    if match:
        return match[1]
    if ".spec." in test_id or test_id.startswith("frontend/fast/"):
        return "frontend"
    return "verification"


def playwright_tests(report):
    tests = []

    def walk(suite, parents):
        for spec in suite.get("specs", []):
            for test in spec.get("tests", []):
                results = test.get("results", [])
                actual = results[-1].get("status") if results else None
                expected = test.get("expectedStatus", "passed")
                reason = "; ".join(
                    a.get("description", "")
                    for a in test.get("annotations", [])
                    if a.get("type") in ("fail", "skip", "fixme", "issue")
                )
                status = "not_run"
                if actual == "skipped" or (not results and expected == "skipped"):
                    status = "skipped"
                elif actual == "passed":
                    status = "xpassed" if expected == "failed" else "passed"
                elif actual in ("failed", "timedOut"):
                    status = "xfailed" if actual == expected else "failed"
                tests.append(
                    {
                        "id": "::".join(
                            [
                                spec.get("file", ""),
                                *parents,
                                spec["title"],
                                test.get("projectName", ""),
                            ]
                        ),
                        "status": status,
                        "issues": sorted(
                            set(
                                re.findall(
                                    r"(?:#|@issue-)(\d+)",
                                    reason
                                    + " "
                                    + spec["title"]
                                    + " "
                                    + " ".join(spec.get("tags", [])),
                                )
                            )
                        ),
                        "reason": reason,
                        "flaky": test.get("status") == "flaky",
                        "attempts": len(results),
                    }
                )
        for child in suite.get("suites", []):
            walk(child, [*parents, child.get("title", "")])

    for suite in report["suites"]:
        walk(suite, [])
    return tests


def vitest_tests(path):
    report = ElementTree.parse(path).getroot()
    cases = report.findall("./testsuite/testcase")
    if (
        report.tag != "testsuites"
        or not cases
        or len(cases) != int(report.attrib["tests"])
    ):
        raise ValueError("missing or incomplete Vitest JUnit results")
    tests = []
    for case in cases:
        title = case.attrib["name"]
        filename = case.attrib["classname"]
        failure = next(
            (item for item in case if item.tag in ("failure", "error")), None
        )
        skipped = case.find("skipped") is not None
        tests.append(
            {
                "id": f"frontend/fast/{filename}::{title}",
                "status": "failed"
                if failure is not None
                else "skipped"
                if skipped
                else "passed",
                "issues": sorted(set(re.findall(r"@issue-(\d+)", title))),
                "reason": failure.get("message", "") if failure is not None else "",
                "flaky": False,
                "attempts": int(not skipped),
            }
        )
    if sum(test["status"] == "failed" for test in tests) != (
        int(report.attrib["failures"]) + int(report.attrib["errors"])
    ):
        raise ValueError("Vitest JUnit reports errors outside test cases")
    return tests, report.find("testsuite").get("timestamp")


class GitLab:
    def __init__(self, env):
        self.base = env.get("CI_API_V4_URL", "")
        self.project = env.get("CI_PROJECT_ID", "")
        token = env.get("DEPLOY_STATUS_READ_TOKEN")
        self.headers = (
            {"PRIVATE-TOKEN": token}
            if token
            else {"JOB-TOKEN": env.get("CI_JOB_TOKEN", "")}
        )

    def get(self, path, query=None):
        if not self.base or not self.project:
            raise ValueError("API unavailable")
        url = f"{self.base}/projects/{self.project}/{path}"
        if query:
            url += "?" + urlencode(query, doseq=True)
        return read_json(
            url,
            self.headers,
            artifact=bool(
                re.fullmatch(r"jobs/\d+/artifacts/build-metadata\.json", path)
            ),
        )

    def artifact_bytes(self, job, path, limit=5_000_000):
        if not str(job).isdigit() or path not in (
            "status-public/summary.json",
            "status-public/restore-summary.json",
            "status-public/manifest.json",
            "status-public/history.zip",
            "status-public/coverage.xml",
        ):
            raise ValueError("Artifact path is not allowlisted")
        return read_bytes(
            f"{self.base}/projects/{self.project}/jobs/{job}/artifacts/{path}",
            self.headers,
            limit=limit,
            artifact=True,
        )

    def text(self, path):
        if not self.base or not self.project:
            raise ValueError("API unavailable")
        return read_bytes(
            f"{self.base}/projects/{self.project}/{path}", self.headers, limit=2_000_000
        ).decode("utf-8", errors="replace")

    def jobs(self, pipeline, *, include_retried=False):
        jobs = []
        for page in range(1, 101):
            query = {"per_page": 100, "page": page}
            if include_retried:
                query["include_retried"] = "true"
            batch = self.get(f"pipelines/{pipeline}/jobs", query)
            jobs.extend(batch)
            if len(batch) < 100:
                return jobs
        raise ValueError("Too many jobs")


API_ERRORS = (
    HTTPError,
    URLError,
    TimeoutError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    OSError,
)


def api_snapshot(env):
    api = GitLab(env)
    jobs, deployment, notices = [], None, []
    try:
        latest = {}
        for job in api.jobs(env.get("CI_PIPELINE_ID", "")):
            if job["name"] not in latest or job["id"] > latest[job["name"]]["id"]:
                latest[job["name"]] = job
        jobs = [
            {k: job.get(k) for k in ("id", "name", "stage", "status", "web_url")}
            for job in latest.values()
            if job["name"] not in ("deploy-status", "deploy-status-pages")
        ]
    except API_ERRORS:
        notices.append(
            "Live job metadata unavailable; showing any captured job artifacts."
        )
    try:
        deployments = api.get(
            "deployments",
            {
                "environment": "staging",
                "status": "success",
                "order_by": "id",
                "sort": "desc",
                "per_page": 1,
            },
        )
        if deployments:
            d = deployments[0]
            deployment = {
                "commit": d["sha"],
                "branch": d.get("ref"),
                "jobId": d.get("deployable", {}).get("id"),
                "environment": d.get("environment", {}).get("name", "staging"),
                "finishedAt": d.get("updated_at"),
                "url": d.get("environment", {}).get("external_url"),
                "jobUrl": d.get("deployable", {}).get("web_url"),
                "imageRef": None,
            }
            # Use this deployment's build, never a newer, undeployed branch build.
            pipeline = d.get("deployable", {}).get("pipeline", {}).get("id")
            if pipeline:
                builds = [
                    j
                    for j in api.jobs(pipeline)
                    if j["name"] == "build" and j["status"] == "success"
                ]
                if builds:
                    build = max(builds, key=lambda j: j["id"])
                    metadata = api.get(
                        f"jobs/{build['id']}/artifacts/build-metadata.json"
                    )
                    deployment["imageRef"] = metadata.get("containerimage.digest")
        else:
            notices.append("No successful staging deployment found.")
    except API_ERRORS:
        notices.append("Staging deployment metadata is incomplete or unavailable.")
    return jobs, deployment, notices


def artifact_jobs(reports, env):
    """Read portable after_script evidence; ignore another pipeline's files."""
    latest = {}
    for path in (reports / "status/jobs").glob("*.txt"):
        try:
            fields = dict(line.split("=", 1) for line in path.read_text().splitlines())
            if any(
                fields.get(field) != env.get(variable)
                for field, variable in (
                    ("pipelineId", "CI_PIPELINE_ID"),
                    ("commit", "CI_COMMIT_SHA"),
                )
            ):
                continue
            job = {key: fields[key] for key in ("name", "stage", "status", "web_url")}
            job["id"] = int(fields["id"])
            if job["name"] in ("deploy-status", "deploy-status-pages"):
                continue
            if job["name"] not in latest or job["id"] > latest[job["name"]]["id"]:
                latest[job["name"]] = job
        except (OSError, ValueError, KeyError):
            continue
    return list(latest.values())


def omitted_source_reason(job, env):
    """Only explicit CI rules decisions can establish a deliberate omission."""
    checks = env.get("APPLICATION_CHECKS")
    if checks == "not_required":
        return "Application checks are not required for this change set."
    if checks != "required":
        return None
    branch = env.get("CI_MERGE_REQUEST_SOURCE_BRANCH_NAME") or env.get(
        "CI_COMMIT_BRANCH"
    )
    if job == "python-issue-test" and branch and not re.match(r"^\d+-", branch):
        return "The source branch has no issue-number prefix."
    if (
        logical_job(job) in ("ui-level2-test", "ui-fast-test")
        and env.get("UI_CHECKS") == "not_required"
    ):
        return "The change set does not touch the UI or its mocks."
    if (
        logical_job(job) == "ui-level2-test"
        and env.get("UI_BROWSER_CHECKS") == "not_required"
    ):
        return "Only the fast frontend test inputs changed."
    default = env.get("CI_DEFAULT_BRANCH")
    source = env.get("CI_PIPELINE_SOURCE")
    if job == "integration-test" and default and source:
        main_mr = (
            source == "merge_request_event"
            and env.get("CI_MERGE_REQUEST_TARGET_BRANCH_NAME") == default
        )
        if not main_mr and branch and env.get("CI_COMMIT_BRANCH") != default:
            return "Level 3 runs on the default branch and MRs targeting it."
    return None


def summarize(reports, env, jobs=None, deployment=None, notices=None):
    job_by_name = {j["name"]: j for j in artifact_jobs(reports, env)}
    job_by_name.update({j["name"]: j for j in jobs or []})
    jobs = sorted(job_by_name.values(), key=lambda job: job["id"])
    sources, tests, diagnostics = [], [], []
    collected = set()
    local_ui = (
        not env.get("CI")
        and not env.get("CI_PIPELINE_ID")
        and (reports / "ui-results.json").exists()
    )
    for job, level, filename, kind, included in SOURCES:
        if local_ui and logical_job(job) == "ui-level2-test":
            if job == "ui-level2-test 2/2":
                continue
            job, filename = "ui-level2-test", "ui-results.json"
        source = {
            "job": job,
            "level": level,
            "file": filename,
            "included": included,
            "state": "missing",
            "counts": None,
            "jobStatus": job_by_name.get(job, {}).get("status"),
            "provenance": provenance(source=filename),
        }
        path = reports / filename
        omission = omitted_source_reason(job, env)
        if omission and job not in job_by_name and not path.exists():
            source.update(
                state="not_required", reason=omission, jobStatus="not_required"
            )
        if source["jobStatus"] == "success" and not path.exists():
            if job == "ui-fast-test" and (reports / "ui/playwright-only").is_file():
                source.update(
                    state="not_required", reason="Only Playwright specs changed."
                )
            if job == "ui-level2-test 2/2" and (reports / "ui/test-list.txt").is_file():
                source.update(
                    state="not_required",
                    reason="The selected tests ran in the first UI job.",
                )
        if path.exists():
            try:
                raw = json.loads(path.read_text()) if kind != "vitest" else {}
                observed_at = None
                if kind == "pytest":
                    if raw["schemaVersion"] != 1:
                        raise ValueError("unsupported schema")
                    for field, variable in (
                        ("pipelineId", "CI_PIPELINE_ID"),
                        ("commit", "CI_COMMIT_SHA"),
                    ):
                        if env.get(variable) and str(raw.get(field)) != env[variable]:
                            raise ValueError("report from another pipeline or commit")
                    records = raw["tests"]
                    source["exitCode"] = raw["exitCode"]
                    source["collectionErrors"] = raw["collectionErrors"]
                    observed_at = raw.get("generatedAt")
                elif kind == "vitest":
                    records, observed_at = vitest_tests(path)
                    source["collectionErrors"] = 0
                else:
                    records = playwright_tests(raw)
                    source["collectionErrors"] = len(raw.get("errors", []))
                    observed_at = raw.get("stats", {}).get("startTime")
                source["provenance"] = provenance(
                    source=filename,
                    observed_at=observed_at,
                    commit=raw.get("commit") if kind == "pytest" else None,
                )
                seen = set()
                for record in records:
                    if record["status"] not in STATUSES or record["id"] in seen:
                        raise ValueError("invalid or duplicate test result")
                    seen.add(record["id"])
                    record.update(
                        job=job,
                        level=level,
                        component=component(record["id"]),
                        provenance=dict(source["provenance"]),
                    )
                keys = {(logical_job(job), record["id"]) for record in records}
                if included and keys & collected:
                    raise ValueError("duplicate test result across sources")
                source["state"] = "available"
                source["counts"] = counts(records)
                if included:
                    collected.update(keys)
                    tests.extend(records)
                else:
                    diagnostics.extend(records)
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                OSError,
                ElementTree.ParseError,
            ):
                source["state"] = "invalid"
        sources.append(source)
    complete = all(s["state"] == "available" for s in sources if s["included"])
    return {
        "schemaVersion": 1,
        "generatedAt": datetime.now(UTC).isoformat(),
        "pipeline": {
            "id": env.get("CI_PIPELINE_ID"),
            "url": env.get("CI_PIPELINE_URL"),
            "commit": env.get("CI_COMMIT_SHA"),
            "branch": env.get("CI_MERGE_REQUEST_SOURCE_BRANCH_NAME")
            or env.get("CI_COMMIT_BRANCH", "local"),
            "projectUrl": env.get("CI_PROJECT_URL"),
            # complete retains its full-suite meaning for sprint baselines.
            "complete": complete,
            "reportsComplete": all(
                s["state"] in ("available", "not_required")
                for s in sources
                if s["included"]
            ),
            "applicationChecks": env.get("APPLICATION_CHECKS"),
            "jobs": jobs or [],
        },
        "deployment": deployment,
        "counts": counts(tests)
        if any(s["included"] and s["state"] == "available" for s in sources)
        else None,
        "sources": sources,
        "tests": tests,
        "issueChecks": diagnostics,
        "disabledLevels": ["4"],
        "notices": notices or [],
    }


def build(
    reports,
    output,
    env,
    enrich=False,
    sprint_config=None,
    feature_config=None,
    history_dir=None,
):
    jobs, deployment, notices = api_snapshot(env) if enrich else ([], None, [])
    summary = summarize(reports, env, jobs, deployment, notices)
    summary["coverage"] = coverage_snapshot(reports, env)
    summary["contact"] = owners(ROOT, env)
    summary["operations"] = (
        operational_snapshot(GitLab(env), deployment, API_ERRORS)
        if enrich
        else {
            "health": {
                "state": "unavailable",
                "checkedAt": None,
                "checks": health_checks(),
            },
            "issues": None,
            "mergeRequests": [],
        }
    )
    if (reports / "status/health.json").exists():
        summary["operations"]["health"] = load_health(
            reports / "status/health.json",
            deployment,
            expected_pipeline=env.get("CI_PIPELINE_ID"),
        )
    sprint_path = Path(sprint_config or ROOT / "config/deploy-status-sprint.json")
    summary["sprint"] = compare(summary, sprint_path)
    sprint = summary["sprint"]
    sprint["evidence"] = evidence(
        "available" if sprint["state"] == "available" else "unknown",
        "Comparison with the explicitly configured baseline."
        if sprint["state"] == "available"
        else "No usable sprint baseline configured.",
        source=str(sprint_path.relative_to(ROOT))
        if sprint_path.is_relative_to(ROOT)
        else sprint_path.name,
        observed_at=sprint.get("capturedAt"),
        commit=sprint.get("baselinePipeline", {}).get("commit"),
    )
    summary["features"] = feature_snapshot(
        summary, Path(feature_config or ROOT / "config/deploy-status-features.json")
    )
    summary["system"] = system_snapshot(
        Path(feature_config or ROOT / "config/deploy-status-features.json"), ROOT, env
    )
    summary["issueMetadata"] = issue_snapshot(
        summary["tests"], GitLab(env) if enrich else None, API_ERRORS
    )
    annotate_issues(
        summary["issueMetadata"],
        Path(feature_config or ROOT / "config/deploy-status-features.json"),
        ROOT,
        env.get("CI_COMMIT_SHA"),
    )
    history_path = Path(history_dir or ROOT / "config/deploy-status-history")
    summary["history"] = history_snapshot(history_path)
    summary["history"]["provenance"] = provenance(
        source=str(history_path.relative_to(ROOT))
        if history_path.is_relative_to(ROOT)
        else history_path.name,
        commit=env.get("CI_COMMIT_SHA"),
    )
    summary["progress"] = progress_snapshot(ROOT, env, as_of=summary["generatedAt"])
    write_site(summary, output, reports / "coverage/cobertura.xml")
    return summary


def write_site(summary, output, coverage_file=None):
    output.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(summary, ensure_ascii=False, indent=2)
    (output / "summary.json").write_text(serialized + "\n")
    if (
        summary.get("coverage", {}).get("state") == "available"
        and coverage_file
        and coverage_file.exists()
    ):
        if coverage_file.resolve() != (output / "coverage.xml").resolve():
            shutil.copyfile(coverage_file, output / "coverage.xml")
    template = (ROOT / "src/deploy-status/index.html").read_text()
    embedded = (
        serialized.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    (output / "index.html").write_text(template.replace("__STATUS_DATA__", embedded))
    for name in ("style.css", "app.js"):
        shutil.copyfile(ROOT / "src/deploy-status" / name, output / name)


def check_publication(env):
    """Run under the publication resource group; reject stale/retried snapshots."""
    api = GitLab(env)
    pipelines = api.get(
        "pipelines",
        {
            "ref": env["CI_DEFAULT_BRANCH"],
            "order_by": "id",
            "sort": "desc",
            "per_page": 1,
        },
    )
    if not pipelines or str(pipelines[0]["id"]) != env["CI_PIPELINE_ID"]:
        raise ValueError(
            "A newer default-branch pipeline exists; refusing old publication"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    parser.add_argument("--output", type=Path, default=ROOT / "deploy-status-site")
    parser.add_argument("--gitlab", action="store_true")
    parser.add_argument("--check-publication", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--incoming", type=Path, default=ROOT / "deploy-status-site")
    parser.add_argument(
        "--health-file", type=Path, default=ROOT / "reports/status/health.json"
    )
    parser.add_argument(
        "--nightly-file", type=Path, default=ROOT / "reports/nightly/nightly.json"
    )
    parser.add_argument(
        "--sprint-config", type=Path, default=ROOT / "config/deploy-status-sprint.json"
    )
    parser.add_argument("--capture-baseline", type=Path, metavar="SUMMARY_JSON")
    parser.add_argument("--capture-history", type=Path, metavar="SUMMARY_JSON")
    parser.add_argument(
        "--history-dir", type=Path, default=ROOT / "config/deploy-status-history"
    )
    parser.add_argument("--goal")
    parser.add_argument("--starts-on")
    parser.add_argument("--ends-on")
    parser.add_argument(
        "--feature-config",
        type=Path,
        default=ROOT / "config/deploy-status-features.json",
    )
    parser.add_argument("--sprint", default="")
    parser.add_argument("--issues", nargs="+", default=[])
    args = parser.parse_args()
    if args.publish:
        try:
            from scripts.status_publication import PublicationError, publish
        except ModuleNotFoundError:
            from status_publication import PublicationError, publish
        try:
            _, deployment, _ = api_snapshot(os.environ)
            publish(
                GitLab(os.environ),
                os.environ,
                args.incoming,
                args.output,
                current_deployment=deployment,
                health_path=args.health_file,
                nightly_path=args.nightly_file,
            )
        except PublicationError as error:
            parser.exit(1, error.diagnostic + "\n")
        except Exception as error:
            parser.exit(1, PublicationError("initialization", error).diagnostic + "\n")
        return
    if args.capture_baseline:
        try:
            capture(
                args.capture_baseline,
                args.sprint_config,
                args.sprint,
                args.issues,
                goal=args.goal,
                starts_on=args.starts_on,
                ends_on=args.ends_on,
            )
        except (
            BaselineError,
            OSError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as error:
            parser.exit(1, f"Baseline not captured: {error}\n")
        return
    if args.capture_history:
        try:
            capture_history(args.capture_history, args.sprint_config, args.history_dir)
        except (BaselineError, OSError, KeyError, TypeError, ValueError) as error:
            parser.exit(1, f"History not captured: {error}\n")
        return
    if args.check_publication:
        try:
            check_publication(os.environ)
        except API_ERRORS:
            parser.exit(
                1, "Publication refused: pipeline freshness could not be verified.\n"
            )
        return
    build(
        args.reports,
        args.output,
        os.environ,
        args.gitlab,
        args.sprint_config,
        args.feature_config,
        args.history_dir,
    )


if __name__ == "__main__":
    main()
