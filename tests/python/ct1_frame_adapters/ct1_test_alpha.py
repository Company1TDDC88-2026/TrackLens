"""Synthetic frame-detector adapter for #832's tests: records every call."""

from company1.derivation.frame_detectors._ct1_recorder import Recorder

NAME = "ct1_test_alpha"
EVENT_FILES = ("ct1_test_alpha.rule.jsonl",)


def create():
    return Recorder("ct1_test_alpha")
