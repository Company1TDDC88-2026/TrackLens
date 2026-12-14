"""#1239 (test issue #1240): the frame Tailgating event file through the real
frame rules runtime (FR-126; ADR 0021, update of 2026-11-30). 49-CT2-12.

The real FrameRulesRuntime discovers the #1239 adapter and reads synthetic
raw frames (R3) of the one-leader scenario in
tests/data/samples_data/ct2/tailgating-frames-1239 from a frame buffer file.
The camera's tailgating configuration is saved under RULES_DIR. The event
goes to micro_event/tailgating_frames.rule.jsonl, and a
tailgating.rule.jsonl with an event published from completed tracks stays
byte for byte as it was. The detector contract is the one in
level1/ct2/test_ct2_tailgating_frames.py.
"""

import importlib
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.derivation.frame_rules import FrameRulesRuntime
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct2/tailgating-frames-1239"
SCENARIOS = json.loads((SAMPLES / "scenarios.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct2/tailgating-frames-1239/events.json").read_text()
)
BASE_TIME = datetime.fromisoformat(SCENARIOS["base_time"])
CAMERA = load_camera_config(SAMPLES / f"camera_{SCENARIOS['cameras'][0]}.json")
BUFFER_NAME = "20261130T100000.000000Z.jsonl"
SCENARIO = "one-leader"


def at(seconds):
    return (BASE_TIME + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def raw_lines(name):
    """The scenario's raw frame.v1 messages in time order, one per time step."""
    by_time = {}
    for short, points in SCENARIOS["scenarios"][name]["tracks"].items():
        for seconds, where, class_type in points:
            detection = {
                "object_track_id": SCENARIOS["tracks"][short],
                "bounding_box": dict(SCENARIOS["boxes"][where]),
            }
            if class_type is not None:
                detection["class"] = {"type": class_type, "score": 0.9}
            by_time.setdefault(seconds, []).append(detection)
    return [
        json.dumps(
            {
                "jsonrpc": "2.0",
                "method": "data-hub_v1:topicSample",
                "params": {
                    "data": {
                        "channel_id": 1,
                        "timestamp": at(seconds),
                        "detections": by_time[seconds],
                    },
                    "instance": {"channel_id": 1},
                    "isHistorical": False,
                    "subscriptionId": "fictional-1239",
                    "timestamp": at(seconds + 0.25),
                    "topic": "com.axis.scene.frame.v1",
                },
            }
        )
        + "\n"
        for seconds in sorted(by_time)
    ]


@pytest.mark.issue(1239)
def test_49_ct2_12_runtime_writes_tailgating_frames_and_keeps_old_file(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    ConfigurationStore().save(
        CAMERA.camera_id, "tailgating", SCENARIOS["configuration"]
    )
    out = tmp_path / "derived"
    old_file = out / "micro_event" / EXPECTED["old_event_file"]
    old_file.parent.mkdir(parents=True)
    shutil.copy(SAMPLES / EXPECTED["old_event_file"], old_file)
    old_bytes = old_file.read_bytes()
    buffer = tmp_path / "frames" / str(CAMERA.camera_id) / BUFFER_NAME
    buffer.parent.mkdir(parents=True)
    buffer.write_text("".join(raw_lines(SCENARIO)), newline="\n")
    name = importlib.import_module(
        "company1.derivation.frame_detectors.tailgating"
    ).NAME

    runtime = FrameRulesRuntime(
        tmp_path / "frames", out, [CAMERA], ConfigurationStore()
    )
    assert name in runtime.adapters and name not in runtime.disabled_adapters
    found = runtime.step()[name]

    (wanted,) = EXPECTED["scenarios"][SCENARIO]
    assert [event["object_track_id"] for event in found] == [
        SCENARIOS["tracks"][wanted["follower"]]
    ]
    assert found[0]["event_type"] == EXPECTED["event_type"]
    assert found[0]["detector"] == EXPECTED["detector"]
    published = out / "micro_event" / EXPECTED["event_file"]
    assert [json.loads(line) for line in published.read_text().splitlines()] == found
    assert old_file.read_bytes() == old_bytes
