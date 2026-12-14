"""Clip service: for every event whose clip is still pending, cut event_time
-5 s to +5 s out of its camera's video, <VIDEO_BUFFER_DIR>/<camera_id>/, into
clips/<event_id>.mp4 and record the result on its micro_event row (FR-007,
FR-010). Runs next to the video buffer, since it reads the segments from disk.

    python -m company1.video.clips

An event is settled once the buffer has recorded past the end of its window,
or GRACE_S after that if the buffer is not recording:

    ready        the clip covers the whole window
    partial      a clip exists but part of the window has no video, for
                 example an event right after the buffer started (FR-010)
    unavailable  no video in the window at all, also when the event's camera
                 has no folder in the buffer

Segments are joined as they are, without re-encoding, so the clip starts at a
segment boundary up to a second before event_time -5 s. clip_start_time is
that exact moment: the event is event_time - clip_start_time into the clip.

After settling, each pass gives every ready or partial clip still without one
an image (FR-052), with the person's box drawn on it, at full resolution,
into clips/<event_id>.jpg, recorded as image_path. Rule events use the event's
own moment and stored box, without reading the track, and so do Gathering
events, whose moment and box are the whole group's, and camera-level events
with no object_track_id (ADR 0022 decision 5), whose box is the whole image.
All other events, including those with no detector, use the frame where the
person is seen best: the largest box clear of the frame edge on the event's
track, from <RECORDS_DIR>/<camera_id>/track_completed/, between the clip's
start and the event; without one it is the event's own moment and box.
A failed frame is tried again on the next pass; a clip that ends before its
event gives no image, and image_path stays null. The images are deleted with
the clips. A deleted event (SC-013) is never cut and gets no image; a file
made while it was deleted is removed again.

Event times come from the camera's clock and segment times from this
computer's; capture sets the camera's clock at start (company1.video.clock).

Settings come from environment variables: DATABASE_URL (see
company1.store.db), VIDEO_BUFFER_DIR, CLIPS_DIR (shared with the API),
RECORDS_DIR, CLIP_PRE_S, CLIP_POST_S, CLIP_GRACE_S, CLIP_INTERVAL_S.
"""

import argparse
import json
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from company1.ingestion.records import hour_of, owner_dir
from company1.store.db import connect
from company1.video import segments

GAP_S = 0.5  # more missing between segments than this is a hole in the video
# a box this close to the frame edge has the person partly out of view; the
# camera stops boxes at about 0.98 even when the person is cut off
EDGE = 0.05

PENDING = """
SELECT event_id, event_time, camera_id FROM micro_event
WHERE clip_status = 'pending' AND deleted_at IS NULL
ORDER BY seq
LIMIT 100
"""

SETTLE = """
UPDATE micro_event
SET clip_status = %s, clip_path = %s, clip_start_time = %s
WHERE event_id = %s AND clip_status = 'pending' AND deleted_at IS NULL
"""

# ponytail: newest first, so clips that never give an image (they end before
# the event, or were deleted) cannot block new events, but each costs an ffmpeg
# call per pass; store the clip's end time to skip them if that adds up
IMAGELESS = """
SELECT event_id, event_time, clip_start_time, clip_path, camera_id,
  object_track_id, bounding_box, detector, event_type, attributes FROM micro_event
WHERE clip_path IS NOT NULL AND image_path IS NULL AND deleted_at IS NULL
  AND clip_start_time <= event_time
ORDER BY seq DESC
LIMIT 100
"""

SET_IMAGE = """
UPDATE micro_event SET image_path = %s WHERE event_id = %s AND deleted_at IS NULL
"""

DELETED = "SELECT 1 FROM micro_event WHERE event_id = %s AND deleted_at IS NOT NULL"


