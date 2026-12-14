"""W-T 41-28–31: one paced replay supplies all four integration assertions."""

import json
import math

import pytest
from tests.ci.deploy import REPORTS, run

pytestmark = [pytest.mark.issue(118), pytest.mark.replay]


@pytest.fixture(scope="module")
def replay_metrics():
    REPORTS.mkdir(exist_ok=True)
    try:
        metrics = run()
    except Exception as error:
        metrics = {"checks": {"deployment": f"{type(error).__name__}: {error}"}}
    (REPORTS / "deploy-metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    if metrics["checks"].get("deployment") != "passed":
        pytest.fail(f"replay deployment failed: {metrics}")
    # The child Playwright JUnit report alone cannot fail a GitLab job.
    # Propagate its exit status after retaining all independent measurements.
    if metrics["checks"].get("detection_and_ui") != "passed":
        pytest.fail(f"unexpected replay/browser failure: {metrics}")
    return metrics


def failure(metrics, check, *keys):
    """Only the checked values: the whole dict is cut off in the job log."""
    values = ", ".join(f"{key}={metrics.get(key)}" for key in keys)
    return f"{check}={metrics['checks'].get(check)!r}; {values}; full metrics in {REPORTS.name}/deploy-metrics.json"


def test_41_28_smoke_replay_processes_every_valid_update(replay_metrics):
    detail = failure(
        replay_metrics,
        "processing_capacity",
        "input_updates",
        "processed_updates",
        "load_duration_s",
        "max_input_schedule_lag_s",
    )
    assert replay_metrics["checks"]["processing_capacity"] == "passed", detail


@pytest.mark.issue(64)
def test_41_29_replay_notification_latency_is_at_most_one_second(replay_metrics):
    detail = failure(replay_metrics, "notification_latency", "notification_latency_s")
    assert replay_metrics["checks"]["notification_latency"] == "passed", detail


@pytest.mark.issue(65)
@pytest.mark.issue(122)
def test_41_30_clip_is_playable_within_two_seconds_of_required_video(replay_metrics):
    latencies = replay_metrics["clip_latency_s"]
    detail = failure(replay_metrics, "clip_latency", "clip_latency_s", "human_events")
    assert len(latencies) == replay_metrics["human_events"] == 3, detail
    assert all(math.isfinite(latency) and latency >= 0 for latency in latencies), detail
    assert all(latency <= 2 for latency in latencies), detail
    assert replay_metrics["checks"]["clip_latency"] == "passed", detail


def test_41_31_replay_clips_cover_pre_and_post_event_video(replay_metrics):
    detail = failure(
        replay_metrics, "clip_coverage", "offline_clip_coverage_measurements"
    )
    assert replay_metrics["checks"]["clip_coverage"] == "passed", detail
