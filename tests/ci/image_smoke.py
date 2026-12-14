"""#185: smoke check of the built image, run inside it by the image-smoke CI job.

    python -m tests.ci.image_smoke

Migrates the database in DATABASE_URL, starts the downstream processes against
new data directories and checks that they keep running, that the API serves
the UI, a clip and its own routes, and that every process stops on SIGTERM.
The directories are empty except for camera 1 of the #200 right-to-left demo:
its settings, a direction baseline from the image's own command and its
records. The statistical run's one event must reach GET /events with its
anomaly unchanged (#201). Capture and the video buffer need the camera, so they are only imported. Uses
the standard library and the image's packages only: the image has no pytest.
"""

import importlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from string import Template

from tests.ci.deploy import database_ready, http_ok, wait_for

APP = Path("/app")
API = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "tests/data/simulations_data/ct3/right-to-left-demo"
DEMO_EXPECTED = ROOT / "tests/data/expected_results/ct3/right-to-left-demo.json"
# ${NAME} is a data directory, as $(NAME) in the pod's arguments
# (deployment/k8s/base/app-statefulset.yaml).
PROCESSES = {
    "records": ["company1.ingestion.records"],
    "watch": ["company1.derivation.watch"],
    "statistical": [
        "company1.derivation.statistical",
        "run",
        "--records",
        "${RECORDS_DIR}",
        "--out",
        "${DERIVED_DIR}",
    ],
    "loader": ["company1.store.load"],
    "clips": ["company1.video.clips"],
    "api": ["company1.api.app"],
}
CAMERA_ONLY = ("company1.ingestion.capture", "company1.video.buffer")
DIRS = {
    "RAW_DIR": "raw",
    "RECORDS_DIR": "records",
    "DERIVED_DIR": "derived",
    "VIDEO_BUFFER_DIR": "video",
    "CLIPS_DIR": "clips",
    "RULES_DIR": "rules",
    "DETECTOR_CONFIG_DIR": "statistics",
    "BASELINE_DIR": "baselines",
}
RUNNING_S = 10  # every process must still run this long after starting
STOP_S = 10  # and stop within this long of SIGTERM


def passed(message):
    print(f"passed: {message}", flush=True)


def get(path):
    with urllib.request.urlopen(API + path, timeout=5) as response:
        return response.read()


def statistical_setup(env, demo):
    """Camera 1 in the order of the first staging setup: the settings, then a
    baseline built outside RECORDS_DIR, then the records. Returns the settings."""
    settings = Path(env["DETECTOR_CONFIG_DIR"]) / "1.json"
    shutil.copyfile(DEMO / "settings/1.json", settings)
    baseline = Path(env["BASELINE_DIR"]) / "1/direction.json"
    baseline.parent.mkdir()
    subprocess.run(
        [
            sys.executable,
            "-m",
            "company1.derivation.statistical",
            "baseline",
            "--records",
            str(DEMO / "records"),
            "--camera",
            "1",
            "--from",
            demo["from"],
            "--to",
            demo["to"],
            "--dataset",
            demo["dataset_id"],
            "--out",
            str(baseline),
        ],
        cwd=APP,
        env=env,
        check=True,
    )
    shutil.copytree(DEMO / "records", env["RECORDS_DIR"], dirs_exist_ok=True)
    passed("camera 1's demo settings, direction baseline and records are in place")
    return json.loads(settings.read_text())


def statistical_events():
    return json.loads(get("/events?camera_id=1&detector=statistical"))["events"]


