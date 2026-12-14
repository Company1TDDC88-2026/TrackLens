"""Dead Zone (US-036, FR-289, FR-290, #1077), CT2's frame adapter.

The detector's logic is company1.statistics.dead_zone; this adapter runs it
in the frame rules process. Its settings are the defaults file
config/defaults/dead_zone.json (#1075), the same for every camera of the
camera config and not editable. A missing, unreadable or invalid file
disables Dead Zone alone and logs why. The version is the first 16 hex
characters of the SHA-256 of the defaults, without their enabled entry, as
JSON with sorted keys.

Each camera's saved dead_zone.json holds only enabled, set in Admin (#1181);
without one its events are off, the defaults' enabled. The switch is for
events only: the configuration keeps the detector settings and their version
either way, so the runtime neither resets the camera nor stops reading its
frames (#832), and every frame is learned and decided as with events on,
including the visit state (FR-291, FR-293). While it is off, an event the
detector decides is dropped and never published later; its visit stays
suppressed until an empty healthy interval closes. Events already pending
are published by the runtime as before.

A camera's baseline is its date-hour aggregates with their baseline_id; a new
timezone starts a new one (ADR 0021, decision 6 and runtime contract 5).
The exported state is the whole detector: the settings, the baselines and
each camera's interval in progress, last frame_time, open date-hour, active
visit and tracks already seen, so a restart decides as a run without one
(FR-293, #1082). A camera reset clears only that camera's active visit and
tracks already seen; the baselines, the position and the runtime's pending
events are kept (ADR 0021, decision 7). A copy of the baselines for readers,
such as GET /cameras/{camera_id}/baselines, is written under
BASELINE_DIR/<camera_id>/dead_zone/ from committed state only, as Gathering
does (#877), and is never read back (ADR 0021, decision 6). The detector
decides FR-291's events (#1078), and process returns them built as FR-294's
events (#1081), with the defaults' version as config_version, so the runtime
publishes them to dead_zone.statistical.jsonl. A camera and hour without
enough observed prior dates decides none (FR-290).
"""

import copy
import hashlib
import json
import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

from company1.rules.config import load_defaults
from company1.statistics.dead_zone import DeadZoneDetector, dead_zone_event

log = logging.getLogger(__name__)

NAME = "dead_zone"
EVENT_FILES = ("dead_zone.statistical.jsonl",)
COPY_NAME = "baseline.json"


def _copies(state):
    """Each camera's baseline of an exported state, with its timezone, as its
    copy holds it."""
    if not state:
        return []
    timezone = state["settings"]["timezone"]
    return [
        copy.deepcopy(entry) | {"timezone": timezone} for entry in state["baselines"]
    ]


def read_baseline_copy(baseline_dir, camera_id):
    """The camera's published baseline copy; FileNotFoundError when there is
    none, ValueError when it is not the camera's."""
    path = Path(baseline_dir) / str(camera_id) / NAME / COPY_NAME
    baseline = json.loads(path.read_text(encoding="utf-8"))
    if baseline["camera_id"] != camera_id:
        raise ValueError(f"Dead Zone baseline copy of another camera: {path}")
    return baseline


class DeadZone:
    def __init__(self):
        self.detector = None
        # The runtime commits each export before asking again, or restores the
        # committed state, so the previous export is committed at the next one.
        self.exported = None
        self.committed = []
        self.copied = {}

    def configuration(self, camera_id, store):
        """Return the defaults with their version and the camera's enabled, or
        None to disable. enabled leaves the version unchanged (#1181)."""
        try:
            defaults = load_defaults(NAME)
            settings = dict(defaults["settings"])
            enabled = settings.pop("enabled")["default"]
            values = {name: entry["default"] for name, entry in settings.items()}
            DeadZoneDetector(values)  # an unknown timezone or setting raises
            content = json.dumps(defaults | {"settings": settings}, sort_keys=True)
            values["version"] = hashlib.sha256(content.encode()).hexdigest()[:16]
            saved = store.get(camera_id, NAME)
            values["enabled"] = enabled if saved is None else saved["enabled"]
            return values
        except FileNotFoundError as error:
            log.error(
                "%s: defaults file %s is missing, the detector does not run",
                NAME,
                error.filename,
            )
        except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError) as error:
            log.error(
                "%s: defaults file %s.json is invalid, the detector does not run: %r",
                NAME,
                NAME,
                error,
            )
        return None

    def process(self, frame, configuration):
        """Learn from the frame and return the Dead Zone events it triggers
        (FR-291, FR-294), with the defaults' version as config_version. The
        frame is learned and decided also while events are off, which then
        gives none (#1181)."""
        settings = {
            key: value
            for key, value in configuration.items()
            if key not in ("version", "enabled")
        }
        if self.detector is None:
            self.detector = DeadZoneDetector(settings)
        elif settings != self.detector.settings:
            self.detector.configure(settings)
        decisions = self.detector.process(frame)
        if not configuration["enabled"]:
            return []
        return [
            dead_zone_event(decision, configuration["version"], frame["schema_version"])
            for decision in decisions
        ]

    def rejected(self, camera_id, rejection):
        """A rejected frame is not valid, so it adds nothing."""

    def reset(self, camera_id, cause):
        """Clear the camera's active visit and tracks already seen, for any
        cause; its baseline is kept (FR-293, ADR 0021, decision 7)."""
        if self.detector is not None:
            self.detector.reset(camera_id)

    def export_state(self):
        """The detector's state as JSON values, empty before the first
        frame. Publishes the copies of the previous, now committed, export."""
        if self.exported is not None:
            self.committed = _copies(self.exported)
        self._publish_copies()
        state = {} if self.detector is None else self.detector.export_state()
        self.exported = copy.deepcopy(state)
        return state

    def restore_state(self, state):
        """Restore an exported state; an empty one is a new detector."""
        self.exported = None
        self.copied = {}
        self.committed = _copies(state)
        if not state:
            self.detector = None
            return
        self.detector = DeadZoneDetector(state["settings"])
        self.detector.restore_state(state)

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
    return DeadZone()
