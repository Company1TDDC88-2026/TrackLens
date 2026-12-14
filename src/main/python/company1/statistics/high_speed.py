"""#928, FR-187/185: the statistical High speed baseline from completed tracks.

build_high_speed_baseline groups one camera's completed-track samples by
retained class and the local hour of their winning window's start, using
#916's shared track_sample for every sample - this module never computes a
speed itself. The threshold per group is the nearest-rank percentile from
the camera's high_speed.json. The baseline id hashes everything else, so the
same records and settings give the same id and bytes in any order.

#929, FR-188: score_high_speed compares one completed track's sample with
the threshold of its class and local hour, and maps a speed strictly above
it to #901's statistical high_speed event. A group with fewer than n_min
samples gives no event. Rule settings are never read.

#930, FR-189: high_speed_readiness reports each class's sample_counts and
which local hours are Active (at least n_min samples), from a baseline and
the camera's high_speed.json - read-only, no I/O.

#902, FR-210: high_speed_compatibility tells per class whether a baseline's
samples still mean what the saved high_speed.json would sample: the same
METRIC_VERSION, timezone, class t_speed and, for Vehicle, the same camera
classes. reuse_high_speed_baseline recalculates the thresholds of compatible
samples for new percentiles; n_min is never stored, so it only changes
readiness.
"""

import json
import math
from pathlib import Path

from company1.derivation.geometry import event_id
from company1.derivation.high_speed import (
    METRIC_VERSION,
    SPEED_UNIT,
    high_speed_event,
    mapped_class,
    track_sample,
)
from company1.rules.config import load_defaults


def _threshold(speeds, percentile):
    if not speeds:
        return None
    index = math.ceil(percentile * len(speeds) / 100) - 1
    return speeds[index]


def _vehicle_classes():
    return sorted(load_defaults("vehicle_exit_entry")["vehicle_classes"]["default"])


def _identified(data):
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return {"id": event_id("high_speed_baseline", canonical), **data}


def build_high_speed_baseline(records, camera_id, configuration, image, data_period):
    """camera_id's High speed baseline as {id, camera_id, data_period,
    speed_unit, metric_version, timezone, vehicle_classes, classes: {class:
    {t_speed, percentile, sample_counts, speeds, thresholds}}}.
    vehicle_classes are the camera classes sampled as Vehicle. configuration
    is the camera's high_speed.json; image is {"width", "height"};
    data_period is {"from", "to"}. Each record gives at most one sample, once
    per record_id."""
    classes = load_defaults("high_speed")["classes"]
    timezone = configuration["timezone"]
    speeds_by_class = {class_type: [[] for _ in range(24)] for class_type in classes}
    seen = set()
    for record in records:
        if record["camera_id"] != camera_id:
            continue
        if record["record_id"] in seen:
            continue
        seen.add(record["record_id"])
        class_type = mapped_class(record["payload"]["class_type"])
        if class_type not in speeds_by_class:
            continue
        t_speed = configuration[class_type]["t_speed"]
        sample = track_sample(record, image, t_speed, timezone)
        if sample is None:
            continue
        speeds_by_class[class_type][sample["hour"]].append(sample["speed"])
    classes_data = {}
    for class_type in classes:
        hours = [sorted(values) for values in speeds_by_class[class_type]]
        percentile = configuration[class_type]["percentile"]
        classes_data[class_type] = {
            "t_speed": configuration[class_type]["t_speed"],
            "percentile": percentile,
            "sample_counts": [len(values) for values in hours],
            "speeds": hours,
            "thresholds": [_threshold(values, percentile) for values in hours],
        }
    data = {
        "camera_id": camera_id,
        "data_period": data_period,
        "speed_unit": SPEED_UNIT,
        "metric_version": METRIC_VERSION,
        "timezone": timezone,
        "vehicle_classes": _vehicle_classes(),
        "classes": classes_data,
    }
    return _identified(data)


def high_speed_compatibility(baseline, configuration):
    """{Vehicle, Human: bool}: whether the class's stored samples are what
    configuration would sample now. A speed definition or timezone change
    affects both classes, t_speed its class, the vehicle class grouping
    (compared as a set) Vehicle only. No other setting is read."""
    shared = (
        baseline["metric_version"] == METRIC_VERSION
        and baseline["timezone"] == configuration["timezone"]
    )
    result = {}
    for class_type, group in baseline["classes"].items():
        result[class_type] = (
            shared and group["t_speed"] == configuration[class_type]["t_speed"]
        )
    if "Vehicle" in result:
        grouping = baseline.get("vehicle_classes")
        result["Vehicle"] = (
            result["Vehicle"]
            and grouping is not None
            and set(grouping) == set(_vehicle_classes())
        )
    return result


