"""Event store loader: follow the micro_event files the detectors write and
insert them into PostgreSQL. Runs next to the watcher as its own process.

    python -m company1.store.load --derived data/real/derived

An event_id already in the table is left alone, so reading a file again never
duplicates rows or overwrites a clip_path the clip service filled in. How far
each file has been read is kept in the load_progress table, committed together
with the rows, so wiping the database also resets progress. --once exits after
catching up.

Only one loader may write to an event store at a time, because the API's
notification feed pages on micro_event.seq (docs/decisions/0007). A second
loader against the same database exits instead of starting.

Two kinds of file are loaded (data model 01, section 9.5), told apart by name:

    <event_type>.<detector>.jsonl  a detector's snapshot, detector rule or
                                   statistical, replaced whole on every publish
    YYYY-MM-DDTHH.jsonl            the watcher's hourly file, appended to

A snapshot is read whole and checked before anything changes: one bad or
unfinished line rejects it, and its rows and progress stay as they were. An
hourly file is read on from where it stopped: a bad line is skipped, and a
half-written last line waits. A file with any other name is not loaded.

A file counts as unchanged while its mtime and size are the ones saved. When an
hourly file's mtime moves, the part already read is hashed again; if that no
longer matches, the file was rewritten (the watcher replayed it) and is read
from the start. The hourly kind goes when the watcher publishes snapshots.

Each flag falls back to an environment variable: DERIVED_DIR, LOAD_INTERVAL_S.
The database comes from DATABASE_URL, see company1.store.db.
"""

import argparse
import hashlib
import json
import os
import re
import time
from contextlib import ExitStack, contextmanager
from itertools import batched
from pathlib import Path

from psycopg.types.json import Jsonb

from company1.store.db import connect

INSERT = """
INSERT INTO micro_event (
    event_id, camera_id, object_track_id, event_type, event_time, bounding_box,
    class_type, zone_id, related_track_id, attributes, clip_path, clip_start_time,
    config_version, detector, anomaly, schema_version, source_file
) VALUES (
    %(event_id)s, %(camera_id)s, %(object_track_id)s, %(event_type)s,
    %(event_time)s, %(bounding_box)s, %(class_type)s, %(zone_id)s,
    %(related_track_id)s, %(attributes)s, %(clip_path)s, %(clip_start_time)s,
    %(config_version)s, %(detector)s, %(anomaly)s, %(schema_version)s,
    %(source_file)s
)
ON CONFLICT (event_id) DO NOTHING
"""

SAVE_PROGRESS = """
INSERT INTO load_progress (path, byte_offset, mtime_ns, read_sha256)
VALUES (%s, %s, %s, %s)
ON CONFLICT (path) DO UPDATE SET
    byte_offset = EXCLUDED.byte_offset,
    mtime_ns = EXCLUDED.mtime_ns,
    read_sha256 = EXCLUDED.read_sha256,
    updated_at = now()
"""

UNREAD = (0, 0, hashlib.sha256().hexdigest())

SNAPSHOT = re.compile(r"[a-z_]+\.(rule|statistical)\.jsonl")
HOURLY = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}\.jsonl")

# ponytail: grows by one entry per distinct message for the process's life
reported = set()

# advisory lock key reserved for the loader; any fixed number works
LOADER_LOCK = 7_431_100_001


def row(event, source_file=None):
    anomaly = event.get("anomaly")
    return {
        "event_id": event["event_id"],
        "camera_id": event["camera_id"],
        "object_track_id": event["object_track_id"],
        "event_type": event["event_type"],
        "event_time": event["event_time"],
        "bounding_box": Jsonb(event["bounding_box"]),
        "class_type": event.get("class_type"),
        "zone_id": event.get("zone_id"),
        "related_track_id": event.get("related_track_id"),
        "attributes": Jsonb(event.get("attributes") or {}),
        "clip_path": event.get("clip_path"),
        "clip_start_time": event.get("clip_start_time"),
        "config_version": event["config_version"],
        "detector": event.get("detector"),
        "anomaly": None if anomaly is None else Jsonb(anomaly),
        "schema_version": event.get("schema_version"),
        "source_file": source_file,
    }


def hash_prefix(f, length):
    digest = hashlib.sha256()
    while length > 0:
        block = f.read(min(length, 1 << 20))
        if not block:
            break
        digest.update(block)
        length -= len(block)
    return digest


def claim(conn):
    """Take the loader lock for this database. Held until the connection
    closes, so a crashed loader never leaves it behind."""
    return conn.execute("SELECT pg_try_advisory_lock(%s)", (LOADER_LOCK,)).fetchone()[0]


