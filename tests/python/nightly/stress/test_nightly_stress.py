"""W-T 49-QA-21–25: how far each load dimension scales (#1195, NFR-004).

Each test ramps one dimension (tests/ci/stress.py) through the all-detectors
replay (tests/ci/deploy.py, REPLAY_ALL_DETECTORS=1), with the other dimensions
at the base level. A ramp checks its base level in a BASE_STEP_S step, then
tests at most 3 levels one unit apart, STEP_S seconds each, next to the limit
of earlier nights (#1304): the nightly report's history as the status page last
published it. Without it, the ramp goes up through the fixed levels, and the
report says why. Track updates come from the ten-minute hallway generator and
frames from the synthetic site generator; the statistical run scores camera 1
against a baseline built here from the site's normal day. The UI users poll the
event feed every 500 ms, as the UI does, and their first sighting of an event
is its notification time: the API delivers it, the browser's drawing is not
included. A ramp stops at its first broken step going up, or its first held
step going down; the next test's ramp still runs. The tests record only each
ramp's limit, with met=None, for the nightly report (#1302): the highest level
held, the lowest level that broke and its checks, and a level the time budget
left out. Each step's measurements and logs stay under reports/stress/.
NFR-004 has no capacity target.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

import pytest
from tests.ci import deploy, stress

pytestmark = [pytest.mark.issue(1195), pytest.mark.nightly]

HALLWAY_GENERATOR = (
    deploy.ROOT / "tests/data/simulations_data/nightly/ten-minute-hallway/generate.py"
)
WHY = {
    "speed": "Speed shortens every duration and raises every rate together, as "
    "a backlog being caught up would. Man down's lying time shrinks too, so "
    "fewer frame events fire above speed 1; the break rule does not count them.",
    "cameras": "Each camera adds its own track updates, frames and video; the "
    "statistical run scores only camera 1, which has the baseline.",
    "tracks_per_s": "More tracks load records, watch, the loader and the event "
    "store, where the API's single database connection is a likely bottleneck.",
    "frame_rate": "More frames per second load the frame rules and Man down, "
    "which read every frame of every camera.",
    "ui_users": "Each UI user polls the event feed every 500 ms, as the UI does, "
    "so more users load the API and its database connection.",
}


@pytest.fixture(scope="module")
def baseline(tmp_path_factory):
    """The Wrong way and Long dwell baselines of the site's normal day, as the
    detectors suite builds them."""
    work = tmp_path_factory.mktemp("stress-baseline")
    normal = deploy.generate_site(work / "normal", "--seed", "2", "--days", "1")
    return deploy.build_baseline(normal, work)


@pytest.fixture(scope="module")
def history():
    """Earlier nights' results, and why there are none, read once for every ramp."""
    nights, missing = stress.published_history(os.environ)
    if missing:
        print(f"Stress ramps use the fixed levels: {missing}")
    return nights, missing


@pytest.fixture(scope="module")
def seconds_left():
    """The job's time left (GitLab's CI_JOB_STARTED_AT), or the suite's locally."""
    started = os.environ.get("CI_JOB_STARTED_AT")
    return stress.deadline(
        datetime.fromisoformat(started).timestamp() if started else time.time()
    )


def keep(dimension, level, metrics):
    """The step's logs and measurements, before the next step overwrites them."""
    out = deploy.REPORTS / "stress" / f"{dimension}-{level:g}"
    out.mkdir(parents=True, exist_ok=True)
    for path in deploy.REPORTS.glob("deploy-*.log"):
        shutil.copy(path, out)
    for name in ("replay-measurements.json", "replay-inputs.jsonl"):
        if (deploy.REPORTS / name).exists():
            shutil.copy(deploy.REPORTS / name, out)
    (out / "deploy-metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")


