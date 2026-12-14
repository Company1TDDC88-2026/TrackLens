"""Synthetic rule adapter for #833's tests: on every frame of a camera it
returns the event of the first detection this instance saw on that camera
again, so its event_id repeats, with the current frame's raw_ref in its
attributes, so its payload changes."""

from company1.derivation.frame_detectors._ct1_events import Emitter, build

NAME = "ct1_test_repeat"
EVENT_FILES = ("repeat_probe.rule.jsonl",)


class Repeat(Emitter):
    def __init__(self, label):
        super().__init__(label)
        self.first = {}

    def events(self, frame, configuration):
        camera_id = frame["camera_id"]
        if camera_id not in self.first and frame["detections"]:
            self.first[camera_id] = frame, frame["detections"][0]
        if camera_id not in self.first:
            return []
        first, detection = self.first[camera_id]
        return [
            build(
                first,
                detection,
                "repeat_probe",
                "rule",
                configuration,
                attributes={"raw_ref": frame["raw_ref"]},
            )
        ]


def create():
    return Repeat(NAME)
