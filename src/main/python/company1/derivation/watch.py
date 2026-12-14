"""Live derivation: follow the track_completed records (#125) of every camera
in CAMERA_CONFIG and run enabled Wrong way for the record's camera on it
(company1.derivation.rules, #283).
Every camera's events go to the same event files (AD-19), one snapshot per rule
type, <out>/micro_event/<event_type>.rule.jsonl, replaced whole and never
appended to (data model 01, section 9.4). Runs next to the records follower as
its own process.

    python -m company1.derivation.watch --records data/real/records --out data/real/derived

Progress is saved in <out>/watch_state.json: per camera_id, the watcher's own
records cursor and the record ids of the last two records files, so a restart
resumes where it stopped and a repeated record_id is dropped (data model 5.3).
A camera added to the list later starts from its first record. A new --out
(or deleting that file) replays everything. --once exits after catching up.
An error in one camera is logged with its camera_id and the others go on. A
record whose rule evaluation fails is logged with its record_id and skipped,
so the camera moves on and no event is written twice.
A snapshot keeps every line already published and adds the new ones, so a
changed or deleted rule affects only later tracks (ADR 0016). Progress is saved
after publishing: a failed publish leaves the file and the progress as they
were and the next check retries, and a replayed event is not added twice. A
snapshot that cannot be read whole is never replaced.
A byte-offset checkpoint from the raw-store watcher is refused, and so is the
old single-cursor state when more than one camera is listed: use a new --out
and replay. With one camera listed, the old state is that camera's cursor.

Tailgating moved to the frame rules process (#1239, ADR 0021, update of
2026-11-30). A state saved before that still holds window_from, the tailgating
window's position; it is ignored and left out when the state is saved again.

A camera without a saved rule produces no events. Rules must be saved through
Admin; starting or restarting the watcher never creates or replaces a rule.

Each flag falls back to an environment variable, so containers can be set up
from a ConfigMap: CAMERA_CONFIG, RECORDS_DIR, DERIVED_DIR, WATCH_INTERVAL_S.
Rules are read from RULES_DIR (company1.rules.config).
"""

import argparse
import json
import logging
import os
import time
from pathlib import Path

from company1.config import load_cameras, load_settings
from company1.derivation import rules
from company1.ingestion import records
from company1.ingestion.normaliser import SCHEMA_VERSION
from company1.rules.config import ConfigurationStore
from company1.statistics.direction import track_heading


def load_state(path, camera_ids):
    """Each camera's {"camera_id", "cursor", "seen"}, by camera_id. The old
    single-cursor state belongs to the one listed camera."""
    try:
        state = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    if "cameras" in state:
        return {entry["camera_id"]: entry for entry in state["cameras"]}
    if "cursor" not in state:
        raise ValueError(
            f"{path} is a byte-offset checkpoint from the raw-store watcher; "
            "use a new --out and replay from the records"
        )
    if len(camera_ids) > 1:
        raise ValueError(
            f"{path} holds one cursor without a camera_id, and CAMERA_CONFIG "
            f"lists {len(camera_ids)} cameras; use a new --out and replay from "
            "the records"
        )
    return {camera_ids[0]: {"camera_id": camera_ids[0], **state}}


def describe(record, events):
    payload = record["payload"]
    direction = track_heading(record)
    direction = "    -" if direction is None else f"{direction:4.0f}°"
    return (
        f"{payload['end_time'][11:19]}  {payload['class_type'] or '?':5}  "
        f"{payload['duration_s']:5.1f}s  heading {direction}  "
        f"{', '.join(event['event_type'] for event in events) or 'ok'}"
    )


def published_lines(path):
    """The snapshot's lines and their event ids, or raises ValueError."""
    lines = path.read_bytes().splitlines(keepends=True) if path.exists() else []
    identities = set()
    for line in lines:
        if not line.endswith(b"\n"):
            raise ValueError(f"{path} ends with an unfinished line")
        identities.add(json.loads(line)["event_id"])
    if len(identities) != len(lines):
        raise ValueError(f"{path} repeats an event id")
    return lines, identities