def stepper(dimension, baseline, work):
    def run_step(level, run_s):
        step = stress.inputs(stress.load(dimension, level), run_s)
        folder = work / f"{dimension}-{level:g}"
        hallway = folder / "hallway"
        subprocess.run(
            [sys.executable, str(HALLWAY_GENERATOR), "--out", str(hallway)]
            + step["hallway"],
            cwd=deploy.ROOT,
            check=True,
        )
        site = deploy.generate_site(folder / "site", *step["site"])
        stress.fresh_database(os.environ["DATABASE_URL"])
        with pytest.MonkeyPatch.context() as patch:
            for name, value in step["env"].items():
                patch.setenv(name, value)
            patch.setenv("REPLAY_SITE", str(site))
            patch.setenv("REPLAY_BASELINE", str(baseline))
            patch.setenv("REPLAY_SOURCE", str(hallway / "stream.jsonl"))
            patch.setenv("REPLAY_EXPECTED", str(hallway / "expected-events.json"))
            try:
                metrics = deploy.run()
            except Exception as error:
                metrics = {"checks": {"deployment": f"{type(error).__name__}: {error}"}}
        keep(dimension, level, metrics)
        return metrics

    return run_step


def stress_ramp(dimension, baseline, history, seconds_left, work, nightly_metric):
    label, unit, _ = stress.DIMENSIONS[dimension]
    nights, missing = history
    planned = stress.plan(dimension, nights, *([missing] if missing else []))
    print(f"{label}: {planned['why']}")

    def record(name, value, unit, what):
        nightly_metric(
            name,
            value,
            unit=unit,
            target=None,
            met=None,
            requirement="NFR-004",
            goal="Performance",
            group=f"Stress · {label}",
            what=f"{what} {planned['why']}",
            why=WHY[dimension],
        )

    results = stress.ramp(planned, stepper(dimension, baseline, work), seconds_left)
    outcome = stress.summary(results)
    record(
        f"{label}: highest level held",
        outcome["held"],
        unit,
        f"The highest {label.lower()} at which a step ({stress.STEP_S} s, "
        f"{stress.BASE_STEP_S} s at the base level) dropped no "
        "update, notified within 1 s, made clips within 2 s and kept its schedule "
        "within 1 s. Empty when the base level broke.",
    )
    if outcome["broke_at"] is not None:
        record(
            f"{label}: first level broken",
            outcome["broke_at"],
            unit,
            f"Broken by: {', '.join(outcome['broke_by'])}. The lowest level that "
            "broke. Its logs are in reports/stress/.",
        )
    if outcome["not_run"]:
        record(
            f"{label}: first level not run (time budget)",
            outcome["not_run"][0],
            unit,
            "The job's 60 min ran short, so this level and those above it were "
            "not started.",
        )
    ran = [result for result in results if not result.get("not_run")]
    if not ran:
        pytest.fail(f"{label} ramp not run: time budget", pytrace=False)
    if not stress.completed(ran[0]["metrics"]):
        pytest.fail(
            f"{label} ramp failed at its base level: "
            f"{ran[0]['metrics']['checks']['deployment']}; logs in reports/stress/",
            pytrace=False,
        )


def test_49_qa_21_stress_replay_speed(
    baseline, history, seconds_left, tmp_path, nightly_metric
):
    stress_ramp("speed", baseline, history, seconds_left, tmp_path, nightly_metric)


def test_49_qa_22_stress_cameras(
    baseline, history, seconds_left, tmp_path, nightly_metric
):
    stress_ramp("cameras", baseline, history, seconds_left, tmp_path, nightly_metric)


def test_49_qa_23_stress_tracks_per_second(
    baseline, history, seconds_left, tmp_path, nightly_metric
):
    stress_ramp(
        "tracks_per_s", baseline, history, seconds_left, tmp_path, nightly_metric
    )


def test_49_qa_24_stress_frames_per_second(
    baseline, history, seconds_left, tmp_path, nightly_metric
):
    stress_ramp("frame_rate", baseline, history, seconds_left, tmp_path, nightly_metric)


def test_49_qa_25_stress_ui_users(
    baseline, history, seconds_left, tmp_path, nightly_metric
):
    stress_ramp("ui_users", baseline, history, seconds_left, tmp_path, nightly_metric)
