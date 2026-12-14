"""Publication preserves previous evidence across health-only and racing pipelines."""

import copy
import io
import json
import stat
import sys
import zipfile
from pathlib import Path
from urllib.error import HTTPError

import pytest
from scripts import deploy_status, status_publication
from scripts.deploy_status import ROOT, build
from scripts.deployment_details import annotate_issues, evidence, system_snapshot
from scripts.nightly_report import append_history
from scripts.status_publication import (
    PublicationError,
    digest,
    latest_pages_job,
    publish,
    restore_previous,
    unpack_history,
)
from scripts.status_transport import SizeLimitError

DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/deploy-status"
# The reviewed nightly-report output is the nightly publication's input.
NIGHTLY = DATA.parents[1] / "expected_results/nightly/nightly.json"
NIGHTLY_JOBS = ["nightly: [smoke]", "nightly-report"]
SPECIFICATION = DATA.parents[1] / "samples_data/nightly/nfr-specification.md"
STATEMENTS = {
    "NFR-001": "WHEN a test event is detected, the system SHALL show its "
    "notification within 1 second."
}


class API:
    def __init__(self, fixture):
        self.fixture = fixture
        self.pipelines = {90: ["deploy-status"]}
        self.successful = []
        self.artifacts = {}
        self.calls = []
        self.artifact_reads = []
        self.retries = []

    def get(self, path, query=None):
        self.calls.append((path, query))
        if path == "pipelines":
            return [{"id": number} for number in sorted(self.pipelines, reverse=True)]
        if path.startswith("pipelines/"):
            raise HTTPError(self.fixture["projectUrl"], 403, "not exported", {}, None)
        if path == "deployments":
            assert query["environment"] == "deploy-status"
            jobs = sorted(self.successful, key=lambda job: -job["id"])
            return (
                [
                    {
                        "environment": {"name": "deploy-status"},
                        "status": "success",
                        "ref": jobs[0]["ref"],
                        "sha": jobs[0]["commit"]["id"],
                        "deployable": copy.deepcopy(jobs[0]),
                    }
                ]
                if jobs
                else []
            )
        if path.startswith("jobs/"):
            raise HTTPError(self.fixture["projectUrl"], 403, "not exported", {}, None)
        if path.startswith("repository/commits/"):
            return self.fixture["mergeRequests"]
        raise AssertionError(path)

    def jobs(self, pipeline, *, include_retried=False):
        self.calls.append(
            (f"pipelines/{pipeline}/jobs", {"include_retried": include_retried})
        )
        if include_retried:
            return [
                copy.deepcopy(job)
                for job in sorted(
                    [*self.successful, *self.retries], key=lambda job: -job["id"]
                )
                if str(job["pipeline"]["id"]) == str(pipeline)
            ]
        return [{"name": name} for name in self.pipelines[int(pipeline)]]

    def artifact_bytes(self, job, path, limit=5_000_000):
        self.artifact_reads.append((job, path))
        try:
            content = self.artifacts[int(job)][path]
        except KeyError:
            raise HTTPError(
                self.fixture["projectUrl"], 404, "not exported", {}, None
            ) from None
        if len(content) > limit:
            raise SizeLimitError("HTTPS response exceeds size limit")
        return content

    def retain(self, site, pipeline, job):
        commit = self.fixture["commits"].get(
            str(pipeline), self.fixture["commits"]["100"]
        )
        self.successful.append(
            {
                "id": job,
                "name": "deploy-status-pages",
                "status": "success",
                "ref": "main",
                "pipeline": {
                    "id": pipeline,
                    "ref": "main",
                    "sha": commit,
                    "status": "failed",
                },
                "commit": {"id": commit},
            }
        )
        self.artifacts[job] = {
            f"status-public/{name}": (site / name).read_bytes()
            for name in (
                "summary.json",
                "restore-summary.json",
                "manifest.json",
                "history.zip",
                "coverage.xml",
            )
            if (site / name).exists()
        }


@pytest.fixture
def scenario(tmp_path):
    fixture = json.loads((DATA / "publication.json").read_text())
    base = build(
        DATA / "overview", tmp_path / "base", {}, feature_config=DATA / "features.json"
    )
    api = API(fixture)
    return fixture, base, api, tmp_path


def incoming(scenario, pipeline):
    fixture, base, _, root = scenario
    summary = copy.deepcopy(base)
    key = str(pipeline)
    summary["generatedAt"] = fixture["times"][key]
    summary["pipeline"].update(
        id=key,
        commit=fixture["commits"][key],
        branch="main",
        projectUrl=fixture["projectUrl"],
    )
    summary["coverage"] = {"state": "missing"}
    output = root / f"incoming-{pipeline}"
    output.mkdir(exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary))
    return output


