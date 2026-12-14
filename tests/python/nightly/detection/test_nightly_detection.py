"""W-T 49-QA-28–29: how well the rule and frame detectors find what they
should (#1197).

Each detector runs offline over temporary folders (tests/python/nightly/
detection/runner.py) on labelled data, and its events are matched with the
expected ones (scoring.py). Per detector, the tests record hits, false
alarms, misses, precision and recall, for trend only: they never gate.

- 49-QA-28: the labelled scenarios listed in
  tests/data/expected_results/nightly/detection-scenarios.json.
- 49-QA-29: the seeded synthetic site (#1196), seed 1: a normal day, then a
  day with every anomaly type once an hour at size 2.0, as one stream. The
  rules are saved at the site's true thresholds, so on normal data about 2 %
  of people are above them. Every event of the normal day is a false alarm.

Statistical detectors on completed tracks are measured by QAT-Nightly-07.
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta

import pytest
from tests.python.nightly.detection import runner, scenarios, scoring

from company1.config import load_cameras
from company1.rules.config import MAN_DOWN_SETTINGS, load_defaults

pytestmark = [pytest.mark.issue(1197), pytest.mark.nightly]

ROOT = runner.ROOT
GENERATOR = ROOT / "tests/data/simulations_data/nightly/synthetic-site/generate.py"
SIZE = 2.0
INJECT = ",".join(
    f"{kind}:{SIZE}"
    for kind in (
        "wrong_way",
        "long_dwell",
        "high_speed",
        "forbidden_zone",
        "man_down",
        "gathering",
        "overcrowding",
    )
)
# The detector that should find each injected type. A wrong-way walker at
# size 2.0 still walks the walkway's way, about 23 degrees off, so the cell
# based Wrong way rule cannot see it; the statistical direction detector is
# measured by QAT-Nightly-07.
LABELS = {
    "long_dwell": ("long_dwell", "rule"),
    "high_speed": ("high_speed", "rule"),
    "forbidden_zone": ("forbidden_zone", "rule"),
    "man_down": ("man_down", "rule"),
    "gathering": ("gathering", "statistical"),
    "overcrowding": ("overcrowding", "statistical"),
}
SITE_DETECTORS = [f"{kind} ({detector})" for kind, detector in LABELS.values()]
REQUIREMENT = "None: detection quality (#1197)"
WHY = (
    "No requirement sets a detection rate yet (NFR-006 is not on GitLab). "
    "A change after a commit shows that it made a detector raise more false "
    "alarms or miss more."
)
WHAT = {
    "hits": "Expected events the detector published.",
    "false_alarms": "Events the detector published that nothing expected.",
    "misses": "Expected events the detector did not publish.",
    "precision": "Hits divided by all published events; empty without events.",
    "recall": "Hits divided by all expected events; empty without expected events.",
}
UNITS = {
    "hits": "events",
    "false_alarms": "events",
    "misses": "events",
    "precision": "",
    "recall": "",
}


def record(nightly_metric, source, counts, detectors, what):
    """Every count of every detector, as one row group per detector."""
    for detector in detectors:
        values = counts[detector]
        for key, unit in UNITS.items():
            value = values[key]
            nightly_metric(
                f"{detector}, {source}: {key.replace('_', ' ')}",
                round(value, 4) if isinstance(value, float) else value,
                unit=unit,
                target=None,
                met=None,
                requirement=REQUIREMENT,
                goal="Detection quality",
                group=f"Detection quality · {detector}",
                what=f"{WHAT[key]} {what}",
                why=WHY,
            )


def test_49_qa_28_labelled_scenarios(nightly_metric, tmp_path):
    counts, detectors = [], []
    for number, entry in enumerate(scenarios.entries()):
        for _, found, expected in scenarios.run(entry, tmp_path / str(number)):
            counts.append(scoring.count(expected, found, entry["detectors"]))
        detectors += [d for d in entry["detectors"] if d not in detectors]
    record(
        nightly_metric,
        "Scenarios",
        scoring.total(*counts),
        detectors,
        "Summed over the labelled scenarios of the team's tests.",
    )


def generate(out, *options, seed=1, days=2):
    subprocess.run(
        [sys.executable, str(GENERATOR), "--out", str(out), "--seed", str(seed)]
        + ["--days", str(days), *options],
        cwd=ROOT,
        check=True,
    )
    return out


def first_day_end(frames, days=1):
    """The midnight days days after the first frame file's date, as a file
    name prefix and as event time text."""
    first = min(path.name for path in frames.iterdir())
    day = datetime.strptime(first[:8], "%Y%m%d") + timedelta(days=days)
    return day.strftime("%Y%m%d"), day.strftime("%Y-%m-%dT%H:%M:%S")


def site_frames(work):
    """One frame buffer of a normal day followed by an anomaly day. Both
    days come from 2-day runs of the same seed, so the normal people continue
    through midnight (injection has its own random stream). Returns the
    anomaly run's folder, the buffer and the second day's start."""
    buffer = work / "frames/1"
    buffer.mkdir(parents=True)
    normal = generate(work / "normal", "--inject", "none")
    cut, day_two = first_day_end(normal / "frames/1")
    for path in (normal / "frames/1").iterdir():
        if path.name < cut:
            os.replace(path, buffer / path.name)
    shutil.rmtree(normal)
    site = generate(work / "site", "--inject", INJECT)
    for path in (site / "frames/1").iterdir():
        if path.name >= cut:
            os.replace(path, buffer / path.name)
    shutil.rmtree(site / "frames")
    return site, work / "frames", day_two


def site_rules(site):
    """The site's rules at its true thresholds (distributions.json): Long
    dwell at p98 duration, in whole seconds as the rule stores it; High speed
    for people at p98 speed; the forbidden rows; Man down and Gathering at
    their defaults, enabled. Overcrowding needs no saved rule."""
    truth = json.loads((site / "distributions.json").read_text())
    thresholds, zone = truth["thresholds"], truth["forbidden_zone"]
    man_down = load_defaults("man_down")
    speed = load_defaults("high_speed")["settings"]
    per_class = {
        name: speed[name]["default"]
        for name in ("rule_enabled", "t_speed", "statistical_enabled", "percentile")
    }
    gathering = load_defaults("gathering")["settings"]
    return [
        (
            1,
            "forbidden_zone",
            {
                "grid_resolution": zone["grid_resolution"],
                "forbidden_cells": zone["cells"],
            },
        ),
        (1, "long_dwell", {"max_seconds": round(thresholds["duration_s"])}),
        (
            1,
            "high_speed",
            {
                # Vehicles: off; the limit is required but never used.
                "Vehicle": per_class | {"speed_limit": 1.0},
                "Human": per_class
                | {
                    "rule_enabled": True,
                    "speed_limit": thresholds["speed_heights_per_s"],
                },
                "n_min": speed["n_min"]["default"],
                "timezone": "UTC",
            },
        ),
        (
            1,
            "man_down",
            {name: man_down[name]["default"] for name in MAN_DOWN_SETTINGS}
            | {"enabled": True},
        ),
        (
            1,
            "gathering",
            {name: e["default"] for name, e in gathering.items() if "default" in e}
            | {"enabled": True},
        ),
    ]


def frame_track_ids(site):
    """The frame track id of each completed track id: labels.json lists the
    object_track ids, the frames and their events use parts[0]'s id."""
    ids = {}
    for path in (site / "raw").glob("*/*/*.jsonl"):
        for line in path.read_text().splitlines():
            track = json.loads(line)["params"]["data"]
            ids[track["id"]] = track["parts"][0]["object_track_id"]
    return ids


