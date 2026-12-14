"""W-T 41-21/22: validating evidence does not replace live-camera testing."""

import json
from pathlib import Path

import pytest
from tests.ci.live_signoff import status

pytestmark = pytest.mark.issue(118)
DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/live-signoff"


def test_41_21_live_signoff_is_pending_without_camera_result(tmp_path):
    assert status(tmp_path / "missing.json", "commit") == (
        "pending live-camera verification",
        {},
    )


def test_41_22_live_signoff_matches_commit_and_every_run_under_limits(tmp_path):
    path = DATA / "passed.json"
    assert status(path, "tested-commit") == (
        "passed",
        {"notification_s": 0.8, "clip_s": 1.1, "alignment_error_s": 0.4},
    )
    assert status(path, "different-commit")[0].startswith("failed:")
    for case in json.loads((DATA / "invalid.json").read_text()):
        invalid = tmp_path / "invalid.json"
        invalid.write_text(json.dumps(case))
        assert status(invalid, "tested-commit")[0].startswith("failed:")
