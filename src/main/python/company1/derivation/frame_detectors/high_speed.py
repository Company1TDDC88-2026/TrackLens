"""Live High speed rule (FR-186, FR-185, FR-251, #918), CT5's frame adapter.

Each new observation of a track with an enabled rule gives one segment speed
from the shared calculation (#916). The first run that stays strictly above
the class limit for t_speed confirms the track's only rule event (#1015),
which is built and stored as in #901. Statistical events are independent.

A new configuration version (#902, FR-210) applies from the camera's next
frame: tracks of a class whose rule_enabled, speed_limit or t_speed changed
lose their pending confirmation and last observation. Confirmed tracks stay
suppressed under the new version.
"""

import copy

from company1.derivation.high_speed import (
    HighSpeedEpisodes,
    high_speed_event,
    mapped_class,
    segment_speed_body_heights,
    sustained_speed,
)

NAME = "high_speed"
EVENT_FILES = ("high_speed.rule.jsonl",)
CLASSES = ("Vehicle", "Human")
RULE_SETTINGS = ("rule_enabled", "speed_limit", "t_speed")


def _key(camera_id, object_track_id):
    return f"{camera_id}:{object_track_id}"


class HighSpeed:
    def __init__(self):
        self.episodes = HighSpeedEpisodes()
        self.tracks = {}
        self.cameras = {}

    def configuration(self, camera_id, store):
        """The camera's saved High speed settings, or None so the rule does
        not run when no class has its rule enabled."""
        saved = store.get(camera_id, NAME)
        if saved is None or not any(saved[name]["rule_enabled"] for name in CLASSES):
            return None
        return saved

    def process(self, frame, configuration):
        camera_id = frame["camera_id"]
        self._apply_version(camera_id, configuration)
        events = []
        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            key = _key(camera_id, track_id)
            track = self.tracks.get(key)
            if track is None:
                if detection["class_type"] is None or self.episodes.rule_fired(
                    camera_id, track_id
                ):
                    continue
                track = {
                    "class_type": mapped_class(detection["class_type"]),
                    "last": None,
                    "run": [],
                    "active": False,
                }
                self.tracks[key] = track
            if track["class_type"] is None:
                continue
            settings = configuration[track["class_type"]]
            if not settings["rule_enabled"]:
                continue
            event = self._observe(frame, detection, track, settings, configuration)
            if event is not None:
                events.append(event)
        for track_id in frame["ended_track_ids"]:
            self.tracks.pop(_key(camera_id, track_id), None)
        return events

    def _apply_version(self, camera_id, configuration):
        rules = {
            name: [configuration[name][key] for key in RULE_SETTINGS]
            for name in CLASSES
        }
        previous = self.cameras.get(str(camera_id))
        self.cameras[str(camera_id)] = {
            "version": configuration["version"],
            "rules": rules,
        }
        if previous is None or previous["version"] == configuration["version"]:
            return
        changed = {name for name in CLASSES if previous["rules"][name] != rules[name]}
        prefix = f"{camera_id}:"
        cleared = []
        for key, track in self.tracks.items():
            if key.startswith(prefix) and track["class_type"] in changed:
                track["last"], track["run"] = None, []
                cleared.append(key[len(prefix) :])
        self.episodes.reset(camera_id, cleared)

    def _observe(self, frame, detection, track, settings, configuration):
        if track["active"]:
            return None
        current = {"t": frame["frame_time"], "box": detection["box"].copy()}
        previous, track["last"] = track["last"], current
        if previous is None:
            return None
        speed = segment_speed_body_heights(previous, current, frame["image"])
        exceeds = None if speed is None else speed > settings["speed_limit"]
        t_speed = settings["t_speed"]
        confirmed = self.episodes.rule(
            {
                "camera_id": frame["camera_id"],
                "object_track_id": detection["object_track_id"],
                "segment_start": previous["t"],
                "frame_time": frame["frame_time"],
                "exceeds": exceeds,
            },
            t_speed,
        )
        if exceeds is not True:
            track["run"] = []
            return None
        track["run"] = track["run"] or [previous]
        track["run"].append(current)
        if not confirmed:
            return None
        sustained = sustained_speed(track["run"], frame["image"], t_speed)
        track["run"], track["active"] = [], True
        return high_speed_event(
            {
                "camera_id": frame["camera_id"],
                "object_track_id": detection["object_track_id"],
                "class_type": track["class_type"],
                "detector": "rule",
                "event_time": frame["frame_time"],
                "bounding_box": detection["box"],
                "schema_version": frame["schema_version"],
                "config_version": configuration["version"],
                "confirmation_time": t_speed,
                "speed": sustained["speed"],
                "threshold": settings["speed_limit"],
            }
        )

    def rejected(self, camera_id, rejection):
        """An invalid frame interrupts confirmation like a reset."""
        self.reset(camera_id, "rejected")

    def reset(self, camera_id, cause):
        """Drop this camera's pending confirmations and last observations;
        confirmed tracks stay suppressed. A config_version
        reset is applied per class by process()."""
        if cause == "config_version":
            return
        prefix = f"{camera_id}:"
        for key, track in self.tracks.items():
            if key.startswith(prefix):
                track["last"], track["run"] = None, []
        self.episodes.reset(camera_id)

    def export_state(self):
        """JSON state, detached from subsequent processing and runtime rollback."""
        return {
            "episodes": self.episodes.export_state(),
            "tracks": copy.deepcopy(self.tracks),
            "cameras": copy.deepcopy(self.cameras),
        }

    def restore_state(self, state):
        """Restore committed tracks and episodes; an empty state is new."""
        self.episodes = HighSpeedEpisodes()
        self.episodes.restore_state(state["episodes"])
        self.tracks = copy.deepcopy(state["tracks"])
        self.cameras = copy.deepcopy(state.get("cameras", {}))


def create():
    return HighSpeed()
