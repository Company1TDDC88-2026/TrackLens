"""Synthetic frame-detector adapter for #832's tests: processing a frame of
camera 1 fails, after the call is recorded."""

from company1.derivation.frame_detectors._ct1_recorder import Recorder

NAME = "ct1_test_broken_process"
EVENT_FILES = ("ct1_test_broken_process.rule.jsonl",)


class BrokenProcess(Recorder):
    def process(self, frame, configuration):
        events = super().process(frame, configuration)
        if frame["camera_id"] == 1:
            raise RuntimeError("ct1_test_broken_process fails on camera 1")
        return events


def create():
    return BrokenProcess(NAME)
