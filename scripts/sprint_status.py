"""Compare CI evidence with an explicit, version-controlled sprint baseline."""

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

STATUSES = ("passed", "xfailed", "failed", "xpassed", "error", "skipped", "not_run")


class BaselineError(ValueError):
    pass


def logical_job(job):
    # Shard assignment can change; retain the pre-sharding sprint identity.
    return (
        "ui-level2-test" if job in ("ui-level2-test 1/2", "ui-level2-test 2/2") else job
    )


def test_key(test):
    return logical_job(test["job"]), test["id"]


def validate_snapshot(summary):
    if not isinstance(summary, dict) or summary.get("schemaVersion") != 1:
        raise BaselineError("Unsupported snapshot schema")
    if (
        not isinstance(summary["pipeline"], dict)
        or not isinstance(summary["sources"], list)
        or not isinstance(summary["tests"], list)
    ):
        raise BaselineError("Invalid snapshot structure")
    jobs = set()
    for source in summary["sources"]:
        if (
            not isinstance(source["job"], str)
            or not isinstance(source["included"], bool)
            or source["state"]
            not in ("available", "missing", "invalid", "not_required")
        ):
            raise BaselineError("Invalid source evidence")
        if source["included"]:
            jobs.add(source["job"])
        if any(
            key in source and not isinstance(source[key], int)
            for key in ("collectionErrors", "exitCode")
        ):
            raise BaselineError("Invalid runner evidence")
    for test in summary["tests"]:
        if (
            not isinstance(test["id"], str)
            or not test["id"]
            or test["job"] not in jobs
            or test["status"] not in STATUSES
            or not isinstance(test["issues"], list)
            or any(not isinstance(iid, str) for iid in test["issues"])
        ):
            raise BaselineError("Invalid test evidence")
    if len({test_key(t) for t in summary["tests"]}) != len(summary["tests"]):
        raise BaselineError("Duplicate logical test identities")
    moment = datetime.fromisoformat(summary["generatedAt"])
    if moment.tzinfo is None:
        raise BaselineError("Snapshot timestamp needs a timezone")
    if moment > datetime.now(UTC):
        raise BaselineError("Cannot record a future report observation")
    return moment


def validate_complete(summary):
    moment = validate_snapshot(summary)
    if not summary["pipeline"]["complete"]:
        raise BaselineError("Capture a baseline only from a complete report")
    if any(s["state"] != "available" for s in summary["sources"] if s["included"]):
        raise BaselineError("All included source reports must be available")
    if any(
        s.get("collectionErrors") or s.get("exitCode", 0) not in (0, 1)
        for s in summary["sources"]
        if s["included"]
    ):
        raise BaselineError("A baseline cannot contain collection errors")
    if any(t["status"] == "not_run" for t in summary["tests"]):
        raise BaselineError("A baseline cannot contain tests that did not run")
    return moment


def sprint_dates(starts_on, ends_on):
    if starts_on is None and ends_on is None:
        return
    if (
        not starts_on
        or not ends_on
        or date.fromisoformat(starts_on) > date.fromisoformat(ends_on)
    ):
        raise BaselineError("Sprint start and end dates must be valid and ordered")


def capture(
    summary_path,
    config_path,
    sprint_id,
    issues,
    *,
    goal=None,
    starts_on=None,
    ends_on=None,
):
    summary = json.loads(Path(summary_path).read_text())
    validate_complete(summary)
    if not sprint_id.strip() or not issues or any(not str(i).isdigit() for i in issues):
        raise BaselineError("A sprint ID and numeric issue IDs are required")
    sprint_dates(starts_on, ends_on)
    config_path = Path(config_path)
    if config_path.exists():
        raise BaselineError(
            "Baseline already exists; review its removal before resetting"
        )
    membership = sorted({str(i) for i in issues})
    config = {
        "schemaVersion": 1,
        "sprintId": sprint_id.strip(),
        "goal": goal,
        "startsOn": starts_on,
        "endsOn": ends_on,
        "issues": membership,
        "baseline": {
            "capturedAt": summary["generatedAt"],
            "pipeline": summary["pipeline"],
            "issues": membership,
            "fullSuite": True,
            "tests": summary["tests"],
        },
    }
    config_path.parent.mkdir(parents=True, exist_ok=True)
    # Refuse to overwrite an existing baseline even if another process wrote it.
    with config_path.open("x") as stream:
        stream.write(json.dumps(config, indent=2) + "\n")
    return config


def compare(summary, config_path):
    path = Path(config_path)
    if not path.exists():
        return {"state": "not_configured"}
    try:
        return compare_data(summary, json.loads(path.read_text()))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return {"state": "invalid"}


