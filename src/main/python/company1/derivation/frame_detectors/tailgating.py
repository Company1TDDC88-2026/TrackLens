"""Tailgating (FR-124 to FR-126, FR-285), CT2's frame adapter (ADR 0021,
update of 2026-11-30).

The detector reads the camera's saved tailgating configuration, and the frame
rules runtime resets the camera when its version changes. A configuration
without A, B, min_delta or max_delta (FR-285), or a disabled one, stops the
rule.

A frame track's positions count from its first observation, and it is a
person from its first Human observation on. Its passage is the first frame in
which it is a person and its box centre is in a destination cell (B), after an
earlier frame with its centre in a source cell (A). Each frame track passes at
most once (FR-124).

The event is decided at the follower's passage: the leader is the latest
earlier passage of another frame track of the camera, more than 0 s before it
and from min_delta to max_delta before it, both included. Passages of the same
frame are never paired, and each follower passage gives at most one event
(FR-125). The event is the follower's at its passage, with the leader and the
interval in attributes; its id leaves out the leader (FR-126, ADR 0022).

Per camera the state holds each frame track's A visit, person latch and
whether it passed, and the passages of the last max_delta seconds. A track the
camera reports ended is forgotten. A reset clears the camera's state.
"""

import logging
from datetime import datetime

from company1.derivation.configured_tailgating import configured
from company1.derivation.frame_rules import frame_event
from company1.derivation.geometry import centre

NAME = "tailgating"
EVENT_FILES = ("tailgating_frames.rule.jsonl",)
# tailgating.rule.jsonl keeps the events published from completed tracks
EVENT_FILE_BY_TYPE = {"tailgating": "tailgating_frames.rule.jsonl"}

log = logging.getLogger(__name__)


def _cells(cells):
    return {(cell["row"], cell["column"]) for cell in cells}


def _cell(box, grid):
    x, y = centre(box)
    rows, columns = grid["rows"], grid["columns"]
    return min(int(y * rows), rows - 1), min(int(x * columns), columns - 1)


class _Camera:
    def __init__(self, tracks=None, passages=None):
        self.tracks = tracks or {}  # track id: [in A before, person, passed]
        self.passages = passages or []  # [track id, frame_time], oldest first


class Tailgating:
    def __init__(self):
        self.cameras = {}
        self.warned = set()  # cameras logged as having an old configuration

    def configuration(self, camera_id, store):
        """The saved configuration with its version, or None to stop the rule."""
        saved = store.get(camera_id, NAME)
        if saved is None:
            return None
        if not configured(saved):
            if camera_id not in self.warned:
                self.warned.add(camera_id)
                log.warning(
                    "camera %s: its Tailgating configuration is from before "
                    "source cells, destination cells, min_delta and max_delta; "
                    "no Tailgating is identified until it is saved again in Admin",
                    camera_id,
                )
            return None
        return saved if saved.get("enabled") is True else None

    def process(self, frame, configuration):
        """Return the events of the follower passages in this frame."""
        camera = self.cameras.setdefault(frame["camera_id"], _Camera())
        now = datetime.fromisoformat(frame["frame_time"])
        grid = configuration["grid_resolution"]
        source = _cells(configuration["source_cells"])
        destination = _cells(configuration["destination_cells"])
        passed = []
        for detection in frame["detections"]:
            track = camera.tracks.setdefault(
                detection["object_track_id"], [False, False, False]
            )
            if detection["class_type"] == "Human":
                track[1] = True
            cell = _cell(detection["box"], grid)
            if track[0] and track[1] and not track[2] and cell in destination:
                track[2] = True
                passed.append(detection)
            if cell in source:
                track[0] = True
        events = []
        for follower in passed:
            leader = self._leader(camera, follower, now, configuration)
            if leader is not None:
                track_id, difference = leader
                events.append(
                    frame_event(
                        frame,
                        follower,
                        configuration,
                        NAME,
                        {"leader_track_id": track_id, "time_difference_s": difference},
                    )
                    | {"related_track_id": None}
                )
        camera.passages = [
            [track_id, time]
            for track_id, time in camera.passages
            if (now - datetime.fromisoformat(time)).total_seconds()
            <= configuration["max_delta"]
        ] + [[d["object_track_id"], frame["frame_time"]] for d in passed]
        for track_id in frame["ended_track_ids"]:
            camera.tracks.pop(track_id, None)
        return events

    def _leader(self, camera, follower, now, configuration):
        """(track id, seconds) of the latest qualifying earlier passage."""
        for track_id, time in reversed(camera.passages):
            difference = (now - datetime.fromisoformat(time)).total_seconds()
            if (
                track_id != follower["object_track_id"]
                and difference > 0
                and configuration["min_delta"]
                <= difference
                <= configuration["max_delta"]
            ):
                return track_id, difference
        return None

    def rejected(self, camera_id, rejection):
        """A rejected frame is not observed, so it changes nothing."""

    def reset(self, camera_id, cause):
        """Clear the camera's tracks and passages."""
        self.cameras.pop(camera_id, None)

    def export_state(self):
        """Detached JSON state; camera ids are values, not dictionary keys."""
        return {
            "cameras": [
                {
                    "camera_id": camera_id,
                    "tracks": [[key, *value] for key, value in camera.tracks.items()],
                    "passages": [list(passage) for passage in camera.passages],
                }
                for camera_id, camera in self.cameras.items()
            ]
        }

    def restore_state(self, state):
        self.cameras = {
            saved["camera_id"]: _Camera(
                {key: list(value) for key, *value in saved["tracks"]},
                [list(passage) for passage in saved["passages"]],
            )
            for saved in state["cameras"]
        }


def create():
    return Tailgating()
