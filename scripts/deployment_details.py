"""Optional deployment evidence; missing measurements never imply success."""

import json
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit

try:
    from scripts.sprint_status import logical_job
except ModuleNotFoundError:
    from sprint_status import logical_job


def provenance(source=None, observed_at=None, commit=None, environment=None):
    """Keep absent provenance explicit; capture time is not measurement time."""
    try:
        if datetime.fromisoformat(observed_at).tzinfo is None:
            observed_at = None
    except (ValueError, TypeError):
        observed_at = None
    return {
        "source": source,
        "observedAt": observed_at,
        "commit": commit or None,
        "environment": environment or None,
    }


def evidence(state="unknown", reason=None, **context):
    return {"state": state, "reason": reason, "provenance": provenance(**context)}


def health_checks(deployment=None, verified=False):
    """Historical deploy checks cannot attest the current pipeline or runtime."""
    deployment = deployment or {}
    context = provenance(
        source=f"jobs/{deployment['jobId']}/trace" if deployment.get("jobId") else None,
        observed_at=deployment.get("finishedAt"),
        commit=deployment.get("commit"),
        environment=deployment.get("environment"),
    )
    complete = all(context.values()) and context["environment"] == "staging"
    return {
        name: {
            "state": "passed" if verified and complete else "unknown",
            "reason": "Authenticated deployment-script check; not a current probe."
            if verified and complete
            else "No authenticated check with complete deployment provenance.",
            "scope": "deployment",
            "provenance": dict(context),
        }
        for name in ("api", "database", "access")
    }


def issue_snapshot(tests, api=None, errors=()):
    """Issue references are evidence from tests, metadata only comes from GitLab."""
    items = []
    for iid in sorted(
        {str(iid) for test in tests for iid in test.get("issues", [])},
        key=lambda iid: (not iid.isdigit(), int(iid) if iid.isdigit() else iid),
    ):
        item = {
            "iid": iid,
            "title": None,
            "impact": None,
            "owner": None,
            "nextStep": None,
            "issueState": None,
            "url": None,
            "metadata": evidence(reason="Issue metadata has not been retrieved."),
            "testSources": sorted(
                {
                    test["provenance"]["source"]
                    for test in tests
                    if iid in test.get("issues", [])
                }
            ),
        }
        items.append(item)
    requested = {item["iid"]: item for item in items if item["iid"].isdigit()}
    ids = list(requested)
    started = monotonic()
    stop_reason = "Issue enrichment request/time budget exhausted."
    if api:
        for offset in range(0, min(len(ids), 150), 50):
            if monotonic() - started >= 30:
                break
            batch = ids[offset : offset + 50]
            query = {"iids[]": batch, "state": "all", "scope": "all", "per_page": 100}
            source = "issues?" + urlencode(query, doseq=True)
            try:
                rows = api.get("issues", query)
                for iid in batch:
                    requested[iid]["metadata"] = evidence(
                        reason="Issue not returned by GitLab; unavailable or inaccessible.",
                        source=source,
                    )
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    iid = str(row.get("iid"))
                    if iid not in batch or not isinstance(row.get("title"), str):
                        continue
                    requested[iid].update(
                        title=row["title"],
                        owner=", ".join(
                            f"@{person['username']}"
                            for person in row.get("assignees", [])
                            if person.get("username")
                        )
                        or None,
                        issueState=row.get("state"),
                        url=row.get("web_url"),
                        metadata=evidence(
                            "available",
                            "Issue tracker metadata; does not establish delivery status.",
                            source=source,
                            observed_at=datetime.now(UTC).isoformat(),
                        ),
                    )
            except errors as error:
                for iid in batch:
                    requested[iid]["metadata"] = evidence(
                        reason="Issue metadata unavailable from GitLab.", source=source
                    )
                if (
                    isinstance(error, TimeoutError)
                    or (
                        isinstance(error, URLError)
                        and isinstance(error.reason, TimeoutError)
                    )
                    or (isinstance(error, HTTPError) and error.code in (401, 403))
                ):
                    stop_reason = (
                        "Issue enrichment stopped after API denial or timeout."
                    )
                    break
        for item in items:
            if item["metadata"]["provenance"]["source"] is None:
                item["metadata"] = evidence(reason=stop_reason)
    known = sum(item["metadata"]["state"] == "available" for item in items)
    return {
        **evidence(
            "available"
            if items and known == len(items)
            else "partial"
            if known
            else "unknown",
            "Metadata availability is recorded separately for every referenced issue.",
        ),
        "items": items,
    }


