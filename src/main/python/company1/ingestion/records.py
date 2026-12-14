"""Records files: the normaliser's output, handed to Derivation (ADR 0009).

    <records>/<camera_id>/track_completed/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
    <records>/<camera_id>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
    <records>/unknown/<host>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl

The follower runs the normaliser (#114) over the raw store from its start and
keeps following it; --once is the replay. One writer per camera and version
holds <owner>/v<version>.lock, and keeps its raw-store position and
caught_up_at in <owner>/v<version>.state.json next to it.

Consumers follow records with read_records and keep their own cursor. Batch
jobs read only hours for which is_sealed is true.

    python -m company1.ingestion.records --raw data/real/raw --records data/real/records

Each flag falls back to an environment variable: CAMERA_CONFIG, RAW_DIR,
RECORDS_DIR. --config takes one or more camera config files separated by
commas, and every listed camera's records go under its own camera_id; a host in
no listed file is rejected as unknown_camera.
"""

import argparse
import fcntl
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from company1.config import camera_id_for_host, load_cameras, load_settings
from company1.ingestion.normaliser import SCHEMA_VERSION, normalise, raw_files
from company1.ingestion.raw_store import end_unfinished_line

GRACE = timedelta(minutes=10)
CAUGHT_UP_SAVE_S = 5


