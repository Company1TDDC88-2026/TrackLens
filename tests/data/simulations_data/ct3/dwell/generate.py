"""Write the fictional Long dwell records and probes in this folder (#297).

Run with `python generate.py`. The output depends only on this file, so two
runs give byte-identical files. See README.md for what each camera holds.
"""

import hashlib
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
LOCAL = ZoneInfo("Europe/Stockholm")
BASELINE_DAY = (2026, 10, 5)
PROBE_DAY = (2026, 10, 12)
TOPIC = "com.axis.scene.object_track.v1"


def local(day, hour, second=0):
    start = datetime(*day, hour, tzinfo=LOCAL) + timedelta(seconds=second)
    return start.astimezone(timezone.utc)


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def track(
    camera, track_id, start, duration, class_type="Human", points=3, last_box=None
):
    end = start + timedelta(seconds=duration)
    times = [start, start + (end - start) / 2, end] if points > 1 else [start]
    path = []
    for index, moment in enumerate(times):
        left = round(0.2 + 0.2 * index, 4)
        box = {"left": left, "top": 0.3, "right": round(left + 0.06, 4), "bottom": 0.52}
        path.append({"t": stamp(moment), "box": box})
    if last_box is not None:
        path[-1]["box"] = last_box
    record_id = hashlib.sha256(
        f"track_completed|1|{camera}|{track_id}".encode()
    ).hexdigest()[:16]
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": record_id,
        "camera_id": camera,
        "published_at": stamp(end + timedelta(seconds=4)),
        "source_topic": TOPIC,
        "payload": {
            "track_id": track_id,
            "start_time": stamp(start),
            "end_time": stamp(end),
            "duration_s": int(duration) if duration == int(duration) else duration,
            "class_type": class_type,
            "class_score": 0.9,
            "classes": [{"type": class_type, "score": 0.9, "attributes": {}}],
            "path": path,
            "frame_track_ids": [],
        },
    }


def ids(camera, kind="8000"):
    number = 0
    while True:
        number += 1
        yield f"00000000-0000-4000-{kind}-{camera:04d}{number:08d}"


def camera_1():
    """Brief fixture: 100 stays of 1-100 s in hours 13-15, all-day 120."""
    new_id, tracks = ids(1), []
    for duration in range(1, 101):
        hour, slot = 13 + (duration - 1) % 3, (duration - 1) // 3
        tracks.append(track(1, next(new_id), local(BASELINE_DAY, hour, slot * 100),
                            duration))
    for index, duration in enumerate([6, 8, 10, 12, 14, 16, 18, 20, 22, 24]):
        hour = 2 if index < 4 else 3 if index < 7 else 4
        tracks.append(track(1, next(new_id), local(BASELINE_DAY, hour, index * 300),
                            duration))
    for index in range(10):
        hour = 8 + index % 3
        tracks.append(track(1, next(new_id), local(BASELINE_DAY, hour, index * 300),
                            20 + 12 * index))
    tracks.append(track(1, next(new_id), local(BASELINE_DAY, 14, 1800), 200,
                        class_type="Head"))
    tracks.append(track(1, next(new_id), local(BASELINE_DAY, 14, 2400), 30, points=1))
    return tracks


def camera_2():
    """Too small: 30 stays over the whole day, below n_min 50."""
    new_id = ids(2)
    return [
        track(2, next(new_id), local(BASELINE_DAY, index % 24, (index // 24) * 900),
              10 + 3 * index)
        for index in range(30)
    ]


def camera_3():
    """Day profile: 20 short stays per night hour, 30 longer stays per day hour."""
    new_id, tracks = ids(3), []
    for hour in range(24):
        night = hour >= 22 or hour <= 5
        count = 20 if night else 30
        for index in range(count):
            duration = 5 + (index * 7) % 26 if night else 20 + (index * 37) % 161
            start = local(BASELINE_DAY, hour, index * (3600 // count))
            tracks.append(track(3, next(new_id), start, duration))
    return tracks


def probes():
    new_id = {camera: ids(camera, "a000") for camera in (1, 2, 3)}
    brief_box = {"left": 0.41, "top": 0.30, "right": 0.47, "bottom": 0.52}
    at_1411 = local(PROBE_DAY, 14, 11 * 60)
    utc = timezone.utc
    return {
        "t1-97_5s-1411": [track(1, "5d1e8b2a-7c44-4f0e-a9b3-2e6f1c0d9a18", at_1411,
                                97.5, last_box=brief_box)],
        "t2-50s-1411": [track(1, next(new_id[1]), at_1411, 50)],
        "t3-95s-1411": [track(1, next(new_id[1]), at_1411, 95)],
        "t4-0310": [track(1, next(new_id[1]), local(PROBE_DAY, 3, 10 * 60), 150)],
        "t5-any": [track(2, next(new_id[2]), at_1411, 500)],
        "t6-2330": [track(3, next(new_id[3]), local(PROBE_DAY, 23, 30 * 60), 45)],
        "t7-dst": [
            track(3, next(new_id[3]), datetime(2026, 10, 24, 22, 30, tzinfo=utc), 20),
            track(3, next(new_id[3]), datetime(2026, 10, 26, 22, 30, tzinfo=utc), 20),
        ],
        "t8-600s": [track(1, next(new_id[1]), at_1411, 600)],
        "t9-skipped": [
            track(1, next(new_id[1]), at_1411, 120, class_type="Head"),
            track(1, next(new_id[1]), at_1411, 120, points=1),
        ],
    }


def write_lines(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(record) + "\n" for record in records)
    path.write_text(text)


def main():
    shutil.rmtree(HERE / "records", ignore_errors=True)
    shutil.rmtree(HERE / "probes", ignore_errors=True)
    for camera, tracks in ((1, camera_1()), (2, camera_2()), (3, camera_3())):
        hours = {}
        for record in sorted(tracks, key=lambda item: item["published_at"]):
            hours.setdefault(record["published_at"][:13], []).append(record)
        folder = HERE / "records" / str(camera) / "track_completed" / "v1"
        for hour, records in hours.items():
            write_lines(folder / f"{hour}.jsonl", records)
    for name, records in probes().items():
        write_lines(HERE / "probes" / f"{name}.jsonl", records)


if __name__ == "__main__":
    main()
