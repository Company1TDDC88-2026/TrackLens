"""Shared part of the synthetic adapters for #834's recovery tests.

Faults: FRAME_ADAPTER_TEST_FAULTS is a JSON file {label: [call, ...]}. A
listed call raises RuntimeError after its effect: "restore" (after the call
is recorded), "export_state", or "process:<raw_ref>" (after the frame is
learned, so a retry that does not go back to the committed state learns it
twice). The tests write and delete the file between steps. This module's
name starts with "_", so the runtime does not register it.
"""

import hashlib
import json
import os
from pathlib import Path


def check(label, call):
    path = os.environ.get("FRAME_ADAPTER_TEST_FAULTS")
    if path and Path(path).exists():
        if call in json.loads(Path(path).read_text()).get(label, []):
            raise RuntimeError(f"{label} fails in {call}")


def event(event_type, frame, **fields):
    """An event for <event_type>.rule.jsonl. Its id covers every field, so an
    event decided again with other values gets another id."""
    identity = {
        "camera_id": frame["camera_id"],
        "event_type": event_type,
        "event_time": frame["frame_time"],
        "raw_ref": frame["raw_ref"],
        **fields,
    }
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode())
    return {"event_id": digest.hexdigest()[:16], **identity, "detector": "rule"}