def environment(scenario, pipeline, health_only=False, nightly=False):
    fixture, _, _, root = scenario
    return {
        "CI_PIPELINE_ID": str(pipeline),
        "CI_COMMIT_SHA": fixture["commits"].get(
            str(pipeline), fixture["commits"]["100"]
        ),
        "CI_COMMIT_BRANCH": "main",
        "CI_DEFAULT_BRANCH": "main",
        "CI_PROJECT_ID": fixture["projectId"],
        "CI_PROJECT_URL": fixture["projectUrl"],
        "CI_PIPELINE_SOURCE": "schedule" if health_only or nightly else "push",
        "DEPLOY_STATUS_HEALTH_ONLY": "true" if health_only else "false",
        "NIGHTLY": "true" if nightly else "false",
        "DEPLOY_STATUS_SPRINT_CONFIG": str(root / "no-sprint.json"),
        "DEPLOY_STATUS_HISTORY_DIR": str(root / "no-local-history"),
    }


def initial(scenario):
    _, _, api, root = scenario
    site = root / "published-90"
    summary = publish(api, environment(scenario, 90), incoming(scenario, 90), site)
    api.retain(site, 90, 900)
    return summary


@pytest.mark.parametrize("http_status", [401, 403, 404, 500, 503, None])
@pytest.mark.parametrize(
    "stage",
    [
        "freshness",
        "deployment_ledger",
        "pipeline_jobs",
        "previous_summary",
        "previous_manifest",
        "history_restore",
    ],
)
def test_cli_failure_exposes_only_safe_stage_category_and_status(
    scenario, monkeypatch, capsys, stage, http_status
):
    fixture, _, api, root = scenario
    initial(scenario)
    api.pipelines[100] = ["deploy-status"]
    previous_artifacts = copy.deepcopy(api.artifacts)
    secrets = fixture["diagnostics"]
    failure = (
        HTTPError(
            secrets["url"],
            http_status,
            secrets["message"],
            {"Authorization": secrets["header"]},
            io.BytesIO(secrets["body"].encode()),
        )
        if http_status is not None
        else json.JSONDecodeError(secrets["message"], " ".join(secrets.values()), 0)
    )
    original_get, original_jobs, original_artifact = (
        api.get,
        api.jobs,
        api.artifact_bytes,
    )

    def get(path, query=None):
        if (stage == "freshness" and path == "pipelines") or (
            stage == "deployment_ledger" and path == "deployments"
        ):
            raise failure
        return original_get(path, query)

    def jobs(pipeline, **options):
        if stage == "pipeline_jobs" and options.get("include_retried"):
            raise failure
        return original_jobs(pipeline, **options)

    def artifact(job, path, **options):
        expected = {
            "previous_summary": "restore-summary.json",
            "previous_manifest": "manifest.json",
            "history_restore": "history.zip",
        }.get(stage)
        if expected and path == f"status-public/{expected}":
            raise failure
        return original_artifact(job, path, **options)

    monkeypatch.setattr(api, "get", get)
    monkeypatch.setattr(api, "jobs", jobs)
    monkeypatch.setattr(api, "artifact_bytes", artifact)
    monkeypatch.setattr(deploy_status, "GitLab", lambda env: api)
    monkeypatch.setattr(deploy_status, "api_snapshot", lambda env: ([], None, []))
    for key, value in environment(scenario, 100).items():
        monkeypatch.setenv(key, value)
    source = incoming(scenario, 100)
    destination = root / "preserved"
    destination.mkdir()
    (destination / "sentinel").write_text("preserve")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "deploy_status.py",
            "--publish",
            "--incoming",
            str(source),
            "--output",
            str(destination),
        ],
    )
    with pytest.raises(SystemExit) as refused:
        deploy_status.main()
    assert refused.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    expected = f"http http_status={http_status}" if http_status is not None else "json"
    assert (
        output.err
        == f"Publication refused: stage={stage} category={expected}; published state is preserved.\n"
    )
    assert not any(value in output.err for value in secrets.values())
    assert "Traceback" not in output.err
    assert (destination / "sentinel").read_text() == "preserve"
    assert api.artifacts == previous_artifacts


