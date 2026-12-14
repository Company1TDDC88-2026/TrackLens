"""Synthetic rule adapter for #833's tests: one rule_probe event for every
Human detection in every frame, so one track gets an event per frame."""

from company1.derivation.frame_detectors._ct1_events import Emitter, build, humans

NAME = "ct1_test_rule_events"
EVENT_FILES = ("rule_probe.rule.jsonl",)


class RuleEvents(Emitter):
    def events(self, frame, configuration):
        return [
            build(
                frame,
                detection,
                "rule_probe",
                "rule",
                configuration,
                attributes={"raw_ref": frame["raw_ref"]},
            )
            for detection in humans(frame)
        ]


def create():
    return RuleEvents(NAME)