def hour_of(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")


def owner_dir(records_dir, camera_id, host=None):
    """The folder of one writer: the camera's, or the unknown host's."""
    if camera_id is None:
        return Path(records_dir) / "unknown" / host
    return Path(records_dir) / str(camera_id)


def complete_lines(path, offset=0):
    """The complete lines from offset on, and the offset after the last one.
    A half-written last line is left for later."""
    with open(path, "rb") as f:
        f.seek(offset)
        chunk = f.read()
    end = chunk.rfind(b"\n") + 1
    return chunk[:end].decode("utf-8").split("\n")[:-1], offset + end


def load_state(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {"lines": {}, "caught_up_at": None}


def save_state(path, state):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(path)


class RecordWriter:
    """Appends records and rejections to their hour files, flushed per line.
    clock() gives the current UTC time."""

    def __init__(self, records_dir, clock):
        self.records_dir = Path(records_dir)
        self.clock = clock
        self.locks = {}

    def lock(self, owner, version):
        """Hold the lock of one camera (or unknown host) and version, or exit."""
        path = owner / f"v{version}.lock"
        if path in self.locks:
            return
        owner.mkdir(parents=True, exist_ok=True)
        f = open(path, "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            f.close()
            raise SystemExit(f"another writer holds {path}") from None
        self.locks[path] = f

    def write_record(self, record):
        owner = owner_dir(self.records_dir, record["camera_id"])
        self.write(owner, "track_completed", record)

    def write_rejection(self, rejection):
        owner = owner_dir(self.records_dir, rejection["camera_id"], rejection["host"])
        self.write(owner, "rejections", rejection)

    def write(self, owner, kind, item):
        version = item["schema_version"]
        self.lock(owner, version)
        folder = owner / kind / f"v{version}"
        folder.mkdir(parents=True, exist_ok=True)
        now = self.clock()
        hour = (item["published_at"] or hour_of(now))[:13]
        hour = min(hour, hour_of(now + GRACE))  # a camera clock running ahead
        # never before the current file, so a later file seals an hour.
        # ponytail: an hour sealed only by caught_up_at is not checked here, so
        # a message more than 10 min late can still land in it (needs a camera
        # clock 10 min behind; NFR-003 keeps it within 1 s)
        current = max((p.stem for p in folder.glob("*.jsonl")), default=hour)
        path = folder / f"{max(hour, current)}.jsonl"
        end_unfinished_line(path)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(item) + "\n")

    def close(self):
        for f in self.locks.values():
            f.close()
        self.locks.clear()


def read_records(records_dir, camera_id, schema_version, cursor=None):
    """(record, cursor) for every complete record after cursor, in arrival
    order. A cursor is (file name, complete lines read from it): save the last one
    and pass it back to resume. Drop repeats by record_id."""
    folder = owner_dir(records_dir, camera_id) / "track_completed"
    folder = folder / f"v{schema_version}"
    start, done = cursor or ("", 0)
    if start and not (folder / start).is_file():
        raise ValueError(f"cursor file is missing: {folder / start}")
    for path in sorted(folder.glob("*.jsonl")):
        if path.name < start:
            continue
        skip = done if path.name == start else 0
        number = 0
        with open(path, "rb") as source:
            # A poll consumes the file as opened, not an indefinitely growing
            # append. Keep the public cursor in complete physical lines.
            end = os.fstat(source.fileno()).st_size
            while source.tell() < end:
                line = source.readline(end - source.tell())
                if not line.endswith(b"\n"):
                    break
                number += 1
                if number <= skip:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    logging.getLogger(__name__).warning(
                        "skipped invalid JSON in %s at line %s", path, number
                    )
                    continue
                yield record, (path.name, number)
        if number < skip:
            raise ValueError(f"{path} has fewer records than its cursor ({skip})")


def is_sealed(records_dir, camera_id, schema_version, hour, now):
    """True once no more records go into the hour's file: a later hour's file
    exists, or the writer was caught up more than 10 min after the hour ended.
    A stopped writer must not seal by the clock, so only caught_up_at counts,
    not now."""
    owner = owner_dir(records_dir, camera_id)
    folder = owner / "track_completed" / f"v{schema_version}"
    if any(p.stem > hour for p in folder.glob("*.jsonl")):
        return True
    caught_up_at = load_state(owner / f"v{schema_version}.state.json")["caught_up_at"]
    if caught_up_at is None:
        return False
    end = datetime.fromisoformat(f"{hour}:00+00:00") + timedelta(hours=1)
    return datetime.fromisoformat(caught_up_at) > end + GRACE


def offset_after(path, count):
    """The byte offset after the first count lines of a raw file."""
    data = path.read_bytes()
    if data.count(b"\n") < count:
        raise ValueError(f"raw file {path} is shorter than its saved position {count}")
    offset = 0
    for _ in range(count):
        offset = data.index(b"\n", offset) + 1
    return offset


def follower_for(writer, records_dir, cameras, host):
    """Lock the host's writer, then load its state."""
    owner = owner_dir(records_dir, camera_id_for_host(cameras, host), host)
    writer.lock(owner, SCHEMA_VERSION)
    state_path = owner / f"v{SCHEMA_VERSION}.state.json"
    return state_path, load_state(state_path), {}


def follow_file(writer, raw, host, path, cameras, follower):
    """Normalise a raw file's new complete lines. True if there were any."""
    state_path, state, offsets = follower
    name = path.relative_to(raw).as_posix()
    done = state["lines"].get(name, 0)
    if name not in offsets:
        offsets[name] = offset_after(path, done)
    if path.stat().st_size == offsets[name]:
        return False
    lines, offsets[name] = complete_lines(path, offsets[name])
    for number, line in enumerate(lines, start=done + 1):
        kind, item = normalise(line, host, cameras, f"{name}:{number}")
        (writer.write_record if kind == "record" else writer.write_rejection)(item)
    if not lines:
        return False
    # a crash before this save re-appends these lines; consumers drop them by id
    state["lines"][name] = done + len(lines)
    save_state(state_path, state)
    return True


def follow(raw_dir, records_dir, cameras, interval=0.1, once=False):
    """Normalise the raw store into records files from its start, then keep
    following it. once=True is the replay: catch up, then return."""
    raw = Path(raw_dir)
    writer = RecordWriter(records_dir, lambda: datetime.now(timezone.utc))
    followers = {}  # host -> (state path, state, {raw file: byte offset})
    caught_up_saved = {}  # host -> monotonic time caught_up_at was last saved
    try:
        while True:
            wrote = {}
            for host, path in raw_files(raw) if raw.is_dir() else ():
                if host not in followers:
                    followers[host] = follower_for(writer, records_dir, cameras, host)
                new = follow_file(writer, raw, host, path, cameras, followers[host])
                wrote[host] = new or wrote.get(host, False)
            now = datetime.now(timezone.utc)
            for host, (state_path, state, _) in followers.items():
                last = caught_up_saved.get(host, -CAUGHT_UP_SAVE_S)
                due = once or time.monotonic() - last >= CAUGHT_UP_SAVE_S
                if not wrote.get(host) and due:
                    state["caught_up_at"] = now.isoformat()
                    save_state(state_path, state)
                    caught_up_saved[host] = time.monotonic()
            if any(wrote.values()):
                continue
            if once:
                return
            time.sleep(interval)
    finally:
        writer.close()


def main():
    settings = load_settings(os.environ)
    parser = argparse.ArgumentParser(description="Follow the raw store into records")
    parser.add_argument("--config", default=settings.camera_config)
    parser.add_argument("--raw", default=settings.raw_dir)
    parser.add_argument("--records", default=settings.records_dir)
    parser.add_argument(
        "--interval", type=float, default=0.1, help="seconds between polls"
    )
    parser.add_argument("--once", action="store_true", help="exit after catching up")
    args = parser.parse_args()

    print(f"following {args.raw} into {args.records}, schema v{SCHEMA_VERSION}")
    cameras = load_cameras(args.config)
    follow(args.raw, args.records, cameras, args.interval, args.once)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