def check(data, processes):
    env = {
        **os.environ,
        "API_HOST": "127.0.0.1",
        "API_PORT": "8000",
        "PYTHONUNBUFFERED": "1",  # complete logs if a process fails
    }
    for name, folder in DIRS.items():
        (data / folder).mkdir()
        env[name] = str(data / folder)

    wait_for(lambda: database_ready(env["DATABASE_URL"]), 30, "no PostgreSQL")
    alembic = Path(sys.executable).parent / "alembic"
    subprocess.run([str(alembic), "upgrade", "head"], cwd=APP, env=env, check=True)
    passed("migrations applied to an empty database")
    for program in ("ffmpeg", "ffprobe"):
        subprocess.run([program, "-version"], check=True, stdout=subprocess.DEVNULL)
    passed("ffmpeg and ffprobe run")
    for module in CAMERA_ONLY:
        importlib.import_module(module)
    passed(f"camera processes import: {', '.join(CAMERA_ONLY)}")
    demo = json.loads(DEMO_EXPECTED.read_text())
    settings = statistical_setup(env, demo)

    started = time.monotonic()
    for name, args in PROCESSES.items():
        processes[name] = subprocess.Popen(
            [sys.executable, "-m", *(Template(arg).substitute(env) for arg in args)],
            cwd=APP,
            env=env,
            stdout=(data / f"{name}.log").open("w"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    wait_for(lambda: http_ok(f"{API}/health"), 30, "/health did not answer 200")
    passed("/health answers 200")
    time.sleep(max(0, started + RUNNING_S - time.monotonic()))
    exited = [name for name, process in processes.items() if process.poll() is not None]
    if exited:
        raise AssertionError(f"exited within {RUNNING_S} s: {', '.join(exited)}")
    passed(f"{', '.join(processes)} still run after {RUNNING_S} s")

    if '<div id="root">' not in get("/").decode():
        raise AssertionError("/ does not serve the UI")
    ui = Path(env["UI_DIR"])
    scripts = sorted(ui.rglob("*.js"))
    for script in scripts:
        served = get(f"/{script.relative_to(ui)}")
        if served != script.read_bytes() or b"127.0.0.1:8000" in served:
            raise AssertionError(f"{script.name} is not served or calls a fixed API")
    passed(f"/ serves the UI and its {len(scripts)} scripts call the API on / only")
    clip = data / "clips/smoke.mp4"
    clip.write_bytes(b"fictional clip bytes")
    if get("/clips/smoke.mp4") != clip.read_bytes():
        raise AssertionError("/clips does not serve a clip")
    title = json.loads(get("/openapi.json"))["info"]["title"]
    if title != "TrackLens Query API":
        raise AssertionError("/openapi.json is not the API's")
    passed("/clips and the API's routes win over the UI")

    saved = json.loads(get("/cameras/1/statistics"))
    if not saved["saved"] or saved["statistics"] != settings:
        raise AssertionError("the API does not read the run's DETECTOR_CONFIG_DIR")
    passed("the API and the statistical run share DETECTOR_CONFIG_DIR")
    wait_for(statistical_events, 30, "no statistical event in GET /events")
    snapshot = (
        Path(env["DERIVED_DIR"]) / "micro_event/wrong_direction.statistical.jsonl"
    )
    published = [json.loads(line) for line in snapshot.read_text().splitlines()]
    if [e["object_track_id"] for e in published] != [demo["left_to_right"]["track_id"]]:
        raise AssertionError(f"the run published {published}, not the one demo event")
    served = [
        (e["event_id"], e["detector"], e["anomaly"]) for e in statistical_events()
    ]
    expected = [(published[0]["event_id"], "statistical", published[0]["anomaly"])]
    if served != expected:
        raise AssertionError(f"GET /events serves {served}, expected {expected}")
    passed("the statistical event reaches GET /events with its anomaly unchanged")

    for process in processes.values():
        os.killpg(process.pid, signal.SIGTERM)
    deadline = time.monotonic() + STOP_S
    slow = []
    for name, process in processes.items():
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            slow.append(name)
    if slow:
        raise AssertionError(f"still running {STOP_S} s after SIGTERM: {slow}")
    passed(f"every process stopped within {STOP_S} s of SIGTERM")


def main():
    data = Path(tempfile.mkdtemp(prefix="image-smoke-"))
    processes = {}
    try:
        check(data, processes)
    except Exception as error:
        print(f"FAILED: {error}", flush=True)
        for name in processes:
            print(f"--- {name} log ---\n{(data / f'{name}.log').read_text()}")
        sys.exit(1)
    finally:
        for process in processes.values():
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()


if __name__ == "__main__":
    main()
