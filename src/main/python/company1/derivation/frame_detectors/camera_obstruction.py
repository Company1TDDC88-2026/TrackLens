"""Camera obstruction (FR-196 to FR-204, FR-210, #1164, #1169, #1165), CT5's
frame adapter.

The detector's logic is company1.statistics.camera_obstruction; this adapter
runs it in the frame rules process, one detector per camera. Its settings are
the camera's saved camera_obstruction.json (#1170). Without one, and with
CAMERA_OBSTRUCTION_WINDOW_SECONDS set, the camera's windows are counted with
that duration and nothing is learned, until settings can be saved.
A configuration without enabled is such a counting-only one.

Learning starts at the first frame the adapter receives with the camera saved
as enabled: the first sample is the first complete healthy window that starts
at or after it. Saving as disabled pauses learning and keeps the baseline;
enabling again resumes it, without the windows of the disabled period. A new
baseline_reset value (Reset baseline) clears the camera's baseline in every
hour and keeps enabled. A runtime reset clears only the camera's open window
(ADR 0021, decision 7). The exported state holds per camera its enabled, its
last baseline_reset and the detector's aggregates and learned position, never
frames or timestamped samples, so a restart learns as a run without one.

A copy of each baseline for readers, such as GET /cameras/{camera_id}/baselines,
is written under BASELINE_DIR/<camera_id>/camera_obstruction/ from committed
state only, as Dead Zone does, and is never read back (ADR 0021, decision 6).

process returns the camera_obstruction event of each episode a frame
confirms, with the saved version as config_version (#1165). The first frame
with a new version arms the camera from that frame, or disarms it while
disabled: the pending streak is cleared and the active episode kept
(FR-210). The exported state also holds per camera that version and the
detector's episodes, so a restart neither repeats nor loses an event.
"""

import copy
import json
import logging
import os
from pathlib import Path

from company1.statistics.camera_obstruction import (
    ObstructionDetector,
    obstruction_event,
)

log = logging.getLogger(__name__)

NAME = "camera_obstruction"
EVENT_FILES = ("camera_obstruction.statistical.jsonl",)
COPY_NAME = "baseline.json"
SWITCHES = ("version", "enabled", "baseline_reset", "camera_id")


def read_baseline_copy(baseline_dir, camera_id):
    """The camera's published baseline copy; FileNotFoundError when there is
    none, ValueError when it is not the camera's."""
    path = Path(baseline_dir) / str(camera_id) / NAME / COPY_NAME
    baseline = json.loads(path.read_text(encoding="utf-8"))
    if baseline["camera_id"] != camera_id:
        raise ValueError(f"Camera obstruction baseline copy of another camera: {path}")
    return baseline


