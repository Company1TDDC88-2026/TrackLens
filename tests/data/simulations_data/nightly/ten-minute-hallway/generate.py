"""Generate the fictional ten-minute hallway stream and its expected events (#661).

    python tests/data/simulations_data/nightly/ten-minute-hallway/generate.py --out DIR
        [--tracks-per-s 0.2] [--cameras 1] [--run-s 600]

Writes DIR/stream.jsonl (camera 1), DIR/stream-<id>.jsonl (cameras 2..N), one
DIR/camera-<id>.json per camera and DIR/expected-events.json for every camera.
The load options (#1193) default to the stream the performance suite replays.
The output depends only on this file, the saved replay rule and the replay
camera: no recording is read and nothing is random. The expected events come
from the stream's own geometry, never from the detector.
"""

import argparse
import json
import math
import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
RULE = ROOT / "tests/data/samples_data/replay/hallway-rule.json"
CAMERA = ROOT / "tests/data/samples_data/replay/camera.json"
TOPIC = "com.axis.scene.object_track.v1"
# deploy.shifted moves only timestamps on this date
FIRST_START = datetime(2026, 9, 25, 13, 0, 0, tzinfo=UTC)
STEPS = 40  # 4 s at 10 Hz: 41 path points
STEP_S = 0.1
ARRIVAL_DELAY_S = 0.3
X_FROM, X_STEP = 0.10, 0.02  # box centre walks 0.10 -> 0.90 or back
ROW_CENTRES = (0.2, 0.5, 0.8)  # one row of the 3 x 4 rule grid each
HALF_WIDTH, HALF_HEIGHT = 0.06, 0.15  # an upright person


def stamp(moment, digits=6):
    text = moment.isoformat(timespec="microseconds").replace("+00:00", "")
    return text[: len(text) - 6 + digits] + "Z"


def track_id(k, part=0, camera=0):
    """camera is the 0-based camera index; camera 0 keeps the original ids."""
    return f"00000000-0000-4000-{8000 + camera:04d}-{2 * k + 1 + part:012d}"


def wrong_way(k):
    """Every 4th track walks left to right: column 1 then column 3."""
    return k % 4 == 3


def box(x, y):
    return {
        "bottom": round(y + HALF_HEIGHT, 4),
        "left": round(x - HALF_WIDTH, 4),
        "right": round(x + HALF_WIDTH, 4),
        "top": round(y - HALF_HEIGHT, 4),
    }


def track(k, every_s, camera=0):
    start = FIRST_START + timedelta(seconds=k * every_s)
    y = ROW_CENTRES[k % len(ROW_CENTRES)]
    path = []
    for i in range(STEPS + 1):
        step = i if wrong_way(k) else STEPS - i
        path.append(
            {
                "bounding_box": box(X_FROM + X_STEP * step, y),
                "timestamp": stamp(start + timedelta(seconds=i * STEP_S)),
            }
        )
    end = start + timedelta(seconds=STEPS * STEP_S)
    return {
        "jsonrpc": "2.0",
        "method": "data-hub_v1:topicSample",
        "params": {
            "topic": TOPIC,
            "timestamp": stamp(end + timedelta(seconds=ARRIVAL_DELAY_S), 3),
            "data": {
                "channel_id": 1,
                "classes": [{"type": "Human", "score": 0.9}],
                "duration": STEPS * STEP_S,
                "end_time": stamp(end),
                "id": track_id(k, camera=camera),
                "parts": [{"object_track_id": track_id(k, part=1, camera=camera)}],
                "path": path,
                "start_time": stamp(start),
            },
        },
    }


def track_count(every_s, run_s):
    """Every track that arrives before run_s, one starting every every_s."""
    k = 0
    while k * every_s + STEPS * STEP_S + ARRIVAL_DELAY_S < run_s:
        k += 1
    return k


