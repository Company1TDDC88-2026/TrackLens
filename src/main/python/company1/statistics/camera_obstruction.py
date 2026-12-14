"""Per-camera activity in complete frame windows (FR-196, FR-197, FR-200)
and its hourly baselines (FR-198, FR-201, #1169).

ObstructionDetector scores each closed window against the samples of its
camera and local hour (of the window start, in the timezone setting) learned
before it, then learns it: every healthy window, a zero included, once, as
statistics/overcrowding.py does. A baseline holds only the number of windows
per count for each hour, its baseline_id and the start of the last window
learned. The expected count is the nearest-rank lower percentile of the
hour's samples; an hour is Insufficient baseline below n_min_baseline
samples, else Low expected activity below a_min, else Ready.

Episodes (FR-199, FR-202, FR-203, #1165): a window qualifies when it is
complete, healthy, has no track, its hour is Ready when scored and it starts
at or after the camera's armed moment. k_windows qualifying windows in a row
confirm one episode, decided by the window that completes it; any other
window ends the pending streak. While an episode is active no window
qualifies, and only a healthy window with a track ends it.
"""

import copy
import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from company1.ingestion.normaliser import utc_micro
from company1.statistics.overcrowding import threshold
from company1.store.event_id import event_id

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MAX_GAP = timedelta(seconds=5)
FEATURE = "activity_count"
INSUFFICIENT = "Insufficient baseline"
LOW = "Low expected activity"
READY = "Ready"


@dataclass
class _CameraWindow:
    latest: datetime | None = None
    tracks: set[str] = field(default_factory=set)
    healthy: bool = True
    reader_gap: bool = False
    readiness: str | None = None


class ObstructionWindows:
    def __init__(self, window_seconds):
        self.duration = timedelta(seconds=window_seconds)
        if self.duration <= timedelta(0):
            raise ValueError("window_seconds must be positive")
        self.cameras: dict[int, _CameraWindow] = {}

    def _start(self, moment):
        return moment - (moment - EPOCH) % self.duration

    def process(self, record):
        camera_id = record["camera_id"]
        now = datetime.fromisoformat(record["frame_time"])
        camera = self.cameras.setdefault(camera_id, _CameraWindow())
        previous = camera.latest
        if previous is not None and now < previous:
            self.reset(camera_id)
            camera = self.cameras[camera_id]
            previous = None

        start = self._start(now)
        long_gap = previous is not None and now - previous > MAX_GAP
        closed = []
        if previous is None:
            camera.healthy = now == start
        else:
            previous_start = self._start(previous)
            if start != previous_start:
                healthy = camera.healthy and not long_gap and not camera.reader_gap
                closed.append(
                    {
                        "camera_id": camera_id,
                        "start": utc_micro(previous_start),
                        "end": utc_micro(previous_start + self.duration),
                        "healthy": healthy,
                        "count": len(camera.tracks) if healthy else None,
                    }
                )
                camera.readiness = "Available" if healthy else "Data unavailable"
                camera.tracks.clear()
                # A frame at the start supplies coverage after a reader reset.
                camera.healthy = now == start if camera.reader_gap else not long_gap
            elif long_gap:
                self.rejected(camera_id)

        camera.latest = now
        camera.reader_gap = False
        if camera.healthy:
            camera.tracks.update(
                detection["object_track_id"] for detection in record["detections"]
            )
        return closed

    def rejected(self, camera_id):
        if (camera := self.cameras.get(camera_id)) is not None:
            camera.healthy = False
            camera.tracks.clear()

    def gap(self, camera_id):
        self.rejected(camera_id)
        if (camera := self.cameras.get(camera_id)) is not None:
            camera.reader_gap = True

    def reset(self, camera_id):
        self.cameras[camera_id] = _CameraWindow()

    def input_readiness(self, camera_id):
        camera = self.cameras.get(camera_id)
        return camera.readiness if camera is not None else None

    def export_state(self):
        return {
            str(camera_id): {
                "latest": utc_micro(camera.latest)
                if camera.latest is not None
                else None,
                "tracks": sorted(camera.tracks),
                "healthy": camera.healthy,
                "reader_gap": camera.reader_gap,
                "readiness": camera.readiness,
            }
            for camera_id, camera in self.cameras.items()
        }

    def restore_state(self, state):
        self.cameras = {
            int(camera_id): _CameraWindow(
                latest=datetime.fromisoformat(camera["latest"])
                if camera["latest"]
                else None,
                tracks=set(camera["tracks"]),
                healthy=camera["healthy"],
                reader_gap=camera["reader_gap"],
                readiness=camera["readiness"],
            )
            for camera_id, camera in state.items()
        }


