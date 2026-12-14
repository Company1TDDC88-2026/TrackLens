"""W-T-ID throughput from first-parent report history; no pytest XPASS inference."""

import logging
import re
import shutil
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import quote

REPORT = "docs/test-report/01-test-report.md"
REQUIREMENT_SOURCE = "docs/architecture/01-architecture-notebook.md"
MODEL_VERSION = "requirements-1"
DEADLINE = "2026-12-10"
# Deadline includes the whole Swedish calendar day (CET).
DEADLINE_AT = "2026-12-11T00:00:00+01:00"
WEEK = timedelta(days=7)
MAX_COMMITS = 2000
TREE_PAGE_SIZE = 100
MAX_TREE_ENTRIES = 2000
LOGGER = logging.getLogger(__name__)

# The #613 renumbering reached main in 09c5b991. cd8bf62 had previously
# renumbered the UI tests once. Keep both old IDs tied to the same test.
IDS_CORRECTED_AT = datetime(2026, 11, 10, 14, 58, 13, tzinfo=UTC)
RENUMBERED_TESTS = (
    (511, (19, 147), 248, "man_down_form_renders_supplied_state_and_rule_based_method"),
    (511, (20, 148), 249, "man_down_numeric_edits_preserve_the_other_values"),
    (511, (21, 149), 250, "man_down_advanced_section_preserves_values_when_collapsed"),
    (
        511,
        (22,),
        150,
        "man_down_controls_have_accessible_labels_and_keyboard_operation",
    ),
    (511, (23,), 151, "man_down_values_are_isolated_between_cameras"),
    (528, (130,), 235, "rebuild_learns_every_scored_track_of_the_window"),
    (528, (131,), 236, "tracks_with_events_or_rule_violations_are_learned"),
    (528, (132,), 237, "window_keeps_the_6_day_old_track_and_drops_the_8_day_old_one"),
    (528, (133,), 238, "dwell_rebuild_adds_a_track_to_its_local_start_hour_only"),
    (530, (134,), 239, "thin_rebuild_keeps_the_working_baseline_and_logs_it"),
    (529, (138,), 240, "two_replays_give_byte_identical_baselines_and_events"),
    (529, (139,), 241, "failed_rebuild_keeps_scoring_with_the_previous_baseline"),
    (529, (140,), 242, "rebuilt_baseline_applies_from_the_next_record_and_is_recorded"),
)
RENUMBERED_BASELINE_TESTS = (
    (
        116,
        142,
        243,
        "learning on and off are displayed",
        "learning on and off are displayed",
    ),
    (
        117,
        143,
        244,
        "each baseline shows its feature, count and build time",
        "each baseline shows its feature, sample count and build time",
    ),
    (
        118,
        144,
        245,
        "camera change replaces previous baseline summaries",
        "camera change replaces previous baseline summaries",
    ),
    (
        119,
        145,
        246,
        "loading, error and empty baseline states are distinct",
        "loading error and empty baseline states are distinct",
    ),
    (
        120,
        146,
        247,
        "baselines are not combined across features or cameras",
        "baselines are not combined across features or cameras",
    ),
)
HISTORICAL_IDS = {
    (
        f"#{issue}",
        f"46-{old}",
        f"test_46_{old}_{name}" + (" @issue-511" if issue == 511 else ""),
    ): f"46-{current}"
    for issue, old_ids, current, name in RENUMBERED_TESTS
    for old in old_ids
} | {
    ("#512", f"46-{old}", f"46-{old} {name} @issue-512"): f"46-{current}"
    for first, second, current, first_name, second_name in RENUMBERED_BASELINE_TESTS
    for old, name in ((first, first_name), (second, second_name))
}


class ForecastImportError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class ReportIdConflict(ForecastImportError):
    def __init__(self, commit, test_id, first_line, second_line):
        super().__init__("conflicting_test_id")
        # Log source coordinates only; report text and API responses stay private.
        self.commit = (
            commit if re.fullmatch(r"[0-9a-f]{40}", commit or "") else "unknown"
        )
        self.test_id = test_id
        self.lines = first_line, second_line

    def __str__(self):
        return (
            f"Conflicting rows for W-T-ID {self.test_id} in {REPORT} "
            f"at commit {self.commit}, lines {self.lines[0]} and {self.lines[1]}"
        )


