"""Collect the nightly suites' measurements into one report (stdlib only).

Reads reports/nightly/<suite>.json, written by the nightly_metric fixture. The
expected suites are the folders under tests/python/nightly/, so a suite whose job
wrote nothing is reported as missing instead of disappearing. Writes
reports/nightly/nightly.json (the status page input) and quality-report.md.
The status publication adds each night to the report's history (append_history).
"""

import argparse
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE_STATES = ("available", "missing", "invalid", "too_many")
TEXT_FIELDS = ("goal", "name", "unit", "target", "requirement")
# Optional, so reports written before #1073 stay valid.
OPTIONAL_FIELDS = ("group", "wt")
EXPLANATIONS = ("what", "why")
MAX_TEXT = 200
MAX_EXPLANATION = 400
MAX_SUITES = 50
# Per suite, per night and per history night (#1307).
MAX_METRICS = 300
HISTORY_NIGHTS = 60


def text(value, *, required=False, limit=MAX_TEXT):
    if value is None and not required:
        return None
    if not isinstance(value, str) or len(value) > limit or (required and not value):
        raise ValueError("Invalid text field")
    return value


def timestamp(value):
    if value is None:
        return None
    if datetime.fromisoformat(text(value)).tzinfo is None:
        raise ValueError("Timestamp without time zone")
    return value


def wt_id(test_name):
    """The W-T ID in a test name: test_47_1_x -> 47-1, test_47_qa_3_x -> 47-QA-3."""
    found = re.match(r"test_(\d+)_(?:(ct\d+|qa)_)?(\d+)_", test_name)
    return "-".join(part.upper() for part in found.groups() if part) if found else None