@pytest.mark.parametrize(
    "stage", ["incoming_report", "assembly", "history_update", "render", "retention"]
)
@pytest.mark.parametrize(
    "error_type,category", [(ValueError, "validation"), (Exception, "runtime")]
)
def test_non_http_failure_is_classified_and_keeps_private_cause(
    scenario, monkeypatch, capsys, stage, error_type, category
):
    fixture, _, api, root = scenario
    initial(scenario)
    api.pipelines[100] = ["deploy-status"]
    previous_artifacts = copy.deepcopy(api.artifacts)
    failure = error_type(" ".join(fixture["diagnostics"].values()))
    source = incoming(scenario, 100)
    destination = root / "preserved"
    destination.mkdir()
    (destination / "sentinel").write_text("preserve")

    def fail(*args, **kwargs):
        raise failure

    if stage == "incoming_report":
        original = status_publication.safe_summary

        def incoming_summary(raw, env):
            if raw["pipeline"]["id"] == "100":
                raise failure
            return original(raw, env)

        monkeypatch.setattr(status_publication, "safe_summary", incoming_summary)
    elif stage == "render":
        monkeypatch.setattr(deploy_status, "write_site", fail)
    else:
        method = {
            "assembly": "merge_health",
            "history_update": "import_local_history",
            "retention": "pack_history",
        }[stage]
        monkeypatch.setattr(status_publication, method, fail)
    with pytest.raises(PublicationError) as refused:
        publish(api, environment(scenario, 100), source, destination)
    error = refused.value
    assert (
        error.stage == stage
        and error.category == category
        and error.http_status is None
    )
    assert error.__cause__ is failure
    assert fixture["diagnostics"]["message"] not in error.diagnostic
    assert (destination / "sentinel").read_text() == "preserve"
    assert api.artifacts == previous_artifacts
    monkeypatch.setattr(deploy_status, "GitLab", lambda env: api)
    monkeypatch.setattr(deploy_status, "api_snapshot", lambda env: ([], None, []))
    for key, value in environment(scenario, 100).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "deploy_status.py",
            "--publish",
            "--incoming",
            str(source),
            "--output",
            str(destination),
        ],
    )
    with pytest.raises(SystemExit) as cli_refused:
        deploy_status.main()
    assert cli_refused.value.code == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert (
        output.err
        == f"Publication refused: stage={stage} category={category}; published state is preserved.\n"
    )
    assert (destination / "sentinel").read_text() == "preserve"
    assert api.artifacts == previous_artifacts


@pytest.mark.parametrize("status", [0, 99, 600, "fictional-secret", True, None])
def test_invalid_http_status_and_unrecognized_stage_cannot_enter_diagnostics(status):
    fixture = json.loads((DATA / "publication.json").read_text())["diagnostics"]
    error = HTTPError(fixture["url"], status, fixture["message"], {}, None)
    safe = PublicationError(fixture["message"], error)
    assert safe.stage == "publication" and safe.http_status is None
    assert (
        safe.diagnostic
        == "Publication refused: stage=publication category=http; published state is preserved."
    )


@pytest.mark.parametrize(
    "field,value",
    [("ref", "other"), ("name", "other"), ("status", "failed"), ("id", 999)],
)
def test_environment_ledger_requires_the_actual_successful_pages_job(
    scenario, monkeypatch, field, value
):
    _, _, api, _ = scenario
    initial(scenario)
    original = api.jobs

    def jobs(pipeline, *, include_retried=False):
        return [
            {**job, field: value}
            for job in original(pipeline, include_retried=include_retried)
        ]

    monkeypatch.setattr(api, "jobs", jobs)
    with pytest.raises(ValueError):
        latest_pages_job(api, "main")


def test_predecessor_uses_exact_pipeline_job_including_old_successful_retry(scenario):
    _, _, api, _ = scenario
    initial(scenario)
    api.retries.append(
        {**copy.deepcopy(api.successful[0]), "id": 901, "status": "failed"}
    )
    api.calls.clear()
    job = latest_pages_job(api, "main")
    assert job["id"] == 900 and job["status"] == "success"
    assert job["pipeline"]["status"] == "failed"
    assert api.calls == [
        (
            "deployments",
            {
                "environment": "deploy-status",
                "status": "success",
                "order_by": "id",
                "sort": "desc",
                "per_page": 1,
            },
        ),
        ("pipelines/90/jobs", {"include_retried": True}),
    ]
    # Both singular endpoints are deliberately denied by this simulated token.
    with pytest.raises(HTTPError):
        api.get("jobs/900")
    with pytest.raises(HTTPError):
        api.get("pipelines/90")


@pytest.mark.parametrize("count", [0, 2])
def test_missing_or_duplicate_exact_job_refuses_before_artifact_read(
    scenario, monkeypatch, count
):
    _, _, api, root = scenario
    initial(scenario)
    api.artifact_reads.clear()
    monkeypatch.setattr(
        api,
        "jobs",
        lambda pipeline, **options: [
            copy.deepcopy(api.successful[0]) for _ in range(count)
        ],
    )
    with pytest.raises(PublicationError) as refused:
        restore_previous(api, environment(scenario, 90), root / "refused")
    assert refused.value.stage == "pipeline_jobs"
    assert not api.artifact_reads


