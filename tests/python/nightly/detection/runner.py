"""Run detectors offline in temporary folders for the detection suite (#1197).

Frames go through the real frame rules runtime, FrameRulesRuntime.step(),
which runs Forbidden zone, Long dwell and every frame adapter (Man down, High
speed, Tailgating, Bag handover, Vehicle exit/entry, Overcrowding, Gathering,
...). Completed tracks go through the records follower and the Wrong way
watcher, derivation.watch.step(). No database, no staging and no live
baseline: DEFAULTS_DIR, RULES_DIR, BASELINE_DIR and DETECTOR_CONFIG_DIR are
temporary folders under work.

The statistical checks (#1198) also build and run the statistical detectors on
completed tracks, python -m company1.statistics.run, over records folders, and
start frame adapters from a given state.

Logging is switched off while the detectors run: Gathering logs every frame
while its baseline is too small, which makes a camera-day 50 times slower.
"""

import json
import logging
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest

from company1.ingestion.frame_buffer import TIME_FORMAT

ROOT = Path(__file__).resolve().parents[4]


@contextmanager
def detector_folders(work, defaults=None):
    """Temporary settings folders; defaults maps a defaults file name to the
    content it gets in the copy of config/defaults."""
    work = Path(work)
    copy = work / "defaults"
    shutil.copytree(ROOT / "config/defaults", copy, dirs_exist_ok=True)
    for name, content in (defaults or {}).items():
        (copy / name).write_text(json.dumps(content))
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DEFAULTS_DIR", str(copy))
        for variable, folder in (
            ("RULES_DIR", "rules"),
            ("BASELINE_DIR", "baselines"),
            ("DETECTOR_CONFIG_DIR", "statistics"),
        ):
            (work / folder).mkdir(parents=True, exist_ok=True)
            patch.setenv(variable, str(work / folder))
        logging.disable(logging.CRITICAL)
        try:
            yield
        finally:
            logging.disable(logging.NOTSET)


def save_rules(rules):
    """Save (camera_id, type, values) through the configuration store."""
    from company1.rules.config import ConfigurationStore

    store = ConfigurationStore()
    for camera_id, kind, values in rules:
        store.save(camera_id, kind, values)
    return store


def published(out):
    """Every event in the output folder's event files."""
    return [
        json.loads(line)
        for path in sorted((Path(out) / "micro_event").glob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]


def frame_file_name(line):
    """A frame buffer file name for the frame time of a frame.v1 line."""
    stamp = json.loads(line)["params"]["data"]["timestamp"]
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return moment.strftime(TIME_FORMAT)


def write_frames(frames_dir, frames):
    """Write each camera's frame.v1 lines, in order, to one buffer file."""
    for camera_id, lines in frames.items():
        if not lines:
            continue
        folder = Path(frames_dir) / str(camera_id)
        folder.mkdir(parents=True, exist_ok=True)
        text = "".join(line.rstrip("\n") + "\n" for line in lines)
        (folder / frame_file_name(lines[0])).write_text(text)


def run_frames(work, cameras, frames_dir, rules=(), defaults=None, adapters=None):
    """The events the frame rules runtime publishes for the frames under
    frames_dir. step() publishes an adapter's pending events at the start of
    the next step, so it runs twice. adapters names the frame adapters that
    run, all by default: each one reads every frame again."""
    from company1.derivation.frame_rules import FrameRulesRuntime

    work = Path(work)
    with detector_folders(work, defaults):
        store = save_rules(rules)
        runtime = FrameRulesRuntime(frames_dir, work / "derived", cameras, store)
        for name in set(runtime.adapters) - set(adapters or runtime.adapters):
            del runtime.adapters[name]
        runtime.step()
        runtime.step()
    return published(work / "derived")


def run_tracks(work, camera, messages, rules=()):
    """The events the Wrong way watcher publishes for object_track messages,
    stored as capture stores them and followed into records."""
    from company1.derivation.watch import step
    from company1.ingestion.raw_store import append
    from company1.ingestion.records import follow

    work = Path(work)
    raw, records, out = (work / name for name in ("raw", "records", "derived"))
    with detector_folders(work):
        store = save_rules(rules)
        for message in messages:
            arrival = message["params"]["timestamp"]
            moment = datetime.fromisoformat(arrival.replace("Z", "+00:00"))
            append(raw, camera.host, json.dumps(message), moment)
        follow(raw, records, [camera], once=True)
        step(records, out, camera.camera_id, store, log=lambda _: None)
    return published(out)


def adapter_path(work, name):
    """The frame adapter's state file, the one a restart restores from."""
    return Path(work) / "derived" / "frame_detectors" / f"{name}.json"


def adapter_state(work, name):
    return json.loads(adapter_path(work, name).read_text())["state"]


def start_state(work, name, state):
    """Make the frame adapter start from state at the next run_frames, as
    after a restart, with no cursor and nothing pending."""
    path = adapter_path(work, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"state": state, "cameras": [], "pending": []}))


# The statistical baselines on completed tracks, and the file each is saved
# to under BASELINE_DIR/<camera_id>/ (None: the command chooses).
TRACK_BASELINES = (
    ("wrong_direction", "direction.json"),
    ("long_dwell", "track_duration_s.hourly.json"),
    ("high_speed", None),
)


def statistics(work, camera_config, *arguments):
    """python -m company1.statistics.run with the settings folders under work."""
    with detector_folders(work):
        result = subprocess.run(
            [sys.executable, "-m", "company1.statistics.run", *arguments],
            cwd=ROOT,
            env={**os.environ, "CAMERA_CONFIG": str(camera_config)},
            capture_output=True,
            text=True,
        )
    assert result.returncode == 0, result.stderr[-2000:]


def build_statistics(work, camera_config, records, start, end, camera_id=1):
    """The camera's statistical baselines from the records of the hours
    [start, end), as tests/ci/deploy.py builds them, with the saved settings."""
    folder = Path(work) / "baselines" / str(camera_id)
    folder.mkdir(parents=True, exist_ok=True)
    for event_type, name in TRACK_BASELINES:
        out = []
        if name is not None:
            out = ["--dataset", "nightly-statistical", "--out", str(folder / name)]
        statistics(
            work,
            camera_config,
            *("baseline", "--records", str(records), "--camera", str(camera_id)),
            *("--from", start, "--to", end, "--event-type", event_type),
            *out,
        )


def run_statistics(work, camera_config, records, out):
    """The events the statistical run publishes into out for the records."""
    statistics(
        work,
        camera_config,
        *("run", "--records", str(records), "--out", str(out), "--once"),
    )
    return published(out)
