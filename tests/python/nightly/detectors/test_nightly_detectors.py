"""W-T 49-QA-10–11: every detector staging runs, in one replay (#1194, NFR-004).

The replay (tests/ci/deploy.py) runs with REPLAY_ALL_DETECTORS=1: next to
records, watch and the loader it starts the frame rules, which run Man down
too (#1265), and the statistical run, and writes the frames of a synthetic site (#1196) at speed 1.
The window holds the site's injected Forbidden zone and Man down. The
statistical run scores the hallway tracks against a baseline built here from
the site's normal day, in a temporary folder. The tests record values for the
nightly report; they never gate.
"""

import json
import math
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from tests.ci import deploy

from company1.ingestion.frame_buffer import TIME_FORMAT

pytestmark = [pytest.mark.issue(1194), pytest.mark.nightly]

NIGHTLY_DATA = deploy.ROOT / "tests/data/simulations_data/nightly"
HALLWAY_GENERATOR = NIGHTLY_DATA / "ten-minute-hallway/generate.py"
# Man down's size 3 lies at box ratio p2 / 3, about 0.7, under the default
# lying threshold 0.8; size 4 puts the walker in the forbidden rows.
INJECT = "forbidden_zone:4,man_down:3"
MARGIN = timedelta(seconds=20)
# {event_type}.{detector} of each process's events, in micro_event
DETECTORS = {
    "Wrong way (watch)": "wrong_direction.rule",
    "Forbidden zone (frame rules)": "forbidden_zone.rule",
    "Man down": "man_down.rule",
    "Wrong way (statistical run)": "wrong_direction.statistical",
}


def replay_window(site):
    """Keep the frame files from just before the first injected anomaly to just
    after the last; return the replay's length in seconds."""
    labels = json.loads((site / "labels.json").read_text())
    start = min(deploy.stamp(label["start"]) for label in labels) - MARGIN
    end = max(deploy.stamp(label["end"]) for label in labels) + MARGIN
    kept = []
    for path in sorted((site / "frames/1").iterdir()):
        begins = datetime.strptime(path.name, TIME_FORMAT).replace(tzinfo=timezone.utc)
        if begins + timedelta(seconds=10) <= start or begins >= end:
            path.unlink()
        else:
            kept.append(begins)
    return math.ceil((end - kept[0]).total_seconds())


@pytest.fixture(scope="module")
def detectors_run(tmp_path_factory):
    work = tmp_path_factory.mktemp("all-detectors")
    normal = deploy.generate_site(work / "normal", "--seed", "2", "--days", "1")
    baselines = deploy.build_baseline(normal, work)
    site = deploy.generate_site(work / "site", "--days", "0.05", "--inject", INJECT)
    run_s = replay_window(site)
    hallway = work / "hallway"
    subprocess.run(
        [sys.executable, str(HALLWAY_GENERATOR), "--out", str(hallway)]
        + ["--run-s", str(run_s)],
        cwd=deploy.ROOT,
        check=True,
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("REPLAY_ALL_DETECTORS", "1")
        patch.setenv("REPLAY_SITE", str(site))
        patch.setenv("REPLAY_BASELINE", str(baselines))
        patch.setenv("REPLAY_RUN_S", str(run_s))
        patch.setenv("REPLAY_SPEED", "1")
        patch.setenv("REPLAY_SOURCE", str(hallway / "stream.jsonl"))
        patch.setenv("REPLAY_EXPECTED", str(hallway / "expected-events.json"))
        try:
            metrics = deploy.run()
        except Exception as error:
            metrics = {"checks": {"deployment": f"{type(error).__name__}: {error}"}}
    deploy.REPORTS.mkdir(exist_ok=True)
    (deploy.REPORTS / "deploy-metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    return metrics


def record(nightly_metric, name, value, **options):
    nightly_metric(
        name,
        value,
        unit="",
        requirement="NFR-004",
        goal="Performance",
        group="All detectors",
        **options,
    )


def completed(metrics):
    return metrics["checks"].get("deployment") == "passed"


def check_completed(metrics):
    if not completed(metrics):
        pytest.fail(
            f"all-detectors replay failed: {metrics['checks']['deployment']}; "
            f"logs in {deploy.REPORTS.name}/",
            pytrace=False,
        )


def test_49_qa_10_every_detectors_events_reach_the_event_store(
    detectors_run, nightly_metric
):
    counts = detectors_run.get("events_by_detector", {})
    for name, key in DETECTORS.items():
        value = counts.get(key, 0) if completed(detectors_run) else None
        record(
            nightly_metric,
            f"{name} events stored",
            value,
            target=">= 1",
            met=value is not None and value >= 1,
            what="Events of this detector that the loader stored in the event "
            "store during the all-detectors replay.",
        )
    others = sum(
        count for key, count in counts.items() if key not in DETECTORS.values()
    )
    record(
        nightly_metric,
        "Other detectors' events stored",
        others if completed(detectors_run) else None,
        target=None,
        met=None,
        what="Events of the team frame adapters and the other statistical "
        "detectors, which have no injected anomaly in this replay.",
        why="A sudden change shows that a detector began or stopped firing on "
        "the same seeded input.",
    )
    check_completed(detectors_run)


def test_49_qa_11_every_detector_process_ran_to_the_end_and_was_stopped(
    detectors_run, nightly_metric
):
    processes = detectors_run.get("detector_processes", {})
    stopped = (
        sum(code is not None for code in processes.values())
        if completed(detectors_run)
        else None
    )
    record(
        nightly_metric,
        "Detector processes stopped",
        stopped,
        target="2",
        met=stopped == 2,
        what="The frame rules, which run Man down too (#1265), and the "
        "statistical run each ran for the whole replay (one that exits fails it) "
        "and was stopped at its end.",
    )
    check_completed(detectors_run)
