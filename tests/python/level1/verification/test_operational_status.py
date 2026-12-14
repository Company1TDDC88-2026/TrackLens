"""Read-only probes must validate bodies, runtime identity and credential boundaries."""

import copy
import io
import json
import os
import shutil
import subprocess
from datetime import datetime
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest
from scripts import operational_status as health
from scripts import status_transport as transport

DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/deploy-status"


@pytest.fixture
def fixture():
    return json.loads((DATA / "operations.json").read_text())


def proof(directory, fixture):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "health.json").write_text(json.dumps(fixture["probe"]))
    for name in ("before", "after"):
        (directory / f"runtime-{name}.json").write_text(
            json.dumps({**fixture[name], "runtime": fixture["runtime"]})
        )
    return directory / "health.json"


def test_runtime_proof_binds_actual_image_and_selects_no_private_fields(
    tmp_path, fixture
):
    result = health.load_health(
        proof(tmp_path, fixture),
        fixture["deployment"],
        datetime.fromisoformat(fixture["now"]),
        expected_pipeline="100",
    )
    assert result["state"] == "passed" and result["versionVerified"]
    assert result["checkedCommit"] == fixture["deployment"]["commit"]
    assert len(result["runtimeSources"]) == 2
    assert all(
        check["provenance"]["commit"] == result["checkedCommit"]
        for check in result["checks"].values()
    )
    assert "fictional-secret" not in json.dumps(result)
    assert (
        health.refresh_health(
            result, fixture["deployment"], datetime.fromisoformat(fixture["later"])
        )["state"]
        == "stale"
    )
    result["response"] = "fictional-secret"
    result["checks"]["api"]["body"] = "fictional-secret"
    assert "fictional-secret" not in json.dumps(health.sanitize_health(result))
    result["runtimeSources"][1]["observedAt"] = fixture["later"]
    assert (
        health.refresh_health(
            result, fixture["deployment"], datetime.fromisoformat(fixture["now"])
        )["state"]
        == "unknown"
    )


@pytest.mark.parametrize(
    "problem",
    [
        "image-id",
        "pod",
        "revision",
        "not-ready",
        "pipeline",
        "environment",
        "namespace",
        "time",
        "missing",
    ],
)
def test_changed_or_foreign_runtime_cannot_attest_a_commit(tmp_path, fixture, problem):
    path = proof(tmp_path, fixture)
    after_path = tmp_path / "runtime-after.json"
    after = json.loads(after_path.read_text())
    if problem == "image-id":
        for filename in ("runtime-before.json", "runtime-after.json"):
            row = json.loads((tmp_path / filename).read_text())
            row["runtime"]["imageID"] = fixture["wrongImage"]
            (tmp_path / filename).write_text(json.dumps(row))
    else:
        if problem == "pod":
            after["runtime"]["podUID"] += "-changed"
        if problem == "revision":
            after["runtime"]["revision"] += "-changed"
        if problem == "not-ready":
            after["runtime"]["ready"] = False
        if problem == "pipeline":
            after["pipelineId"] = "99"
        if problem == "environment":
            after["environment"] = "other"
        if problem == "namespace":
            after["namespace"] = "other"
        if problem == "time":
            after["checkedAt"] = fixture["before"]["checkedAt"]
        after_path.write_text(json.dumps(after))
    if problem == "missing":
        after_path.unlink()
    result = health.load_health(
        path,
        fixture["deployment"],
        datetime.fromisoformat(fixture["now"]),
        expected_pipeline="100",
    )
    assert result["state"] == "unknown" and result["checkedCommit"] is None
    assert result["checks"]["api"]["lastResult"] == "passed"
    assert result["checks"]["api"]["scope"] == "endpoint_only"


def test_endpoint_failure_survives_missing_runtime_and_old_health_never_overwrites_new(
    tmp_path, fixture
):
    fixture["probe"].update(authenticatedStatus="503", healthValid=False)
    path = proof(tmp_path, fixture)
    (tmp_path / "runtime-after.json").unlink()
    result = health.load_health(
        path, fixture["deployment"], datetime.fromisoformat(fixture["now"])
    )
    assert (
        result["state"] == "failed"
        and result["checks"]["database"]["lastResult"] == "failed"
    )
    assert result["checkedCommit"] is None
    earlier = copy.deepcopy(result)
    earlier["checkedAt"] = fixture["before"]["checkedAt"]
    # Malformed retained provenance is rejected rather than trusted or echoed.
    earlier["response"] = "fictional-secret"
    assert (
        health.merge_health(
            [result, earlier],
            fixture["deployment"],
            datetime.fromisoformat(fixture["now"]),
        )["checkedAt"]
        == result["checkedAt"]
    )


