"""Track heading, displacement filtering, the direction baseline and
statistical wrong-way detection for the Statistical Anomaly Detector.

Input is a valid, normalised schema-version-1 track_completed record.
track_heading and is_scored leave person selection to the caller and use only
the first and last positions. build_baseline and detect_wrong_way both use only
the scored Human tracks of one camera. build_baseline counts their headings per
direction bin.
Bin i covers headings from i * 360 / K up to, not including, (i + 1) * 360 / K.
detect_wrong_way flags a track whose bin has probability n_k / N below alpha,
unless the baseline holds fewer than N_min tracks.
"""

import json
import logging
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from company1.derivation.geometry import centre, event_id, heading
from company1.ingestion.normaliser import utc_micro
from company1.statistics.settings import config_version

logger = logging.getLogger(__name__)
RECORD_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Baseline:
    id: str
    camera_id: int
    dataset_id: str
    schema_version: int
    k: int
    n: int
    counts: list
    built_at: datetime


@dataclass(frozen=True)
class StatisticalWrongWayEvent:
    camera_id: int
    track_id: str
    heading: float
    direction_bin: int
    bin_probability: float
    alpha: float
    baseline_id: str


def track_heading(record) -> float | None:
    """Degrees in [0, 360), or None when the endpoint direction is undefined."""
    path = record["payload"]["path"]
    if len(path) == 1:
        return None
    first = centre(path[0]["box"])
    last = centre(path[-1]["box"])
    if first == last:
        return None
    return heading(first, last)


def is_scored(record, config) -> bool:
    """Whether endpoint displacement reaches d_min in normalised image units."""
    path = record["payload"]["path"]
    if len(path) == 1:
        return False
    first = centre(path[0]["box"])
    last = centre(path[-1]["box"])
    return math.dist(first, last) >= config.d_min


def direction_bin(direction, k) -> int:
    return int(direction // (360 / k)) % k


def flagged_bin(baseline, index, alpha) -> bool:
    """Whether a heading in bin index is flagged: its share n_k / N is below alpha."""
    return baseline.counts[index] / baseline.n < alpha


def scored_heading(record, camera_id, config) -> float | None:
    """The heading of a scored Human track of camera_id, otherwise None."""
    if record["camera_id"] != camera_id:
        return None
    if record["payload"]["class_type"] != "Human":
        return None
    if not is_scored(record, config):
        return None
    return track_heading(record)  # None only when d_min is 0 and the ends meet


def build_baseline(records, camera_id, dataset_id, config) -> Baseline:
    """Count the scored Human tracks of camera_id per direction bin."""
    counts = [0] * config.k
    seen = set()
    for record in records:
        # the same record twice changes nothing
        if record["record_id"] in seen:
            continue
        seen.add(record["record_id"])
        direction = scored_heading(record, camera_id, config)
        if direction is None:
            continue
        counts[direction_bin(direction, config.k)] += 1
    data = {
        "camera_id": camera_id,
        "dataset_id": dataset_id,
        "schema_version": RECORD_SCHEMA_VERSION,
        "k": config.k,
        "n": sum(counts),
        "counts": counts,
    }
    return Baseline(
        id=event_id(
            "direction_baseline",
            json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        ),
        **data,
        built_at=datetime.now(timezone.utc),
    )


def save_baseline(baseline, path):
    data = asdict(baseline) | {"built_at": baseline.built_at.isoformat()}
    Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_baseline(path) -> Baseline:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Baseline(**data | {"built_at": datetime.fromisoformat(data["built_at"])})


def detect_wrong_way(record, baseline, config) -> list:
    """The statistical wrong-way events for one track: one event, or none."""
    if baseline.n == 0 or baseline.n < config.n_min:
        logger.warning(
            "baseline for camera %s is insufficient: %s tracks, N_min %s",
            baseline.camera_id,
            baseline.n,
            config.n_min,
        )
        return []
    direction = scored_heading(record, baseline.camera_id, config)
    if direction is None:
        return []
    k = direction_bin(direction, config.k)
    if not flagged_bin(baseline, k, config.alpha):
        return []
    probability = baseline.counts[k] / baseline.n
    return [
        StatisticalWrongWayEvent(
            camera_id=baseline.camera_id,
            track_id=record["payload"]["track_id"],
            heading=direction,
            direction_bin=k,
            bin_probability=probability,
            alpha=config.alpha,
            baseline_id=baseline.id,
        )
    ]


def statistical_events(records, baseline, config) -> list:
    """Map flagged tracks to producer events in input order, without I/O.

    CT1's shared helper is required when producing events. Importing it here
    keeps baseline building independent of its delivery under #158.
    """
    from company1.store.event_id import event_id as canonical_event_id

    version = config_version(config)
    events = []
    for record in records:
        for detection in detect_wrong_way(record, baseline, config):
            payload = record["payload"]
            event_time = utc_micro(datetime.fromisoformat(payload["end_time"]))
            bin_count = baseline.counts[detection.direction_bin]
            dominant_bin = max(range(baseline.k), key=baseline.counts.__getitem__)
            events.append(
                {
                    "event_id": canonical_event_id(
                        camera_id=detection.camera_id,
                        object_track_id=detection.track_id,
                        event_type="wrong_direction",
                        detector="statistical",
                        event_time=event_time,
                        schema_version=record["schema_version"],
                        config_version=version,
                        baseline_id=detection.baseline_id,
                    ),
                    "camera_id": detection.camera_id,
                    "object_track_id": detection.track_id,
                    "event_type": "wrong_direction",
                    "detector": "statistical",
                    "class_type": payload["class_type"],
                    "event_time": event_time,
                    "bounding_box": payload["path"][-1]["box"].copy(),
                    "zone_id": None,
                    "attributes": {
                        "heading_degrees": round(detection.heading, 1) % 360
                    },
                    "schema_version": record["schema_version"],
                    "config_version": version,
                    "anomaly": {
                        "feature_name": "travel_direction_deg",
                        "value": detection.heading,
                        "score_type": "bin_probability",
                        "score": detection.bin_probability,
                        "threshold": detection.alpha,
                        "percentile_rank": None,
                        "baseline_id": detection.baseline_id,
                        "baseline_sample_count": baseline.n,
                        "direction_bin": detection.direction_bin,
                        "bin_center_deg": (detection.direction_bin + 0.5)
                        * 360
                        / baseline.k,
                        "bin_count_in_baseline": bin_count,
                        "dominant_bin_center_deg": (dominant_bin + 0.5)
                        * 360
                        / baseline.k,
                        "dominant_bin_share": baseline.counts[dominant_bin]
                        / baseline.n,
                        "reason": (
                            f"Direction {detection.heading} degrees: {bin_count} of "
                            f"{baseline.n} baseline tracks in bin {detection.direction_bin} "
                            f"(p={detection.bin_probability} < alpha={detection.alpha})."
                        ),
                    },
                }
            )
    return events