def compare_data(summary, config):
    try:
        if (
            config["schemaVersion"] != 1
            or not config["sprintId"]
            or (not config["issues"] and not config.get("allTests"))
        ):
            raise BaselineError("Invalid sprint configuration")
        sprint_dates(config.get("startsOn"), config.get("endsOn"))
        if not isinstance(config["issues"], list) or any(
            not isinstance(iid, str) or not iid.isdigit() for iid in config["issues"]
        ):
            raise BaselineError("Sprint scope must be explicit numeric issue IDs")
        original = config["baseline"].get("issues")
        if original is not None and (
            not isinstance(original, list)
            or any(not isinstance(iid, str) or not iid.isdigit() for iid in original)
        ):
            raise BaselineError("Invalid original sprint scope")
        if "fullSuite" in config["baseline"] and not isinstance(
            config["baseline"]["fullSuite"], bool
        ):
            raise BaselineError("Invalid baseline scope marker")
        membership = set(config["issues"])
        baseline = {
            test_key(t): t
            for t in config["baseline"]["tests"]
            if config.get("allTests")
            or not config["baseline"].get("fullSuite")
            or set(t["issues"]) & membership
        }
        baseline_scope = config["baseline"].get("issues")
        current = {test_key(t): t for t in summary["tests"]}
        available = {
            logical_job(s["job"])
            for s in summary["sources"]
            if s["included"]
            and s["state"] == "available"
            and not s.get("collectionErrors")
            and s.get("exitCode", 0) in (0, 1)
        }
        # Replay and the two UI shards each need all their source reports.
        unavailable = {
            logical_job(s["job"])
            for s in summary["sources"]
            if s["included"]
            and (
                s["state"] != "available"
                or s.get("collectionErrors")
                or s.get("exitCode", 0) not in (0, 1)
            )
        }
        available -= unavailable
        sprint_tests = {
            key: t
            for key, t in current.items()
            if config.get("allTests")
            or key in baseline
            or set(t["issues"]) & membership
        }
        groups = {
            name: []
            for name in (
                "resolved",
                "newExpectedFailures",
                "remaining",
                "removed",
                "skipped",
                "unreported",
                "regressions",
                "newPassingChecks",
                "recoveredChecks",
            )
        }
        unreliable = {
            s["job"]
            for s in summary["sources"]
            if s["included"]
            and (
                s["state"] != "available"
                or s.get("collectionErrors")
                or s.get("exitCode", 0) not in (0, 1)
            )
        }
        for key, old in baseline.items():
            now = current.get(key)
            if now and now["job"] in unreliable:
                groups["unreported"].append(now)
            elif not now:
                groups[
                    "removed" if logical_job(old["job"]) in available else "unreported"
                ].append(old)
            elif now["status"] in ("skipped", "not_run"):
                groups["skipped"].append(now)
            elif old["status"] == "xfailed" and now["status"] == "passed":
                groups["resolved"].append(now)
            elif (
                old["status"] in ("failed", "error", "xpassed")
                and now["status"] == "passed"
            ):
                groups["recoveredChecks"].append(now)
            elif now["status"] in ("failed", "error", "xpassed"):
                groups["regressions"].append(now)
        for key, now in sprint_tests.items():
            if now["job"] in unreliable:
                if key not in baseline:
                    groups["unreported"].append(now)
            elif now["status"] == "xfailed":
                groups["remaining"].append(now)
                if baseline.get(key, {}).get("status") != "xfailed":
                    groups["newExpectedFailures"].append(now)
            elif key not in baseline and now["status"] in (
                "failed",
                "error",
                "xpassed",
            ):
                groups["regressions"].append(now)
            elif key not in baseline and now["status"] == "passed":
                groups["newPassingChecks"].append(now)
        return {
            "state": "available",
            "id": config["sprintId"],
            "issues": config["issues"],
            "goal": config.get("goal"),
            "startsOn": config.get("startsOn"),
            "endsOn": config.get("endsOn"),
            "baselineIssues": baseline_scope,
            "scopeChanges": {
                "added": sorted(membership - set(baseline_scope)),
                "removed": sorted(set(baseline_scope) - membership),
            }
            if baseline_scope is not None
            else None,
            "capturedAt": config["baseline"]["capturedAt"],
            "baselinePipeline": config["baseline"]["pipeline"],
            "baselineExpectedFailures": sum(
                t["status"] == "xfailed" for t in baseline.values()
            ),
            "groups": groups,
        }
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return {"state": "invalid"}


