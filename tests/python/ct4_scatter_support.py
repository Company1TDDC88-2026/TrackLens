"""Sudden scatter fictional fixtures and proposed internal test boundaries.

The public HTTP routes, records and event file are existing application entry
points. Internal names in require() are a test adapter proposal while CT4
implements the detector. A missing boundary can xfail; an implemented boundary
that returns the wrong answer must fail normally.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from company1.ingestion.records import RecordWriter
from company1.rules.config import load_defaults

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "tests/data"
TYPE = "sudden_scatter"
MODULE = f"company1.statistics.{TYPE}"


def fixture(name, *, expected=False):
    folder = "expected_results" if expected else "samples_data"
    return json.loads((DATA / folder / "ct4/scatter" / f"{name}.json").read_text())


SETTINGS_SPEC = json.loads(
    (DATA / "mocks_data/ui/sudden-scatter-defaults.json").read_text()
)
SETTINGS = {name: spec["default"] for name, spec in SETTINGS_SPEC["settings"].items()}
SETTINGS_CASES = fixture("settings_cases")
CAMERA = SETTINGS_CASES["camera"]
OTHER_CAMERA = SETTINGS_CASES["other_camera"]


class MissingScatter(AssertionError):
    """An owned Sudden scatter feature boundary is not present on main."""


def require(name):
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingScatter(
            f"Proposed detector test boundary: {MODULE}.{name}"
        ) from error
    boundary = getattr(module, name, None)
    if not callable(boundary):
        raise MissingScatter(f"No callable detector test boundary: {MODULE}.{name}")
    return boundary


def production_defaults():
    try:
        return load_defaults(TYPE)
    except FileNotFoundError as error:
        if Path(error.filename).name != f"{TYPE}.json":
            raise
        raise MissingScatter(f"Missing config/defaults/{TYPE}.json (#1141)") from error


def files(directory):
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


TRACKS = fixture("tracks")
TRACK_RESULTS = fixture("tracks", expected=True)
IMAGE = TRACKS["image"]


def moment(seconds=0):
    return datetime.fromisoformat(TRACKS["origin"]) + timedelta(seconds=seconds)


def iso(seconds=0):
    return moment(seconds).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def track_id(number):
    return f"00000000-0000-4000-8000-{number:012d}"


def record(number, path, *, camera=CAMERA, klass="Human", offset=0):
    base = copy.deepcopy(TRACKS["base_record"])
    start, end = path[0][0] + offset, path[-1][0] + offset
    base.update(
        camera_id=camera,
        record_id=f"scatter-{camera}-{number}",
        published_at=iso(end + 20),
    )
    base["payload"].update(
        track_id=track_id(number),
        class_type=klass,
        classes=[{"type": klass, "score": base["payload"]["class_score"]}],
        start_time=iso(start),
        end_time=iso(end),
        duration_s=end - start,
        path=[{"t": iso(t + offset), "box": box(x, y)} for t, x, y in path],
    )
    return base


def box(x, y):
    half = TRACKS["box_half_size"]
    return {"left": x - half, "top": y - half, "right": x + half, "bottom": y + half}


def group(number=1, *, offset=0, camera=CAMERA, still=False):
    paths = TRACKS["still_paths" if still else "group_paths"]
    return [
        record(number + index, path, camera=camera, offset=offset)
        for index, path in enumerate(paths)
    ]


def append_records(directory, items):
    """Write fixtures through the real follower writer and its hourly layout."""
    writer = RecordWriter(directory, lambda: moment(10 * 86400))
    try:
        for item in items:
            writer.write_record(item)
    finally:
        writer.close()


SCORING = fixture("scoring")
EVENT_FILE = f"{TYPE}.statistical.jsonl"


def scoring_settings(**changes):
    return (
        SETTINGS
        | {
            "enabled": True,
            "sensitivity_level": "custom",
            "scatter_percentile": SCORING["threshold"],
            "n_min_scatter": SCORING["minimum_size"],
            "n_min_baseline": SCORING["minimum_samples"],
            "timezone": SCORING["timezone"],
        }
        | changes
    )


def candidate(camera=CAMERA, seconds=0, *, value=3):
    return {
        "camera_id": camera,
        "moment": iso(seconds),
        "origin": TRACK_RESULTS["origin"][:],
        "scatter_size": value,
    }


def detection(seconds=0, include_smaller=False):
    numbers = SCORING["accelerating"][:]
    if include_smaller:
        numbers.append(SCORING["unaccelerated"])
    return candidate(seconds=seconds) | {
        "schema_version": 1,
        "config_version": "fictional-scatter-settings",
        "baseline_id": SCORING["baseline_id"],
        "track_boxes": {
            track_id(number): box(*SCORING["position_by_track"][str(number)])
            for number in numbers
        },
        "accelerating_track_ids": [
            track_id(number) for number in SCORING["accelerating"]
        ],
        "anomaly": {
            "feature_name": "scatter_size",
            "value": 3,
            "threshold": SCORING["threshold"],
            "percentile_rank": SCORING["threshold"],
            "baseline_id": SCORING["baseline_id"],
            "n": SCORING["minimum_samples"],
        },
    }


def produce(seconds=0):
    return require("scatter_event")(detection(seconds))


def isolate_runtime(root, monkeypatch):
    cameras = DATA / "samples_data/ct4/scatter"
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{cameras / 'camera.json'},{cameras / 'other_camera.json'}"
    )
    for variable, subdir in (
        ("RULES_DIR", "rules"),
        ("BASELINE_DIR", "baselines"),
        ("DERIVED_DIR", "derived"),
        ("DETECTOR_CONFIG_DIR", "statistics"),
    ):
        monkeypatch.setenv(variable, str(root / subdir))