def annotate_issues(snapshot, config_path, root, commit=None):
    """Optional reviewed planning facts; tracker metadata remains independent."""
    source = f"{config_path.relative_to(root) if config_path.is_relative_to(root) else config_path.name}#/issueAnnotations"
    snapshot["annotations"] = evidence(
        reason="No issue annotations configured.", source=source, commit=commit
    )
    for item in snapshot["items"]:
        item["impact"] = item["nextStep"] = None
        item["annotation"] = evidence(reason="No recorded impact or next step.")
    if not config_path.exists():
        return
    try:
        config = json.loads(config_path.read_text())
        rows = config.get("issueAnnotations", [])
        if config["schemaVersion"] != 1 or not isinstance(rows, list):
            raise ValueError("Invalid annotations schema")
        seen = set()
        for row in rows:
            moment = datetime.fromisoformat(row["observedAt"])
            if (
                not isinstance(row["iid"], str)
                or not row["iid"].isdigit()
                or row["iid"] in seen
                or any(
                    value is not None
                    and (not isinstance(value, str) or not value.strip())
                    for value in (row["impact"], row["nextStep"])
                )
                or not (row["impact"] or row["nextStep"])
                or not isinstance(row["source"], str)
                or not row["source"]
                or not re.fullmatch(r"[a-f0-9]{7,40}", row["commit"])
                or moment.tzinfo is None
                or moment > datetime.now(UTC)
            ):
                raise ValueError("Invalid annotation entry")
            seen.add(row["iid"])
        known = {row["iid"]: row for row in rows}
        for item in snapshot["items"]:
            row = known.get(item["iid"])
            if row:
                item.update(
                    impact=row["impact"],
                    nextStep=row["nextStep"],
                    annotation={
                        **evidence(
                            "available",
                            "Recorded planning annotation; not a delivery claim.",
                            source=f"{source}/{row['iid']}",
                            commit=commit,
                            observed_at=row["observedAt"],
                        ),
                        "evidenceSource": {
                            "source": row["source"],
                            "commit": row["commit"],
                        },
                    },
                )
        if rows:
            snapshot["annotations"] = evidence(
                "available",
                "Reviewed annotation configuration.",
                source=source,
                commit=commit,
            )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        snapshot["annotations"] = evidence(
            "invalid",
            "Issue annotations are invalid; impact and next step remain unknown.",
            source=source,
            commit=commit,
        )


