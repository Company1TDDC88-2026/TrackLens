"""The video buffer on disk, shared by the buffer (which writes and prunes it),
the clip service (which cuts clips from it) and the Query API (stills and
/health/video). Every camera has its own folder, <VIDEO_BUFFER_DIR>/<camera_id>/
(AD-19):

    <camera folder>/<run>.csv            index kept by ffmpeg: name,start,end
    <camera folder>/<run>-000042.ts      one segment, about a second of video

One run is one ffmpeg process; a restart starts a new run. Times in the index
are this computer's wall clock (UTC epoch seconds) when the video arrived. The
index lists only finished segments, so a segment in it is safe to read.
"""

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Segment:
    path: Path
    start: float
    end: float


def read(buffer_dir, *, include_missing=False):
    """Every finished segment still on disk in one camera's folder, oldest
    first. Include missing files when the caller needs to detect a gap."""
    buffer_dir = Path(buffer_dir)
    found = []
    for index in sorted(buffer_dir.glob("*.csv")):
        try:
            rows = list(csv.reader(index.read_text().splitlines()))
        except FileNotFoundError:  # pruned while listing
            continue
        for name, start, end in (r for r in rows if len(r) == 3):
            start, end = float(start), float(end)
            # ffmpeg reports the first segment of a run as starting at 0
            if start <= 0 or end <= start:
                continue
            path = buffer_dir / name
            if include_missing or path.exists():
                found.append(Segment(path, start, end))
    return sorted(found, key=lambda s: s.start)
