"""Frame metadata outside the raw store (ADR 0018).

append(frames_dir, camera_id, line, now) writes unchanged text to
<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl and returns its path.
Files start every 10 s, using the capture computer's UTC clock. A clock
rollback keeps the newest file, including after a restart.

Capture prunes at startup and every 10 s. Files older than 590 s by their
names are deleted, leaving a 10 s margin for the 600 s retention limit.

Detectors follow one camera's folder with

    read_frames(frames_dir, camera, cursor=None)

which yields (kind, item, cursor) for every complete line after cursor and
returns at the end of what is on disk. kind is "frame" (a frame record, data
model 02, section 12.2), "rejection" (section 12.3, item 1) or "gap", whose
item is the name of a frame file deleted before it was read to the end. A
cursor is (file name, complete lines read); None starts at the oldest file.
Pass back the last cursor yielded to resume.

replay(lines, frames_dir, camera, now) writes frame messages unchanged through
append, in order without pacing, and returns the paths written. now is a
function giving the computer's UTC time. The whole batch is checked before
writing; cameras configured for live frame capture are refused.

    python -m company1.ingestion.frame_buffer replay <file> --camera <id>

CAMERA_CONFIG selects the camera configs and FRAMES_DIR the output folder.
"""

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from company1.config import load_cameras, load_settings
from company1.ingestion.normaliser import normalise_frame
from company1.ingestion.raw_store import end_unfinished_line
from company1.ingestion.records import complete_lines
from company1.video import buffer

FILE_NAME = re.compile(r"[0-9]{8}T[0-9]{6}\.[0-9]{6}Z\.jsonl")
TIME_FORMAT = "%Y%m%dT%H%M%S.%fZ.jsonl"
KEEP_S = 600
PRUNE_INTERVAL_S = 10
FRAME_TOPIC = "com.axis.scene.frame.v1"
UPLOAD_GAP_SUFFIX = ".gap"


def append(frames_dir, camera_id, line, now):
    folder = Path(frames_dir) / str(camera_id)
    now = now.astimezone(timezone.utc)
    path = folder / now.strftime(TIME_FORMAT)
    latest = max(
        (p for p in folder.glob("*.jsonl") if FILE_NAME.fullmatch(p.name)),
        default=None,
    )
    if latest is not None:
        started = datetime.strptime(latest.name, TIME_FORMAT).replace(
            tzinfo=timezone.utc
        )
        if (now - started).total_seconds() < 10:
            path = latest
    path.parent.mkdir(parents=True, exist_ok=True)
    end_unfinished_line(path)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(line.rstrip("\n") + "\n")
    return path


def prune(frames_dir, now):
    """Delete expired frame files across camera folders; never wait for readers."""

    def age(path):
        if not FILE_NAME.fullmatch(path.name):
            return 0
        try:
            started = datetime.strptime(path.name, TIME_FORMAT).replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return 0
        return (now - started).total_seconds()

    return buffer.prune(
        Path(frames_dir),
        KEEP_S - PRUNE_INTERVAL_S,
        now,
        patterns=("*/*.jsonl",),
        age=age,
    )


def read_frames(frames_dir, camera, cursor=None, *, upload_gaps=False):
    """(kind, item, cursor) for every line of the camera's frame files after
    cursor, in file and line order (see the module docstring). A lost file
    gives one gap, whose cursor resumes at the next file. With upload_gaps,
    also report staging refusal markers before the next available frame file."""
    folder = Path(frames_dir) / str(camera.camera_id)
    names = sorted(
        p.name for p in folder.glob("*.jsonl") if FILE_NAME.fullmatch(p.name)
    )

    if upload_gaps and names:
        # Keep the cursor on actual frames until there is a file to advance to.
        # A retry can still append to the last frame file before then.
        last_frame_file = names[-1]
        names.extend(
            p.name
            for p in folder.glob(f"*.jsonl{UPLOAD_GAP_SUFFIX}")
            if p.name < last_frame_file
            and FILE_NAME.fullmatch(p.name.removesuffix(UPLOAD_GAP_SUFFIX))
        )
        names.sort()

    def after(i):
        return (names[i + 1], 0) if i + 1 < len(names) else None

    start, done = cursor or (None, 0)
    if start is not None and start not in names:
        yield "gap", start, after(-1)  # pruned: go on from the oldest file
        start, done = None, 0
    for i, name in enumerate(names):
        if start is not None and name < start:
            continue
        if name.endswith(UPLOAD_GAP_SUFFIX):
            yield "gap", name, after(i)
            continue
        skip = done if name == start else 0
        try:
            lines, _ = complete_lines(folder / name)
        except FileNotFoundError:  # deleted after it was listed
            yield "gap", name, after(i)
            continue
        if len(lines) < skip:
            raise ValueError(
                f"{folder / name} has fewer lines than its cursor ({skip})"
            )
        for number, line in enumerate(lines[skip:], start=skip + 1):
            raw_ref = f"{camera.camera_id}/{name}:{number}"
            kind, item = normalise_frame(line, camera, raw_ref)
            yield kind, item, (name, number)


def replay(lines, frames_dir, camera, now):
    """Validate the whole batch, then append unchanged lines without pacing."""
    if FRAME_TOPIC in camera.capture_topics:
        raise ValueError(f"camera {camera.camera_id} is configured for live frames")
    lines = list(lines)
    for line in lines:
        message = json.loads(line)
        params = message.get("params") if isinstance(message, dict) else None
        if not isinstance(params, dict) or params.get("topic") != FRAME_TOPIC:
            raise ValueError(f"replay accepts only {FRAME_TOPIC} messages")
    return [append(frames_dir, camera.camera_id, line, now()) for line in lines]


def main():
    parser = argparse.ArgumentParser(description="Frame metadata buffer")
    commands = parser.add_subparsers(required=True)
    command = commands.add_parser(
        "replay", help="Replay frame messages without a camera"
    )
    command.add_argument("file")
    command.add_argument("--camera", type=int, required=True)
    args = parser.parse_args()
    try:
        current = load_settings(os.environ)
        cameras = load_cameras(current.camera_config)
        camera = next((c for c in cameras if c.camera_id == args.camera), None)
        if camera is None:
            raise ValueError(f"camera {args.camera} is not listed in CAMERA_CONFIG")
        with open(args.file, encoding="utf-8", newline="") as lines:
            replay(
                lines, current.frames_dir, camera, lambda: datetime.now(timezone.utc)
            )
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