def plan(found, start, end, now, grace_s):
    """What to do for the window start..end (epoch seconds).

    Returns None to wait for more video, otherwise (status, segments to join).
    """
    recorded_past_end = any(s.end >= end for s in found)
    if not recorded_past_end and now < end + grace_s:
        return None
    chosen = [s for s in found if s.end > start and s.start < end]
    if not chosen:
        return "unavailable", []
    whole = (
        chosen[0].start <= start + GAP_S
        and chosen[-1].end >= end - GAP_S
        and all(b.start - a.end <= GAP_S for a, b in zip(chosen, chosen[1:]))
    )
    return ("ready" if whole else "partial"), chosen


def cut(chosen, target):
    """Join segments on their indexed timeline, written atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    # next to the target, so the final rename never crosses file systems
    partial = target.with_name(f".{target.stem}.part.mp4")
    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp) / "segments.txt"
        # Probed TS durations can omit the interval to the next segment's
        # first packet. Letting concat infer them shortens the clip timeline.
        listing.write_text(
            "".join(
                f"file '{s.path.resolve()}'\nduration {s.end - s.start:.9f}\n"
                for s in chosen
            )
        )
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
             "-f", "concat", "-safe", "0", "-i", str(listing),
             "-c", "copy", "-movflags", "+faststart", str(partial)],
            check=True, capture_output=True, text=True,
        )  # fmt: skip
        partial.replace(target)


def track_path(records_dir, camera_id, track_id, since):
    """The path of the track's record, which is filed in the hour it was
    published, never before since; [] when it is not there or there are no
    records."""
    if records_dir is None:
        return []
    folder = owner_dir(records_dir, camera_id) / "track_completed"
    for path in sorted(folder.glob("v*/*.jsonl")):
        if path.stem < hour_of(since):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if track_id in line:  # parse only the candidates
                payload = json.loads(line)["payload"]
                if payload["track_id"] == track_id:
                    return payload["path"]
    return []


def seen_best(path, start, end):
    """(time, box) of the largest box clear of the frame edge from start to end,
    or None."""
    points = [
        (datetime.fromisoformat(point["t"]), point["box"])
        for point in path
        if min(point["box"]["left"], point["box"]["top"],
               1 - point["box"]["right"], 1 - point["box"]["bottom"]) >= EDGE
    ]  # fmt: skip
    return max(
        (p for p in points if start <= p[0] <= end),
        key=lambda p: (p[1]["right"] - p[1]["left"]) * (p[1]["bottom"] - p[1]["top"]),
        default=None,
    )


def drawbox(box, color):
    """The ffmpeg drawbox filter for a normalised box."""
    left, top, right, bottom = (box[k] for k in ("left", "top", "right", "bottom"))
    return (
        f"drawbox=x=iw*{left:.4f}:y=ih*{top:.4f}:w=iw*{right - left:.4f}"
        f":h=ih*{bottom - top:.4f}:color={color}:t=max(2\\,ih/200)"
    )


def frame(clip, offset, box, vehicle_box=None):
    """The clip's frame offset seconds in, with box drawn on it in red and
    vehicle_box, if any, in blue (#1188), as JPEG; empty past its end."""
    draw = drawbox(box, "red")
    if vehicle_box is not None:
        draw += "," + drawbox(vehicle_box, "blue")
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
         "-ss", f"{offset:.6f}", "-i", str(clip),
         "-frames:v", "1", "-vf", draw, "-f", "mjpeg", "pipe:1"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip


def step(conn, buffer_dir, clips_dir, pre_s=5.0, post_s=5.0, grace_s=30.0,
         now=None, log=print, records_dir=None):  # fmt: skip
    """Settle every pending event that can be settled, then take the missing
    images. Returns how many clips were settled."""
    now = time.time() if now is None else now
    found = {}  # each camera's segments, read once per pass
    settled = 0
    for event_id, event_time, camera_id in conn.execute(PENDING).fetchall():
        if camera_id not in found:
            found[camera_id] = segments.read(Path(buffer_dir) / str(camera_id))
        moment = event_time.timestamp()
        decision = plan(found[camera_id], moment - pre_s, moment + post_s, now, grace_s)
        if decision is None:
            continue
        status, chosen = decision
        path = start = None
        if chosen:
            try:
                cut(chosen, clips_dir / f"{event_id}.mp4")
            except subprocess.CalledProcessError as error:
                # left pending: tried again next pass, and settles as
                # unavailable once its segments have been pruned
                log(f"could not cut {event_id}: {error.stderr.strip()}")
                continue
            path = f"clips/{event_id}.mp4"  # relative to the API, which serves it
            start = datetime.fromtimestamp(chosen[0].start, timezone.utc)
        if not conn.execute(SETTLE, (status, path, start, event_id)).rowcount:
            # deleted while it was cut: the clip must not outlive its event
            if conn.execute(DELETED, (event_id,)).fetchall():
                (clips_dir / f"{event_id}.mp4").unlink(missing_ok=True)
            continue
        settled += 1
        log(f"{event_id}  {status}" + (f"  {path}" if path else ""))
    # after every clip, so making images never delays one (NFR-002)
    for row in conn.execute(IMAGELESS).fetchall():
        event_id, event_time, start, clip_path, camera_id, track_id, box = row[:7]
        detector, event_type, attributes = row[7:]
        moment = event_time
        # Gathering and Sudden scatter representatives are one group member;
        # a camera-level event has no track to look up (ADR 0022 decision 5)
        if (
            track_id is not None
            and detector != "rule"
            and event_type not in ("gathering", "sudden_scatter")
        ):
            track = track_path(records_dir, camera_id, str(track_id), event_time)
            moment, box = seen_best(track, start, event_time) or (event_time, box)
        # The vehicle's box only when stored: events from before #1188 have no
        # vehicle box, or null attributes
        vehicle_box = (attributes or {}).get("vehicle_bounding_box")
        boxes = (box,) if vehicle_box is None else (box, vehicle_box)
        try:
            image = frame(
                clips_dir / Path(clip_path).name,
                (moment - start).total_seconds(),
                *boxes,
            )
        except subprocess.CalledProcessError as error:
            log(f"no image for {event_id}: {error.stderr.decode().strip()}")
            continue
        if not image:  # the clip ends before the event
            continue
        partial = clips_dir / f".{event_id}.part.jpg"
        partial.write_bytes(image)
        partial.replace(clips_dir / f"{event_id}.jpg")
        if not conn.execute(SET_IMAGE, (f"clips/{event_id}.jpg", event_id)).rowcount:
            # deleted meanwhile; the API may have removed the file already
            (clips_dir / f"{event_id}.jpg").unlink(missing_ok=True)
            continue
        log(f"{event_id}  image")
    return settled


def main():
    env = os.environ.get
    parser = argparse.ArgumentParser(description="Cut event clips from the buffer")
    parser.add_argument("--buffer", default=env("VIDEO_BUFFER_DIR", "data/live/video"))
    parser.add_argument("--clips", default=env("CLIPS_DIR", "clips"))
    parser.add_argument("--records", default=env("RECORDS_DIR", "data/real/records"))
    parser.add_argument("--pre", type=float, default=float(env("CLIP_PRE_S", "5")))
    parser.add_argument("--post", type=float, default=float(env("CLIP_POST_S", "5")))
    parser.add_argument(
        "--grace",
        type=float,
        default=float(env("CLIP_GRACE_S", "30")),
        help="seconds past a window to wait for video before settling without it",
    )
    parser.add_argument(
        "--interval", type=float, default=float(env("CLIP_INTERVAL_S", "1"))
    )
    parser.add_argument("--once", action="store_true", help="exit after one pass")
    args = parser.parse_args()

    buffer_dir, clips_dir = Path(args.buffer), Path(args.clips)
    with connect(autocommit=True) as conn:
        print(f"cutting clips from {buffer_dir} into {clips_dir}")
        while True:
            step(conn, buffer_dir, clips_dir, args.pre, args.post, args.grace,
                 records_dir=args.records)  # fmt: skip
            if args.once:
                break
            time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
