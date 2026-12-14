"""Restore, merge and retain the independent report under its CI publication lock."""

import hashlib
import io
import json
import re
import shutil
import stat
import zipfile
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError

try:
    from scripts.deployment_details import evidence
    from scripts.nightly_report import append_history, nfr_statements, sanitize_nightly
    from scripts.operational_status import load_health, merge_health, sanitize_health
    from scripts.progress_forecast import progress_snapshot
    from scripts.sprint_status import (
        BaselineError,
        capture_history,
        history_snapshot,
        observation_id,
        validate_snapshot,
    )
    from scripts.status_transport import SizeLimitError
except ModuleNotFoundError:
    from deployment_details import evidence
    from nightly_report import append_history, nfr_statements, sanitize_nightly
    from operational_status import load_health, merge_health, sanitize_health
    from progress_forecast import progress_snapshot
    from sprint_status import (
        BaselineError,
        capture_history,
        history_snapshot,
        observation_id,
        validate_snapshot,
    )
    from status_transport import SizeLimitError

SPECIFICATION = (
    Path(__file__).resolve().parents[1]
    / "docs/system-specification/03-functional-and-non-functional-requirements.md"
)
MAX_LEGACY_SUMMARY = 16 * 1024 * 1024
MAX_RESTORE_SUMMARY = 5_000_000
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_HISTORY = 1000
MAX_HISTORY_ENTRY = 5_000_000
FILENAME = re.compile(r"\d{8}T\d{12}Z\.json")
SUMMARY_FIELDS = {
    "schemaVersion",
    "generatedAt",
    "pipeline",
    "deployment",
    "counts",
    "sources",
    "tests",
    "issueChecks",
    "disabledLevels",
    "notices",
    "coverage",
    "contact",
    "operations",
    "sprint",
    "features",
    "issueMetadata",
    "history",
    "system",
    "progress",
}
PUBLICATION_STAGES = {
    "initialization",
    "publication",
    "freshness",
    "deployment_ledger",
    "pipeline_jobs",
    "previous_summary",
    "previous_manifest",
    "history_restore",
    "incoming_report",
    "assembly",
    "history_update",
    "coverage",
    "render",
    "retention",
    "output",
}


class PublicationError(ValueError):
    """Only fixed diagnostic fields are public; chained causes remain private."""

    def __init__(self, stage, error):
        self.stage = stage if stage in PUBLICATION_STAGES else "publication"
        self.category = (
            "http"
            if isinstance(error, HTTPError)
            else "timeout"
            if isinstance(error, TimeoutError)
            or (isinstance(error, URLError) and isinstance(error.reason, TimeoutError))
            else "network"
            if isinstance(error, URLError)
            else "json"
            if isinstance(error, json.JSONDecodeError)
            else "archive"
            if isinstance(error, zipfile.BadZipFile)
            else "filesystem"
            if isinstance(error, OSError)
            else "size_limit"
            if isinstance(error, SizeLimitError)
            else "validation"
            if isinstance(error, (ValueError, KeyError, TypeError, AttributeError))
            else "runtime"
        )
        status = error.code if isinstance(error, HTTPError) else None
        self.http_status = (
            status if type(status) is int and 100 <= status <= 599 else None
        )
        self.diagnostic = (
            f"Publication refused: stage={self.stage} category={self.category}"
        )
        if self.http_status is not None:
            self.diagnostic += f" http_status={self.http_status}"
        self.diagnostic += "; published state is preserved."
        super().__init__(self.diagnostic)


@contextmanager
def publication_step(stage):
    try:
        yield
    except PublicationError:
        raise
    except Exception as error:
        raise PublicationError(stage, error) from error


def digest(value):
    return hashlib.sha256(value).hexdigest()


