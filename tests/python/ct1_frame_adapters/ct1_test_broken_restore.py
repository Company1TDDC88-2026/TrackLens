"""Synthetic frame-detector adapter for #832's tests: restoring its state
fails."""

from company1.derivation.frame_detectors._ct1_recorder import Recorder, record

NAME = "ct1_test_broken_restore"
EVENT_FILES = ("ct1_test_broken_restore.rule.jsonl",)


class BrokenRestore(Recorder):
    def restore_state(self, state):
        record(self.label, "restore", state=state)
        raise RuntimeError("ct1_test_broken_restore fails in restore_state()")


def create():
    return BrokenRestore(NAME)
