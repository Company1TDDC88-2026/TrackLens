"""Synthetic rule adapter for #833's tests: it owns unowned_probe.rule.jsonl,
and for every Human detection returns one event for that file and one for
each of these files it does not own: unowned_probe.statistical.jsonl (the
other kind), forbidden_zone.rule.jsonl (Forbidden zone's),
rule_probe.rule.jsonl (ct1_test_rule_events') and nobody_probe.rule.jsonl
(nobody's)."""

from company1.derivation.frame_detectors._ct1_events import Emitter, build, humans

NAME = "ct1_test_unowned"
EVENT_FILES = ("unowned_probe.rule.jsonl",)
TARGETS = (
    ("unowned_probe", "rule"),
    ("unowned_probe", "statistical"),
    ("forbidden_zone", "rule"),
    ("rule_probe", "rule"),
    ("nobody_probe", "rule"),
)


class Unowned(Emitter):
    def events(self, frame, configuration):
        return [
            build(
                frame,
                detection,
                event_type,
                detector,
                configuration,
                attributes={"from": NAME},
            )
            for detection in humans(frame)
            for event_type, detector in TARGETS
        ]


def create():
    return Unowned(NAME)