@publication_step("deployment_ledger")
def latest_pages_job(api, branch):
    """The Pages environment ledger establishes first or previous publication."""
    rows = api.get(
        "deployments",
        {
            "environment": "deploy-status",
            "status": "success",
            "order_by": "id",
            "sort": "desc",
            "per_page": 1,
        },
    )
    if not isinstance(rows, list) or len(rows) > 1:
        raise ValueError("Invalid Pages deployment inventory")
    if not rows:
        return None
    row = rows[0]
    if row.get("environment", {}).get("name") != "deploy-status":
        raise ValueError("Previous publication is from another environment")
    deployable = row["deployable"]
    pipeline = deployable["pipeline"]
    job_id, pipeline_id = str(deployable["id"]), str(pipeline["id"])
    if (
        not re.fullmatch(r"[1-9]\d*", job_id)
        or not re.fullmatch(r"[1-9]\d*", pipeline_id)
        or row.get("status") != "success"
        or row.get("ref") != branch
        or deployable.get("name") != "deploy-status-pages"
        or deployable.get("status") != "success"
        or deployable.get("ref") != branch
        or pipeline.get("ref") != branch
        or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", row.get("sha", ""))
        or pipeline.get("sha") != row["sha"]
        or deployable.get("commit", {}).get("id") != row["sha"]
    ):
        raise ValueError("Invalid previous publication deployment/pipeline identity")
    # A later failed retry must not hide the successful job recorded by the ledger.
    with publication_step("pipeline_jobs"):
        matches = [
            job
            for job in api.jobs(pipeline_id, include_retried=True)
            if str(job.get("id")) == job_id
        ]
        if len(matches) != 1:
            raise ValueError("Previous publication job is missing or ambiguous")
        job = matches[0]
        if (
            job.get("name") != "deploy-status-pages"
            or job.get("status") != "success"
            or job.get("ref") != branch
            or str(job.get("pipeline", {}).get("id")) != pipeline_id
            or job.get("pipeline", {}).get("ref") != branch
            or job.get("pipeline", {}).get("sha") != row["sha"]
            or job.get("commit", {}).get("id") != row["sha"]
            or (
                job.get("environment") is not None
                and job["environment"].get("name") != "deploy-status"
            )
        ):
            raise ValueError(
                "Previous publication is not a successful default-branch Pages job"
            )
        return job


@publication_step("freshness")
def check_report_freshness(api, env):
    """Health-only pipelines cannot supersede an actual report producer."""
    current = int(env["CI_PIPELINE_ID"])
    for page in range(1, 11):
        pipelines = api.get(
            "pipelines",
            {
                "ref": env["CI_DEFAULT_BRANCH"],
                "order_by": "id",
                "sort": "desc",
                "per_page": 100,
                "page": page,
            },
        )
        for pipeline in pipelines:
            number = int(pipeline["id"])
            if number == current:
                return
            if number < current:
                raise ValueError("Current report pipeline not found")
            jobs = api.jobs(number)
            names = {job["name"] for job in jobs}
            if "deploy-status" in names:
                raise ValueError("A newer default-branch report pipeline exists")
            if "nightly-report" in names:
                continue  # the nightly report reuses the published test snapshot
            if (
                not {
                    "staging-runtime-before",
                    "staging-health",
                    "staging-runtime-after",
                }
                <= names
            ):
                raise ValueError("A newer pipeline cannot be classified safely")
        if len(pipelines) < 100:
            raise ValueError("Current report pipeline not found")
    raise ValueError("Report freshness inventory limit exceeded")


def safe_summary(raw, env):
    validate_snapshot(raw)
    if raw["pipeline"].get("branch") != env["CI_DEFAULT_BRANCH"]:
        raise ValueError("Snapshot is from another branch")
    if raw["pipeline"].get("projectUrl") not in (None, env.get("CI_PROJECT_URL")):
        raise ValueError("Snapshot is from another project")
    summary = {key: value for key, value in raw.items() if key in SUMMARY_FIELDS}
    summary["deployment"] = safe_deployment(raw.get("deployment"))
    operations = raw.get("operations") or {}
    summary["operations"] = {
        key: operations[key]
        for key in (
            "issues",
            "mergeRequests",
            "mergeRequestsCommit",
            "mergeRequestsState",
            "historicalMergeRequests",
        )
        if key in operations
    }
    if "checkedDeployment" in operations:
        summary["operations"]["checkedDeployment"] = safe_deployment(
            operations["checkedDeployment"]
        )
    summary["operations"]["health"] = sanitize_health(operations.get("health"))
    if raw.get("nightly") is not None:
        try:
            summary["nightly"] = sanitize_nightly(raw["nightly"])
        except (ValueError, KeyError, TypeError, AttributeError):
            pass  # an unusable retained nightly report is shown as not recorded
    return summary


def safe_deployment(value):
    if not value:
        return None
    if (
        not isinstance(value, dict)
        or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", value.get("commit", ""))
        or value.get("environment") != "staging"
    ):
        raise ValueError("Invalid staging deployment metadata")
    return {
        key: value[key]
        for key in (
            "commit",
            "branch",
            "jobId",
            "environment",
            "finishedAt",
            "url",
            "jobUrl",
            "imageRef",
        )
        if key in value
    }


