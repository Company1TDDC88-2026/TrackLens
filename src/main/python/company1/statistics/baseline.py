"""The CT3 baseline command over the records files (ADR 0009).

    python -m company1.statistics.run baseline --records data/real/records \
        --camera 1 --from 2026-10-01T08 --to 2026-10-01T11 --dataset <id> \
        --out <baseline file> [--event-type long_dwell]

baseline builds a camera's direction baseline (#96) from the track_completed
storage-hour files in [from, to). The hours are the files' arrival hours, not
track times. Every hour must be sealed; a sealed hour without a file is a quiet
hour and holds no records. Next to the baseline it writes
<out stem>.manifest.json with the hours, every training record_id, the
config_version, k and d_min and the baseline file's SHA-256, so detection
(#178) can tell training from evaluation. Nothing is written when a check fails.
With --event-type long_dwell it builds the camera's dwell baseline (#297)
instead, and the manifest has the same keys, with the dwell config_version and
the time zone as its parameters. Both read the camera's saved statistics
settings, or the defaults without a saved file, as the run does (#525).

The command line is company1.statistics.run.main; python -m
company1.derivation.statistical baseline still works until next sprint (#522).
"""

import argparse
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from company1.config import load_cameras
from company1.derivation.high_speed import METRIC_VERSION
from company1.ingestion.records import is_sealed, owner_dir, read_records
from company1.rules.config import ConfigurationStore, load_defaults
from company1.statistics.direction import (
    RECORD_SCHEMA_VERSION,
    build_baseline,
    load_baseline,
    save_baseline,
)
from company1.statistics.dwell import (
    build_dwell_baseline,
    load_dwell_baseline,
    save_dwell_baseline,
)
from company1.statistics.high_speed import (
    build_high_speed_baseline,
    save_high_speed_baseline,
)
from company1.statistics.settings import (
    STATISTICS_FIELDS,
    checked_setting,
    config_version,
    dwell_config_version,
    load_detector_defaults,
    statistics_settings,
)

HOUR = "%Y-%m-%dT%H"


def hour(text):
    try:
        datetime.strptime(text, HOUR)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an hour YYYY-MM-DDTHH: {text}") from None
    return text


def hours(start, end):
    """Every storage hour in [start, end)."""
    moment, last = datetime.strptime(start, HOUR), datetime.strptime(end, HOUR)
    selected = []
    while moment < last:
        selected.append(moment.strftime(HOUR))
        moment += timedelta(hours=1)
    return selected


def manifest_path(out):
    out = Path(out)
    return out.with_name(f"{out.stem}.manifest.json")


def training_records(records_dir, camera_id, selected):
    """The records of the selected storage hours, in arrival order."""
    return [record for record, _ in training_items(records_dir, camera_id, selected)]


def training_items(records_dir, camera_id, selected):
    """(record, records position) of the selected storage hours, in arrival
    order."""
    return list(iter_training_items(records_dir, camera_id, selected))


def iter_training_items(records_dir, camera_id, selected):
    """Stream selected training hours after the usual sealing checks."""
    folder = owner_dir(records_dir, camera_id) / "track_completed"
    folder = folder / f"v{RECORD_SCHEMA_VERSION}"
    if not folder.is_dir():
        raise SystemExit(f"no records folder: {folder}")
    now = datetime.now(timezone.utc)
    unsealed = [
        h
        for h in selected
        if not is_sealed(records_dir, camera_id, RECORD_SCHEMA_VERSION, h, now)
    ]
    if unsealed:
        raise SystemExit(f"hours not sealed yet: {', '.join(unsealed)}")
    if not any((folder / f"{h}.jsonl").is_file() for h in selected):
        raise SystemExit(f"no records files for {selected[0]} to {selected[-1]}")
    for record, position in read_records(records_dir, camera_id, RECORD_SCHEMA_VERSION):
        stem = Path(position[0]).stem
        if stem > selected[-1]:
            break
        if stem >= selected[0]:
            yield record, position


