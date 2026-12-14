"""Synthetic frame-detector adapter with a baseline, for #834's tests.

Its baseline counts every frame it learns, keyed by the frame's position
(raw_ref), so a frame learned twice shows as 2, and it keeps the learned
position. Its detection state is the number of frames in a row with a
person: at two it decides an event and starts again. The event names how
many observations were learned when it was decided, so the same frame
decided again after more learning gets another event id. reset clears the
camera's detection state only.
"""

import copy

from company1.derivation.frame_detectors._ct1_recorder import Recorder, record
from company1.derivation.frame_detectors._ct1_recovery import check, event

NAME = "ct1_test_learner"
EVENT_FILES = ("ct1_test_learner.rule.jsonl",)


class Learner(Recorder):
    def __init__(self, label):
        super().__init__(label)
        self.state = {
            "frames": 0,
            "baseline_id": "b1",
            "learned": {},
            "position": {},
            "in_a_row": {},
        }

    def process(self, frame, configuration):
        super().process(frame, configuration)
        camera = str(frame["camera_id"])
        learned = self.state["learned"].setdefault(camera, {})
        learned[frame["raw_ref"]] = learned.get(frame["raw_ref"], 0) + 1
        self.state["position"][camera] = frame["raw_ref"]
        check(self.label, f"process:{frame['raw_ref']}")
        person = any(d["class_type"] == "Human" for d in frame["detections"])
        row = self.state["in_a_row"].get(camera, 0) + 1 if person else 0
        events = []
        if row == 2:
            total = sum(sum(c.values()) for c in self.state["learned"].values())
            decided = event(
                NAME, frame, learned=total, baseline_id=self.state["baseline_id"]
            )
            record(self.label, "decided", camera_id=frame["camera_id"], event=decided)
            events.append(decided)
            row = 0
        self.state["in_a_row"][camera] = row
        return events

    def reset(self, camera_id, cause):
        super().reset(camera_id, cause)
        self.state["in_a_row"].pop(str(camera_id), None)

    def export_state(self):
        check(self.label, "export_state")
        return copy.deepcopy(self.state)

    def restore_state(self, state):
        record(self.label, "restore", state=state)
        check(self.label, "restore")
        self.state = copy.deepcopy(state)


def create():
    return Learner(NAME)
