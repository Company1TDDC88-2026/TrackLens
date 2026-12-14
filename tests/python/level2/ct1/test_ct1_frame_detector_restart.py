"""#832 CT1: a restart restores what the detector saved (basic save and
restore, #832; ADR 0021, the runtime contract of 2026-11-16, point 1).
47-CT1-38.

This test was written with #834's recovery tests and uses their harness
(test_ct1_frame_detector_recovery.py), but #832's basic save and restore
already satisfies it, so it belongs to #832: otherwise it would pass as a
strict expected failure of #834 once #832 lands (agreed with the #832/#834
developer on #834, 17 November 2026).
"""

import pytest
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import (
    LEARNER,
    Recovery,
    ref,
    refs,
)

pytestmark = [
    pytest.mark.issue(832),
]


def test_47_ct1_38_a_restart_does_not_read_again_from_the_last_reset(
    tmp_path, monkeypatch
):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    detectors.configure({LEARNER: {"1": {"version": "v2"}}})
    detectors.write(1, "next", file=1)
    detectors.step()
    assert detectors.resets(LEARNER) == ["config_version"]

    mark = detectors.mark()
    detectors.start()
    detectors.write(1, "later", file=2)
    detectors.step()

    assert detectors.processed(LEARNER, mark) == refs(1, 2, "later")
    assert detectors.resets(LEARNER, mark) == []
    assert [e["raw_ref"] for e in detectors.decided(LEARNER, mark)] == [ref(1, 2, 2)]

    detectors.configure({LEARNER: {"1": {"version": "v3"}}})  # while stopped
    detectors.write(1, "last", file=3)
    mark = detectors.mark()
    detectors.start()
    detectors.step()

    assert detectors.sequence_of(LEARNER, mark) == [
        ("reset", "config_version", None)
    ] + [("process", None, r) for r in refs(1, 3, "last")]
    every = (
        refs(1, 0, "warm")
        + refs(1, 1, "next")
        + refs(1, 2, "later")
        + refs(1, 3, "last")
    )
    assert detectors.committed()[LEARNER]["learned"]["1"] == {r: 1 for r in every}


def test_adapter_events_are_returned_unchanged_for_publication(tmp_path, monkeypatch):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    runtime = detectors.start()

    events = runtime.step()

    assert events[LEARNER] == detectors.decided(LEARNER)
    assert events[LEARNER]