@pytest.mark.parametrize(
    "scope,path,value",
    [
        ("ledger", "environment.name", "other"),
        ("ledger", "status", "failed"),
        ("ledger", "ref", "other"),
        ("ledger", "sha", "bad-commit"),
        ("ledger", "deployable.name", "other"),
        ("ledger", "deployable.status", "failed"),
        ("ledger", "deployable.ref", "other"),
        ("ledger", "deployable.commit.id", "bad-commit"),
        ("ledger", "deployable.pipeline.id", "0"),
        ("ledger", "deployable.pipeline.ref", "other"),
        ("ledger", "deployable.pipeline.sha", "bad-commit"),
        ("job", "pipeline.id", 91),
        ("job", "pipeline.ref", "other"),
        ("job", "pipeline.sha", "bad-commit"),
        ("job", "commit.id", "bad-commit"),
        ("job", "environment", {"name": "other"}),
    ],
)
def test_predecessor_identity_mismatch_never_reads_artifacts(
    scenario, monkeypatch, scope, path, value
):
    _, _, api, root = scenario
    initial(scenario)
    api.artifact_reads.clear()
    original_get, original_jobs = api.get, api.jobs

    def mutate(row):
        target = row
        parts = path.split(".")
        for key in parts[:-1]:
            target = target[key]
        target[parts[-1]] = value

    def get(endpoint, query=None):
        result = original_get(endpoint, query)
        if scope == "ledger" and endpoint == "deployments":
            mutate(result[0])
        return result

    def jobs(pipeline, **options):
        result = original_jobs(pipeline, **options)
        if scope == "job":
            mutate(result[0])
        return result

    monkeypatch.setattr(api, "get", get)
    monkeypatch.setattr(api, "jobs", jobs)
    with pytest.raises(ValueError):
        restore_previous(api, environment(scenario, 90), root / "refused")
    assert not api.artifact_reads


@pytest.mark.parametrize(
    "problem", ["denied", "missing-summary", "corrupt-summary", "corrupt-history"]
)
def test_restore_failure_never_replaces_previous_publication_with_empty_history(
    scenario, monkeypatch, problem
):
    _, _, api, root = scenario
    initial(scenario)
    api.pipelines[100] = ["deploy-status"]
    if problem == "denied":
        original = api.get

        def get(path, query=None):
            if path == "deployments":
                raise HTTPError("https://example.test", 403, "not exported", {}, None)
            return original(path, query)

        monkeypatch.setattr(api, "get", get)
    elif problem == "missing-summary":
        del api.artifacts[900]["status-public/restore-summary.json"]
    elif problem == "corrupt-summary":
        api.artifacts[900]["status-public/restore-summary.json"] += b" "
    else:
        api.artifacts[900]["status-public/history.zip"] = b"corrupt"
    destination = root / "keep"
    destination.mkdir()
    (destination / "sentinel").write_text("preserve")
    with pytest.raises((HTTPError, ValueError)):
        publish(api, environment(scenario, 100), incoming(scenario, 100), destination)
    assert (900, "status-public/summary.json") not in api.artifact_reads
    assert (destination / "sentinel").read_text() == "preserve"


def test_migrates_large_public_summary_then_restores_without_reading_it(scenario):
    _, _, api, root = scenario
    initial(scenario)
    artifacts = api.artifacts[900]
    # Reproduce the old reader's byte limit without keeping a multi-MB fixture.
    previous = artifacts["status-public/summary.json"].ljust(5_000_001, b" ")
    artifacts["status-public/summary.json"] = previous
    del artifacts["status-public/restore-summary.json"]
    manifest = json.loads(artifacts["status-public/manifest.json"])
    manifest["schemaVersion"] = 1
    manifest.pop("restoreSummarySha256")
    manifest["summarySha256"] = digest(previous)
    artifacts["status-public/manifest.json"] = json.dumps(manifest).encode()

    api.pipelines[100] = ["deploy-status"]
    site = root / "migrated"
    result = publish(api, environment(scenario, 100), incoming(scenario, 100), site)
    observations = result["history"]["entries"]
    assert [entry["pipeline"]["id"] for entry in observations] == ["90", "100"]
    assert (
        json.loads((site / "summary.json").read_bytes())["history"] == result["history"]
    )
    assert "history" not in json.loads((site / "restore-summary.json").read_bytes())
    api.retain(site, 100, 1000)
    del api.artifacts[1000]["status-public/summary.json"]

    second = publish(
        api, environment(scenario, 101, True), root / "absent", root / "next"
    )
    assert second["pipeline"]["id"] == "100"
    assert second["history"]["entries"] == observations
    assert (1000, "status-public/summary.json") not in api.artifact_reads