def replace_snapshot(final, data):
    """Replace the file whole, as data model 01, section 9.4 asks."""
    tmp = final.with_name(f"{final.name}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    fd = os.open(final.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(events_dir, events, *, filename=None):
    """Add events to an explicit snapshot or their legacy rule-type files."""
    by_file = {}
    for event in events:
        destination = (
            filename if filename is not None else f"{event['event_type']}.rule.jsonl"
        )
        by_file.setdefault(destination, []).append(event)
    for destination, typed in by_file.items():
        path = events_dir / destination
        lines, published = published_lines(path)
        published_tracks = None
        if destination == "high_speed.rule.jsonl":
            # A replay under different settings can produce a new ID for an
            # already published track, including with a pre-#1015 checkpoint.
            published_tracks = {
                (event["camera_id"], event["object_track_id"])
                for event in map(json.loads, lines)
            }
        new = []
        for event in typed:
            if event["event_id"] not in published:
                if published_tracks is not None:
                    track = (event["camera_id"], event["object_track_id"])
                    if track in published_tracks:
                        continue
                    published_tracks.add(track)
                published.add(event["event_id"])
                new.append((json.dumps(event) + "\n").encode())
        if new:
            replace_snapshot(path, b"".join(lines + new))


def step(records_dir, out, camera_id, store, log=print):
    """Process every complete record of the camera not seen before. Returns how
    many were read."""
    state_path = out / "watch_state.json"
    state = load_state(state_path, [camera_id])
    entry = state.get(camera_id, {"cursor": None, "seen": {}})
    cursor, seen = entry["cursor"], entry["seen"]
    known = {record_id for ids in seen.values() for record_id in ids}
    events_dir = out / "micro_event"
    events_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    pending = []
    for record, cursor in records.read_records(
        records_dir, camera_id, SCHEMA_VERSION, cursor
    ):
        count += 1
        if record["record_id"] in known:
            continue
        known.add(record["record_id"])
        seen.setdefault(cursor[0], []).append(record["record_id"])
        try:
            events = rules.evaluate_track(record, store)
        except Exception:
            # retrying would stop the camera at this record for good
            logging.getLogger(__name__).exception(
                "camera %s: skipped record %s", camera_id, record["record_id"]
            )
            continue
        pending.extend(events)
        log(describe(record, events))
    if not count:
        return 0
    publish(events_dir, pending)
    # ponytail: a crash between publishing and saving state re-reads those
    # records on restart; publish drops the events already in the snapshot.
    # A crashed follower re-appends into the current or next hour file, so the
    # ids of the last two files are enough to drop its repeats.
    seen = {name: seen[name] for name in sorted(seen)[-2:]}
    state[camera_id] = {"camera_id": camera_id, "cursor": cursor, "seen": seen}
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"cameras": list(state.values())}))
    tmp.replace(state_path)
    return count


def main():
    settings = load_settings(os.environ)
    parser = argparse.ArgumentParser(description="Live rule derivation")
    env = os.environ.get
    parser.add_argument("--config", default=settings.camera_config)
    parser.add_argument("--records", default=settings.records_dir)
    parser.add_argument("--out", default=env("DERIVED_DIR", "data/real/derived"))
    parser.add_argument(
        "--interval",
        type=float,
        default=float(env("WATCH_INTERVAL_S", "0.1")),
        help="seconds between checks for new records",
    )
    parser.add_argument("--once", action="store_true", help="exit after catching up")
    args = parser.parse_args()

    camera_ids = [camera.camera_id for camera in load_cameras(args.config)]
    records_dir, out = Path(args.records), Path(args.out)
    load_state(out / "watch_state.json", camera_ids)
    store = ConfigurationStore()
    for camera_id in camera_ids:
        print(
            f"watching {records_dir / str(camera_id)}/track_completed/"
            f"v{SCHEMA_VERSION} every {args.interval}s"
        )
    while True:
        for camera_id in camera_ids:
            try:
                step(records_dir, out, camera_id, store)
            except Exception:
                logging.getLogger(__name__).exception(
                    "camera %s: rule evaluation failed", camera_id
                )
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