def saved_settings(camera_id):
    """The saved settings, normalized, or defaults for a camera without a saved
    file. A missing or invalid value stops with its name."""
    saved = ConfigurationStore().get(camera_id, "statistics")
    if saved is None:
        defaults = load_detector_defaults()["settings"]
        return statistics_settings(
            {name: value["default"] for name, value in defaults.items()}
        )
    try:
        missing = [name for name in STATISTICS_FIELDS if name not in saved]
        if missing:
            raise ValueError(f"statistics settings are missing {', '.join(missing)}")
        return statistics_settings(saved)
    except ValueError as error:
        raise SystemExit(str(error)) from None


def dwell_settings(camera_id):
    """The statistics settings of a dwell build, with a known time zone."""
    settings = saved_settings(camera_id)
    try:
        checked_setting("timezone", settings.timezone, {})
    except ValueError as error:
        raise SystemExit(str(error)) from None
    return settings


def high_speed_configuration(camera_id):
    """The camera's saved high_speed.json, or its defaults per field, as
    gathering_configuration does."""
    saved = ConfigurationStore().get(camera_id, "high_speed")
    if saved is not None:
        return saved
    defaults = load_defaults("high_speed")
    settings = defaults["settings"]
    configuration = {
        class_type: {
            name: settings[name]["default"]
            for name in defaults["class_settings"]
            if "default" in settings[name]
        }
        for class_type in defaults["classes"]
    }
    for name in defaults["camera_settings"]:
        configuration[name] = settings[name]["default"]
    return configuration


def high_speed_baseline(args, selected):
    """Build and save the camera's High speed baseline and its manifest."""
    configuration = high_speed_configuration(args.camera)
    camera = next(
        (
            c
            for c in load_cameras(
                os.environ.get("CAMERA_CONFIG", "config/camera_1.json")
            )
            if c.camera_id == args.camera
        ),
        None,
    )
    if camera is None or camera.image is None:
        raise SystemExit(f"no image size configured for camera {args.camera}")
    items = training_items(args.records, args.camera, selected)
    records = [record for record, _ in items]
    built = build_high_speed_baseline(
        records,
        args.camera,
        configuration,
        camera.image,
        {"from": args.start, "to": args.end},
    )
    path = save_high_speed_baseline(
        built, os.environ.get("BASELINE_DIR", "data/real/baselines")
    )
    classes = load_defaults("high_speed")["classes"]
    manifest = {
        "camera_id": args.camera,
        "hours": selected,
        "record_ids": list(dict.fromkeys(r["record_id"] for r, _ in items)),
        "parameters": {
            "metric_version": METRIC_VERSION,
            "timezone": configuration["timezone"],
            "t_speed": {c: configuration[c]["t_speed"] for c in classes},
            "percentile": {c: configuration[c]["percentile"] for c in classes},
        },
        "baseline_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    manifest_path(path).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"High speed baseline {built['id']}: camera {args.camera}, "
        f"{len(records)} records, {path}"
    )


def baseline(args):
    if args.start >= args.end:
        raise SystemExit(f"--from {args.start} is not before --to {args.end}")
    selected = hours(args.start, args.end)
    if args.event_type == "high_speed":
        high_speed_baseline(args, selected)
        return
    if args.event_type == "long_dwell":
        config = dwell_settings(args.camera)
        records = training_records(args.records, args.camera, selected)
        built = build_dwell_baseline(records, args.camera, args.dataset, config)
        save_dwell_baseline(built, args.out)
        version = dwell_config_version(config)
        parameters = {"timezone": config.timezone}
    else:
        config = saved_settings(args.camera)
        records = training_records(args.records, args.camera, selected)
        built = build_baseline(records, args.camera, args.dataset, config)
        save_baseline(built, args.out)
        version = config_version(config)
        parameters = {"k": config.k, "d_min": config.d_min}
    manifest = {
        "camera_id": args.camera,
        "schema_version": RECORD_SCHEMA_VERSION,
        "dataset_id": args.dataset,
        "hours": selected,
        "record_ids": list(dict.fromkeys(r["record_id"] for r in records)),
        "config_version": version,
        "parameters": parameters,
        "baseline_sha256": hashlib.sha256(Path(args.out).read_bytes()).hexdigest(),
    }
    manifest_path(args.out).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"baseline {built.id}: camera {built.camera_id}, n {built.n}, {args.out}")


