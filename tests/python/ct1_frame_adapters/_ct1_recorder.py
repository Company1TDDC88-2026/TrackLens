"""Shared part of the synthetic frame-detector adapters for #832's tests.

The tests copy the adapters they need into a temporary folder and add it to
company1.derivation.frame_detectors.__path__. Each adapter call is one JSON
line in FRAME_ADAPTER_TEST_LOG. The configuration of each adapter and camera
comes from the JSON file FRAME_ADAPTER_TEST_CONFIG, {label: {camera_id: config
or null}}; without an entry it is {"version": "v1"}. This module's name starts
with "_", so the runtime does not register it.
"""

import json
import os
from pathlib import Path


def record(label, call, **fields):
    with open(os.environ["FRAME_ADAPTER_TEST_LOG"], "a") as log:
        log.write(json.dumps({"adapter": label, "call": call, **fields}) + "\n")


class Recorder:
    """Records every call and keeps a count of processed frames as its state."""

    def __init__(self, label):
        self.label = label
        self.state = {"frames": 0}
        record(label, "create")

    def configuration(self, camera_id, store):
        path = os.environ.get("FRAME_ADAPTER_TEST_CONFIG")
        configs = (
            json.loads(Path(path).read_text()) if path and Path(path).exists() else {}
        )
        return configs.get(self.label, {}).get(str(camera_id), {"version": "v1"})

    def process(self, frame, configuration):
        record(
            self.label,
            "process",
            camera_id=frame["camera_id"],
            frame=frame,
            version=configuration["version"],
        )
        self.state["frames"] += 1
        return []

    def rejected(self, camera_id, rejection):
        record(self.label, "rejected", camera_id=camera_id, rejection=rejection)

    def reset(self, camera_id, cause):
        record(self.label, "reset", camera_id=camera_id, cause=cause)

    def export_state(self):
        return dict(self.state)

    def restore_state(self, state):
        record(self.label, "restore", state=state)
        self.state = dict(state)