def test_compacts_legacy_history_to_fit_another_report(scenario, monkeypatch):
    _, _, api, root = scenario
    initial(scenario)
    artifacts = api.artifacts[900]
    manifest_path = "status-public/manifest.json"
    archive_path = "status-public/history.zip"
    manifest = json.loads(artifacts[manifest_path])
    (name,) = manifest["historyFiles"]
    original = json.loads((root / "published-90" / "history" / name).read_bytes())
    legacy = json.dumps(original, indent=8).encode("utf-8")
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, legacy)
    artifacts[archive_path] = data.getvalue()
    manifest["historySha256"] = digest(data.getvalue())
    manifest["historyFiles"][name] = digest(legacy)
    artifacts[manifest_path] = json.dumps(manifest).encode("utf-8")
    monkeypatch.setattr(status_publication, "MAX_EXPANDED", len(legacy))

    api.pipelines[100] = ["deploy-status"]
    site = root / "compacted"
    env = environment(scenario, 100)
    result = publish(api, env, incoming(scenario, 100), site)

    assert [row["pipeline"]["id"] for row in result["history"]["entries"]] == [
        "90",
        "100",
    ]
    manifest = json.loads((site / "manifest.json").read_bytes())
    with zipfile.ZipFile(site / "history.zip") as archive:
        assert sum(entry.file_size for entry in archive.infolist()) < len(legacy)
        assert json.loads(archive.read(name)) == original
        for entry in archive.namelist():
            content = (site / "history" / entry).read_bytes()
            assert archive.read(entry) == content
            assert manifest["historyFiles"][entry] == digest(content)
    api.retain(site, 100, 1000)
    restored, _ = restore_previous(api, env, root / "restored-compacted")
    assert restored["pipeline"]["id"] == "100"


def test_refuses_oversized_restore_summary_before_replacing_output(
    scenario, monkeypatch
):
    _, _, api, root = scenario
    monkeypatch.setattr(status_publication, "MAX_RESTORE_SUMMARY", 1)
    destination = root / "preserved"
    destination.mkdir()
    (destination / "sentinel").write_text("preserve")
    with pytest.raises(PublicationError) as refused:
        publish(api, environment(scenario, 90), incoming(scenario, 90), destination)
    assert (refused.value.stage, refused.value.category) == ("retention", "size_limit")
    assert (destination / "sentinel").read_text() == "preserve"


def test_health_only_cannot_bootstrap_a_test_snapshot(scenario):
    _, _, api, root = scenario
    with pytest.raises(PublicationError) as refused:
        publish(
            api, environment(scenario, 101, True), root / "absent", root / "refused"
        )
    assert refused.value.stage == "incoming_report"
    assert not (root / "refused").exists()


def test_health_only_retains_system_definition_and_source_versions(scenario):
    _, _, api, root = scenario
    source = incoming(scenario, 90)
    raw = json.loads((source / "summary.json").read_text())
    system = system_snapshot(
        ROOT / "config/deploy-status-features.json", ROOT, environment(scenario, 90)
    )
    raw["system"] = system
    annotations = root / "annotations.json"
    annotations.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "issueAnnotations": json.loads((DATA / "issues.json").read_text())[
                    "annotations"
                ],
            }
        )
    )
    annotate_issues(
        raw["issueMetadata"],
        annotations,
        root,
        environment(scenario, 90)["CI_COMMIT_SHA"],
    )
    issue_metadata = copy.deepcopy(raw["issueMetadata"])
    (source / "summary.json").write_text(json.dumps(raw))
    publish(api, environment(scenario, 90), source, root / "first-system")
    api.retain(root / "first-system", 90, 900)
    result = publish(
        api, environment(scenario, 101, True), root / "absent", root / "system-health"
    )
    assert result["system"] == system
    assert result["issueMetadata"] == issue_metadata
    assert result["system"]["architecture"]["commit"] == "76e2593"


def test_normal_pending_then_health_then_normal_preserves_latest_test_observation(
    scenario,
):
    _, _, api, root = scenario
    first = initial(scenario)
    api.pipelines.update(
        {
            100: ["deploy-status"],
            101: ["staging-runtime-before", "staging-health", "staging-runtime-after"],
        }
    )
    monitor = publish(
        api, environment(scenario, 101, True), root / "absent", root / "health-101"
    )
    assert monitor["pipeline"] == first["pipeline"]
    assert (
        monitor["generatedAt"] == first["generatedAt"]
        and monitor["tests"] == first["tests"]
    )
    assert len(monitor["history"]["entries"]) == 1
    api.retain(root / "health-101", 101, 901)
    normal = publish(
        api, environment(scenario, 100), incoming(scenario, 100), root / "normal-100"
    )
    assert normal["pipeline"]["id"] == "100" and len(normal["history"]["entries"]) == 2
    api.retain(root / "normal-100", 100, 902)
    retry = publish(
        api,
        environment(scenario, 101, True),
        root / "absent",
        root / "old-health-retry",
    )
    assert retry["pipeline"]["id"] == "100" and len(retry["history"]["entries"]) == 2


