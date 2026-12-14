"""Bag handover (US-040, FR-341 to FR-347), CT3's frame adapter.

The frame rules dispatcher runs this adapter for every camera that delivers
frames and publishes what process() reports on the frame that reported it.
Its settings are #1008's defaults file config/defaults/bag_handover.json, the
same for every camera. Only enabled is saved per camera (FR-364, #1012);
without a saved enabled true the camera is off. A missing or invalid file
stops the rule and logs why.

Each camera has its own active rule state and emitted-event history. A reset
clears only that camera's active state (its persons, bags and meetings, #1009
and #1010) and keeps its history; both are exported and restored through the
frame rules runtime (ADR 0021, #1011). A handover the rule confirms becomes a
bag_handover event (#1013), reported at most once per receiver and bag gain,
and the camera's history is created when it first reports one.
"""

import hashlib
import json

from company1.rules import bag_handover as rule
from company1.rules.config import load_defaults
from company1.store.event_id import event_id

NAME = "bag_handover"
EVENT_FILES = ("bag_handover.rule.jsonl",)


class BagHandover:
    def __init__(self):
        self.cameras = {}
        self.emitted = {}

    def configuration(self, camera_id, store):
        """Return the checked defaults with their version, or None to stop the rule.

        The version is the first 16 hex characters of the SHA-256 of the
        defaults as JSON with sorted keys (ADR 0010).
        """
        saved = store.get(camera_id, NAME)
        if saved is None or saved.get("enabled") is not True:
            return None
        configuration = rule.configuration()
        if configuration is None:
            return None
        content = json.dumps(load_defaults(NAME), sort_keys=True).encode()
        configuration["version"] = hashlib.sha256(content).hexdigest()[:16]
        return configuration

    def _event(self, frame, handover, configuration):
        """The event for the receiver, with the giver as a role (ADR 0022)."""
        identity = {
            "camera_id": frame["camera_id"],
            "event_type": NAME,
            "event_time": handover["event_time"],
            "object_track_id": handover["receiver_track_id"],
            "related_track_id": None,
            "detector": "rule",
            "zone_id": None,
            "schema_version": frame["schema_version"],
            "config_version": configuration["version"],
        }
        return {
            **identity,
            "event_id": event_id(**identity),
            "class_type": "Human",
            "anomaly": None,
            "bounding_box": dict(handover["bounding_box"]),
            "attributes": {
                "giver_track_id": handover["giver_track_id"],
                "meeting_time": handover["meeting_time"],
            },
        }

    def process(self, frame, configuration):
        """Send the frame to its camera's rule and return the new events.

        A bag gain is the receiver's track id with the time of its first bag
        report after the meeting (FR-342). Each gain is reported once (FR-341).
        The history leaves out config_version, so the same frames processed
        again after any reset or restore report nothing.
        """
        camera_id = frame["camera_id"]
        handovers = self.cameras.setdefault(camera_id, rule.Handovers())
        events = []
        for handover in handovers.observe(frame, configuration):
            gain = (handover["receiver_track_id"], handover["event_time"])
            history = self.emitted.setdefault(camera_id, set())
            if gain not in history:
                history.add(gain)
                events.append(self._event(frame, handover, configuration))
        return events

    def rejected(self, camera_id, rejection):
        """A rejected frame is not observed, so it changes nothing."""

    def reset(self, camera_id, cause):
        """Clear this camera's persons, bags and meetings, keeping its history."""
        self.cameras.pop(camera_id, None)

    def export_state(self):
        """Return detached JSON state. Camera ids are values in lists, so JSON
        cannot turn numeric dictionary keys into strings. A history is a sorted
        list of [receiver track id, gain time]."""
        return {
            "cameras": [
                {"camera_id": camera_id, "state": handovers.export_state()}
                for camera_id, handovers in self.cameras.items()
            ],
            "emitted": [
                {"camera_id": camera_id, "history": sorted(map(list, history))}
                for camera_id, history in self.emitted.items()
            ],
        }

    def restore_state(self, state):
        """Replace active state and histories with the committed checkpoint."""
        cameras = {}
        for saved in state["cameras"]:
            cameras[saved["camera_id"]] = rule.Handovers()
            cameras[saved["camera_id"]].restore_state(saved["state"])
        self.cameras = cameras
        self.emitted = {
            saved["camera_id"]: {tuple(gain) for gain in saved["history"]}
            for saved in state["emitted"]
        }


def create():
    return BagHandover()