def observation_id(summary, sprint):
    identity = {
        "pipeline": {key: summary["pipeline"].get(key) for key in ("id", "commit")},
        "sources": sorted(
            (s for s in summary["sources"] if s["included"]), key=lambda s: s["job"]
        ),
        "tests": sorted(summary["tests"], key=test_key),
        "deployment": summary.get("deployment"),
        "sprint": sprint,
    }
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def capture_history(summary_path, config_path, directory):
    summary = json.loads(Path(summary_path).read_text())
    moment = validate_snapshot(summary)
    config = (
        json.loads(Path(config_path).read_text())
        if Path(config_path).exists()
        else None
    )
    if config is not None and compare_data(summary, config)["state"] != "available":
        raise BaselineError("A valid explicit sprint configuration is required")
    if not summary["pipeline"].get("id") or not summary["pipeline"].get("commit"):
        raise BaselineError("History requires pipeline ID and commit")
    entry = {
        "schemaVersion": 1,
        "capturedAt": datetime.now(UTC).isoformat(),
        "snapshotAt": summary["generatedAt"],
        "sprint": {
            key: config.get(key)
            for key in ("sprintId", "goal", "startsOn", "endsOn", "issues")
        }
        if config is not None
        else None,
        "summary": {
            key: summary.get(key)
            for key in (
                "schemaVersion",
                "generatedAt",
                "pipeline",
                "sources",
                "tests",
                "deployment",
            )
        },
    }
    entry["observationId"] = observation_id(summary, entry["sprint"])
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if any(
        json.loads(path.read_text()).get("observationId") == entry["observationId"]
        for path in directory.glob("*.json")
    ):
        raise BaselineError("This report observation already exists in history")
    path = directory / (moment.astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ") + ".json")
    try:
        with path.open("x") as stream:
            stream.write(json.dumps(entry, indent=2) + "\n")
    except FileExistsError as error:
        raise BaselineError(
            "A history observation already exists at this timestamp"
        ) from error
    return entry


def history_snapshot(directory):
    directory = Path(directory)
    if not directory.exists():
        return {
            "state": "unknown",
            "reason": "No dated sprint history configured.",
            "entries": [],
        }
    try:
        entries, moments, observations = [], set(), set()
        for path in directory.glob("*.json"):
            entry = json.loads(path.read_text())
            moment = validate_snapshot(entry["summary"])
            captured = datetime.fromisoformat(entry["capturedAt"])
            if (
                entry["schemaVersion"] != 1
                or captured.tzinfo is None
                or moment > captured
                or captured > datetime.now(UTC)
                or moment in moments
                or entry["snapshotAt"] != entry["summary"]["generatedAt"]
                or not entry["summary"]["pipeline"].get("commit")
                or not entry["summary"]["pipeline"].get("id")
                or not entry.get("observationId")
                or entry["observationId"] in observations
                or entry["observationId"]
                != observation_id(entry["summary"], entry["sprint"])
            ):
                raise BaselineError("Invalid or duplicate dated history")
            moments.add(moment)
            observations.add(entry["observationId"])
            entry["source"] = f"{directory.name}/{path.name}"
            entries.append(entry)
        entries.sort(key=lambda entry: datetime.fromisoformat(entry["snapshotAt"]))
        previous = None
        for entry in entries:
            old = previous
            entry["delta"] = None
            entry["deploymentsObserved"] = []
            if old:
                comparison = compare_data(
                    entry["summary"],
                    {
                        "schemaVersion": 1,
                        "sprintId": "report-history",
                        "issues": (entry["sprint"] or {}).get("issues", []),
                        "allTests": True,
                        "baseline": {
                            "capturedAt": old["snapshotAt"],
                            "pipeline": old["summary"]["pipeline"],
                            "issues": (old["sprint"] or {}).get("issues", []),
                            "fullSuite": True,
                            "tests": old["summary"]["tests"],
                        },
                    },
                )
                if comparison["state"] != "available":
                    raise BaselineError("Invalid history scope")
                old_tests = {test_key(t): t for t in old["summary"]["tests"]}
                comparison["groups"]["regressions"] = [
                    t
                    for t in comparison["groups"]["regressions"]
                    if old_tests.get(test_key(t), {}).get("status")
                    not in ("failed", "error", "xpassed")
                ]
                comparison["groups"]["remainingFailures"] = [
                    t
                    for t in entry["summary"]["tests"]
                    if t["status"] in ("failed", "error", "xpassed")
                    and old_tests.get(test_key(t), {}).get("status")
                    in ("failed", "error", "xpassed")
                ]
                entry["delta"] = {
                    "from": old["snapshotAt"],
                    "groups": comparison["groups"],
                    "scopeChanges": comparison["scopeChanges"]
                    if entry["sprint"] or old["sprint"]
                    else None,
                    "sprintStarted": bool(entry["sprint"] and not old["sprint"]),
                    "sprintEnded": bool(old["sprint"] and not entry["sprint"]),
                    "scope": "all_reported_tests",
                }
                deployment = entry["summary"].get("deployment") or {}
                old_deployment = old["summary"].get("deployment") or {}
                if deployment.get("commit") and (
                    deployment.get("commit"),
                    deployment.get("jobId"),
                ) != (old_deployment.get("commit"), old_deployment.get("jobId")):
                    entry["deploymentsObserved"].append(deployment)
            previous = entry
        visible = [
            {key: value for key, value in entry.items() if key != "summary"}
            | {
                "pipeline": entry["summary"]["pipeline"],
                "deployment": entry["summary"].get("deployment"),
            }
            for entry in entries
        ]
        return {
            "state": "available",
            "reason": "Version-controlled dated observations; deployment records do not establish feature completion.",
            "entries": visible,
        }
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return {
            "state": "invalid",
            "reason": "Dated sprint history is invalid; review its records.",
            "entries": [],
        }
