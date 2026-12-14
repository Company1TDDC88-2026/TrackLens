"""Normalize allowlisted read-only probes; credentials and bodies never enter data."""

import argparse
import base64
import json
import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

try:
    from scripts.deployment_details import evidence
    from scripts.status_transport import NoRedirect
except ModuleNotFoundError:
    from deployment_details import evidence
    from status_transport import NoRedirect

ORIGIN = "https://tddc88-company1-ht26-staging.kubernetes-public.it.liu.se"
NAMESPACE = "tddc88-2026-company1"
TTL_SECONDS = 3600


def unknown_health(reason):
    return {
        "state": "unknown",
        "reason": reason,
        "checkedAt": None,
        "checks": {
            key: {
                **evidence(reason=reason, environment="staging"),
                "scope": "endpoint_only",
            }
            for key in ("api", "database", "access", "flow")
        },
        "runtime": None,
        "checkedCommit": None,
    }


def runtime_snapshot(raw):
    if (
        not isinstance(raw, dict)
        or raw.get("stable") is not True
        or raw.get("ready") is not True
    ):
        return None
    if not all(
        re.fullmatch(r"[a-zA-Z0-9-]+", raw.get(key, ""))
        for key in ("podUID", "revision")
    ):
        return None
    if not re.fullmatch(
        r"[a-zA-Z0-9./:_-]+@sha256:[a-f0-9]{64}", raw.get("imageRef", "")
    ) or not re.fullmatch(
        r"[a-zA-Z0-9./:_@-]*sha256:[a-f0-9]{64}", raw.get("imageID", "")
    ):
        return None
    if raw["imageRef"].split("@")[-1] != raw["imageID"][-71:]:
        return None
    return {
        key: raw[key]
        for key in ("podUID", "revision", "imageRef", "imageID", "ready", "stable")
    }


