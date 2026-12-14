"""Fictional camera 1 records for the learning tests (US-014, #528, #530).

The tests import this module and write the records they need into a
temporary records folder; nothing here reads real data. Every track is a
Human track that moves 0.3 of the view at the given heading, so it is scored
(d_min 0.1), and stays for the given number of seconds. Headings follow the
records of ../records: 10 degrees is left to right, slightly upwards.

baselines/1 holds camera 1's direction and Long dwell baselines, built with
the baseline command from initial_training() over storage hour
2026-11-01T09 (sealed by a later Head track), with
samples_data/ct3/config/defaults-direction.json and settings/learning-on.json.
settings/ holds the statistics defaults with learning on and off.
"""

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOPIC = "com.axis.scene.object_track.v1"
# the initial baselines' training: 120 tracks on 1 Nov, 09:00-10:00 UTC
TRAINING_START = datetime(2026, 11, 1, 9, 0, 30, tzinfo=timezone.utc)
TRAINING_TRACKS = 120


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def track_id(number):
    return f"00000000-0000-4000-c014-{number:012d}"


def record_id(number):
    return hashlib.sha256(
        f"track_completed|1|1|{track_id(number)}".encode()
    ).hexdigest()[:16]


def track(number, start, heading=10.0, duration_s=2.0, class_type="Human"):
    """A completed track of camera 1, published 4 s after it ends."""
    end = start + timedelta(seconds=duration_s)
    angle = math.radians(heading)
    dx, dy = 0.3 * math.cos(angle), -0.3 * math.sin(angle)
    left, top = 0.45 - dx / 2, 0.4 - dy / 2
    path = []
    for step in range(3):
        moment = start + (end - start) * step / 2
        x, y = round(left + dx * step / 2, 4), round(top + dy * step / 2, 4)
        box = {
            "left": x,
            "top": y,
            "right": round(x + 0.1, 4),
            "bottom": round(y + 0.2, 4),
        }
        path.append({"t": stamp(moment), "box": box})
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": record_id(number),
        "camera_id": 1,
        "published_at": stamp(end + timedelta(seconds=4)),
        "source_topic": TOPIC,
        "payload": {
            "track_id": track_id(number),
            "start_time": stamp(start),
            "end_time": stamp(end),
            "duration_s": duration_s,
            "class_type": class_type,
            "class_score": 0.9,
            "classes": [{"type": class_type, "score": 0.9, "attributes": {}}],
            "path": path,
            "frame_track_ids": [],
        },
    }


def tracks(first, count, start, every_s=60, heading=10.0, duration_s=None):
    """count tracks numbered from first, one every every_s seconds. Durations
    run 2.0, 2.1, ..., 3.9 s unless duration_s is given."""
    return [
        track(
            first + n,
            start + timedelta(seconds=every_s * n),
            heading,
            duration_s if duration_s is not None else 2.0 + (n % 20) / 10,
        )
        for n in range(count)
    ]


def initial_training():
    """120 tracks at 10 degrees, numbered 1-120, the initial baselines' data."""
    return tracks(1, TRAINING_TRACKS, TRAINING_START, every_s=25)


def clock(number, moment):
    """A Head track, which is not scored, to move record time to moment."""
    return track(number, moment, class_type="Head")


def write(records_dir, records):
    """Append records to camera 1's storage-hour files, by publish hour."""
    folder = Path(records_dir) / "1/track_completed/v1"
    folder.mkdir(parents=True, exist_ok=True)
    hours = {}
    for item in sorted(records, key=lambda r: r["published_at"]):
        hours.setdefault(item["published_at"][:13], []).append(item)
    for hour, items in hours.items():
        with open(folder / f"{hour}.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(item) + "\n" for item in items)
