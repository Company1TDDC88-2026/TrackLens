"""Man down in the shared frame runtime (#1265, ADR 0018).

The detector and configuration boundary are unchanged. The runtime owns
publication, camera cursors and atomic checkpoints with pending events.
"""

import json
import logging
from pathlib import Path

from company1.derivation.man_down import ManDownDetector, man_down_event
from company1.rules.config import man_down_configuration

NAME = "man_down"
EVENT_FILES = ("man_down.rule.jsonl",)
log = logging.getLogger(__name__)


class ManDown:
    def __init__(self):
        self.detector = ManDownDetector()

    def configuration(self, camera_id, store):
        return man_down_configuration(store, camera_id)

    def process(self, frame, configuration):
        return [
            man_down_event(detection)
            for detection in self.detector.process(frame, configuration)
        ]

    def rejected(self, camera_id, rejection):
        log.warning("camera %s: rejected Man down frame %s", camera_id, rejection)

    def reset(self, camera_id, cause):
        self.detector.clear(camera_id)

    def export_state(self):
        return self.detector.export_state()

    def restore_state(self, state):
        self.detector.restore_state(state)


def create():
    return ManDown()


def migrate(frames_dir, out, cameras, store):
    """Rebuild the old process's committed state once, without publishing.

    Only frames between its last reset and committed cursor are replayed.
    A changed configuration starts empty at that cursor. The old writer must
    be stopped first; the shared checkpoint takes precedence on every restart.
    """
    from company1.ingestion.frame_buffer import read_frames

    try:
        saved = json.loads((Path(out) / "man_down_state.json").read_text())
    except FileNotFoundError:
        return None
    positions = {entry["camera_id"]: entry for entry in saved["cameras"]}
    detector = create()
    migrated = []
    for camera in cameras:
        position = positions.get(camera.camera_id)
        if position is None:
            continue
        configuration = detector.configuration(camera.camera_id, store)
        cursor = tuple(position["cursor"]) if position["cursor"] else None
        latest = None
        if position["version"] == configuration["version"] and cursor is not None:
            since = tuple(position["since"]) if position["since"] else None
            for kind, item, mark in read_frames(frames_dir, camera, since):
                if mark is not None and mark > cursor:
                    break
                if kind == "frame":
                    detector.process(item, configuration)
                    latest = item["frame_time"]
                elif kind == "gap":
                    detector.reset(camera.camera_id, "missing_buffer")
                    latest = None
                else:
                    detector.rejected(camera.camera_id, item)
                if mark == cursor:
                    break
        migrated.append(
            {
                "camera_id": camera.camera_id,
                "cursor": cursor,
                "version": configuration["version"],
                "latest": latest,
            }
        )
    log.info("Man down: migrated standalone progress for %s cameras", len(migrated))
    return {"state": detector.export_state(), "cameras": migrated, "pending": []}