def sanitize_health(raw):
    """Persisted reports are input too: never echo arbitrary retained fields."""
    try:
        checked = raw["checkedAt"]
        if not checked or datetime.fromisoformat(checked).tzinfo is None:
            raise ValueError("No observation time")
        runtime = runtime_snapshot(raw.get("runtime"))
        verified = bool(runtime and raw.get("versionVerified") is True)
        pipeline = str(raw["pipelineId"])
        started = datetime.fromisoformat(raw["startedAt"])
        if (
            not pipeline.isdigit()
            or started.tzinfo is None
            or started > datetime.fromisoformat(checked)
        ):
            raise ValueError("Invalid probe pipeline/interval")
        commit = raw.get("checkedCommit")
        if commit is not None and not re.fullmatch(
            r"[a-f0-9]{40}|[a-f0-9]{64}", commit
        ):
            raise ValueError("Invalid checked commit")
        if commit is not None and not verified:
            raise ValueError("Unverified runtime cannot attest a commit")
        source = raw["source"]
        if not re.fullmatch(
            r"(?:jobs/\d+/artifacts/)?reports/status/health\.json", source
        ):
            raise ValueError("Invalid probe source")
        checks = {}
        for key in ("api", "database", "access", "flow"):
            item = raw["checks"][key]
            state = item["state"]
            last = item.get("lastResult", state)
            context = item["provenance"]
            if (
                state not in ("passed", "failed", "unknown", "stale")
                or last not in ("passed", "failed", "unknown")
                or context["environment"] != "staging"
                or context["observedAt"] != checked
                or context["commit"] != commit
                or context["source"] != source
            ):
                raise ValueError("Invalid check evidence")
            checks[key] = {
                **evidence(
                    state,
                    "Retained read-only authenticated probe observation.",
                    source=source,
                    observed_at=checked,
                    commit=commit,
                    environment="staging",
                ),
                "lastResult": last,
                "scope": "runtime_image" if verified else "endpoint_only",
            }
        runtime_sources = []
        if verified:
            if pipeline == "0" or source == "reports/status/health.json":
                raise ValueError("Runtime evidence requires CI job identity")
            rows = raw["runtimeSources"]
            if len(rows) != 2:
                raise ValueError("Missing runtime sources")
            for row, name in zip(rows, ("before", "after"), strict=True):
                moment = datetime.fromisoformat(row["observedAt"])
                if (
                    row["pipelineId"] != pipeline
                    or moment.tzinfo is None
                    or not re.fullmatch(
                        rf"jobs/[1-9]\d*/artifacts/reports/status/runtime-{name}\.json",
                        row["source"],
                    )
                ):
                    raise ValueError("Invalid runtime source")
                runtime_sources.append(
                    {key: row[key] for key in ("source", "observedAt", "pipelineId")}
                )
            if (
                not datetime.fromisoformat(runtime_sources[0]["observedAt"])
                <= started
                <= datetime.fromisoformat(checked)
                <= datetime.fromisoformat(runtime_sources[1]["observedAt"])
            ):
                raise ValueError("Runtime sources do not bracket the probe")
        return {
            "state": "unknown",
            "pipelineId": pipeline,
            "startedAt": raw["startedAt"],
            "checkedAt": checked,
            "checkedCommit": commit if verified else None,
            "runtime": runtime if verified else None,
            "runtimeSources": runtime_sources,
            "versionVerified": verified,
            "checks": checks,
            "source": source,
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        return unknown_health("Stored runtime evidence is invalid or unavailable.")


def refresh_health(health, deployment=None, now=None):
    """Re-evaluate freshness/version binding without changing observation time."""
    now = now or datetime.now(UTC)
    result = sanitize_health(health)
    if not result.get("checkedAt"):
        return result
    checked = datetime.fromisoformat(result["checkedAt"])
    if (
        checked.tzinfo is None
        or checked > now
        or any(
            datetime.fromisoformat(row["observedAt"]) > now
            for row in result.get("runtimeSources", [])
        )
    ):
        return unknown_health("Health evidence has an invalid or future timestamp.")
    result["expiresAt"] = (checked + timedelta(seconds=TTL_SECONDS)).isoformat()
    deployment = deployment or {}
    runtime = result.get("runtime")
    unbound = not runtime or result.get("versionVerified") is not True
    digest = deployment.get("imageRef")
    mismatch = bool(
        runtime and digest and not runtime["imageRef"].endswith("@" + digest)
    )
    mismatch = mismatch or bool(
        result.get("checkedCommit")
        and deployment.get("commit")
        and result["checkedCommit"] != deployment["commit"]
    )
    stale = (now - checked).total_seconds() > TTL_SECONDS
    for check in result["checks"].values():
        check["lastResult"] = check.get("lastResult", check["state"])
        check["state"] = (
            "stale"
            if stale
            else "unknown"
            if mismatch or (unbound and check["lastResult"] != "failed")
            else check["lastResult"]
        )
        if mismatch:
            check["reason"] = (
                "Probe version differs from the recorded staging deployment; recheck required."
            )
    states = {check["state"] for check in result["checks"].values()}
    result["state"] = (
        "stale"
        if stale
        else "failed"
        if "failed" in states
        else "passed"
        if states == {"passed"}
        else "unknown"
    )
    result["reason"] = (
        "Health evidence is stale; no current result is inferred."
        if stale
        else "Runtime/deployment version mismatch; check again."
        if mismatch
        else "Runtime version is unknown; endpoint observations do not verify a version."
        if unbound
        else "Timestamped authenticated observations; not continuous uptime monitoring."
    )
    return result


def runtime_pair(directory, started, checked, pipeline, now):
    try:
        pair = []
        for name in ("runtime-before.json", "runtime-after.json"):
            path = Path(directory) / name
            if path.stat().st_size > 100_000:
                return None, []
            row = json.loads(path.read_text())
            moment = datetime.fromisoformat(row["checkedAt"])
            if (
                row["schemaVersion"] != 1
                or moment.tzinfo is None
                or moment > now
                or row.get("environment") != "staging"
                or row.get("namespace") != NAMESPACE
                or str(row.get("pipelineId")) != pipeline
                or not str(row.get("jobId", "")).isdigit()
                or str(row["jobId"]) == "0"
                or pipeline == "0"
            ):
                return None, []
            pair.append(
                (
                    moment,
                    runtime_snapshot(row.get("runtime")),
                    {
                        "source": f"jobs/{row['jobId']}/artifacts/reports/status/{name}",
                        "observedAt": row["checkedAt"],
                        "pipelineId": pipeline,
                    },
                )
            )
        return (
            (pair[0][1], [pair[0][2], pair[1][2]])
            if pair[0][1]
            and pair[0][1] == pair[1][1]
            and pair[0][0] <= started <= checked <= pair[1][0]
            else (None, [])
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None, []


def load_health(path, deployment=None, now=None, expected_pipeline=None):
    now = now or datetime.now(UTC)
    try:
        path = Path(path)
        if path.stat().st_size > 100_000:
            raise ValueError("Oversized probe")
        raw = json.loads(path.read_text())
        checked = datetime.fromisoformat(raw["checkedAt"])
        if (
            raw["schemaVersion"] != 1
            or raw["environment"] != "staging"
            or raw["origin"] != ORIGIN
            or checked.tzinfo is None
            or checked > now
        ):
            raise ValueError("Wrong provenance")
        if not all(
            re.fullmatch(r"\d{3}|unknown", raw[key])
            for key in ("authenticatedStatus", "unauthenticatedStatus")
        ) or not isinstance(raw["httpRedirectVerified"], bool):
            raise ValueError("Invalid probe status")
        started = datetime.fromisoformat(raw["startedAt"])
        if started.tzinfo is None or started > checked:
            raise ValueError("Invalid probe interval")
        pipeline = str(raw["pipelineId"])
        if not pipeline.isdigit() or (
            expected_pipeline is not None and pipeline != str(expected_pipeline)
        ):
            raise ValueError("Health artifact is from another pipeline")
        runtime, runtime_sources = runtime_pair(
            path.parent, started, checked, pipeline, now
        )
        deployment = deployment or {}
        commit = (
            deployment.get("commit")
            if runtime
            and deployment.get("imageRef")
            and runtime["imageRef"].endswith("@" + deployment["imageRef"])
            else None
        )
        job = str(raw.get("jobId", ""))
        source = (
            f"jobs/{job}/artifacts/reports/status/health.json"
            if job.isdigit() and job != "0"
            else "reports/status/health.json"
        )
        auth = raw["authenticatedStatus"]
        if (
            not isinstance(raw["healthValid"], bool)
            or not isinstance(raw["flowValid"], bool)
            or not re.fullmatch(r"\d{3}|unknown", raw["flowStatus"])
        ):
            raise ValueError("Invalid response validation evidence")
        api = (
            "passed"
            if auth == "200" and raw["healthValid"]
            else "failed"
            if auth != "unknown" and auth not in ("401", "403")
            else "unknown"
        )
        database = (
            "passed"
            if auth == "200" and raw["healthValid"]
            else "failed"
            if auth == "503"
            else "unknown"
        )
        access = (
            "failed"
            if raw["unauthenticatedStatus"] != "401"
            or not raw["httpRedirectVerified"]
            or auth in ("401", "403")
            else "passed"
            if auth == "200"
            else "unknown"
        )
        flow = (
            "passed"
            if raw["flowStatus"] == "200" and raw["flowValid"]
            else "unknown"
            if raw["flowStatus"] in ("unknown", "401", "403")
            else "failed"
        )
        checks = {}
        for key, state in (
            ("api", api),
            ("database", database),
            ("access", access),
            ("flow", flow),
        ):
            checks[key] = {
                **evidence(
                    state,
                    "Authenticated /health and HTTPS/access status-code check.",
                    source=source,
                    observed_at=raw["checkedAt"],
                    commit=commit,
                    environment="staging",
                ),
                "scope": "runtime_image" if runtime else "endpoint_only",
            }
            if not runtime:
                checks[key]["lastResult"] = state
                checks[key]["state"] = "unknown"
                checks[key]["reason"] = (
                    "Runtime version was not verified across the probe; endpoint observation only."
                )
        health = {
            "state": "unknown",
            "pipelineId": pipeline,
            "startedAt": raw["startedAt"],
            "checkedAt": raw["checkedAt"],
            "checkedCommit": commit,
            "runtime": runtime,
            "runtimeSources": runtime_sources,
            "checks": checks,
            "source": source,
            "versionVerified": bool(runtime),
        }
        return refresh_health(health, deployment, now)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return unknown_health(
            "No valid authenticated runtime health evidence is available."
        )


def merge_health(candidates, deployment=None, now=None):
    valid = [sanitize_health(health) for health in candidates if health]
    valid = [health for health in valid if health.get("checkedAt")]
    if not valid:
        return unknown_health("No authenticated runtime probe has been recorded.")
    try:
        latest = max(
            valid, key=lambda health: datetime.fromisoformat(health["checkedAt"])
        )
        return refresh_health(latest, deployment, now)
    except (ValueError, KeyError, TypeError):
        return unknown_health("Stored runtime evidence is invalid.")


def request_status(url, authorization=None):
    """No redirects; bounded private body. Never return exception text."""
    parsed = urlsplit(url)
    if (
        parsed.username
        or parsed.password
        or (authorization and not url.startswith(ORIGIN + "/"))
    ):
        raise ValueError("Credentials may only reach the fixed HTTPS origin")
    if parsed.scheme != "https" and url != ORIGIN.replace("https://", "http://") + "/":
        raise ValueError("Unexpected probe origin/protocol")
    headers = {"Authorization": authorization} if authorization else {}
    started = monotonic()
    try:
        with build_opener(NoRedirect()).open(
            Request(url, headers=headers), timeout=10
        ) as response:
            body = bytearray()
            while len(body) <= 65_536:
                if monotonic() - started > 10:
                    raise TimeoutError
                chunk = response.read1(min(4096, 65_537 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            return (
                str(response.status),
                response.headers.get_content_type(),
                bytes(body),
                None,
            )
    except HTTPError as error:
        return str(error.code), "", b"", error.headers.get("Location")
    except (OSError, URLError, TimeoutError):
        return "000", "", b"", None


def perform_probe(env, now=None):
    now = now or (lambda: datetime.now(UTC))
    started = now().isoformat()
    unauth, _, _, _ = request_status(ORIGIN + "/")
    redirect, _, _, location = request_status(
        ORIGIN.replace("https://", "http://") + "/"
    )
    auth = None
    if env.get("STATUS_HEALTH_USERNAME") and env.get("STATUS_HEALTH_PASSWORD"):
        encoded = base64.b64encode(
            f"{env['STATUS_HEALTH_USERNAME']}:{env['STATUS_HEALTH_PASSWORD']}".encode()
        ).decode()
        auth = "Basic " + encoded
    health_status, flow_status, health_valid, flow_valid = (
        "unknown",
        "unknown",
        False,
        False,
    )
    if auth:
        health_status, content_type, body, _ = request_status(ORIGIN + "/health", auth)
        try:
            health_valid = (
                health_status == "200"
                and content_type == "application/json"
                and len(body) <= 65_536
                and json.loads(body) == {"status": "ok"}
            )
        except (ValueError, UnicodeDecodeError):
            pass
        flow_status, content_type, body, _ = request_status(
            ORIGIN + "/events?limit=1", auth
        )
        try:
            value = json.loads(body) if len(body) <= 65_536 else None
            flow_valid = (
                flow_status == "200"
                and content_type == "application/json"
                and isinstance(value, dict)
                and isinstance(value.get("events"), list)
                and len(value["events"]) <= 1
                and all(
                    isinstance(event, dict) and isinstance(event.get("event_id"), str)
                    for event in value["events"]
                )
            )
        except (ValueError, UnicodeDecodeError):
            pass
    job = str(env.get("CI_JOB_ID", "0"))
    pipeline = str(env.get("CI_PIPELINE_ID", "0"))
    return {
        "schemaVersion": 1,
        "environment": "staging",
        "origin": ORIGIN,
        "pipelineId": pipeline if pipeline.isdigit() else "0",
        "startedAt": started,
        "checkedAt": now().isoformat(),
        "jobId": job if job.isdigit() else "0",
        "unauthenticatedStatus": unauth,
        "authenticatedStatus": health_status,
        "httpRedirectVerified": redirect in ("301", "302", "307", "308")
        and location == ORIGIN + "/",
        "healthValid": health_valid,
        "flowStatus": flow_status,
        "flowValid": flow_valid,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/status/health.json")
    )
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(perform_probe(os.environ), indent=2) + "\n")
    print(
        "Recorded allowlisted read-only probe evidence; response bodies and credentials were discarded."
    )
