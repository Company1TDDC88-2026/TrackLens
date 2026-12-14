"""Overcrowding (US-034, FR-252, FR-256, FR-257, #848), CT2's frame adapter.

The detector's logic is company1.statistics.overcrowding; this adapter runs it
in the frame rules process. Its settings are the defaults file
config/defaults/overcrowding.json, the same for every camera of the camera
config (FR-048) and not editable. A missing, unreadable or invalid file
disables Overcrowding alone and logs why. The version is the first 16 hex
characters of the SHA-256 of the defaults as JSON with sorted keys.

Each camera's saved overcrowding.json holds only enabled, set in Admin
(#1146); without one its events are on. The switch is for events only: the
configuration keeps the defaults and their version either way, so the
runtime neither resets the camera nor stops reading its frames (#832), and
every frame is counted, evaluated and learned. While it is off, an event the
detector decides is dropped, never published later, and stays active for
FR-259. Events already pending are published by the runtime as before.

A rejected frame is not a valid frame, so it adds nothing: an interval
without a valid frame is missing (FR-254). A runtime reset clears the camera's
detection state and keeps its baseline (ADR 0021, decision 7). What the state
holds and how it is restored after a restart belong to #847: the exported
state is the detector's own, with its settings, and is empty before the
first frame. A restart restores it, so an active event is not reported again
and a pending high interval still counts (FR-286); defaults changed during
the stop apply to the first frame as any other change of settings.

A copy of each camera's baseline for readers, such as GET
/cameras/{camera_id}/baselines (#1229), is written to
BASELINE_DIR/<camera_id>/overcrowding/baseline.json from committed state only,
as Dead Zone does, and is never read back (ADR 0021, decision 6). It holds the
baseline_id, camera_id, timezone, updated_at and, per local hour, the samples
per people count, as [[hour, [[people, samples], ...]], ...] (FR-255).
"""

import copy
import hashlib
import json
import logging
import os
from pathlib import Path

from company1.rules.config import RuleErrors, checked_rule, load_defaults
from company1.statistics.overcrowding import OvercrowdingDetector, overcrowding_event

log = logging.getLogger(__name__)

NAME = "overcrowding"
EVENT_FILES = ("overcrowding.statistical.jsonl",)
COPY_NAME = "baseline.json"


def _copies(state):
    """Each camera's baseline of an exported state, with its timezone, as its
    copy holds it."""
    if not state:
        return []
    timezone = state["settings"]["timezone"]
    return [
        {
            "camera_id": camera["camera_id"],
            "baseline_id": camera["baseline"]["baseline_id"],
            "timezone": timezone,
            "updated_at": camera["baseline"]["updated_at"],
            "hours": copy.deepcopy(camera["baseline"]["hours"]),
        }
        for camera in state["cameras"]
        if "baseline" in camera
    ]


def read_baseline_copy(baseline_dir, camera_id):
    """The camera's published baseline copy; FileNotFoundError when there is
    none, ValueError when it is not the camera's."""
    path = Path(baseline_dir) / str(camera_id) / NAME / COPY_NAME
    baseline = json.loads(path.read_text(encoding="utf-8"))
    if baseline["camera_id"] != camera_id:
        raise ValueError(f"Overcrowding baseline copy of another camera: {path}")
    return baseline


class Overcrowding:
    def __init__(self):
        self.detector = None
        # The runtime commits each export before asking again, or restores the
        # committed state, so the previous export is committed at the next one.
        self.exported = None
        self.committed = []
        self.copied = {}

    def configuration(self, camera_id, store):
        """Return the checked defaults with their version and the camera's
        enabled, or None to disable. enabled leaves the version unchanged."""
        try:
            defaults = load_defaults(NAME)
            values = {
                name: entry["default"] for name, entry in defaults["settings"].items()
            }
            configuration = checked_rule(NAME, values, defaults)
            content = json.dumps(defaults, sort_keys=True).encode()
            configuration["version"] = hashlib.sha256(content).hexdigest()[:16]
            saved = store.get(camera_id, NAME)
            configuration["enabled"] = saved is None or saved["enabled"]
            return configuration
        except FileNotFoundError as error:
            log.error(
                "%s: defaults file %s is missing, the detector does not run",
                NAME,
                error.filename,
            )
        except RuleErrors as error:
            for wrong in error.errors:
                log.error(
                    "%s: invalid default %s = %r, the detector does not run: %s",
                    NAME,
                    wrong["field"],
                    values.get(wrong["field"]),
                    wrong["message"],
                )
        except ValueError as error:
            log.error(
                "%s: defaults file %s.json is not valid JSON, the detector does not run: %s",
                NAME,
                NAME,
                error,
            )
        return None

    def process(self, frame, configuration):
        """The Overcrowding events decided by the observations this frame
        completes, with the defaults' version as config_version. The frame
        is processed also while events are off, which then gives none."""
        settings = {
            key: value
            for key, value in configuration.items()
            if key not in ("version", "enabled")
        }
        if self.detector is None:
            self.detector = OvercrowdingDetector(settings)
        elif settings != self.detector.settings:
            self.detector.configure(settings)
        decisions = self.detector.process(frame)
        if not configuration["enabled"]:
            return []
        return [
            overcrowding_event(
                found["event"], configuration["version"], frame["schema_version"]
            )
            for found in decisions
            if found["event"] is not None
        ]

    def rejected(self, camera_id, rejection):
        """A rejected frame is not valid, so its interval may become missing."""

    def reset(self, camera_id, cause):
        """Clear the camera's detection state; its baseline stays."""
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
        self.detector = OvercrowdingDetector(state["settings"])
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
    return Overcrowding()
