"""Long dwell scoring for the Statistical Anomaly Detector.

build_dwell_baseline stores the durations of a camera's Human tracks with at
least two path positions per local hour of start_time (US-004). score_dwell
ranks a track's duration against its start hour and neighbouring hours, or the
whole day when those hold fewer than N_min tracks, and flags a rank above
dwell_percentile (data model 02, section 2.9).
"""

import json
import logging
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from company1.derivation.geometry import event_id
from company1.ingestion.normaliser import utc_micro
from company1.statistics.direction import RECORD_SCHEMA_VERSION
from company1.statistics.settings import dwell_config_version

logger = logging.getLogger(__name__)
TRUNCATED_S = 600  # the camera ends a track after ten minutes (FR-061)


@dataclass(frozen=True)
class DwellBaseline:
    id: str
    camera_id: int
    dataset_id: str
    schema_version: int
    timezone: str
    n: int
    counts: list
    durations: list
    period_start: str | None
    period_end: str | None
    built_at: str | None


def dwell_skip_reason(record) -> str | None:
    """Why a completed track has no Long dwell score, otherwise None."""
    payload = record["payload"]
    if payload["class_type"] != "Human":
        return "not_human"
    if len(payload["path"]) < 2:
        return "fewer_than_two_points"
    return None


def log_dwell_skips(camera_id, skips):
    if skips:
        counts = ", ".join(f"{name} {skips[name]}" for name in sorted(skips))
        logger.info("camera %s: skipped tracks: %s", camera_id, counts)


def stay(record, zone):
    """The track's duration in seconds and its start_time in the time zone."""
    payload = record["payload"]
    start = datetime.fromisoformat(payload["start_time"])
    end = datetime.fromisoformat(payload["end_time"])
    return (end - start).total_seconds(), start.astimezone(ZoneInfo(zone))


def build_dwell_baseline(records, camera_id, dataset_id, settings) -> DwellBaseline:
    """The durations of camera_id's scored tracks per local hour of start_time.
    The build time is record time, so the same records give the same bytes."""
    durations = [[] for _ in range(24)]
    skips = Counter()
    first, last = None, None
    seen = set()
    for record in records:
        # the same record twice changes nothing
        if record["record_id"] in seen or record["camera_id"] != camera_id:
            continue
        seen.add(record["record_id"])
        reason = dwell_skip_reason(record)
        if reason:
            skips[reason] += 1
            continue
        duration, start = stay(record, settings.timezone)
        durations[start.hour].append(duration)
        end = datetime.fromisoformat(record["payload"]["end_time"])
        first = start if first is None else min(first, start)
        last = end if last is None else max(last, end)
    log_dwell_skips(camera_id, skips)
    counts = [len(values) for values in durations]
    for values in durations:
        values.sort()
    data = {
        "camera_id": camera_id,
        "dataset_id": dataset_id,
        "schema_version": RECORD_SCHEMA_VERSION,
        "timezone": settings.timezone,
        "n": sum(counts),
        "counts": counts,
        "durations": durations,
        "period_start": utc_micro(first) if first is not None else None,
        "period_end": utc_micro(last) if last is not None else None,
    }
    return DwellBaseline(
        id=event_id(
            "dwell_baseline",
            json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        ),
        **data,
        built_at=data["period_end"],
    )


def save_dwell_baseline(baseline, path):
    Path(path).write_text(
        json.dumps(asdict(baseline), indent=2) + "\n", encoding="utf-8"
    )


def load_dwell_baseline(path) -> DwellBaseline:
    return DwellBaseline(**json.loads(Path(path).read_text(encoding="utf-8")))


def seconds_text(value):
    return f"{round(value, 1):g} s"


def dwell_pool(baseline, hour, settings):
    """The hours and sorted stays that a stay starting at hour is ranked
    against, and whether the whole day was used because the start hour and its
    neighbouring hours hold fewer than N_min stays."""
    width = settings.dwell_neighbour_hours
    hours = [(hour + offset) % 24 for offset in range(-width, width + 1)]
    values = sorted(value for pooled in hours for value in baseline.durations[pooled])
    fallback = not values or len(values) < settings.n_min
    if fallback:
        hours = list(range(24))
        values = sorted(value for day in baseline.durations for value in day)
    return hours, values, fallback