@pytest.mark.parametrize(
    "problem",
    ["html", "wrong-json", "too-large", "flow-html", "flow-wrong-json", "db-error"],
)
def test_status_200_does_not_override_json_contract_or_export_bodies(
    monkeypatch, tmp_path, fixture, problem
):
    rows = copy.deepcopy(fixture["http"])
    if problem == "html":
        rows["health"].update(contentType="text/html", body="fictional-secret")
    if problem == "wrong-json":
        rows["health"]["body"] = '{"status":"login"}'
    if problem == "too-large":
        rows["health"]["body"] = "fictional-secret" * 6000
    if problem == "flow-html":
        rows["flow"].update(contentType="text/html", body="fictional-secret")
    if problem == "flow-wrong-json":
        rows["flow"]["body"] = '{"events":"fictional-secret"}'
    if problem == "db-error":
        rows["health"].update(status="503", body="database error fictional-secret")
    calls = []

    def request(url, authorization=None):
        calls.append((url, authorization))
        name = (
            "health"
            if url.endswith("/health")
            else "flow"
            if "?limit=1" in url
            else "redirect"
            if url.startswith("http:")
            else "unauthenticated"
        )
        row = rows[name]
        return row["status"], row["contentType"], row["body"].encode(), row["location"]

    monkeypatch.setattr(health, "request_status", request)
    result = health.perform_probe(
        {**fixture["credentials"], "CI_PIPELINE_ID": "100", "CI_JOB_ID": "200"},
        now=lambda: datetime.fromisoformat(fixture["probe"]["checkedAt"]),
    )
    assert result["flowValid"] is (problem not in ("flow-html", "flow-wrong-json"))
    assert result["healthValid"] is (problem in ("flow-html", "flow-wrong-json"))
    assert calls[0][1] is None and calls[1][1] is None
    assert all(call[1].startswith("Basic ") for call in calls[2:])
    assert "fictional-secret" not in json.dumps(result)
    fixture["probe"] = result
    normalized = health.load_health(
        proof(tmp_path, fixture),
        fixture["deployment"],
        datetime.fromisoformat(fixture["now"]),
    )
    assert normalized["state"] == "failed"
    assert "fictional-secret" not in json.dumps(normalized)


class Response(io.BytesIO):
    status = 200
    headers = Message()


def test_artifact_cross_origin_redirect_drops_credentials_permanently(
    monkeypatch, fixture
):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            if len(calls) <= 2:
                headers = Message()
                headers["Location"] = (
                    fixture["objectStorage"]
                    if len(calls) == 1
                    else fixture["projectUrl"] + "/artifact"
                )
                raise HTTPError(request.full_url, 302, "not exported", headers, None)
            return Response(b'{"safe":true}')

    monkeypatch.setattr(transport, "build_opener", lambda handler: Opener())
    result = transport.read_json(
        fixture["projectUrl"] + "/artifact",
        {"PRIVATE-TOKEN": "fictional-secret"},
        artifact=True,
    )
    assert result == {"safe": True}
    assert dict(calls[0].header_items())["Private-token"] == "fictional-secret"
    assert not calls[1].header_items() and not calls[2].header_items()


def test_gitlab_build_metadata_alone_uses_json_artifact_redirect_policy(
    monkeypatch, fixture
):
    from scripts import deploy_status

    calls = []

    def read_json(url, headers, **options):
        calls.append((url, options["artifact"]))
        return {}

    monkeypatch.setattr(deploy_status, "read_json", read_json)
    api = deploy_status.GitLab(
        {"CI_API_V4_URL": fixture["projectUrl"], "CI_PROJECT_ID": "123"}
    )
    api.get("jobs/1/artifacts/build-metadata.json")
    api.get("jobs/1")
    api.get("jobs/1/artifacts/unexpected.json")
    assert [artifact for _, artifact in calls] == [True, False, False]


@pytest.mark.parametrize("artifact,insecure", [(False, False), (True, True)])
def test_api_cross_origin_and_insecure_artifact_redirects_are_refused(
    monkeypatch, fixture, artifact, insecure
):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            headers = Message()
            headers["Location"] = (
                fixture["insecureStorage"] if insecure else fixture["objectStorage"]
            )
            raise HTTPError(request.full_url, 302, "not exported", headers, None)

    monkeypatch.setattr(transport, "build_opener", lambda handler: Opener())
    with pytest.raises(ValueError):
        transport.read_bytes(
            fixture["projectUrl"], {"JOB-TOKEN": "fictional-secret"}, artifact=artifact
        )
    assert len(calls) == 1


def test_authenticated_probe_never_follows_redirect(monkeypatch, fixture):
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            headers = Message()
            headers["Location"] = fixture["objectStorage"]
            raise HTTPError(request.full_url, 302, "not exported", headers, None)

    monkeypatch.setattr(health, "build_opener", lambda handler: Opener())
    result = health.request_status(health.ORIGIN + "/health", "Basic fictional-secret")
    assert result[0] == "302" and len(calls) == 1 and result[2] == b""
    with pytest.raises(ValueError):
        health.request_status(fixture["insecureStorage"], "Basic fictional-secret")


@pytest.mark.parametrize("rollout", [False, True])
def test_runtime_shell_only_reads_allowlisted_fields_and_rejects_rollout(
    tmp_path, fixture, rollout
):
    executable = tmp_path / "kubectl"
    shutil.copyfile(DATA / "kubectl", executable)
    executable.chmod(0o755)
    output = tmp_path / "runtime.json"
    calls = tmp_path / "calls.jsonl"
    env = os.environ | {
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "STATUS_TEST_FIXTURE": str(DATA / "operations.json"),
        "STATUS_TEST_CALLS": str(calls),
        "CI_PIPELINE_ID": "100",
        "CI_JOB_ID": "199",
        "KUBE_CONTEXT": "fictional-context",
    }
    if rollout:
        env["STATUS_TEST_ROLLOUT"] = "true"
    result = subprocess.run(
        ["sh", "scripts/staging_runtime.sh", str(output)],
        cwd=DATA.parents[3],
        env=env,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    raw = json.loads(output.read_text())
    assert bool(raw["runtime"]) is not rollout
    assert raw["pipelineId"] == "100" and raw["jobId"] == "199"
    assert len(calls.read_text().splitlines()) == 2
    assert "fictional-secret" not in output.read_text() + result.stdout + result.stderr
