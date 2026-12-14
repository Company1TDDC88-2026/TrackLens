"""Fictional, internally consistent published forecast objects for browser checks."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from scripts.progress_forecast import (  # noqa: E402
    forecast,
    history_ledger,
    requirements_forecast,
)

fixture = json.loads(Path(__file__).with_name("progress.json").read_text())
snapshots = fixture["snapshots"]
requirements = Path(__file__).with_name("requirements.md").read_text()
zero_scope = dict(snapshots[-1], commit="all-completed", at="2026-12-04T12:00:00Z")
zero_scope["report"] = snapshots[-1]["report"].replace("xfailed", "xpassed")
linked = {
    "commit": "direct-link",
    "at": "2026-11-01T12:00:00Z",
    "report": "| W-T ID | Test | Requirement | Status |\n|---|---|---|---|\n| 41-1 | shared | FR-002, FR-003 | xpassed |",
}


def changed_link(value):
    return {
        "commit": "changed-link",
        "at": "2026-11-09T12:00:00Z",
        "report": linked["report"].replace("FR-002, FR-003", value),
    }


def published(rows, as_of):
    project = "https://gitlab.example.test/project"
    ledger = history_ledger(rows, project)
    result = forecast(ledger, as_of, "fictional-main")
    result["requirements"] = requirements_forecast(
        [{**row, "requirements": requirements} for row in rows], ledger, as_of, project
    )
    return result


print(
    json.dumps(
        {
            "normal": published(snapshots, fixture["asOf"]),
            "uncapped": published(snapshots[:3], "2026-11-28T12:00:00Z"),
            "insufficient": published(snapshots[:1], "2026-11-05T12:00:00Z"),
            "zeroRate": published(snapshots[:1], "2026-11-09T12:00:00Z"),
            "beforeDeadline": published(snapshots, "2026-12-10T22:59:59Z"),
            "atDeadline": published(snapshots, "2026-12-10T23:00:00Z"),
            "pastDeadline": published(snapshots, "2026-12-11T12:00:00Z"),
            "zeroScope": published([*snapshots, zero_scope], "2026-12-05T12:00:00Z"),
            "reassigned": published(
                [linked, changed_link("FR-003")], "2026-11-10T12:00:00Z"
            ),
            "supportOnly": published(
                [linked, changed_link("supports FR-002; FR-003")],
                "2026-11-10T12:00:00Z",
            ),
        }
    )
)
