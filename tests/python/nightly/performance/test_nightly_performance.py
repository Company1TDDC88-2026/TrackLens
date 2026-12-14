"""W-T 46-460–461, 47-1–2: ten minutes of track updates at the recorded rate.

NFR-004 (#661), the notification latency of every event, NFR-001 (#662), and the
clip latency of every event, NFR-002 (#663).

One replay of the generated ten-minute hallway stream runs at speed 1 through
the whole stack (tests/ci/deploy.py), and every test in this suite reads its
measurements. The tests record values for the nightly report; they never gate.
"""

import json
import math
import subprocess
import sys

import pytest
from tests.ci import deploy

pytestmark = [pytest.mark.issue(661), pytest.mark.nightly]

GENERATOR = (
    deploy.ROOT / "tests/data/simulations_data/nightly/ten-minute-hallway/generate.py"
)
RUN_S = 600
EXPECTED_EVENTS = 30
# Texts behind the status page's (i) buttons; "why" only for measures without a target.
P50 = {
    "what": f"Half of the {EXPECTED_EVENTS} events were at or below this latency. "
    "It shows the typical case and does not decide Met or Missed.",
    "why": "If p50 rises over several nights, every event got slower, not just a few. "
    "That points to a code or configuration change, such as a longer polling "
    "interval, rather than a noisy CI runner.",
}
P95 = {
    "what": f"95 % of the {EXPECTED_EVENTS} events were at or below this latency. "
    f"With {EXPECTED_EVENTS} events it is in practice the second-slowest event.",
    "why": "If p95 climbs toward the target while max still passes, the slow cases "
    "are getting slower and max is likely to miss soon. If max misses but p95 "
    "stays low, it was probably a single slow event.",
}
SCHEDULE_LAG = {
    "what": "The largest delay between when a track update was scheduled and when "
    "the replay actually sent it. A high value means the test replay fell behind, "
    "not the system under test.",
    "why": "It shows whether the night's load really arrived at the recorded rate. "
    "If the lag is high, the latency and capacity figures for that night are less "
    "trustworthy.",
}