class CameraObstruction:
    upload_gaps = True

    def __init__(self):
        self.cameras = {}  # camera_id -> detector, enabled, baseline_reset, version
        # The runtime commits each export before asking again, or restores the
        # committed state, so the previous export is committed at the next one.
        self.exported = None
        self.committed = []
        self.copied = {}

    def configuration(self, camera_id, store):
        """The camera's saved settings with their version, the counting-only
        fallback, or None to disable."""
        saved = store.get(camera_id, NAME)
        if saved is not None:
            return dict(saved)
        value = os.environ.get("CAMERA_OBSTRUCTION_WINDOW_SECONDS")
        if value is None:
            return None
        seconds = int(value)
        if seconds <= 0:
            raise ValueError("CAMERA_OBSTRUCTION_WINDOW_SECONDS must be positive")
        return {"window_seconds": seconds, "version": f"window-{seconds}"}

    def process(self, frame, configuration):
        """Count, score and learn the camera's windows; the events of the
        episodes this frame confirms."""
        camera_id = frame["camera_id"]
        moment = frame["frame_time"]
        # A configuration without enabled (the fallback) only counts windows,
        # so its hours are never learned and their timezone does not matter.
        settings = {"timezone": "UTC"}
        settings.update((k, v) for k, v in configuration.items() if k not in SWITCHES)
        enabled = configuration.get("enabled", False)
        reset = configuration.get("baseline_reset")
        version = configuration["version"]
        camera = self.cameras.get(camera_id)
        if camera is None:
            detector = ObstructionDetector(settings)
            detector.learn_from(camera_id, moment if enabled else None)
            camera = {
                "detector": detector,
                "enabled": enabled,
                "baseline_reset": reset,
                "version": None,
            }
            self.cameras[camera_id] = camera
        detector = camera["detector"]
        if settings != detector.settings:
            detector.configure(settings)
        if reset != camera["baseline_reset"]:
            detector.clear(camera_id, moment if enabled else None)
        elif enabled != camera["enabled"]:
            detector.learn_from(camera_id, moment if enabled else None)
        if version != camera["version"]:
            detector.arm(camera_id, moment if enabled else None)
        camera["enabled"], camera["baseline_reset"] = enabled, reset
        camera["version"] = version
        return [
            obstruction_event(window["obstruction"], version, frame["schema_version"])
            for window in detector.process(frame)
            if window["obstruction"] is not None
        ]

    def rejected(self, camera_id, rejection):
        if camera_id in self.cameras:
            self.cameras[camera_id]["detector"].rejected(camera_id)

    def reset(self, camera_id, cause):
        """A reader gap invalidates the open window; any other cause clears
        it. The baseline stays."""
        if camera_id not in self.cameras:
            return
        detector = self.cameras[camera_id]["detector"]
        if cause == "missing_buffer":
            detector.gap(camera_id)
        else:
            detector.reset(camera_id)

    def input_readiness(self, camera_id):
        if camera_id in self.cameras:
            return self.cameras[camera_id]["detector"].input_readiness(camera_id)
        return None

    def baseline_copy(self, camera_id):
        """The content of the camera's reader copy, or None without a baseline."""
        if camera_id in self.cameras:
            return self.cameras[camera_id]["detector"].baseline_copy(camera_id)
        return None

    def _copies(self):
        return [
            found
            for camera_id in self.cameras
            if (found := self.baseline_copy(camera_id)) is not None
        ]

    def export_state(self):
        """Every camera's state as JSON values. Publishes the copies of the
        previous, now committed, export."""
        if self.exported is not None:
            self.committed = self.exported
        self._publish_copies()
        self.exported = copy.deepcopy(self._copies())
        return {
            str(camera_id): {
                "enabled": camera["enabled"],
                "baseline_reset": camera["baseline_reset"],
                "version": camera["version"],
                "state": camera["detector"].export_state(),
            }
            for camera_id, camera in self.cameras.items()
        }

    def restore_state(self, state):
        self.cameras = {}
        for camera_id, camera in state.items():
            detector = ObstructionDetector(camera["state"]["settings"])
            detector.restore_state(camera["state"])
            self.cameras[int(camera_id)] = {
                "detector": detector,
                "enabled": camera["enabled"],
                "baseline_reset": camera["baseline_reset"],
                # A checkpoint from before #1165 arms at its first frame.
                "version": camera.get("version"),
            }
        self.exported = None
        self.copied = {}
        self.committed = self._copies()

    def _publish_copies(self):
        """Write changed committed baselines; a failure retries next time."""
        from company1.derivation.watch import replace_snapshot

        root = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
        for entry in self.committed:
            camera_id = entry["camera_id"]
            if self.copied.get(camera_id) == entry:
                continue
            folder = root / str(camera_id) / NAME
            data = json.dumps(entry, indent=2, sort_keys=True) + "\n"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                replace_snapshot(folder / COPY_NAME, data.encode())
            except OSError:
                log.exception(
                    "%s: camera %s baseline copy failed, will retry", NAME, camera_id
                )
                continue
            self.copied[camera_id] = entry


def create():
    return CameraObstruction()