def camera_config(camera_id):
    """The replay camera under camera_id; camera 1 keeps the replay host."""
    config = json.loads(CAMERA.read_text())
    if camera_id != 1:
        name, domain = config["host"].split(".", 1)
        config["host"] = f"{name}-{camera_id}.{domain}"
    return {**config, "camera_id": camera_id}


def column(position):
    centre = (position["bounding_box"]["left"] + position["bounding_box"]["right"]) / 2
    return min(int(centre * 4), 3)


def expected_event(message, config_version, camera_id=1):
    """The rule's event: the first point in column 3 after a point in column 1."""
    from company1.derivation.geometry import centre, heading
    from company1.store.event_id import event_id

    data = message["params"]["data"]
    path = data["path"]
    columns = [column(position) for position in path]
    first = columns.index(1)
    point = path[columns.index(3, first)]
    event = {
        "camera_id": camera_id,
        "object_track_id": data["id"],
        "event_type": "wrong_direction",
        "detector": "rule",
        "anomaly": None,
        "schema_version": 1,
        "event_time": point["timestamp"],
        "bounding_box": dict(point["bounding_box"]),
        "class_type": "Human",
        "zone_id": None,
        "attributes": {
            "heading_degrees": round(
                heading(
                    centre(path[0]["bounding_box"]), centre(path[-1]["bounding_box"])
                ),
                1,
            )
            % 360
        },
        "config_version": config_version,
    }
    ids = ("camera_id", "object_track_id", "event_type", "detector", "zone_id")
    return {
        "event_id": event_id(
            **{key: event[key] for key in ids},
            event_time=event["event_time"],
            schema_version=event["schema_version"],
            config_version=config_version,
        ),
        **event,
    }


def rule_version(camera_id=1):
    """The version the replay's rule store gives the hallway rule of camera_id."""
    from company1.rules.config import ConfigurationStore

    os.environ.setdefault("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    rule = json.loads(RULE.read_text())
    rule.pop("camera_id")
    with tempfile.TemporaryDirectory() as rules:
        store = ConfigurationStore()
        store.dir = Path(rules) / "default"
        return store.save(camera_id, "wrong_direction", rule)


def generate(out, tracks_per_s=0.2, cameras=1, run_s=600):
    out.mkdir(parents=True, exist_ok=True)
    every_s = 1 / tracks_per_s
    tracks = track_count(every_s, run_s)
    events = []
    for camera in range(cameras):
        camera_id = camera + 1
        messages = [track(k, every_s, camera) for k in range(tracks)]
        version = rule_version(camera_id)
        events += [
            expected_event(message, version, camera_id)
            for k, message in enumerate(messages)
            if wrong_way(k)
        ]
        stream = "stream.jsonl" if camera_id == 1 else f"stream-{camera_id}.jsonl"
        (out / stream).write_text(
            "".join(json.dumps(m, separators=(",", ":")) + "\n" for m in messages)
        )
        (out / f"camera-{camera_id}.json").write_text(
            json.dumps(camera_config(camera_id), indent=2) + "\n"
        )
    (out / "expected-events.json").write_text(json.dumps(events, indent=2) + "\n")


def positive(kind):
    """An argparse type: a finite number above zero, or exit code 2."""

    def parse(text):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
        if not (math.isfinite(value) and value > 0):
            raise argparse.ArgumentTypeError(
                f"must be a finite number above zero: {text!r}"
            )
        return value

    return parse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tracks-per-s", type=positive(float), default=0.2)
    parser.add_argument("--cameras", type=positive(int), default=1)
    parser.add_argument("--run-s", type=positive(float), default=600)
    args = parser.parse_args()
    shortest = STEPS * STEP_S + ARRIVAL_DELAY_S
    if args.run_s <= shortest:
        parser.error(f"argument --run-s: must be above {shortest:g} s, one track")
    generate(args.out, args.tracks_per_s, args.cameras, args.run_s)


if __name__ == "__main__":
    main()