class ObstructionDetector:
    def __init__(self, settings):
        self.settings = dict(settings)
        self.windows = ObstructionWindows(settings["window_seconds"])
        self.zone = ZoneInfo(settings["timezone"])
        self.baselines = {}  # camera_id -> baseline_id, hours, learned
        # camera_id -> the first window start to learn, None while paused;
        # without an entry every window is learned (dropped once one is)
        self.since = {}
        # camera_id -> armed, since (the first window start to count, dropped
        # once a window reaches it), pending window starts, active
        self.episodes = {}

    def process(self, record):
        """The windows this frame closes, each scored, decided and then
        learned; obstruction is the decision of a confirmed episode or None."""
        closed = self.windows.process(record)
        for window in closed:
            camera_id = window["camera_id"]
            start = datetime.fromisoformat(window["start"])
            window["hour"] = start.astimezone(self.zone).hour
            baseline = self.baselines.get(camera_id)
            histogram = (
                {} if baseline is None else baseline["hours"].get(window["hour"], {})
            )
            window["samples"] = sum(histogram.values())
            window["expected"], window["readiness"] = self.readiness(histogram)
            window["obstruction"] = self._decide(window, start, baseline)
            if window["healthy"]:
                self.learn(window, start)
        return closed

    def _episode(self, camera_id):
        return self.episodes.setdefault(
            camera_id,
            {"armed": False, "since": None, "pending": [], "active": False},
        )

    def _decide(self, window, start, baseline):
        episode = self._episode(window["camera_id"])
        since = episode["since"]
        if since is not None and start >= datetime.fromisoformat(since):
            episode["since"] = None
        healthy = window["healthy"]
        if episode["active"]:
            if healthy and window["count"] > 0:
                episode["active"] = False
            return None
        if not (
            healthy
            and window["count"] == 0
            and window["readiness"] == READY
            and episode["armed"]
            and episode["since"] is None
        ):
            episode["pending"] = []
            return None
        episode["pending"].append(window["start"])
        if len(episode["pending"]) < self.settings["k_windows"]:
            return None
        pending, episode["pending"] = episode["pending"], []
        episode["active"] = True
        return {
            "camera_id": window["camera_id"],
            "event_time": pending[0],
            "confirmation_time": window["end"],
            "observed_counts": [0] * len(pending),
            "expected": window["expected"],
            "samples": window["samples"],
            "baseline_id": baseline["baseline_id"],
            "window_s": self.settings["window_seconds"],
        }

    def arm(self, camera_id, moment):
        """Count only windows that start at or after moment (a frame_time),
        none for None. Clears the pending streak and keeps an active episode
        (FR-210)."""
        episode = self._episode(camera_id)
        episode["armed"] = moment is not None
        episode["since"] = moment
        episode["pending"] = []

    def readiness(self, histogram):
        """The expected count and readiness of one hour's samples."""
        n = sum(histogram.values())
        if n == 0 or n < self.settings["n_min_baseline"]:
            return None, INSUFFICIENT
        expected = threshold(histogram, self.settings["lower_percentile"])
        return expected, LOW if expected < self.settings["a_min"] else READY

    def learn(self, window, start):
        camera_id = window["camera_id"]
        if camera_id in self.since:
            since = self.since[camera_id]
            if since is None or start < since:
                return
        if camera_id not in self.baselines:
            self.baselines[camera_id] = self._empty(camera_id, window["start"])
        baseline = self.baselines[camera_id]
        learned = baseline["learned"]
        if learned is not None and start <= datetime.fromisoformat(learned):
            return
        samples = baseline["hours"].setdefault(window["hour"], {})
        samples[window["count"]] = samples.get(window["count"], 0) + 1
        baseline["learned"] = window["start"]
        self.since.pop(camera_id, None)

    def learn_from(self, camera_id, moment):
        """Learn the camera's windows that start at or after moment (a
        frame_time); None pauses learning."""
        self.since[camera_id] = (
            None if moment is None else datetime.fromisoformat(moment)
        )

    def clear(self, camera_id, moment):
        """Reset baseline: a new empty baseline, learned from moment."""
        self.baselines[camera_id] = self._empty(camera_id, moment)
        self.learn_from(camera_id, moment)

    def _empty(self, camera_id, start):
        content = json.dumps(
            [
                camera_id,
                self.settings["window_seconds"],
                self.settings["timezone"],
                start,
            ]
        )
        return {
            "baseline_id": hashlib.sha256(content.encode()).hexdigest()[:32],
            "hours": {},
            "learned": None,
        }

    def configure(self, settings):
        """New settings. A new window_seconds or timezone starts the
        baselines from empty; the other settings keep them."""
        if settings["window_seconds"] != self.settings["window_seconds"]:
            self.windows = ObstructionWindows(settings["window_seconds"])
        if any(settings[k] != self.settings[k] for k in ("window_seconds", "timezone")):
            self.baselines = {}
        self.settings = dict(settings)
        self.zone = ZoneInfo(settings["timezone"])

    def rejected(self, camera_id):
        self.windows.rejected(camera_id)

    def gap(self, camera_id):
        self.windows.gap(camera_id)

    def reset(self, camera_id):
        """Clear the camera's open window and pending streak; its baseline
        and active episode are kept."""
        self.windows.reset(camera_id)
        self._episode(camera_id)["pending"] = []

    def input_readiness(self, camera_id):
        return self.windows.input_readiness(camera_id)

    def baseline_copy(self, camera_id):
        """The copy for readers, or None before the camera has a baseline."""
        baseline = self.baselines.get(camera_id)
        if baseline is None:
            return None
        hours = [baseline["hours"].get(hour, {}) for hour in range(24)]
        scored = [self.readiness(histogram) for histogram in hours]
        return {
            "baseline_id": baseline["baseline_id"],
            "camera_id": camera_id,
            "feature": FEATURE,
            "timezone": self.settings["timezone"],
            "window_seconds": self.settings["window_seconds"],
            "input_readiness": self.input_readiness(camera_id),
            "sample_counts": [sum(histogram.values()) for histogram in hours],
            "hours": [sorted(histogram.items()) for histogram in hours],
            "expected": [expected for expected, _ in scored],
            "readiness": [readiness for _, readiness in scored],
        }

    def export_state(self):
        """The settings, open windows, baselines (counts per value as pairs,
        so JSON keeps their types), learning positions and episodes."""
        return {
            "settings": dict(self.settings),
            "windows": self.windows.export_state(),
            "baselines": [
                {
                    **baseline,
                    "camera_id": camera_id,
                    "hours": [
                        [hour, sorted([count, n] for count, n in samples.items())]
                        for hour, samples in sorted(baseline["hours"].items())
                    ],
                }
                for camera_id, baseline in self.baselines.items()
            ],
            "since": [
                [camera_id, None if since is None else utc_micro(since)]
                for camera_id, since in self.since.items()
            ],
            "episodes": [
                [camera_id, copy.deepcopy(episode)]
                for camera_id, episode in self.episodes.items()
            ],
        }

    def restore_state(self, state):
        state = copy.deepcopy(state)
        self.windows.restore_state(state["windows"])
        self.baselines = {}
        for baseline in state["baselines"]:
            camera_id = baseline.pop("camera_id")
            baseline["hours"] = {
                hour: dict(samples) for hour, samples in baseline["hours"]
            }
            self.baselines[camera_id] = baseline
        self.since = {}
        for camera_id, since in state["since"]:
            self.learn_from(camera_id, since)
        # A checkpoint from before #1165 has no episodes: none is active.
        self.episodes = dict(state.get("episodes", []))