def report_status(raw):
    if raw in ("failed", "error", "skipped", "not run", "planned / not run"):
        return raw
    if raw == "not implemented":
        return raw
    outcomes = re.split(r"[,;](?![^()]*\))", raw)
    parsed = [
        re.fullmatch(
            r"(?:\d+\s+)?(passed|xpassed|xfail|xfailed)(?:\s*\([^();]+\))?",
            outcome.strip(),
        )
        for outcome in outcomes
    ]
    if not all(parsed):
        raise ValueError("Unrecognized report status")
    return (
        "xfailed"
        if any(match[1] in ("xfail", "xfailed") for match in parsed)
        else "xpassed"
    )


def instant(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("A timezone is required")
    return result.astimezone(UTC)


def report_tests(markdown, *, commit=None, historical=False):
    """Read named columns, including historical mixed parameter outcomes."""
    tests, issues, columns = {}, {}, None
    for line_number, line in enumerate(markdown.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = [
            cell.strip().replace("\u200b", "")
            for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]
        ]
        clean = [re.sub(r"[*`]", "", cell).strip().lower() for cell in cells]
        if clean and clean[0] in ("w-t id", "w-t-id"):
            columns = {name: index for index, name in enumerate(clean)}
            if "requirement" not in columns and "requirements" in columns:
                columns["requirement"] = columns["requirements"]
            continue
        if not cells or not re.fullmatch(r"\d{1,2}-\d+", clean[0]):
            continue
        if columns is None or not ({"status", "result"} & columns.keys()):
            raise ValueError("Unrecognized report table")
        status_column = columns.get("status", columns.get("result"))
        if len(cells) <= status_column:
            raise ValueError("Incomplete report row")
        raw = clean[status_column]
        status = report_status(raw)
        name_column = columns.get("test", columns.get("test function"))
        if name_column is None or len(cells) <= name_column:
            raise ValueError("Missing test name")
        name = cells[name_column].replace("`", "")
        issue_column = columns.get("issue")
        issue = (
            clean[issue_column]
            if issue_column is not None and len(clean) > issue_column
            else None
        )
        reported_id = clean[0]
        test_id = (
            HISTORICAL_IDS.get((issue, reported_id, name), reported_id)
            if historical
            else reported_id
        )
        item = {
            "id": test_id,
            "name": name,
            "status": status,
            "line": line_number,
            "links": report_links(cells[columns["requirement"]])
            if "requirement" in columns and len(cells) > columns["requirement"]
            else [],
        }
        if test_id != reported_id:
            item["reportedId"] = reported_id
        old = tests.get(test_id)
        if old and (
            issues[test_id] != issue
            or any(
                old.get(key) != item.get(key)
                for key in ("name", "status", "links", "reportedId")
            )
        ):
            raise ReportIdConflict(commit, test_id, old["line"], line_number)
        tests.setdefault(test_id, item)
        issues.setdefault(test_id, issue)
    if not tests:
        raise ValueError("No W-T-ID rows in report")
    return tests


def snapshot_tests(snapshot):
    if snapshot["report"] is None:
        return {}
    return report_tests(
        snapshot["report"],
        commit=snapshot["commit"],
        historical=instant(snapshot["at"]) < IDS_CORRECTED_AT,
    )


def report_links(value):
    """Report prose can cite direct, supporting, and ranged requirements."""
    result = {}
    for part in re.split(r"[;\n]", value, flags=re.I):
        supporting = bool(
            re.search(r"\b(?:enables?|supports?|supporting)\b", part, re.I)
        )
        for match in re.finditer(
            r"\b(FR|NFR|IF)-(\d{1,3})(?:\s*(?:-|–|to)\s*(?:(FR|NFR|IF)-)?(\d{1,3}))?\b",
            part,
            re.I,
        ):
            prefix, first, end_prefix, last = match.groups()
            prefix = prefix.upper()
            end_prefix = (end_prefix or prefix).upper()
            upper = int(last) if last else int(first)
            if end_prefix != prefix or upper < int(first) or upper - int(first) > 200:
                raise ValueError("Invalid requirement range")
            for number in range(int(first), upper + 1):
                key = f"{prefix}-{number:03d}"
                result[key] = (
                    "direct" if not supporting else result.get(key, "supporting")
                )
    return [{"id": key, "kind": kind} for key, kind in sorted(result.items())]


def requirement_catalog(markdown, project_url, sha):
    """Only the notebook's explicit GitLab-numbered requirement descriptions."""
    if "Requirement identifiers follow the requirements on GitLab" not in markdown:
        return {}
    catalog = {}
    section = markdown.split("## Architecturally significant requirements", 1)
    if len(section) != 2:
        return {}
    table = section[1].split("\n## ", 1)[0]
    for line in table.splitlines():
        cells = [part.strip() for part in line.split("|")]
        if len(cells) < 5:
            continue
        ids = report_links(cells[1])
        if not ids or not re.fullmatch(
            r"(?:FR|NFR|IF)-\d{3}(?:\s*(?:,|to|-|–)\s*(?:(?:FR|NFR|IF)-)?\d{3})*",
            cells[1],
        ):
            continue
        for link in ids:
            key = link["id"]
            if key in catalog:
                raise ValueError("Duplicate requirement definition")
            catalog[key] = {
                "id": key,
                "title": cells[2],
                "priority": None,
                "documentStatus": "Unknown in notebook",
                "active": True,
                "path": REQUIREMENT_SOURCE,
                "url": f"{project_url}/-/blob/{sha}/{REQUIREMENT_SOURCE}#architecturally-significant-requirements"
                if project_url
                else None,
            }
    return catalog


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        text=True,
        stderr=subprocess.DEVNULL,
        timeout=20,
    ).rstrip("\n")