def bind_current_deployment(summary, deployment, api):
    operations = summary.setdefault("operations", {})
    old_commit = operations.get("mergeRequestsCommit") or (
        summary.get("deployment") or {}
    ).get("commit")
    if operations.get("mergeRequests"):
        operations["historicalMergeRequests"] = {
            "commit": old_commit,
            "items": [
                {key: row[key] for key in ("iid", "title", "url") if key in row}
                for row in operations["mergeRequests"]
            ],
        }
    operations["checkedDeployment"] = safe_deployment(deployment)
    operations["mergeRequests"], operations["mergeRequestsState"] = [], "unknown"
    operations["mergeRequestsCommit"] = deployment.get("commit") if deployment else None
    if deployment:
        try:
            rows = api.get(f"repository/commits/{deployment['commit']}/merge_requests")
            operations["mergeRequests"] = [
                {"iid": row["iid"], "title": row["title"], "url": row["web_url"]}
                for row in rows
                if row.get("state") == "merged"
            ]
            operations["mergeRequestsState"] = "available"
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    for feature in summary.get("features", {}).get("items", []):
        verification = feature.get("stagingVerification") or {}
        if not deployment or verification.get("provenance", {}).get(
            "commit"
        ) != deployment.get("commit"):
            if verification.get("state") in ("passed", "failed"):
                feature["historicalStagingVerification"] = verification
            feature["stagingVerification"] = {
                **evidence(
                    reason="No explicit verification for the currently observed deployment version.",
                    commit=deployment.get("commit") if deployment else None,
                    environment="staging",
                ),
                "scope": "historical",
            }