def expected_from(labels, day_two, frame_ids):
    """The second day's labels as expected events: one per track, by its
    frame track id, or one per group with its time window for Gathering and
    Overcrowding."""
    expected = []
    for label in labels:
        if label["type"] not in LABELS or label["start"] < day_two:
            continue
        kind, detector = LABELS[label["type"]]
        if kind in scoring.GROUP_TYPES:
            event = scenarios.expected_event(
                label["camera_id"], None, kind, detector, label["start"]
            )
            expected.append(event | {"end": label["end"]})
        else:
            expected += [
                scenarios.expected_event(
                    label["camera_id"], frame_ids[track], kind, detector
                )
                for track in label["track_ids"]
            ]
    return expected


def test_49_qa_29_synthetic_site(nightly_metric, tmp_path):
    site, frames, day_two = site_frames(tmp_path)
    cameras = load_cameras(str(site / "camera-1.json"))
    found = scenarios.scored(
        {"detectors": SITE_DETECTORS},
        runner.run_frames(tmp_path, cameras, frames, site_rules(site)),
    )
    labels = json.loads((site / "labels.json").read_text())
    normal = [e for e in found if e["event_time"] < day_two]
    anomalies = [e for e in found if e["event_time"] >= day_two]
    record(
        nightly_metric,
        "Synthetic site, normal day",
        scoring.count([], normal, SITE_DETECTORS),
        SITE_DETECTORS,
        "Seed 1, rules at the true 98th percentiles: every event is a false alarm.",
    )
    record(
        nightly_metric,
        "Synthetic site, anomaly day",
        scoring.count(
            expected_from(labels, day_two, frame_track_ids(site)),
            anomalies,
            SITE_DETECTORS,
        ),
        SITE_DETECTORS,
        f"Seed 1, every anomaly type once an hour at {SIZE} times its true threshold.",
    )