def baseline_parameters(manifest, config, settings_dir):
    """Resolve older manifests through the original validated settings history."""
    if "parameters" in manifest:
        return manifest["parameters"]
    if config_version(config) == manifest["config_version"]:
        return {"k": config.k, "d_min": config.d_min}
    if settings_dir is not None:
        for path in sorted(settings_dir.glob("*.json")):
            stored = json.loads(path.read_text(encoding="utf-8"))
            original = statistics_settings(stored["settings"])
            if config_version(original) == manifest["config_version"]:
                return {"k": original.k, "d_min": original.d_min}
    return None


def checked_manifest(path):
    """The manifest next to a baseline, once its checksum fits the baseline."""
    manifest_file = manifest_path(path)
    if not manifest_file.is_file():
        raise SystemExit(f"no manifest next to the baseline: {manifest_file}")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if (
        hashlib.sha256(Path(path).read_bytes()).hexdigest()
        != manifest["baseline_sha256"]
    ):
        raise SystemExit(f"{path} does not match the checksum in {manifest_file}")
    return manifest


def checked_baseline(path, camera_id, config, settings_dir=None):
    """The baseline and its training record ids, once the baseline, its
    manifest and the config are shown to belong together."""
    manifest = checked_manifest(path)
    built = load_baseline(path)
    valid_counts = (
        isinstance(built.counts, list)
        and len(built.counts) == config.k
        and all(type(count) is int and count >= 0 for count in built.counts)
    )
    mismatches = [
        name
        for name, ok in (
            (
                "baseline parameters",
                baseline_parameters(manifest, config, settings_dir)
                == {"k": config.k, "d_min": config.d_min},
            ),
            ("camera", built.camera_id == manifest["camera_id"] == camera_id),
            (
                "schema_version",
                built.schema_version
                == manifest["schema_version"]
                == RECORD_SCHEMA_VERSION,
            ),
            ("bin count k", type(built.k) is int and built.k == config.k),
            ("bin counts", valid_counts),
            (
                "sample count n",
                type(built.n) is int
                and built.n >= 0
                and valid_counts
                and built.n == sum(built.counts),
            ),
        )
        if not ok
    ]
    if mismatches:
        raise SystemExit(f"{path} does not fit this run: {', '.join(mismatches)}")
    return built, set(manifest["record_ids"])


def checked_dwell_baseline(path, camera_id, config, settings_dir=None):
    """As checked_baseline. A dwell baseline depends only on the time zone,
    which decides the hour of each stay (ADR 0014, decision 5)."""
    manifest = checked_manifest(path)
    built = load_dwell_baseline(path)
    valid_counts = (
        isinstance(built.counts, list)
        and len(built.counts) == 24
        and all(type(count) is int and count >= 0 for count in built.counts)
    )
    mismatches = [
        name
        for name, ok in (
            (
                "time zone",
                built.timezone == manifest["parameters"]["timezone"] == config.timezone,
            ),
            ("camera", built.camera_id == manifest["camera_id"] == camera_id),
            (
                "schema_version",
                built.schema_version
                == manifest["schema_version"]
                == RECORD_SCHEMA_VERSION,
            ),
            ("hour counts", valid_counts),
            (
                "durations",
                valid_counts
                and isinstance(built.durations, list)
                and [len(values) for values in built.durations] == built.counts,
            ),
            (
                "sample count n",
                type(built.n) is int and valid_counts and built.n == sum(built.counts),
            ),
        )
        if not ok
    ]
    if mismatches:
        raise SystemExit(f"{path} does not fit this run: {', '.join(mismatches)}")
    return built, set(manifest["record_ids"])