@pytest.fixture(scope="module")
def performance_run(tmp_path_factory):
    data = tmp_path_factory.mktemp("ten-minute-hallway")
    subprocess.run(
        [sys.executable, str(GENERATOR), "--out", str(data)],
        cwd=deploy.ROOT,
        check=True,
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("REPLAY_RUN_S", str(RUN_S))
        patch.setenv("REPLAY_SPEED", "1")
        patch.setenv("REPLAY_SOURCE", str(data / "stream.jsonl"))
        patch.setenv("REPLAY_EXPECTED", str(data / "expected-events.json"))
        try:
            metrics = deploy.run()
        except Exception as error:
            metrics = {"checks": {"deployment": f"{type(error).__name__}: {error}"}}
    deploy.REPORTS.mkdir(exist_ok=True)
    (deploy.REPORTS / "deploy-metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    return metrics


def recorder(nightly_metric, group):
    def record(
        name,
        value,
        *,
        unit,
        target=None,
        met=None,
        requirement="NFR-004",
        what=None,
        why=None,
    ):
        nightly_metric(
            name,
            value,
            unit=unit,
            target=target,
            met=met,
            requirement=requirement,
            goal="Performance",
            group=group,
            what=what,
            why=why,
        )

    return record


def completed(metrics):
    """A replay that stopped early has no measurements; the report shows them empty."""
    return metrics["checks"].get("deployment") == "passed"


def check_completed(metrics):
    if not completed(metrics):
        pytest.fail(
            f"ten-minute replay failed: {metrics['checks']['deployment']}; "
            f"logs in {deploy.REPORTS.name}/",
            pytrace=False,
        )


def test_46_460_ten_minute_replay_processes_every_track_update(
    performance_run, nightly_metric
):
    record = recorder(nightly_metric, "Processing capacity")
    metrics = performance_run
    supplied = metrics.get("input_updates")
    processed = metrics.get("processed_updates")
    dropped = supplied - processed if completed(metrics) else None
    duration = metrics.get("load_duration_s")
    record("Track updates supplied", supplied, unit="")
    record("Track updates processed", processed, unit="")
    record(
        "Track updates dropped",
        dropped,
        unit="",
        target="0 dropped",
        met=dropped == 0,
        what="Track updates supplied by the ten-minute replay minus those the "
        "pipeline processed. NFR-004 needs zero.",
    )
    record(
        "Max input schedule lag",
        metrics.get("max_input_schedule_lag_s"),
        unit="s",
        **SCHEDULE_LAG,
    )
    record(
        "Replay duration",
        duration,
        unit="s",
        target=f">= {RUN_S} s",
        met=duration is not None and duration >= RUN_S,
        what=f"Wall-clock time of the replay. It must run the full {RUN_S} s at "
        "speed 1, otherwise the load was not sustained.",
    )
    check_completed(metrics)


def test_46_461_ten_minute_replay_notifies_and_clips_every_event(
    performance_run, nightly_metric
):
    record = recorder(nightly_metric, "Processing capacity")
    metrics = performance_run
    shown = clips = None
    if completed(metrics):
        expected = set(metrics["measurements"])
        observed = metrics["ui_observed"]
        shown = len(expected & set(observed.get("notifications", {})))
        clips = len(expected & set(observed.get("clip_available", {})))
    for name, value in (("Notifications shown", shown), ("Clips playable", clips)):
        record(
            name,
            value,
            unit=f"of {EXPECTED_EVENTS}",
            target=str(EXPECTED_EVENTS),
            met=value == EXPECTED_EVENTS,
        )
    check_completed(metrics)


def nearest_rank(latencies, share):
    """A missing event sorts last as infinite; a figure that lands on it is None."""
    value = sorted(latencies)[math.ceil(share * len(latencies)) - 1]
    return None if math.isinf(value) else round(value, 3)


def record_latency(record, label, latencies, limit_s, requirement):
    """Latency figures over every expected event; a missing one is math.inf."""
    figures = {"p50": None, "p95": None, "max": None}
    measured = None
    if latencies is not None:
        measured = sum(not math.isinf(latency) for latency in latencies)
        if latencies:
            figures = {
                "p50": nearest_rank(latencies, 0.5),
                "p95": nearest_rank(latencies, 0.95),
                "max": nearest_rank(latencies, 1),
            }
    subject = label.lower()
    texts = {
        "p50": P50,
        "p95": P95,
        "max": {
            "what": f"The slowest of the {EXPECTED_EVENTS} events. {requirement} "
            f"requires every {subject} within {limit_s} s, so this value decides "
            "Met or Missed."
        },
    }
    for name, value in figures.items():
        record(
            f"{label} latency {name}",
            value,
            unit="s",
            target=f"<= {limit_s} s",
            met=value is not None and value <= limit_s if name == "max" else None,
            requirement=requirement,
            **texts[name],
        )
    record(
        f"{label}s measured",
        measured,
        unit=f"of {EXPECTED_EVENTS}",
        target=str(EXPECTED_EVENTS),
        met=measured == EXPECTED_EVENTS,
        requirement=requirement,
        what=f"How many of the {EXPECTED_EVENTS} expected events produced a "
        f"{subject} at all. A missing event counts as infinitely slow, so p95 and "
        "max go empty.",
    )


@pytest.mark.issue(662)
def test_47_1_ten_minute_replay_notification_latency(performance_run, nightly_metric):
    metrics = performance_run
    latencies = None
    if completed(metrics):
        notifications = metrics["ui_observed"].get("notifications", {})
        # The merge replay's formula (tests/ci/deploy.py): from the track update that
        # first satisfies the wrong-way definition to the notification in the UI.
        latencies = [
            (notifications[event_id] - item["input_ms"]) / 1000
            if event_id in notifications and "input_ms" in item
            else math.inf
            for event_id, item in metrics["measurements"].items()
        ]
    record = recorder(nightly_metric, "Notification latency")
    record_latency(record, "Notification", latencies, 1, "NFR-001")
    check_completed(metrics)


@pytest.mark.issue(663)
def test_47_2_ten_minute_replay_clip_latency(performance_run, nightly_metric):
    metrics = performance_run
    latencies = None
    if completed(metrics):
        clips = metrics["ui_observed"].get("clip_available", {})
        # The merge replay's formula (tests/ci/deploy.py): from the later of all
        # required video and the event's track to the clip playable in the UI.
        latencies = [
            (clips[event_id] - max(item["video_complete_ms"], item["input_ms"])) / 1000
            if event_id in clips and "input_ms" in item and "video_complete_ms" in item
            else math.inf
            for event_id, item in metrics["measurements"].items()
        ]
    record_latency(
        recorder(nightly_metric, "Clip latency"), "Clip", latencies, 2, "NFR-002"
    )
    check_completed(metrics)