def local_report_exists(repo, sha):
    entries = git(repo, "ls-tree", sha, "--", REPORT).splitlines()
    if len(entries) > 1:
        raise ForecastImportError("report_tree_unverified")
    return bool(entries)


def check_import_budget(started):
    if started is not None and monotonic() - started > 150:
        raise ForecastImportError("history_import_timeout")


def api_report_exists(api, sha, *, started=None):
    """A 404 is a deletion only after the pinned parent tree is fully listed."""
    paths = set()
    parent = REPORT.rsplit("/", 1)[0]
    for page in range(1, MAX_TREE_ENTRIES // TREE_PAGE_SIZE + 2):
        check_import_budget(started)
        try:
            batch = api.get(
                "repository/tree",
                {"ref": sha, "path": parent, "per_page": TREE_PAGE_SIZE, "page": page},
            )
        except Exception as error:
            raise ForecastImportError("report_tree_unverified") from error
        check_import_budget(started)
        if not isinstance(batch, list) or len(batch) > TREE_PAGE_SIZE:
            raise ForecastImportError("report_tree_unverified")
        for item in batch:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                raise ForecastImportError("report_tree_unverified")
            path = item["path"]
            if path in paths:
                raise ForecastImportError("report_tree_unverified")
            paths.add(path)
        if len(paths) > MAX_TREE_ENTRIES:
            raise ForecastImportError("report_tree_limit")
        if len(batch) < TREE_PAGE_SIZE:
            return REPORT in paths
    raise ForecastImportError("report_tree_limit")


def api_report(api, sha, *, started=None):
    check_import_budget(started)
    try:
        result = api.text(f"repository/files/{quote(REPORT, safe='')}/raw?ref={sha}")
        check_import_budget(started)
        return result
    except HTTPError as error:
        if error.code != 404:
            raise
        if api_report_exists(api, sha, started=started):
            raise ForecastImportError("report_read_failed") from error
        return None


def local_history(repo, ref):
    """Ref must be pinned to main, never the working branch's commits."""
    if git(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Shallow history cannot establish coverage")
    commit = git(repo, "rev-parse", "--verify", ref)
    rows = git(
        repo,
        "log",
        "--first-parent",
        "--full-history",
        "--reverse",
        "--format=%H %cI",
        commit,
        "--",
        REPORT,
    ).splitlines()
    if not rows or len(rows) > MAX_COMMITS:
        raise ValueError("Report history is missing or exceeds the import bound")
    snapshots = []
    for row in rows:
        sha, timestamp = row.split(" ", 1)
        try:
            text = git(repo, "show", f"{sha}:{REPORT}")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            try:
                exists = local_report_exists(repo, sha)
            except Exception as tree_error:
                raise ForecastImportError("report_tree_unverified") from tree_error
            if exists:
                raise ForecastImportError("report_read_failed") from error
            text = None
        snapshots.append({"commit": sha, "at": timestamp, "report": text})
    try:
        head = git(repo, "show", f"{commit}:{REPORT}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise ForecastImportError("head_report_unverified") from error
    if snapshots[-1]["report"] != head:
        raise ForecastImportError("head_report_mismatch")
    return commit, snapshots


def gitlab_history(api, ref):
    """API works in the existing slim CI image without installing git."""
    commits = []
    started = monotonic()
    for page in range(1, MAX_COMMITS // 100 + 2):
        check_import_budget(started)
        batch = api.get(
            "repository/commits",
            {
                "ref_name": ref,
                "path": REPORT,
                "first_parent": "true",
                "follow": "false",
                "order": "topo",
                "per_page": 100,
                "page": page,
            },
        )
        if not isinstance(batch, list):
            raise ValueError("Invalid commit listing")
        commits.extend(batch)
        if len(commits) > MAX_COMMITS:
            raise ValueError("Report history exceeds import bound")
        if len(batch) < 100:
            break
    if not commits or len({c["id"] for c in commits}) != len(commits):
        raise ValueError("Missing or duplicate history commits")

    def read(commit):
        check_import_budget(started)
        text = api_report(api, commit["id"], started=started)
        return {"commit": commit["id"], "at": commit["committed_date"], "report": text}

    with ThreadPoolExecutor(max_workers=3) as pool:
        snapshots = list(pool.map(read, reversed(commits)))
    head = api_report(api, ref, started=started)
    if snapshots[-1]["report"] != head:
        raise ForecastImportError("head_report_mismatch")
    return snapshots


def history_ledger(snapshots, project_url):
    """Keep auditable changes rather than hundreds of entire markdown snapshots."""
    current, known, sources, events, seen = {}, {}, [], [], set()
    previous_at = None
    for snapshot in snapshots:
        sha, at = snapshot["commit"], instant(snapshot["at"])
        if sha in seen or (previous_at and at < previous_at):
            raise ValueError("Duplicate or non-monotonic main history")
        seen.add(sha)
        previous_at = at
        tests = snapshot_tests(snapshot)
        source = len(sources)
        sources.append(
            {
                "commit": sha,
                "at": at.isoformat(),
                "commitUrl": f"{project_url}/-/commit/{sha}" if project_url else None,
                "reportUrl": f"{project_url}/-/blob/{sha}/{REPORT}"
                if project_url
                else None,
                "ci": {"state": "unavailable", "reason": "CI metadata not retrieved."},
            }
        )
        for test_id in sorted(current.keys() | tests.keys()):
            before, after = current.get(test_id), tests.get(test_id)
            if (
                before
                and after
                and before["name"] == after["name"]
                and before["status"] == after["status"]
                and before["links"] == after["links"]
            ):
                continue
            old, new = (before or {}).get("status"), (after or {}).get("status")
            kind = "changed"
            if source == 0:
                kind = "baseline"
            elif after is None:
                kind = "removed"
            elif before is None:
                if test_id in known:
                    kind = (
                        "reopened"
                        if known[test_id] == "xpassed" and new == "xfailed"
                        else "restored"
                    )
                else:
                    kind = "new_completed" if new == "xpassed" else "added"
            elif old == "xfailed" and new == "xpassed":
                kind = "completed"
            elif old == "xpassed" and new == "xfailed":
                kind = "reopened"
            elif old == new:
                kind = "renamed"
            events.append(
                {
                    "id": test_id,
                    "name": (after or before)["name"],
                    "kind": kind,
                    "from": old,
                    "to": new,
                    "source": source,
                    "line": (after or before)["line"],
                    "rowSource": source if after else source - 1,
                    "links": (after or before)["links"],
                }
            )
            if reported_id := (after or before).get("reportedId"):
                events[-1]["reportedId"] = reported_id
        known.update({key: value["status"] for key, value in tests.items()})
        current = tests
    if not sources or not current:
        raise ValueError("Current report is missing")
    return {
        "sources": sources,
        "events": events,
        "tests": sorted(current.values(), key=lambda test: test["id"]),
    }


def requirements_forecast(snapshots, ledger, as_of, project_url):
    """Report-backed requirement scenario; acceptance remains unverified."""
    now = instant(as_of)
    catalogs = [
        requirement_catalog(
            snapshot.get("requirements") or "", project_url, snapshot["commit"]
        )
        for snapshot in snapshots
    ]
    current = catalogs[-1]
    if not current:
        raise ValueError("Current GitLab-numbered requirement catalog unavailable")
    active = {key: item for key, item in current.items() if item["active"]}
    current_tests = {test["id"]: test for test in ledger["tests"]}

    def associated(tests, catalog):
        direct = {key: [] for key, item in catalog.items() if item["active"]}
        support = {key: [] for key in direct}
        unknown = {}
        for test in tests.values():
            for link in test["links"]:
                key = link["id"]
                if key not in catalog:
                    unknown.setdefault(key, set()).add(test["id"])
                elif key in direct:
                    (direct if link["kind"] == "direct" else support)[key].append(test)
        return direct, support, unknown

    direct, support, unknown = associated(current_tests, current)
    historic_direct = {key: set() for key in active}
    all_links = {
        test_id: {
            link["id"]
            for link in test["links"]
            if link["kind"] == "direct" and link["id"] in active
        }
        for test_id, test in current_tests.items()
    }
    for snapshot, catalog in zip(snapshots, catalogs):
        if not catalog or snapshot["report"] is None:
            continue
        older_direct, _, _ = associated(snapshot_tests(snapshot), catalog)
        for key, tests in older_direct.items():
            if key in historic_direct:
                for test in tests:
                    historic_direct[key].add(test["id"])
                    all_links.setdefault(test["id"], set()).add(key)
    requirements = []
    completed = []
    for key, item in sorted(active.items()):
        tests = direct[key] + [
            {"id": test_id, "status": "removed"}
            for test_id in sorted(
                historic_direct[key] - {test["id"] for test in direct[key]}
            )
        ]
        supporting = support[key]
        state = (
            "no_direct_tests"
            if not tests
            else (
                "test_complete"
                if all(test["status"] == "xpassed" for test in tests)
                else "incomplete"
            )
        )
        row = {
            **item,
            "state": state,
            "directTests": [test["id"] for test in tests],
            "detachedTests": [
                test["id"] for test in tests if test["status"] == "removed"
            ],
            "supportingTests": [test["id"] for test in supporting],
            "pendingTests": [
                test["id"] for test in tests if test["status"] != "xpassed"
            ],
            "passedTests": [
                test["id"] for test in tests if test["status"] == "xpassed"
            ],
            "planState": "current_xfailed"
            if tests and all(test["status"] in ("xpassed", "xfailed") for test in tests)
            else "uncertain",
            "acceptance": "unverified",
        }
        requirements.append(row)
        if state == "test_complete":
            completed.append(row)

    weights = {
        test_id: 1 / len(keys) if keys else 0 for test_id, keys in all_links.items()
    }
    sample = [
        sum(weights[test_id] for test_id in row["directTests"]) for row in completed
    ]
    typical = statistics.mean(sample) if sample else None
    recent_start = now - WEEK
    valid_transitions = []
    seen = set()
    for event in ledger["events"]:
        at = instant(ledger["sources"][event["source"]]["at"])
        if not (recent_start < at <= now and event["kind"] == "completed"):
            continue
        catalog = catalogs[event["source"]]
        if event["id"] in seen or not any(
            link["kind"] == "direct"
            and link["id"] in catalog
            and catalog[link["id"]]["active"]
            for link in event["links"]
        ):
            continue
        seen.add(event["id"])
        valid_transitions.append(event)
    catalog_start = next(
        (
            instant(snapshot["at"])
            for snapshot, catalog in zip(snapshots, catalogs)
            if catalog
        ),
        None,
    )
    enough = catalog_start is not None and catalog_start <= recent_start
    weekly_rate = len(valid_transitions) if enough else None
    days = max(0, (instant(DEADLINE_AT) - now).total_seconds() / 86400)
    capacity = int(weekly_rate * days / 7) if weekly_rate is not None else None
    forecastable = [
        row
        for row in requirements
        if row["state"] == "incomplete" and row["planState"] == "current_xfailed"
    ]
    for row in forecastable:
        known_pending = sum(weights[test_id] for test_id in row["pendingTests"])
        passed = sum(weights[test_id] for test_id in row["passedTests"])
        row["estimatedUnplannedTests"] = (
            round(max(0, (typical or 0) - passed - known_pending), 3)
            if typical is not None
            else None
        )
        row["estimatedWork"] = round(known_pending, 3)
    forecastable.sort(
        key=lambda row: (
            row["priority"] if row["priority"] is not None else 999,
            row["estimatedWork"],
            row["id"],
        )
    )
    projected, used_tests, spent = [], set(), 0.0
    if capacity is not None:
        for row in forecastable:
            fresh = set(row["pendingTests"]) - used_tests
            cost = len(fresh)
            if spent + cost <= capacity + 1e-9:
                projected.append(
                    {
                        "id": row["id"],
                        "estimatedTests": round(cost, 3),
                        "knownPending": sorted(fresh),
                    }
                )
                used_tests.update(fresh)
                spent += cost

    history = []
    previously_linked = {}
    for index, snapshot in enumerate(snapshots):
        if snapshot["report"] is None or not catalogs[index]:
            continue
        historical_tests = snapshot_tests(snapshot)
        historical_direct, _, _ = associated(historical_tests, catalogs[index])
        for key, tests in historical_direct.items():
            previously_linked.setdefault(key, set()).update(
                test["id"] for test in tests
            )
        count = sum(
            bool(ids)
            and ids <= {test["id"] for test in historical_direct[key]}
            and all(
                historical_tests.get(test_id, {}).get("status") == "xpassed"
                for test_id in ids
            )
            for key, ids in previously_linked.items()
            if key in catalogs[index]
        )
        history.append(
            {
                "at": instant(snapshot["at"]).isoformat(),
                "completed": count,
                "source": index,
            }
        )
    current_completed = len(completed)
    if history:
        history.append(
            {
                "at": now.isoformat(),
                "completed": current_completed,
                "source": len(snapshots) - 1,
            }
        )
    projected_count = len(projected) if capacity is not None else None
    projection = []
    if projected_count is not None and days:
        projection = [{"at": now.isoformat(), "completed": current_completed}]
        running = current_completed
        cumulative = 0
        for row in projected:
            cumulative += row["estimatedTests"]
            running += 1
            projection.append(
                {
                    "at": (
                        now + timedelta(days=cumulative * 7 / weekly_rate)
                    ).isoformat(),
                    "completed": running,
                }
            )
        if instant(projection[-1]["at"]) < instant(DEADLINE_AT):
            projection.append({"at": DEADLINE_AT, "completed": running})
    return {
        "modelVersion": MODEL_VERSION,
        "state": "available" if enough else "insufficient_data",
        "scope": "GitLab-numbered descriptions in the repository Architecture Notebook only. This is a partial catalog; status and priority are unknown. Test completion is not acceptance verification.",
        "catalogSource": {
            "path": REQUIREMENT_SOURCE,
            "commit": snapshots[-1]["commit"],
            "numbering": "GitLab requirements as recorded on 2026-11-02",
        },
        "catalogCount": len(current),
        "activeCount": len(active),
        "inactive": [item for item in current.values() if not item["active"]],
        "uncatalogued": [
            {"id": key, "testCount": len(value)}
            for key, value in sorted(unknown.items())
        ],
        "uncataloguedTestCount": len(set().union(*unknown.values())) if unknown else 0,
        "currentTestComplete": current_completed,
        "additionalByDeadline": projected_count,
        "totalByDeadline": current_completed + projected_count
        if projected_count is not None
        else None,
        "remainingAtDeadline": len(active) - current_completed - projected_count
        if projected_count is not None
        else None,
        "noDirectTests": sum(row["state"] == "no_direct_tests" for row in requirements),
        "uncertainPlans": sum(
            row["state"] == "incomplete" and row["planState"] != "current_xfailed"
            for row in requirements
        ),
        "weeklyLinkedTestRate": weekly_rate,
        "linkedTransitionIds": sorted(seen),
        "testCapacity": capacity,
        "typicalTests": {
            "sampleSize": len(sample),
            "mean": round(typical, 3) if typical is not None else None,
            "median": round(statistics.median(sample), 3) if sample else None,
            "minimum": round(min(sample), 3) if sample else None,
            "maximum": round(max(sample), 3) if sample else None,
        },
        "typicalCapacity": {
            "atMean": int(capacity // typical)
            if capacity is not None and typical
            else None,
            "atMedian": int(capacity // statistics.median(sample))
            if capacity is not None and sample
            else None,
            "rangeLow": int(capacity // max(sample))
            if capacity is not None and sample
            else None,
            "rangeHigh": int(capacity // min(sample))
            if capacity is not None and sample
            else None,
        },
        "requirements": requirements,
        "projected": projected,
        "chart": {"historical": history, "forecast": projection},
        "assumptions": "No priority is available in the pinned notebook, so known current xfailed plans run smallest remaining work first. Shared tests consume capacity once. Removed tests and missing direct plans stay uncertain. The typical test count describes past linked work but does not fabricate tests in the known-scope scenario.",
    }


def forecast(ledger, as_of, commit):
    """One deterministic calculation shared by publication and the offline UI."""
    now = instant(as_of)
    start = instant(ledger["sources"][0]["at"])
    if instant(ledger["sources"][-1]["at"]) > now:
        raise ValueError("History is newer than the forecast observation")
    current_start, previous_start = now - WEEK, now - 2 * WEEK
    groups = {
        key: []
        for key in (
            "recent",
            "previous",
            "newCompleted",
            "reopened",
            "removed",
            "restored",
        )
    }
    kinds = {
        "completed": "recent",
        "new_completed": "newCompleted",
        "reopened": "reopened",
        "removed": "removed",
        "restored": "restored",
    }
    recent_ids, previous_ids = set(), set()
    chart_start = max(start, previous_start)
    historical, chart_ids = [], set()
    for event in ledger["events"]:
        at = instant(ledger["sources"][event["source"]]["at"])
        if event["kind"] == "completed":
            if current_start < at <= now and event["id"] not in recent_ids:
                recent_ids.add(event["id"])
                groups["recent"].append(event)
            elif (
                previous_start < at <= current_start and event["id"] not in previous_ids
            ):
                previous_ids.add(event["id"])
                groups["previous"].append(event)
            if chart_start < at <= now and event["id"] not in chart_ids:
                chart_ids.add(event["id"])
                historical.append({"at": at.isoformat(), "completed": len(chart_ids)})
        elif current_start < at <= now and event["kind"] in kinds:
            groups[kinds[event["kind"]]].append(event)
    pending = [test for test in ledger["tests"] if test["status"] == "xfailed"]
    enough = start <= current_start
    previous_enough = start <= previous_start
    rate = len(recent_ids) if enough else None
    previous = len(previous_ids) if previous_enough else None
    days = max(0, (instant(DEADLINE_AT) - now).total_seconds() / 86400)
    capacity = int(rate * days / 7) if enough else None
    projected = min(len(pending), capacity) if enough else None
    finish = (
        (now + timedelta(days=len(pending) * 7 / rate)).isoformat()
        if rate and pending
        else None
    )
    projection = []
    if projected is not None and days and pending:
        projection.append({"at": now.isoformat(), "completed": len(chart_ids)})
        # Keep the original pace until today's scope runs out, then plateau.
        if finish and instant(finish) < instant(DEADLINE_AT):
            projection.append(
                {"at": finish, "completed": len(chart_ids) + len(pending)}
            )
        projection.append({"at": DEADLINE_AT, "completed": len(chart_ids) + projected})
    return {
        "state": "available" if enough else "insufficient_history",
        "metric": "Test-based throughput",
        "deadline": DEADLINE,
        "deadlineAt": DEADLINE_AT,
        "asOf": now.isoformat(),
        "commit": commit,
        "historyStart": start.isoformat(),
        "weeklyRate": rate,
        "previousWeeklyRate": previous,
        "weeklyChange": rate - previous
        if rate is not None and previous is not None
        else None,
        "remaining": len(pending),
        "remainingTests": pending,
        "daysRemaining": days,
        "projectedCompletions": projected,
        "capacityCompletions": capacity,
        "remainingAtDeadline": len(pending) - projected
        if projected is not None
        else None,
        "estimatedFinish": finish,
        "deadlinePassed": days == 0,
        "periodStart": current_start.isoformat(),
        "previousPeriodStart": previous_start.isoformat(),
        "groups": groups,
        "sources": ledger["sources"],
        "events": ledger["events"],
        "tests": ledger["tests"],
        "chart": {
            "historical": [
                {"at": chart_start.isoformat(), "completed": 0},
                *historical,
                {"at": now.isoformat(), "completed": len(chart_ids)},
            ],
            "forecast": projection,
            "capacity": [
                {"at": now.isoformat(), "completed": 0},
                {"at": DEADLINE_AT, "completed": capacity},
            ]
            if capacity is not None and days
            else [],
        },
        "assumption": "Unchanged throughput and scope; one W-T-ID is one test. New tests introduced complete are excluded from throughput.",
    }


def progress_snapshot(repo, env, *, api=None, as_of=None):
    """Unknown history must not turn into zero work or zero throughput."""
    as_of = as_of or datetime.now(UTC).isoformat()
    branch = env.get("CI_DEFAULT_BRANCH", "main")
    use_checkout = (
        api is None or env.get("DEPLOY_STATUS_HISTORY_FROM_CHECKOUT") == "true"
    )
    try:
        if api is not None:
            # Pin every API read to the report's main commit, not moving main.
            if env.get("CI_COMMIT_BRANCH") != branch:
                return {
                    "state": "unavailable",
                    "reasonCode": "non_default_branch",
                    "reason": "Forecast is published from main only.",
                }
            commit = env["CI_COMMIT_SHA"]
            if use_checkout:
                # The Pages job has a full runner checkout. Pin both test and
                # requirement history to the pipeline commit, even if main moved.
                commit, snapshots = local_history(Path(repo), commit)
            else:
                snapshots = gitlab_history(api, commit)
        else:
            if not shutil.which("git"):
                raise ValueError("Git is unavailable; use the publication API importer")
            commit, snapshots = local_history(
                Path(repo), f"refs/remotes/origin/{branch}"
            )
        ledger = history_ledger(snapshots, env.get("CI_PROJECT_URL"))
        if api is not None:
            # Pipeline metadata is supplementary; it never proves individual test outcomes.
            ci_started = monotonic()
            wanted = {
                event["source"]
                for event in ledger["events"]
                if event["kind"] == "completed"
                and instant(snapshots[event["source"]]["at"])
                > instant(as_of) - 2 * WEEK
            }

            def pipeline(index):
                source = ledger["sources"][index]
                if monotonic() - ci_started > 20:
                    return
                try:
                    detail = api.get(f"repository/commits/{source['commit']}")
                    item = detail.get("last_pipeline")
                    if item and item.get("sha") == source["commit"]:
                        source["ci"] = {
                            "state": "available",
                            "id": item["id"],
                            "status": item["status"],
                            "url": item.get("web_url"),
                            "scope": "Commit pipeline metadata; individual test result not verified.",
                        }
                except Exception:
                    source["ci"] = {
                        "state": "unavailable",
                        "reason": "CI metadata could not be read.",
                    }

            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(pipeline, sorted(wanted)))
        result = forecast(ledger, as_of, commit)
        try:

            def notebook(sha):
                if not use_checkout:
                    try:
                        return api.text(
                            f"repository/files/{quote(REQUIREMENT_SOURCE, safe='')}/raw?ref={sha}"
                        )
                    except HTTPError as error:
                        if error.code == 404:
                            return None
                        raise
                try:
                    return git(repo, "show", f"{sha}:{REQUIREMENT_SOURCE}")
                except subprocess.CalledProcessError:
                    return None

            with ThreadPoolExecutor(max_workers=3) as pool:
                documents = list(
                    pool.map(notebook, [snapshot["commit"] for snapshot in snapshots])
                )
            requirements_snapshots = [
                {**snapshot, "requirements": document}
                for snapshot, document in zip(snapshots, documents)
            ]
            if requirements_snapshots[-1]["commit"] != commit:
                requirements_snapshots.append(
                    {
                        "commit": commit,
                        "at": as_of,
                        "report": snapshots[-1]["report"],
                        "requirements": notebook(commit),
                    }
                )
            result["requirements"] = requirements_forecast(
                requirements_snapshots, ledger, as_of, env.get("CI_PROJECT_URL")
            )
        except Exception:
            result["requirements"] = {
                "state": "unavailable",
                "reason": "The GitLab-numbered requirement catalog could not be verified at the pinned commit; no requirement forecast was inferred.",
            }
        return result
    except Exception as error:
        code = (
            error.code
            if isinstance(error, ForecastImportError)
            else "history_unverified"
        )
        reason = "Main report history could not be verified. Check history access, completeness and report formats; no forecast was inferred."
        if isinstance(error, ReportIdConflict):
            LOGGER.warning("%s", error)
            reason = "The test report history gives the same ID to conflicting rows. The forecast is paused until the conflict is resolved."
        elif api is not None:
            detail = (
                f"HTTP {error.code}"
                if isinstance(error, HTTPError)
                else type(error).__name__
            )
            LOGGER.warning("Main report history unavailable: %s (%s)", code, detail)
        return {
            "state": "unavailable",
            "deadline": DEADLINE,
            "asOf": as_of,
            "reasonCode": code,
            "reason": reason,
        }