def reuse_high_speed_baseline(baseline, configuration):
    """The baseline with configuration's percentile per class and thresholds
    recalculated from its stored speeds, under its own id. Records are not
    read and baseline is not changed."""
    data = {key: value for key, value in baseline.items() if key != "id"}
    classes = {}
    for class_type, group in baseline["classes"].items():
        percentile = configuration[class_type]["percentile"]
        if percentile == group["percentile"]:
            # 95 and 95.0 are one percentile, so they keep one id.
            percentile = group["percentile"]
        classes[class_type] = {
            **group,
            "percentile": percentile,
            "thresholds": [
                _threshold(values, percentile) for values in group["speeds"]
            ],
        }
    return _identified({**data, "classes": classes})


def score_high_speed(record, baseline, configuration, image):
    """The statistical high_speed event of one track_completed record, or
    None. configuration is the camera's high_speed.json with its version;
    baseline is the camera's High speed baseline, or None. Keeps no state;
    once per track and version is the run's (#900)."""
    class_type = mapped_class(record["payload"]["class_type"])
    if class_type is None or not configuration[class_type]["statistical_enabled"]:
        return None
    if baseline is None or baseline["camera_id"] != record["camera_id"]:
        return None
    t_speed = configuration[class_type]["t_speed"]
    sample = track_sample(record, image, t_speed, configuration["timezone"])
    if sample is None:
        return None
    group = baseline["classes"][class_type]
    count = group["sample_counts"][sample["hour"]]
    threshold = group["thresholds"][sample["hour"]]
    if threshold is None or count < configuration["n_min"]:
        return None
    speed = sample["speed"]
    if speed <= threshold:
        return None
    window_start = sample["window_start"]
    point = next(p for p in record["payload"]["path"] if p["t"] == window_start)
    event = high_speed_event(
        {
            "camera_id": record["camera_id"],
            "object_track_id": record["payload"]["track_id"],
            "class_type": class_type,
            "detector": "statistical",
            "event_time": window_start,
            "bounding_box": point["box"],
            "schema_version": record["schema_version"],
            "config_version": configuration["version"],
            "confirmation_time": t_speed,
            "speed": speed,
            "threshold": threshold,
            "baseline_id": baseline["id"],
            "percentile": group["percentile"],
            "anomaly": {
                "feature_name": "speed",
                "value": speed,
                "threshold": threshold,
                "percentile": group["percentile"],
                "baseline_id": baseline["id"],
                "baseline_sample_count": count,
                "reason": (
                    f"Held {speed:.3g} {SPEED_UNIT} for {t_speed:g} s, above "
                    f"the {group['percentile']}th percentile {threshold:.3g} of "
                    f"the {count} {class_type} tracks at {sample['hour']:02d}:00."
                ),
            },
        }
    )
    event["attributes"]["frame_track_ids"] = list(
        record["payload"].get("frame_track_ids", [])
    )
    return event


def high_speed_readiness(baseline, configuration):
    """{Vehicle, Human: {statistical_enabled, sample_counts, active}} from
    baseline's sample_counts per class and hour and configuration's n_min.
    active[h] is sample_counts[h] >= n_min. rule_enabled, speed_limit and
    percentile never change it; statistical_enabled is reported as given.
    No I/O, does not change its inputs."""
    n_min = configuration["n_min"]
    result = {}
    for class_type, group in baseline["classes"].items():
        sample_counts = list(group["sample_counts"])
        result[class_type] = {
            "statistical_enabled": configuration[class_type]["statistical_enabled"],
            "sample_counts": sample_counts,
            "active": [count >= n_min for count in sample_counts],
        }
    return result


def save_high_speed_baseline(baseline, baseline_dir):
    """Write the baseline as <baseline_dir>/<camera_id>/high_speed/<id>.json
    and return its path. A saved file is never replaced."""
    path = Path(baseline_dir) / str(baseline["camera_id"]) / "high_speed"
    path = path / f"{baseline['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(json.dumps(baseline, indent=2) + "\n")
    except FileExistsError:
        pass
    return path
