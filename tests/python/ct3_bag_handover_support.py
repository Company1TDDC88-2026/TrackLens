"""Expand fictional observation timelines into normalised frame.v1 records."""

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CT3_SAMPLES = DATA / "samples_data/ct3"
CONFIGURATION = {
    **json.loads(
        (DATA / "expected_results/ct3/bag-handover-defaults.json").read_text()
    )["values"],
    "version": "ct3-bag-handover-test",
}


def load_series(folder, filename):
    return json.loads((CT3_SAMPLES / folder / filename).read_text())


def frame_records(timeline, scenario):
    start = datetime.fromisoformat(timeline["start"])
    times = scenario["at"]
    assert times and times == sorted(set(times))

    frames = {}
    for index, at in enumerate(times, start=1):
        time = (start + timedelta(seconds=at)).isoformat(timespec="microseconds")
        time = time.replace("+00:00", "Z")
        raw_ref = f"1/synthetic-bag-handover.jsonl:{index}"
        detections = []
        ended = []
        for person, track in scenario["persons"].items():
            track_id = timeline["tracks"][person]
            if at == track.get("ends_at"):
                ended.append(track_id)
            first, last = track["seen"]
            if not first <= at <= last or at in track.get("missing_at", []):
                continue
            score = track.get("scores_at", {}).get(str(at), 0.9)
            box = next(box for since, box in reversed(track["boxes"]) if since <= at)
            detections.append(
                {
                    "object_track_id": track_id,
                    "class_type": "Human" if score is not None else None,
                    "class_score": score,
                    "box": dict(timeline["boxes"][box]),
                    "carries_bag": True if at in track.get("bag_at", []) else None,
                }
            )

        frames[at] = {
            "record_type": "frame",
            "schema_version": 1,
            "record_id": sha256(f"frame|1|1|{raw_ref}".encode()).hexdigest()[:16],
            "camera_id": 1,
            "frame_time": time,
            "published_at": time,
            "raw_ref": raw_ref,
            "image": dict(timeline["image"]),
            "detections": detections,
            "ended_track_ids": ended,
        }
    return frames


def bag_changes_by_person(bag_changes, person_a, person_b, meeting_time, now, config):
    """The current test contract associates each reply with its argument position."""
    answers = bag_changes(person_a, person_b, meeting_time, now, config)
    return dict(zip((person_a, person_b), answers, strict=True))


def delayed_handover_frames(case="delayed-transfer"):
    """Expand #1227's fictional delayed-transfer and control timelines."""
    series = load_series("bag-handover-1227", "scenarios.json")
    return series, frame_records(series, series["scenarios"][case])


def delayed_handover_configuration():
    """The independently specified #1227 regression values, not legacy defaults."""
    values = json.loads(
        (DATA / "expected_results/ct3/bag-handover-1227-defaults.json").read_text()
    )["values"]
    return values | {"version": "ct3-1227-regression"}


def sparse_handover_frames(case):
    """Expand #1291's fictional timelines with few bag reports."""
    series = load_series("bag-handover-1291", "scenarios.json")
    scenario = {"at": series["at"], **series["scenarios"][case]}
    return series, frame_records(series, scenario)
