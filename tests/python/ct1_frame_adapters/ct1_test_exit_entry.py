"""Synthetic CT3-style frame-detector adapter for #834's tests, with no
baseline.

Active tracking is the last side of each person or vehicle track per camera
(a box centre at x >= 0.5 is inside). Out then in is an entry, in then out
an exit. History is the camera/track pairs that had their entry or their
exit, kept for ever, so each is emitted at most once per camera and track,
and an exit does not block a later first entry. reset clears the camera's
active tracking only. Event ids include the config_version and the frame
time, so only the history, not the event id, stops a repeat after a reset.
"""

import copy

from company1.derivation.frame_detectors._ct1_recorder import Recorder, record
from company1.derivation.frame_detectors._ct1_recovery import event
from company1.derivation.geometry import centre

NAME = "ct1_test_exit_entry"
EVENT_FILES = ("ct1_test_exit.rule.jsonl", "ct1_test_entry.rule.jsonl")
KINDS = {("out", "in"): "entered", ("in", "out"): "exited"}
TYPES = {"entered": "ct1_test_entry", "exited": "ct1_test_exit"}


class ExitEntry(Recorder):
    def __init__(self, label):
        super().__init__(label)
        self.state = {"frames": 0, "active": {}, "entered": [], "exited": []}

    def process(self, frame, configuration):
        super().process(frame, configuration)
        camera = str(frame["camera_id"])
        active = self.state["active"].setdefault(camera, {})
        events = []
        for detection in frame["detections"]:
            if detection["class_type"] not in ("Human", "Car"):
                continue
            track = detection["object_track_id"]
            side = "in" if centre(detection["box"])[0] >= 0.5 else "out"
            kind = KINDS.get((active.get(track), side))
            active[track] = side
            if kind is None or [camera, track] in self.state[kind]:
                continue
            self.state[kind].append([camera, track])
            decided = event(
                TYPES[kind],
                frame,
                object_track_id=track,
                class_type=detection["class_type"],
                config_version=configuration["version"],
            )
            record(self.label, "decided", camera_id=frame["camera_id"], event=decided)
            events.append(decided)
        for track in frame["ended_track_ids"]:
            active.pop(track, None)
        return events

    def reset(self, camera_id, cause):
        super().reset(camera_id, cause)
        self.state["active"].pop(str(camera_id), None)

    def export_state(self):
        return copy.deepcopy(self.state)

    def restore_state(self, state):
        record(self.label, "restore", state=state)
        self.state = copy.deepcopy(state)


def create():
    return ExitEntry(NAME)
