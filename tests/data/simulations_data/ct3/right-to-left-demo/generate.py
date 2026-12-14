"""Generate fictional per-camera direction-demo records and settings (#200).

Run with python generate.py. Output is deterministic; no real data is read.
"""

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULTS = HERE.parents[4] / "config/defaults/statistics.json"
TOPIC = "com.axis.scene.object_track.v1"


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def record(number, start, left_to_right=False, vertical_change=0.0, camera_id=1):
    track_id = f"00000000-0000-4000-b200-{number:012d}"
    duration = 6 + number % 5
    end = start + timedelta(seconds=duration)
    published = end + timedelta(seconds=4)
    top = round(0.25 + number % 6 * 0.03, 4)
    path = []
    for index in range(5):
        x = 0.2 + 0.15 * index if left_to_right else 0.8 - 0.15 * index
        point_top = round(top + vertical_change * index / 4, 4)
        path.append(
            {
                "t": stamp(start + timedelta(seconds=duration * index / 4)),
                "box": {
                    "left": round(x - 0.03, 4),
                    "top": point_top,
                    "right": round(x + 0.03, 4),
                    "bottom": round(point_top + 0.2, 4),
                },
            }
        )
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"track_completed|1|{camera_id}|{track_id}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "published_at": stamp(published),
        "source_topic": TOPIC,
        "payload": {
            "track_id": track_id,
            "start_time": stamp(start),
            "end_time": stamp(end),
            "duration_s": duration,
            "class_type": "Human",
            "class_score": 0.9,
            "classes": [{"type": "Human", "score": 0.9, "attributes": {}}],
            "path": path,
            "frame_track_ids": [],
        },
    }


def generate(output=HERE, camera_id=1):
    if type(camera_id) is not int or camera_id < 1:
        raise ValueError("camera_id must be a positive integer")
    output = Path(output)
    folder = output / "records" / str(camera_id) / "track_completed/v1"
    folder.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 11, 4, 8, tzinfo=timezone.utc)
    training = [
        record(
            number,
            start + timedelta(seconds=30 * (number - 1)),
            left_to_right=number == 100,
            vertical_change=0 if number == 100 else 0.1 if number % 2 else -0.1,
            camera_id=camera_id,
        )
        for number in range(1, 101)
    ]
    evaluation = [
        record(101, start + timedelta(hours=1), camera_id=camera_id),
        record(
            102,
            start + timedelta(hours=1, minutes=1),
            left_to_right=True,
            camera_id=camera_id,
        ),
    ]
    for hour, records in (("08", training), ("09", evaluation)):
        (folder / f"2026-11-04T{hour}.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in records),
            encoding="utf-8",
            newline="\n",
        )
    defaults = json.loads(DEFAULTS.read_text(encoding="utf-8"))["settings"]
    settings = {name: entry["default"] for name, entry in defaults.items()}
    settings["dwell_enabled"] = False
    (output / "settings").mkdir(exist_ok=True)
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
