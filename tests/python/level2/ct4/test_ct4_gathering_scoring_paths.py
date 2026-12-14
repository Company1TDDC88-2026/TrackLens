"""FR-230 to FR-233: frame Gathering scores its own hour before learning."""

import copy
import json
from pathlib import Path

import pytest

from company1.derivation.frame_detectors.gathering import Gathering

DATA = Path(__file__).resolve().parents[3] / "data"
CASES = json.loads((DATA / "samples_data/ct4/gathering_scoring_cases.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_scoring_cases.json").read_text()
)

pytestmark = pytest.mark.issue(878)


def assert_scored(decision, input, baseline_id):
    assert decision["status"] == "scored"
    assert decision["input"] == input
    assert decision["baseline_id"] == baseline_id
    assert decision["camera_id"] == CASES["group"]["camera_id"]
    assert decision["hour"] == EXPECTED["local_hour"]
    assert decision["group_size"] == CASES["group"]["size"]
    assert (
        decision["gathering_percentile"]
        == CASES["configuration"]["gathering_percentile"]
    )
    scored = EXPECTED["scored"]
    assert decision["sample_count"] == scored["sample_count"]
    assert decision["percentile_rank"] == pytest.approx(scored["percentile_rank"])
    assert decision["group_size_threshold"] == scored["group_size_threshold"]
    assert decision["qualifies"] is scored["qualifies"]


def test_47_ct4_166_frame_path_scores_own_hour_before_learning():
    adapter = Gathering()
    adapter.restore_state(
        {
            "baselines": [
                {
                    "camera_id": 1,
                    "baseline_id": "frame-1",
                    "timezone": CASES["configuration"]["timezone"],
                    "buckets": copy.deepcopy(CASES["frame_buckets"]),
                }
            ]
        }
    )
    configuration = CASES["configuration"]
    hour = EXPECTED["local_hour"]
    group = copy.deepcopy(CASES["group"])
    assert adapter.judge_group(group, configuration) == []
    assert_scored(group["score"], "frame", "frame-1")
    # Learned afterwards: the hour now holds the group's own size too.
    assert adapter.baseline_snapshot(1)["sample_counts"][hour] == 6
    # Another camera has its own, still empty, baseline.
    other = {**copy.deepcopy(CASES["group"]), "camera_id": 2}
    adapter.judge_group(other, configuration)
    assert other["score"]["status"] == "insufficient_baseline"
    assert other["score"]["sample_count"] == 0
    assert adapter.baseline_snapshot(2)["sample_counts"][hour] == 1