def feature_snapshot(summary, config_path):
    """Keep declared development, selected checks and staging evidence separate."""
    result = {**evidence(reason="No feature register configured."), "items": []}
    if not config_path.exists():
        return result
    try:
        config = json.loads(config_path.read_text())
        origin = config["requirementsSource"]
        if config["schemaVersion"] != 1 or not all(
            isinstance(origin[key], str) and origin[key]
            for key in ("path", "commit", "numbering")
        ):
            raise ValueError("Invalid feature source")
        seen = set()
        for feature in config["features"]:
            if (
                not isinstance(feature["id"], str)
                or not feature["id"]
                or feature["id"] in seen
                or not isinstance(feature["title"], str)
                or not feature["title"]
                or not isinstance(feature["source"], str)
                or feature["development"]["state"]
                not in ("built", "partly_built", "not_built", "deferred", "unknown")
                or not isinstance(feature["development"]["note"], str)
                or any(
                    not isinstance(feature[key], (str, type(None)))
                    for key in ("team", "owner", "demo")
                )
                or any(
                    not isinstance(feature[key], list)
                    for key in ("requirements", "issues", "tests")
                )
                or any(
                    not isinstance(value, str)
                    for key in ("requirements", "issues")
                    for value in feature[key]
                )
            ):
                raise ValueError("Invalid feature entry")
            seen.add(feature["id"])
            keys = [(test["job"], test["id"]) for test in feature["tests"]]
            if any(
                not all(isinstance(value, str) and value for value in key)
                for key in keys
            ) or len(set(keys)) != len(keys):
                raise ValueError("Invalid selected tests")
        if not isinstance(config.get("verifications", []), list):
            raise ValueError("Invalid verification list")
        tests = {(logical_job(t["job"]), t["id"]): t for t in summary["tests"]}
        items = []
        for feature in config["features"]:
            selected = [(logical_job(t["job"]), t["id"]) for t in feature["tests"]]
            records = [tests[key] for key in selected if key in tests]
            missing = [
                t
                for t in feature["tests"]
                if (logical_job(t["job"]), t["id"]) not in tests
            ]
            sources = [
                s
                for s in summary["sources"]
                if s["included"]
                and logical_job(s["job"]) in {key[0] for key in selected}
            ]
            complete = (
                bool(selected)
                and not missing
                and bool(sources)
                and all(
                    s["state"] == "available"
                    and not s.get("collectionErrors")
                    and s.get("exitCode", 0) in (0, 1)
                    for s in sources
                )
                and {key[0] for key in selected}
                <= {logical_job(s["job"]) for s in sources}
            )
            outcomes = {t["status"] for t in records}
            state = (
                "failed"
                if outcomes & {"failed", "error", "xpassed"}
                else "passed"
                if complete and outcomes == {"passed"}
                else "pending"
                if complete and outcomes <= {"passed", "xfailed"}
                else "partial"
                if records
                else "unknown"
            )
            test_evidence = {
                **evidence(
                    state,
                    "Selected representative checks only; not complete feature acceptance.",
                    source=", ".join(
                        sorted(
                            {
                                t.get("provenance", {}).get("source") or t["job"]
                                for t in records
                            }
                        )
                    ),
                ),
                "tests": records,
                "missing": missing,
                "pipelineCommit": summary["pipeline"].get("commit"),
                "scope": "selected_checks",
            }
            contexts = [t.get("provenance", {}) for t in records]
            if contexts and all(c.get("observedAt") for c in contexts):
                test_evidence["provenance"]["observedAt"] = max(
                    (c["observedAt"] for c in contexts), key=datetime.fromisoformat
                )
            if (
                contexts
                and summary["pipeline"].get("commit")
                and all(
                    c.get("commit") == summary["pipeline"]["commit"] for c in contexts
                )
            ):
                test_evidence["provenance"]["commit"] = summary["pipeline"]["commit"]
            deployment = summary.get("deployment") or {}
            staging = {
                **evidence(
                    reason="No explicit verification for the deployed staging version."
                ),
                "scope": "historical",
            }
            candidates = []
            for row in config.get("verifications", []):
                if (
                    row.get("featureId") != feature["id"]
                    or row.get("commit") != deployment.get("commit")
                    or row.get("environment") != "staging"
                    or deployment.get("environment") != "staging"
                ):
                    continue
                context = provenance(
                    row.get("source"),
                    row.get("observedAt"),
                    row.get("commit"),
                    row.get("environment"),
                )
                if not all(context.values()) or row.get("state") not in (
                    "passed",
                    "failed",
                ):
                    continue
                observed = datetime.fromisoformat(context["observedAt"])
                if observed > datetime.fromisoformat(summary["generatedAt"]):
                    continue
                candidates.append((observed, row, context))
            if candidates:
                _, row, context = max(candidates, key=lambda candidate: candidate[0])
                staging = {
                    "state": row["state"],
                    "reason": "Explicit historical staging verification for this deployed commit; not a current probe.",
                    "scope": "historical",
                    "provenance": context,
                }
            items.append(
                {
                    **feature,
                    "requirementsSource": origin,
                    "development": {
                        **evidence(
                            feature["development"]["state"],
                            feature["development"]["note"],
                            source=feature["source"],
                            commit=origin["commit"],
                        ),
                        "declared": True,
                    },
                    "testEvidence": test_evidence,
                    "stagingVerification": staging,
                }
            )
        return {
            **evidence(
                "available",
                "Version-controlled capability register; no product completion percentage.",
                source=config_path.name,
                commit=summary["pipeline"].get("commit"),
            ),
            "items": items,
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {
            **evidence(
                "invalid",
                "Feature register is invalid; review its schema and entries.",
                source=config_path.name,
            ),
            "items": [],
        }


def coverage_snapshot(reports, env):
    directory = reports / "coverage"
    result = {
        "state": "missing",
        "reason": "Code coverage is not measured in this pipeline.",
        "provenance": provenance(source="coverage/cobertura.xml"),
    }
    if not directory.exists():
        return result
    try:
        metadata = json.loads((directory / "metadata.json").read_text())
        for field, variable in (
            ("pipelineId", "CI_PIPELINE_ID"),
            ("commit", "CI_COMMIT_SHA"),
        ):
            if env.get(variable) and str(metadata.get(field)) != env[variable]:
                raise ValueError("wrong provenance")
        if metadata["job"] not in (
            "python-unit-test",
            "python-level2-test",
            "integration-test",
        ):
            raise ValueError("not a measured test job")
        measured = datetime.fromisoformat(metadata["measuredAt"])
        if measured.tzinfo is None:
            raise ValueError("missing timezone")
        raw = (directory / "cobertura.xml").read_text()
        if len(raw) > 5_000_000 or "<!DOCTYPE" in raw or "<!ENTITY" in raw:
            raise ValueError("unsupported XML")
        root = ET.fromstring(raw)
        if root.tag != "coverage":
            raise ValueError("not Cobertura")
        metrics = {}
        for name in ("lines", "branches"):
            covered, total = (
                int(root.attrib[f"{name}-{suffix}"]) for suffix in ("covered", "valid")
            )
            if not 0 <= covered <= total:
                raise ValueError("invalid counters")
            metrics[name] = {
                "covered": covered,
                "total": total,
                "percent": round(100 * covered / total, 1) if total else None,
            }
        return {
            "state": "available",
            "job": metadata["job"],
            "measuredAt": metadata["measuredAt"],
            "provenance": provenance(
                source="coverage/cobertura.xml",
                observed_at=metadata["measuredAt"],
                commit=metadata.get("commit"),
            ),
            **metrics,
        }
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        return {
            "state": "invalid",
            "reason": "Coverage evidence is invalid or belongs to another pipeline/commit.",
            "provenance": provenance(source="coverage/cobertura.xml"),
        }


def system_snapshot(config_path, root, env):
    """A versioned documentation model; never evidence of running components."""
    result = {**evidence(reason="No system model configured."), "definitionOnly": True}
    if not config_path.exists():
        return result
    try:
        config = json.loads(config_path.read_text())
        if "system" not in config:
            return result
        origin, model = config["requirementsSource"], config["system"]
        if (
            config["schemaVersion"] != 1
            or origin["path"] != "docs/architecture/01-architecture-notebook.md"
            or not re.fullmatch(r"[a-f0-9]{7,40}", origin["commit"])
            or not isinstance(model["stagingNote"], str)
            or not model["stagingNote"]
        ):
            raise ValueError("Invalid architecture source")
        project = env.get("CI_PROJECT_URL")
        source = (
            f"{project}/-/blob/{origin['commit']}/{origin['path']}" if project else None
        )
        flows = {}
        seen = set()
        for key in ("metadataFlow", "videoFlow"):
            rows = model[key]
            if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
                raise ValueError("Invalid system flow")
            flows[key] = []
            for row in rows:
                if (
                    any(
                        not isinstance(row[field], str) or not row[field]
                        for field in ("id", "title", "detail", "team", "anchor")
                    )
                    or row["id"] in seen
                    or not re.fullmatch(r"ad-\d{2}", row["anchor"])
                ):
                    raise ValueError("Invalid system step")
                seen.add(row["id"])
                flows[key].append(
                    {
                        **{
                            field: row[field]
                            for field in ("id", "title", "detail", "team")
                        },
                        "source": f"{source}#{row['anchor']}" if source else None,
                    }
                )
        return {
            **evidence(
                "available",
                "Valid documented system model; runtime state is separate.",
                source=f"{config_path.relative_to(root) if config_path.is_relative_to(root) else config_path.name}#/system",
                commit=env.get("CI_COMMIT_SHA"),
            ),
            "definitionOnly": True,
            "architecture": {
                "title": "Architecture Notebook",
                "path": origin["path"],
                "commit": origin["commit"],
                "url": source,
                "ownership": owners(
                    root, env, "/docs/architecture", "Architecture documentation"
                ),
            },
            **flows,
            "stagingNote": model["stagingNote"],
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {
            **evidence("invalid", "System model configuration is invalid."),
            "definitionOnly": True,
        }


def owners(root, env, pattern="/deployment/", role="Deployment / infrastructure"):
    people = []
    for line in (root / ".gitlab/CODEOWNERS").read_text().splitlines():
        parts = line.split()
        if parts and parts[0] == pattern:
            people.extend(p for p in parts[1:] if p.startswith("@"))
    project = env.get("CI_PROJECT_URL", "")
    return {
        "role": role,
        "people": people,
        "url": f"{project}/-/blob/{env.get('CI_COMMIT_SHA') or env.get('CI_DEFAULT_BRANCH', 'main')}/.gitlab/CODEOWNERS"
        if project
        else None,
        "provenance": provenance(
            source=".gitlab/CODEOWNERS", commit=env.get("CI_COMMIT_SHA")
        ),
    }


def operational_snapshot(api, deployment, errors):
    """Select safe fields only; never export traces or response bodies."""
    result = {
        "health": {
            "state": "unavailable",
            "checkedAt": None,
            "checks": health_checks(deployment),
        },
        "issues": None,
        "mergeRequests": [],
    }
    if deployment and deployment.get("jobId"):
        try:
            trace = api.text(f"jobs/{deployment['jobId']}/trace")
            host = urlsplit(deployment.get("url") or "").hostname
            marker = f"deploy.sh: https://{host} asks for the password, http redirects to https, and /health answers behind it"
            if host and marker in trace:
                result["health"] = {
                    "state": "passed",
                    "checkedAt": deployment.get("finishedAt"),
                    "jobUrl": deployment.get("jobUrl"),
                    "checks": health_checks(deployment, verified=True),
                }
        except errors:
            pass
        try:
            rows = api.get(f"repository/commits/{deployment['commit']}/merge_requests")
            result["mergeRequests"] = [
                {"iid": x["iid"], "title": x["title"], "url": x["web_url"]}
                for x in rows
                if x.get("state") == "merged"
            ]
        except errors:
            pass
    try:
        bugs = []
        for page in range(1, 101):
            rows = api.get(
                "issues",
                {"state": "opened", "labels": "Bug", "per_page": 100, "page": page},
            )
            bugs.extend(
                {"iid": x["iid"], "title": x["title"], "url": x["web_url"]}
                for x in rows
            )
            if len(rows) < 100:
                result["issues"] = bugs
                break
    except errors:
        pass
    return result
