"""Export pytest outcomes without tracebacks or captured output."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest


class StatusReporter:
    def __init__(self, path):
        self.path = Path(path)
        self.tests = {}
        self.collection_errors = 0

    def pytest_collection_finish(self, session):
        for item in session.items:
            issues = sorted(
                {str(m.args[0]) for m in item.iter_markers("issue") if m.args}
            )
            self.tests[item.nodeid] = {
                "id": item.nodeid,
                "issues": issues,
                "status": "not_run",
                "reason": "",
            }

    def pytest_collectreport(self, report):
        if report.failed:
            self.collection_errors += 1

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = (yield).get_result()
        test = self.tests[item.nodeid]
        if test["status"] == "error":
            return
        if report.failed and report.when != "call":
            test["status"] = "error"
        elif hasattr(report, "wasxfail"):
            test["status"] = "xfailed" if report.skipped else "xpassed"
            test["reason"] = str(report.wasxfail)
        elif report.failed and str(report.longrepr).startswith("[XPASS(strict)]"):
            test["status"] = "xpassed"
            test["reason"] = str(report.longrepr).removeprefix("[XPASS(strict)] ")
        elif report.failed:
            test["status"] = "failed"
        elif report.skipped:
            test["status"] = "skipped"
        elif report.when == "call":
            test["status"] = "passed"

    def pytest_sessionfinish(self, session, exitstatus):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(
                {
                    "schemaVersion": 1,
                    "generatedAt": datetime.now(UTC).isoformat(),
                    "pipelineId": os.environ.get("CI_PIPELINE_ID"),
                    "jobId": os.environ.get("CI_JOB_ID"),
                    "commit": os.environ.get("CI_COMMIT_SHA"),
                    "exitCode": int(exitstatus),
                    "collectionErrors": self.collection_errors,
                    "tests": list(self.tests.values()),
                },
                indent=2,
            )
            + "\n"
        )