def once(log, key, message):
    """Log message once per key, so the polling loop doesn't repeat it."""
    if (key, message) not in reported:
        reported.add((key, message))
        log(message)


def read_hourly(src, offset, read_sha256, log):
    """The complete lines added since offset, from the start if the part
    already read changed. Returns (rows, new offset, digest)."""
    with open(src, "rb") as f:
        digest = hash_prefix(f, offset)
        if f.tell() != offset or digest.hexdigest() != read_sha256:
            if offset:
                log(f"{src.name} was rewritten, reading it again")
            offset = 0
            digest = hashlib.sha256()
            f.seek(0)
        chunk = f.read()
    end = chunk.rfind(b"\n") + 1  # leave a half-written last line for later
    digest.update(chunk[:end])
    rows = []
    for line in chunk[:end].splitlines():
        if not line.strip():
            continue
        try:
            rows.append(row(json.loads(line), src.name))
        except (ValueError, KeyError, TypeError) as error:
            log(f"skipped bad event line in {src.name}: {error!r}")
    return rows, offset + end, digest.hexdigest()


@contextmanager
def snapshot_source(src):
    """Validate the entire snapshot before SQL, holding its inode for both passes."""
    with open(src, "rb") as source:
        stat = os.fstat(source.fileno())
        digest, count = hashlib.sha256(), 0
        for number, line in enumerate(source, 1):
            if not line.endswith(b"\n"):
                raise ValueError("the last line is unfinished")
            digest.update(line)
            if not line.strip():
                continue
            try:
                row(json.loads(line), src.name)
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"line {number}: {error!r}") from error
            count += 1
        source.seek(0)
        yield source, stat, digest.hexdigest(), count


def snapshot_rows(source, name):
    for line in source:
        if line.strip():
            yield row(json.loads(line), name)


def read_snapshot(src):
    """Materialized snapshot for callers inspecting rows; the loader streams."""
    with snapshot_source(src) as (source, stat, digest, _):
        return list(snapshot_rows(source, src.name)), stat.st_size, digest


def step(conn, derived, log=print):
    """Load every detector file that changed since last time. Returns how many
    new rows went in. conn must be in autocommit mode."""
    inserted = 0
    progress = {
        path: rest
        for path, *rest in conn.execute(
            "SELECT path, byte_offset, mtime_ns, read_sha256 FROM load_progress"
        )
    }
    for src in sorted((derived / "micro_event").glob("*.jsonl")):
        key = str(src.resolve())
        snapshot = SNAPSHOT.fullmatch(src.name)
        if not snapshot and not HOURLY.fullmatch(src.name):
            once(log, key, f"not loading {src.name}: not a detector file name")
            continue
        offset, mtime, read_sha256 = progress.get(key, UNREAD)
        stat = src.stat()
        if stat.st_mtime_ns == mtime and stat.st_size == offset:
            continue
        with ExitStack() as stack:
            if snapshot:
                try:
                    source, stat, digest, count = stack.enter_context(
                        snapshot_source(src)
                    )
                except ValueError as error:
                    once(log, (key, stat.st_mtime_ns), f"rejected {src.name}: {error}")
                    continue
                end = stat.st_size
                rows = snapshot_rows(source, src.name)
            else:
                rows, end, digest = read_hourly(src, offset, read_sha256, log)
                count = len(rows)
            with conn.transaction():
                with conn.cursor() as cur:
                    new = 0
                    for batch in batched(rows, 256):
                        cur.executemany(INSERT, batch)
                        new += max(cur.rowcount, 0)
                    cur.execute(SAVE_PROGRESS, (key, end, stat.st_mtime_ns, digest))
        inserted += new
        if count:
            log(f"{src.name}  {count} events read, {new} new")
    return inserted


def main():
    parser = argparse.ArgumentParser(description="Load micro_events into PostgreSQL")
    env = os.environ.get
    parser.add_argument("--derived", default=env("DERIVED_DIR", "data/real/derived"))
    parser.add_argument(
        "--interval",
        type=float,
        default=float(env("LOAD_INTERVAL_S", "0.1")),
        help="seconds between checks for new events",
    )
    parser.add_argument("--once", action="store_true", help="exit after catching up")
    args = parser.parse_args()

    derived = Path(args.derived)
    with connect(autocommit=True) as conn:
        if not claim(conn):
            raise SystemExit(
                f"another loader is already writing to {conn.info.dbname}; "
                "stop it first, see docs/decisions/0007-single-loader.md"
            )
        print(
            f"loading {derived / 'micro_event'} into {conn.info.dbname} "
            f"every {args.interval}s"
        )
        while True:
            step(conn, derived)
            if args.once:
                break
            time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