def obstruction_event(decision, config_version, schema_version):
    """The Suspected camera obstruction event of a confirmed episode (FR-204):
    camera-level, with the whole image as its box. The decision is not
    changed."""
    camera_id = decision["camera_id"]
    event_time = decision["event_time"]
    baseline_id = decision["baseline_id"]
    counts = decision["observed_counts"]
    return {
        "event_id": event_id(
            camera_id=camera_id,
            event_type="camera_obstruction",
            detector="statistical",
            event_time=event_time,
            schema_version=schema_version,
            config_version=config_version,
            baseline_id=baseline_id,
        ),
        "camera_id": camera_id,
        "object_track_id": None,
        "event_type": "camera_obstruction",
        "event_time": event_time,
        "class_type": None,
        "bounding_box": {"left": 0, "top": 0, "right": 1, "bottom": 1},
        "zone_id": None,
        "related_track_id": None,
        "attributes": {
            "confirmation_time": decision["confirmation_time"],
            "window_s": decision["window_s"],
            "windows": len(counts),
            "observed_counts": list(counts),
            "expected_lower_percentile_count": decision["expected"],
            "baseline_samples": decision["samples"],
        },
        "detector": "statistical",
        "anomaly": {
            "feature_name": FEATURE,
            "value": counts[-1],
            "threshold": decision["expected"],
            "baseline_id": baseline_id,
        },
        "schema_version": schema_version,
        "config_version": config_version,
    }
