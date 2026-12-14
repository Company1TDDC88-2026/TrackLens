"""Generate fictional per-camera Long dwell demo records and settings (#418).

Run with python generate.py. Output is deterministic; no real data is read.
See README.md for the scenario.
"""

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DEFAULTS = HERE.parents[4] / "config/defaults/statistics.json"
LOCAL = ZoneInfo("Europe/Stockholm")
TOPIC = "com.axis.scene.object_track.v1"
TRAINING_DAY = (2026, 11, 2)
# 1.00, 1.05, ..., 5.95 s in microseconds, so every step is exact
TRAINING_US = [1_000_000 + 50_000 * n for n in range(100)]
PROBE_US = [3_500_000, 5_850_000, 10_000_000]


def local(year, month, day, hour, minute=0, second=0):
    start = datetime(year, month, day, hour, minute, tzinfo=LOCAL)
    return (start + timedelta(seconds=second)).astimezone(timezone.utc)


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def record(track_id, start, duration_us, number, camera_id=1):
    """A completed Human track standing nearly still for duration_us."""
    end = start + timedelta(microseconds=duration_us)
    left = round(0.3 + number % 7 * 0.05, 4)
    path = []
    for index, moment in enumerate([start, start + (end - start) / 2, end]):
        point_left = round(left + 0.01 * index, 4)
        box = {
            "left": point_left,
            "top": 0.3,
            "right": round(point_left + 0.06, 4),
            "bottom": 0.52,
        }
        path.append({"t": stamp(moment), "box": box})
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"track_completed|1|{camera_id}|{track_id}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "published_at": stamp(end + timedelta(seconds=4)),
        "source_topic": TOPIC,
        "payload": {
            "track_id": track_id,
            "start_time": stamp(start),
            "end_time": stamp(end),
            "duration_s": duration_us / 1_000_000,
            "class_type": "Human",
            "class_score": 0.9,
            "classes": [{"type": "Human", "score": 0.9, "attributes": {}}],
            "path": path,
            "frame_track_ids": [],
        },
    }


def training(camera_id=1):
    """100 stays per local hour of the training day, one every 30 s."""
    tracks, number = [], 0
    for hour in range(24):
        for slot, duration in enumerate(TRAINING_US):
            number += 1
            start = local(*TRAINING_DAY, hour, second=15 + 30 * slot)
            track_id = f"00000000-0000-4000-b418-{number:012d}"
            tracks.append(record(track_id, start, duration, number, camera_id))
    return tracks


def probe(number, start, duration_us, camera_id=1):
    return record(
        f"00000000-0000-4000-a418-{number:012d}", start, duration_us, number, camera_id
    )


def evaluation(camera_id=1):
    """3.5, 5.85 and 10 s stays at local 14:10 and at midnight, ten minutes apart."""
    starts = [(2026, 11, 3, 14), (2026, 11, 4, 0)]
    return [
        probe(3 * group + index + 1, local(*day, 10 * (index + 1)), duration, camera_id)
        for group, day in enumerate(starts)
        for index, duration in enumerate(PROBE_US)
    ]


def live(camera_id=1):
    """New stays for the live tests, after the latest evaluation stay."""
    return {
        "stay-5_85s": probe(7, local(2026, 11, 4, 0, 40), 5_850_000, camera_id),
        "stay-10s-while-off": probe(
            8, local(2026, 11, 4, 0, 45), 10_000_000, camera_id
        ),
        "stay-10s-after-on": probe(9, local(2026, 11, 4, 0, 50), 10_000_000, camera_id),
    }


def write_lines(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in records),
        encoding="utf-8",
        newline="\n",
    )


def generate(output=HERE, camera_id=1):
    if type(camera_id) is not int or camera_id < 1:
        raise ValueError("camera_id must be a positive integer")
    output = Path(output)
    folder = output / "records" / str(camera_id) / "track_completed/v1"
    live_folder = output / "live"
    if camera_id != 1:
        live_folder /= str(camera_id)
    hours = {}
    for item in training(camera_id) + evaluation(camera_id):
        hours.setdefault(item["published_at"][:13], []).append(item)
    for hour, records in hours.items():
        write_lines(folder / f"{hour}.jsonl", records)
    for name, item in live(camera_id).items():
        write_lines(live_folder / f"{name}.jsonl", [item])
    defaults = json.loads(DEFAULTS.read_text(encoding="utf-8"))["settings"]
    settings = {name: entry["default"] for name, entry in defaults.items()}
    settings["direction_enabled"] = False
    (output / "settings").mkdir(parents=True, exist_ok=True)
    (output / "settings" / f"{camera_id}.json").write_text(
        json.dumps(settings, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cameras", nargs="+", type=int, default=[1, 2])
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    for camera_id in args.cameras:
        generate(args.output, camera_id)
