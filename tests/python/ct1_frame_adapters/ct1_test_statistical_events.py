"""Synthetic statistical adapter for #833's tests: one statistical_probe event
for every frame with a Human, about its first Human, with its evidence in
anomaly."""

from company1.derivation.frame_detectors._ct1_events import Emitter, build, humans

NAME = "ct1_test_statistical_events"
EVENT_FILES = ("statistical_probe.statistical.jsonl",)


class StatisticalEvents(Emitter):
    def events(self, frame, configuration):
        people = humans(frame)
        if not people:
            return []
        return [
            build(
                frame,
                people[0],
                "statistical_probe",
                "statistical",
                configuration,
                anomaly={"score": len(frame["detections"]), "threshold": 1},
            )
        ]


def create():
    return StatisticalEvents(NAME)
