"""Synthetic frame-detector adapter for #832's tests: takes Forbidden zone's event file."""

from company1.derivation.frame_detectors._ct1_recorder import Recorder

NAME = "ct1_test_takes_fz"
EVENT_FILES = ("forbidden_zone.rule.jsonl",)


def create():
    return Recorder("ct1_test_takes_fz")