def measurement(raw):
    value = raw["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float, type(None))):
        raise ValueError("Metric value must be a number")
    if not isinstance(raw["met"], (bool, type(None))):
        raise ValueError("Metric met must be true, false or null")
    return {"value": value, "met": raw["met"]}


def metric(raw, suite):
    """Keep only the documented fields, with their documented types."""
    cleaned = {"suite": text(suite, required=True)}
    for key in TEXT_FIELDS:
        cleaned[key] = text(raw[key], required=key == "name")
    for key in OPTIONAL_FIELDS:
        cleaned[key] = text(raw.get(key))
    for key in EXPLANATIONS:
        cleaned[key] = text(raw.get(key), limit=MAX_EXPLANATION)
    return cleaned | measurement(raw)


def suite_report(path, suite):
    raw = json.loads(path.read_text())
    if raw.get("schemaVersion") != 1 or raw.get("suite") != suite:
        raise ValueError("Unsupported suite report")
    if not isinstance(raw["metrics"], list) or len(raw["metrics"]) > MAX_METRICS:
        raise ValueError("Invalid metric list")
    return timestamp(raw["measuredAt"]), [metric(row, suite) for row in raw["metrics"]]


def expected_suites(tests):
    return sorted(
        path.name
        for path in tests.iterdir()
        if path.is_dir() and not path.name.startswith(("_", "."))
    )


def collect(reports, suites, env, now=None):
    report = {
        "schemaVersion": 1,
        "measuredAt": now or datetime.now(UTC).isoformat(timespec="seconds"),
        "pipeline": {
            "id": env.get("CI_PIPELINE_ID"),
            "url": env.get("CI_PIPELINE_URL"),
            "commit": env.get("CI_COMMIT_SHA"),
        },
        "suites": [],
        "metrics": [],
    }
    for suite in suites:
        path = reports / f"{suite}.json"
        row = {"suite": suite, "state": "missing", "measuredAt": None}
        if path.exists():
            try:
                row["measuredAt"], metrics = suite_report(path, suite)
                # A suite that does not fit is left out; later suites may still fit.
                if len(report["metrics"]) + len(metrics) > MAX_METRICS:
                    row["state"] = "too_many"
                else:
                    row["state"] = "available"
                    report["metrics"].extend(metrics)
            except (ValueError, KeyError, TypeError, AttributeError):
                row["state"] = "invalid"
        report["suites"].append(row)
    return sanitize_nightly(report)


def pipeline_id(value):
    if value is not None and not re.fullmatch(r"[1-9]\d*", value):
        raise ValueError("Invalid pipeline id")
    return value


def commit(value):
    if value is not None and not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", value):
        raise ValueError("Invalid commit")
    return value


def night(report):
    """One history entry: each measure's value and result, without its texts."""
    return {
        "measuredAt": report["measuredAt"],
        "pipeline": report["pipeline"]["id"],
        "commit": report["pipeline"]["commit"],
        "metrics": [
            {"suite": row["suite"], "name": row["name"]} | measurement(row)
            for row in report["metrics"]
        ],
    }


def append_history(report, previous):
    """Tonight's report with the retained nights; a retried pipeline replaces its own."""
    nights = (previous or {}).get("history", [])
    tonight = night(report)
    if tonight["pipeline"] is not None:
        nights = [row for row in nights if row["pipeline"] != tonight["pipeline"]]
    return report | {"history": [*nights, tonight][-HISTORY_NIGHTS:]}


def sanitize_history(raw):
    """An unusable history is dropped; the chart then starts again from tonight."""
    if raw is None:
        return []
    try:
        if not isinstance(raw, list) or len(raw) > HISTORY_NIGHTS:
            raise ValueError("Invalid history")
        nights = []
        for row in raw:
            if row["measuredAt"] is None:
                raise ValueError("Night without time")
            if (
                not isinstance(row["metrics"], list)
                or len(row["metrics"]) > MAX_METRICS
            ):
                raise ValueError("Invalid metric list")
            nights.append(
                {
                    "measuredAt": timestamp(row["measuredAt"]),
                    "pipeline": pipeline_id(row["pipeline"]),
                    "commit": commit(row["commit"]),
                    "metrics": [
                        {
                            "suite": text(item["suite"], required=True),
                            "name": text(item["name"], required=True),
                        }
                        | measurement(item)
                        for item in row["metrics"]
                    ],
                }
            )
        return nights
    except (ValueError, KeyError, TypeError, AttributeError):
        return []


def sanitize_nightly(raw):
    """Persisted reports are input too: rebuild them from allowlisted fields."""
    if not isinstance(raw, dict) or raw.get("schemaVersion") != 1:
        raise ValueError("Unsupported nightly report")
    pipeline = raw["pipeline"]
    pipeline_id(pipeline["id"])
    commit(pipeline["commit"])
    url = text(pipeline["url"])
    if url is not None and not url.startswith("https://"):
        raise ValueError("Invalid pipeline URL")
    suites, metrics = raw["suites"], raw["metrics"]
    if not isinstance(suites, list) or len(suites) > MAX_SUITES:
        raise ValueError("Invalid suite list")
    if not isinstance(metrics, list) or len(metrics) > MAX_METRICS:
        raise ValueError("Invalid metric list")
    rows = []
    for row in suites:
        if row["state"] not in SUITE_STATES:
            raise ValueError("Invalid suite state")
        rows.append(
            {
                "suite": text(row["suite"], required=True),
                "state": row["state"],
                "measuredAt": timestamp(row["measuredAt"]),
            }
        )
    return {
        "schemaVersion": 1,
        "measuredAt": timestamp(raw["measuredAt"]),
        "pipeline": {"id": pipeline["id"], "url": url, "commit": pipeline["commit"]},
        "suites": rows,
        "metrics": [metric(row, row["suite"]) for row in metrics],
        "history": sanitize_history(raw.get("history")),
    }


def nfr_statements(markdown, report):
    """Each shown NFR's statement: the first paragraph under its specification heading."""
    shown = {
        found[0]
        for row in report["metrics"]
        if (found := re.search(r"NFR-\d+", row["requirement"] or ""))
    }
    statements = {}
    for requirement in sorted(shown):
        heading = rf"^### {requirement} \{{#{requirement.lower()}\}}[ \t]*\n\s*\n(.+)$"
        found = re.search(heading, markdown, re.M)
        if found:
            statements[requirement] = found[1].strip()
    return statements


def cell(value):
    if value is None:
        return "–"
    return str(value).replace("|", "\\|").replace("\n", " ")


def markdown(report):
    pipeline = report["pipeline"]
    commit = (pipeline["commit"] or "unknown")[:8]
    lines = [
        "# Nightly quality report",
        "",
        f"Pipeline {cell(pipeline['id'])} · commit {commit} · {report['measuredAt']}",
        "",
        "| Goal | Measure | Value | Target | Met | Requirement |",
        "|---|---|---|---|---|---|",
    ]
    met = {True: "yes", False: "no", None: "–"}
    for row in report["metrics"]:
        value = row["value"]
        if value is not None and row["unit"]:
            value = f"{value} {row['unit']}"
        cells = [row["goal"], row["name"], value, row["target"]]
        cells = [cell(item) for item in cells]
        cells += [met[row["met"]], cell(row["requirement"])]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    for state in ("missing", "invalid", "too_many"):
        names = [row["suite"] for row in report["suites"] if row["state"] == state]
        if names:
            lines.append(f"Suites without results ({state}): {', '.join(names)}")
    return "\n".join(lines).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=ROOT / "reports/nightly")
    parser.add_argument("--tests", type=Path, default=ROOT / "tests/python/nightly")
    args = parser.parse_args()
    report = collect(args.reports, expected_suites(args.tests), os.environ)
    args.reports.mkdir(parents=True, exist_ok=True)
    (args.reports / "nightly.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.reports / "quality-report.md").write_text(markdown(report))
    states = ", ".join(f"{row['suite']}: {row['state']}" for row in report["suites"])
    print(f"Nightly report: {len(report['metrics'])} measurements ({states})")


if __name__ == "__main__":
    main()