def unpack_history(data, manifest, directory):
    if len(data) > MAX_ARCHIVE or digest(data) != manifest["historySha256"]:
        raise ValueError("History archive size/hash mismatch")
    expected = manifest["historyFiles"]
    if (
        not isinstance(expected, dict)
        or not expected
        or len(expected) > MAX_HISTORY
        or any(not FILENAME.fullmatch(name) for name in expected)
    ):
        raise ValueError("Invalid history manifest")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        names = [item.filename for item in entries]
        if (
            len(names) != len(set(names))
            or set(names) != set(expected)
            or sum(item.file_size for item in entries) > MAX_EXPANDED
        ):
            raise ValueError("Invalid archive inventory")
        for item in entries:
            if (
                not FILENAME.fullmatch(item.filename)
                or item.file_size > MAX_HISTORY_ENTRY
                or stat.S_ISLNK(item.external_attr >> 16)
                or item.flag_bits & 1
                or item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                raise ValueError("Unsafe history archive entry")
            content = archive.read(item)
            if digest(content) != expected[item.filename]:
                raise ValueError("History entry hash mismatch")
            json.loads(content)
            (directory / item.filename).write_bytes(content)
    if history_snapshot(directory)["state"] != "available":
        raise ValueError("Retained history is invalid")


@publication_step("history_restore")
def restore_previous(api, env, directory):
    directory.mkdir(parents=True, exist_ok=True)
    job = latest_pages_job(api, env["CI_DEFAULT_BRANCH"])
    if job is None:
        return None, None
    missing_manifest = None
    with publication_step("previous_manifest"):
        try:
            manifest = json.loads(
                api.artifact_bytes(job["id"], "status-public/manifest.json")
            )
        except HTTPError as error:
            if error.code != 404:
                raise
            missing_manifest = error
            manifest = None
        else:
            if (
                type(manifest["schemaVersion"]) is not int
                or manifest["schemaVersion"] not in (1, 2)
                or manifest["projectId"] != str(env["CI_PROJECT_ID"])
                or manifest["branch"] != env["CI_DEFAULT_BRANCH"]
                or manifest["environment"] != "deploy-status"
            ):
                raise ValueError("Previous publication manifest does not match")
    compact = manifest is not None and manifest["schemaVersion"] == 2
    with publication_step("previous_summary"):
        content = (
            api.artifact_bytes(
                job["id"],
                "status-public/restore-summary.json",
                limit=MAX_RESTORE_SUMMARY,
            )
            if compact
            else api.artifact_bytes(
                job["id"], "status-public/summary.json", limit=MAX_LEGACY_SUMMARY
            )
        )
    with publication_step("previous_manifest"):
        if manifest is not None:
            hash_field = "restoreSummarySha256" if compact else "summarySha256"
            if manifest[hash_field] != digest(content):
                raise ValueError("Previous summary does not match its manifest")
    with publication_step("previous_summary"):
        raw = json.loads(content)
        if compact and "history" in raw:
            raise ValueError("Restore summary must not contain rendered history")
        summary = safe_summary(raw, env)
    if missing_manifest is not None:
        with publication_step("previous_manifest"):
            modern_fields = {"history", "features", "issueMetadata"} & set(raw)
            modern_provenance = any(
                "provenance" in row
                for key in ("sources", "tests", "issueChecks")
                for row in raw.get(key, [])
            )
            modern_health = "checks" in (raw.get("operations", {}).get("health") or {})
            if modern_fields or modern_provenance or modern_health:
                raise missing_manifest
        # A known pre-manifest publication supplies the first dated observation.
        source = directory.parent / "legacy-summary.json"
        source.write_bytes(content)
        capture_history(source, directory.parent / "no-sprint.json", directory)
        return summary, job
    data = api.artifact_bytes(job["id"], "status-public/history.zip", limit=MAX_ARCHIVE)
    unpack_history(data, manifest, directory)
    return summary, job


@publication_step("retention")
def pack_history(directory, site):
    files = sorted(directory.glob("*.json"))
    if len(files) > MAX_HISTORY:
        raise ValueError("History retention limit reached; owner action required")
    output = site / "history.zip"
    published = site / "history"
    published.mkdir()
    expanded_size = 0
    hashes = {}
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            if not FILENAME.fullmatch(path.name):
                raise ValueError("Unexpected history filename")
            content = json.dumps(
                json.loads(path.read_bytes()), separators=(",", ":")
            ).encode("utf-8")
            expanded_size += len(content)
            if len(content) > MAX_HISTORY_ENTRY or expanded_size > MAX_EXPANDED:
                raise ValueError(
                    "History retention limit reached; owner action required"
                )
            (published / path.name).write_bytes(content)
            archive.writestr(path.name, content)
            hashes[path.name] = digest(content)
    if output.stat().st_size > MAX_ARCHIVE:
        raise ValueError("History archive limit reached; owner action required")
    return hashes


@publication_step("history_update")
def append_report(summary, sprint_config, directory, temporary):
    # Rebuilt report time alone must not manufacture another observation.
    source = temporary / "current-summary.json"
    source.write_text(json.dumps(summary))
    try:
        capture_history(source, sprint_config, directory)
    except BaselineError as error:
        if "already exists" not in str(error):
            raise
        # Only the same evidence is idempotent; a same-time different observation is invalid.
        sprint = None
        if sprint_config.exists():
            config = json.loads(sprint_config.read_text())
            sprint = {
                key: config.get(key)
                for key in ("sprintId", "goal", "startsOn", "endsOn", "issues")
            }
        expected = observation_id(summary, sprint)
        if not any(
            json.loads(path.read_text()).get("observationId") == expected
            for path in directory.glob("*.json")
        ):
            raise


@publication_step("history_update")
def import_local_history(source, destination):
    if not source.exists():
        return
    if history_snapshot(source)["state"] != "available":
        raise ValueError("Version-controlled history is invalid")
    existing = {
        json.loads(path.read_text())["observationId"]
        for path in destination.glob("*.json")
    }
    for path in source.glob("*.json"):
        row = json.loads(path.read_text())
        if row["observationId"] in existing:
            continue
        if not FILENAME.fullmatch(path.name) or (destination / path.name).exists():
            raise ValueError(
                "Version-controlled history conflicts with retained history"
            )
        shutil.copyfile(path, destination / path.name)
        existing.add(row["observationId"])


@publication_step("publication")
def publish(
    api,
    env,
    incoming,
    output,
    *,
    current_deployment=None,
    health_path=None,
    nightly_path=None,
    specification=SPECIFICATION,
):
    """Called only inside deploy-status-pages' resource group, never from the browser."""
    if env.get("CI_COMMIT_BRANCH") != env["CI_DEFAULT_BRANCH"]:
        raise ValueError("Only the default branch may publish")
    health_only = env.get("DEPLOY_STATUS_HEALTH_ONLY") == "true"
    if health_only and env.get("CI_PIPELINE_SOURCE") != "schedule":
        raise ValueError("Health-only publication requires its explicit schedule")
    nightly = env.get("NIGHTLY") == "true"
    if nightly and env.get("CI_PIPELINE_SOURCE") != "schedule":
        raise ValueError("Nightly publication requires its explicit schedule")
    # Health-only and nightly runs add their observation to the published tests.
    reuse = health_only or nightly
    if not reuse:
        check_report_freshness(api, env)
    # Work is disposable until every validation passes; existing published data is untouched.
    scratch = output.parent / ".status-publication"
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    history_dir = scratch / "history"
    previous, previous_job = restore_previous(api, env, history_dir)
    with publication_step("incoming_report"):
        if reuse:
            if previous is None:
                raise ValueError(
                    "A health-only or nightly run cannot invent the first test snapshot"
                )
            summary = previous
        else:
            summary = safe_summary(
                json.loads((incoming / "summary.json").read_text()), env
            )
            if str(summary["pipeline"].get("id")) != str(
                env["CI_PIPELINE_ID"]
            ) or summary["pipeline"].get("commit") != env.get("CI_COMMIT_SHA"):
                raise ValueError(
                    "Incoming report pipeline/commit does not match the publishing job"
                )
            if previous and int(summary["pipeline"]["id"]) < int(
                previous["pipeline"]["id"]
            ):
                raise ValueError("A newer test snapshot is already published")
    with publication_step("assembly"):
        deployment = safe_deployment(current_deployment)
        candidates = [summary.get("operations", {}).get("health")]
        if previous:
            candidates.append(previous.get("operations", {}).get("health"))
        if health_path and health_path.exists():
            candidates.append(
                load_health(
                    health_path, deployment, expected_pipeline=env.get("CI_PIPELINE_ID")
                )
            )
        summary.setdefault("operations", {})["health"] = merge_health(
            candidates, deployment
        )
        bind_current_deployment(summary, deployment, api)
        if nightly:
            if not (nightly_path and nightly_path.exists()):
                raise ValueError("Nightly report unavailable")
            summary["nightly"] = append_history(
                sanitize_nightly(json.loads(nightly_path.read_text())),
                previous and previous.get("nightly"),
            )
        elif previous and previous.get("nightly"):
            summary["nightly"] = previous["nightly"]  # kept until the next night
        if summary.get("nightly"):
            # Read at every publication, so the (i) texts follow the specification (#1191).
            summary["nightly"]["requirements"] = nfr_statements(
                specification.read_text(), summary["nightly"]
            )
        if not reuse:
            summary["progress"] = progress_snapshot(
                Path(__file__).resolve().parents[1], env, api=api
            )
    with publication_step("history_update"):
        if not reuse:
            import_local_history(
                Path(
                    env.get("DEPLOY_STATUS_HISTORY_DIR", "config/deploy-status-history")
                ),
                history_dir,
            )
            append_report(
                summary,
                Path(
                    env.get(
                        "DEPLOY_STATUS_SPRINT_CONFIG",
                        "config/deploy-status-sprint.json",
                    )
                ),
                history_dir,
                scratch,
            )
        summary["history"] = history_snapshot(history_dir)
        if summary["history"]["state"] != "available":
            raise ValueError("Publication history is invalid")
    try:
        from scripts.deploy_status import write_site
    except ModuleNotFoundError:
        from deploy_status import write_site

    with publication_step("render"):
        staged = scratch / "site"
        staged.mkdir()
        coverage = incoming / "coverage.xml"
        if reuse and summary.get("coverage", {}).get("state") == "available":
            with publication_step("coverage"):
                if not previous_job:
                    raise ValueError("Coverage source unavailable")
                coverage = scratch / "coverage.xml"
                coverage.write_bytes(
                    api.artifact_bytes(previous_job["id"], "status-public/coverage.xml")
                )
        write_site(summary, staged, coverage)
    with publication_step("retention"):
        restore_summary = json.dumps(
            {key: value for key, value in summary.items() if key != "history"},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        if len(restore_summary) > MAX_RESTORE_SUMMARY:
            raise SizeLimitError("Restore summary exceeds size limit")
        (staged / "restore-summary.json").write_bytes(restore_summary)
        files = pack_history(history_dir, staged)
        manifest = {
            "schemaVersion": 2,
            "projectId": str(env["CI_PROJECT_ID"]),
            "branch": env["CI_DEFAULT_BRANCH"],
            "environment": "deploy-status",
            "restoreSummarySha256": digest(restore_summary),
            "historySha256": digest((staged / "history.zip").read_bytes()),
            "historyFiles": files,
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    with publication_step("output"):
        if output.exists():
            shutil.rmtree(output)
        shutil.move(str(staged), output)
        shutil.rmtree(scratch)
    return summary
