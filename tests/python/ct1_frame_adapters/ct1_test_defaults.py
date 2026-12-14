"""Synthetic defaults-only frame-detector adapter for #832's tests: its
configuration is DEFAULTS_DIR/ct1_test_defaults.json, the same for every
camera, with no saved rule. Its version is the first 16 hex characters of the
SHA-256 of the defaults as JSON with sorted keys, as #832 asks of
vehicle_exit_entry."""

import hashlib
import json

from company1.derivation.frame_detectors._ct1_recorder import Recorder
from company1.rules.config import load_defaults

NAME = "ct1_test_defaults"
EVENT_FILES = ("ct1_test_defaults.rule.jsonl",)


class DefaultsOnly(Recorder):
    def configuration(self, camera_id, store):
        defaults = load_defaults(NAME)
        canonical = json.dumps(defaults, sort_keys=True)
        version = hashlib.sha256(canonical.encode()).hexdigest()[:16]
        return {**defaults, "version": version}


def create():
    return DefaultsOnly(NAME)