def test_newer_normal_report_refuses_older_report_without_mutating_output(scenario):
    _, _, api, root = scenario
    initial(scenario)
    api.pipelines.update({100: ["deploy-status"], 102: ["deploy-status"]})
    output = root / "existing"
    output.mkdir()
    (output / "sentinel").write_text("preserve")
    with pytest.raises(PublicationError) as refused:
        publish(api, environment(scenario, 100), incoming(scenario, 100), output)
    assert refused.value.stage == "freshness"
    assert (output / "sentinel").read_text() == "preserve"


@pytest.mark.issue(420)
def test_nightly_adds_measurements_without_changing_the_published_tests(scenario):
    _, _, api, root = scenario
    first = initial(scenario)
    api.pipelines[101] = NIGHTLY_JOBS
    site = root / "nightly-101"
    result = publish(
        api,
        environment(scenario, 101, nightly=True),
        root / "absent",
        site,
        nightly_path=NIGHTLY,
        specification=SPECIFICATION,
    )
    assert result["nightly"] == append_history(
        json.loads(NIGHTLY.read_text()), None
    ) | {"requirements": STATEMENTS}
    assert result["pipeline"] == first["pipeline"] and result["tests"] == first["tests"]
    assert len(result["history"]["entries"]) == 1
    assert (
        json.loads((site / "summary.json").read_text())["nightly"]
        == (result["nightly"])
    )


@pytest.mark.issue(420)
def test_newer_nightly_pipeline_neither_blocks_nor_erases_the_next_report(scenario):
    _, _, api, root = scenario
    initial(scenario)
    api.pipelines.update({100: ["deploy-status"], 101: NIGHTLY_JOBS})
    publish(
        api,
        environment(scenario, 101, nightly=True),
        root / "absent",
        root / "nightly-101",
        nightly_path=NIGHTLY,
        specification=SPECIFICATION,
    )
    api.retain(root / "nightly-101", 101, 901)
    normal = publish(
        api,
        environment(scenario, 100),
        incoming(scenario, 100),
        root / "normal-100",
        specification=SPECIFICATION,
    )
    assert normal["pipeline"]["id"] == "100"
    assert normal["nightly"] == append_history(
        json.loads(NIGHTLY.read_text()), None
    ) | {"requirements": STATEMENTS}


@pytest.mark.issue(420)
@pytest.mark.parametrize(
    "case,stage",
    [
        ("started by hand", "publication"),
        ("first publication", "incoming_report"),
        ("no report", "assembly"),
    ],
)
def test_nightly_publication_refuses_without_schedule_snapshot_or_report(
    scenario, case, stage
):
    _, _, api, root = scenario
    env = environment(scenario, 101, nightly=True)
    report = NIGHTLY
    if case == "started by hand":
        env["CI_PIPELINE_SOURCE"] = "web"
    if case != "first publication":
        initial(scenario)
    if case == "no report":
        report = root / "absent.json"
    with pytest.raises(PublicationError) as refused:
        publish(api, env, root / "absent", root / "refused", nightly_path=report)
    assert refused.value.stage == stage
    assert not (root / "refused").exists()


@pytest.mark.issue(420)
def test_retained_nightly_is_sanitized_and_an_unusable_one_is_dropped(scenario):
    _, base, _, _ = scenario
    env = environment(scenario, 90)
    raw = copy.deepcopy(base)
    raw["pipeline"].update(branch="main")
    nightly = json.loads(NIGHTLY.read_text())
    raw["nightly"] = copy.deepcopy(nightly) | {"extra": "<script>"}
    assert status_publication.safe_summary(raw, env)["nightly"] == nightly
    raw["nightly"]["pipeline"]["url"] = "javascript:alert(1)"
    assert "nightly" not in status_publication.safe_summary(raw, env)