def percentile_rank(values, duration):
    """The stays in sorted values below duration plus half of the equal ones,
    as a share of all of them."""
    below = bisect_left(values, duration)
    return (below + 0.5 * (bisect_right(values, duration) - below)) / len(values)


def dwell_cutoff(values, dwell_percentile):
    """The smallest stay v in sorted values for which every longer stay is
    flagged, and whether a stay of exactly v is flagged too; (None, None) for
    no values. A stay just above v ranks as the share of values at or below v."""
    for value in sorted(set(values)):
        if bisect_right(values, value) / len(values) > dwell_percentile:
            return value, percentile_rank(values, value) > dwell_percentile
    return None, None


def score_dwell(record, baseline, settings) -> dict | None:
    """The producer event of one flagged track, otherwise None, without I/O.
    See statistical_events for the import of CT1's shared helper."""
    from company1.store.event_id import event_id as canonical_event_id

    if (
        record["camera_id"] != baseline.camera_id
        or baseline.n == 0
        or baseline.n < settings.n_min
        or dwell_skip_reason(record)
    ):
        return None
    duration, start = stay(record, settings.timezone)
    hours, values, fallback = dwell_pool(baseline, start.hour, settings)
    rank = percentile_rank(values, duration)
    if rank <= settings.dwell_percentile:
        return None
    typical = median(values)
    compared = (
        "over the whole day"
        if fallback
        else f"between {hours[0]:02d}:00 and {(hours[-1] + 1) % 24:02d}:00"
    )
    payload = record["payload"]
    event_time = utc_micro(datetime.fromisoformat(payload["end_time"]))
    version = dwell_config_version(settings)
    return {
        "event_id": canonical_event_id(
            camera_id=baseline.camera_id,
            object_track_id=payload["track_id"],
            event_type="long_dwell",
            detector="statistical",
            event_time=event_time,
            schema_version=record["schema_version"],
            config_version=version,
            baseline_id=baseline.id,
        ),
        "camera_id": baseline.camera_id,
        "object_track_id": payload["track_id"],
        "event_type": "long_dwell",
        "detector": "statistical",
        "event_time": event_time,
        "class_type": payload["class_type"],
        "bounding_box": payload["path"][-1]["box"].copy(),
        "zone_id": None,
        "attributes": {
            "duration_s": round(duration, 1),
            "frame_track_ids": list(payload.get("frame_track_ids", [])),
        },
        "anomaly": {
            "feature_name": "duration_s",
            "value": duration,
            "score_type": "percentile_rank",
            "score": rank,
            "threshold": settings.dwell_percentile,
            "percentile_rank": rank,
            "baseline_id": baseline.id,
            "baseline_sample_count": len(values),
            "hours_pooled": hours,
            "fallback_applied": fallback,
            "typical_duration_s": typical,
            "truncated": duration >= TRUNCATED_S,
            "reason": (
                f"Stayed {seconds_text(duration)} from {start:%H:%M}. "
                f"{round(rank * 100, 1):g}% of the {len(values)} stays {compared} "
                f"were shorter; a typical stay is {seconds_text(typical)}."
            ),
        },
        "config_version": version,
        "schema_version": record["schema_version"],
    }


def dwell_events(records, baseline, settings) -> list:
    """The Long dwell events of these records in input order, without I/O."""
    if baseline.n == 0 or baseline.n < settings.n_min:
        logger.warning(
            "dwell baseline for camera %s is insufficient: %s tracks, N_min %s",
            baseline.camera_id,
            baseline.n,
            settings.n_min,
        )
        return []
    own = [record for record in records if record["camera_id"] == baseline.camera_id]
    log_dwell_skips(
        baseline.camera_id, Counter(filter(None, map(dwell_skip_reason, own)))
    )
    scored = (score_dwell(record, baseline, settings) for record in own)
    return [event for event in scored if event is not None]