@pytest.mark.issue(1073)
def test_47_qa_4_nightly_history_grows_and_is_carried_forward(scenario):
    _, _, api, root = scenario
    initial(scenario)
    api.pipelines.update(
        {
            100: ["deploy-status"],
            101: NIGHTLY_JOBS,
            102: NIGHTLY_JOBS,
            103: ["staging-runtime-before", "staging-health", "staging-runtime-after"],
        }
    )
    publish(
        api,
        environment(scenario, 101, nightly=True),
        root / "absent",
        root / "nightly-101",
        nightly_path=NIGHTLY,
    )
    api.retain(root / "nightly-101", 101, 901)
    second = json.loads(NIGHTLY.read_text())
    second["pipeline"]["id"] = "261001"
    second["measuredAt"] = "2026-11-06T02:25:00+00:00"
    second_path = root / "second-night.json"
    second_path.write_text(json.dumps(second))
    nights = publish(
        api,
        environment(scenario, 102, nightly=True),
        root / "absent",
        root / "nightly-102",
        nightly_path=second_path,
    )["nightly"]
    assert [(row["pipeline"], row["measuredAt"]) for row in nights["history"]] == [
        ("261000", "2026-11-05T02:25:00+00:00"),
        ("261001", "2026-11-06T02:25:00+00:00"),
    ]
    api.retain(root / "nightly-102", 102, 902)
    normal = publish(
        api, environment(scenario, 100), incoming(scenario, 100), root / "normal-100"
    )
    assert normal["nightly"] == nights
    api.retain(root / "normal-100", 100, 903)
    health = publish(
        api, environment(scenario, 103, True), root / "absent", root / "health-103"
    )
    assert health["nightly"] == nights


@pytest.mark.parametrize("field,value", [("id", "89"), ("commit", "wrong-commit")])
def test_incoming_pipeline_and_commit_must_match_publishing_job(scenario, field, value):
    _, _, api, root = scenario
    source = incoming(scenario, 90)
    raw = json.loads((source / "summary.json").read_text())
    raw["pipeline"][field] = value
    (source / "summary.json").write_text(json.dumps(raw))
    with pytest.raises(PublicationError) as refused:
        publish(api, environment(scenario, 90), source, root / "refused")
    assert refused.value.stage == "incoming_report"
    assert not (root / "refused").exists()


def test_health_only_rebinds_deployment_feature_and_mr_without_changing_tests(scenario):
    fixture, _, api, root = scenario
    source = incoming(scenario, 90)
    raw = json.loads((source / "summary.json").read_text())
    commit_a = fixture["commits"]["90"]
    commit_b = fixture["commits"]["100"]
    deployment_a = {"commit": commit_a, "environment": "staging", "jobId": 10}
    deployment_b = {"commit": commit_b, "environment": "staging", "jobId": 11}
    raw["deployment"] = deployment_a
    raw["features"]["items"][0]["stagingVerification"] = {
        **evidence(
            "passed",
            source="https://example.test/check/A",
            commit=commit_a,
            observed_at=fixture["times"]["90"],
            environment="staging",
        ),
        "scope": "historical",
    }
    raw["operations"]["mergeRequests"] = [
        {"iid": 1, "title": fixture["oldMrTitle"], "url": fixture["projectUrl"]}
    ]
    (source / "summary.json").write_text(json.dumps(raw))
    first = publish(
        api,
        environment(scenario, 90),
        source,
        root / "first",
        current_deployment=deployment_a,
    )
    api.retain(root / "first", 90, 900)
    api.pipelines[101] = [
        "staging-runtime-before",
        "staging-health",
        "staging-runtime-after",
    ]
    result = publish(
        api,
        environment(scenario, 101, True),
        root / "absent",
        root / "next",
        current_deployment=deployment_b,
    )
    assert result["operations"]["checkedDeployment"]["commit"] == commit_b
    feature = result["features"]["items"][0]
    assert feature["stagingVerification"]["state"] == "unknown"
    assert feature["historicalStagingVerification"]["provenance"]["commit"] == commit_a
    assert result["operations"]["mergeRequestsCommit"] == commit_b
    assert (
        result["operations"]["mergeRequests"][0]["title"]
        == fixture["mergeRequests"][0]["title"]
    )
    assert (
        result["tests"] == first["tests"]
        and result["generatedAt"] == first["generatedAt"]
    )
    assert [row["observationId"] for row in result["history"]["entries"]] == [
        row["observationId"] for row in first["history"]["entries"]
    ]
    assert "fictional-secret" not in json.dumps(result)


def test_manifest_missing_on_modern_snapshot_refuses_reset_but_legacy_is_migrated(
    scenario,
    monkeypatch,
    capsys,
):
    _, _, api, root = scenario
    initial(scenario)
    del api.artifacts[900]["status-public/manifest.json"]
    with pytest.raises(PublicationError) as refused:
        restore_previous(api, environment(scenario, 90), root / "modern-refused")
    assert (
        refused.value.stage == "previous_manifest" and refused.value.http_status == 404
    )
    legacy = json.loads(api.artifacts[900]["status-public/summary.json"])
    for key in ("history", "features", "issueMetadata"):
        legacy.pop(key, None)
    legacy["operations"] = {
        "health": {"state": "unavailable", "checkedAt": None},
        "issues": None,
        "mergeRequests": [],
    }
    for row in [*legacy["sources"], *legacy["tests"], *legacy["issueChecks"]]:
        row.pop("provenance", None)
    api.artifacts[900]["status-public/summary.json"] = json.dumps(legacy).encode()
    restored, job = restore_previous(api, environment(scenario, 90), root / "legacy")
    assert restored["pipeline"]["id"] == "90" and job["id"] == 900
    assert len(list((root / "legacy").glob("*.json"))) == 1
    api.pipelines[100] = ["deploy-status"]
    source = incoming(scenario, 100)
    destination = root / "legacy-published"
    monkeypatch.setattr(deploy_status, "GitLab", lambda env: api)
    monkeypatch.setattr(deploy_status, "api_snapshot", lambda env: ([], None, []))
    for key, value in environment(scenario, 100).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "deploy_status.py",
            "--publish",
            "--incoming",
            str(source),
            "--output",
            str(destination),
        ],
    )
    deploy_status.main()
    output = capsys.readouterr()
    assert output.out == output.err == ""
    published = json.loads((destination / "summary.json").read_text())
    assert [entry["pipeline"]["id"] for entry in published["history"]["entries"]] == [
        "90",
        "100",
    ]


@pytest.mark.parametrize(
    "problem",
    ["traversal", "duplicate", "symlink", "expanded", "manifest", "entry-hash"],
)
def test_unsafe_or_corrupt_zip_cannot_restore_over_valid_history(tmp_path, problem):
    name = "20261016T100000000000Z.json"
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        info = zipfile.ZipInfo("../outside.json" if problem == "traversal" else name)
        if problem == "symlink":
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, b"{}")
        if problem == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate name"):
                archive.writestr(name, b"{}")
    content = data.getvalue()
    manifest = {
        "historySha256": "wrong" if problem == "manifest" else digest(content),
        "historyFiles": {name: "wrong" if problem == "entry-hash" else digest(b"{}")},
    }
    if problem == "expanded":
        # A forged central-directory size must be rejected before extraction.
        central = content.index(b"PK\x01\x02")
        content = (
            content[: central + 24]
            + (300_000_000).to_bytes(4, "little")
            + content[central + 28 :]
        )
        manifest["historySha256"] = digest(content)
    with pytest.raises((ValueError, zipfile.BadZipFile)):
        unpack_history(content, manifest, tmp_path)
    assert not (tmp_path.parent / "outside.json").exists()


def test_publication_calculates_progress_and_health_only_preserves_it(
    scenario, monkeypatch
):
    from scripts.progress_forecast import forecast, history_ledger

    fixture = json.loads((DATA / "progress.json").read_text())
    expected = forecast(
        history_ledger(fixture["snapshots"], ""), fixture["asOf"], "main-head"
    )
    calls = []

    def calculate(repo, env, *, api):
        calls.append(env["CI_COMMIT_SHA"])
        return expected

    monkeypatch.setattr(status_publication, "progress_snapshot", calculate)
    first = initial(scenario)
    assert first["progress"] == expected
    _, _, api, root = scenario
    second = publish(
        api,
        environment(scenario, 100, health_only=True),
        root / "no-incoming",
        root / "health-progress",
    )
    assert second["progress"] == expected
    assert len(calls) == 1
    saved = json.loads((root / "health-progress/summary.json").read_text())
    assert saved["progress"] == expected


def test_report_import_failure_preserves_other_sections_and_health_publication(
    scenario,
):
    first = initial(scenario)
    assert first["progress"]["state"] == "unavailable"
    assert first["progress"]["reasonCode"] == "history_unverified"
    assert first["tests"]
    assert first["sources"]
    _, _, api, root = scenario
    second = publish(
        api,
        environment(scenario, 100, health_only=True),
        root / "no-incoming",
        root / "health-import-failure",
    )
    assert second["progress"] == first["progress"]
    assert (
        json.loads((root / "health-import-failure/summary.json").read_text())[
            "progress"
        ]
        == first["progress"]
    )


@pytest.mark.issue(1191)
def test_48_qa_2_publication_adds_the_shown_nfr_statements(scenario):
    _, _, api, root = scenario
    initial(scenario)
    api.pipelines.update({100: ["deploy-status"], 101: NIGHTLY_JOBS})
    nightly = publish(
        api,
        environment(scenario, 101, nightly=True),
        root / "absent",
        root / "nightly-101",
        nightly_path=NIGHTLY,
        specification=SPECIFICATION,
    )["nightly"]
    assert nightly["requirements"] == STATEMENTS
    api.retain(root / "nightly-101", 101, 901)
    normal = publish(
        api,
        environment(scenario, 100),
        incoming(scenario, 100),
        root / "normal-100",
        specification=SPECIFICATION,
    )["nightly"]
    assert normal["requirements"] == STATEMENTS
