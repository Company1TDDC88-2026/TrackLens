"""#1011, case 2 (FR-347, #1002) and case 11 (FR-345, #1000): the bag handover
adapter in the frame rules dispatcher (test issue #1101). 48-CT3-9 to 48-CT3-12.

Test contract agreed in #1101 (deployment README, "Team-owned frame adapters"):

    company1.derivation.frame_detectors.bag_handover declares
        NAME = "bag_handover", EVENT_FILES = ("bag_handover.rule.jsonl",) and
        create(), whose detector implements the #832 interface.

The real FrameRulesRuntime discovers, steps and restarts the adapter. Its
configuration() and process() are replaced on the instance by a stand-in that
reports one result on the completion frame (#1011: "D's result or a
stand-in"), so these tests need neither the defaults loader (#1008), the
carries_bag field (#1007) nor the rule (#1009, #1010). Event fields and
duplicate suppression are #1013's. The xfail is not strict: every test first
imports the adapter module, which only #1011 adds.
"""

import importlib
import json
import logging
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3/bag-handover-1011"
SCENARIOS = json.loads((SAMPLES / "scenarios.json").read_text())
DEFAULTS = json.loads(
    (DATA / "expected_results/ct3/bag-handover-defaults.json").read_text()
)
CONFIGURATION = DEFAULTS["values"] | {"version": SCENARIOS["configuration_version"]}
RULE = "bag_handover"
EVENT_FILE = "bag_handover.rule.jsonl"
BUFFER_NAME = "20261123T100000.000000Z.jsonl"

pytestmark = pytest.mark.issue(1011)


def adapter_module():
    # imported here, so this file collects before #1011 adds the module
    return importlib.import_module(f"company1.derivation.frame_detectors.{RULE}")


def scenario():
    """Raw rows, the cameras, and (camera_id, frame_time) of every row."""
    rows = [
        json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
    ]
    assert len(rows) == SCENARIOS["frame_count"]
    cameras = {
        camera_id: load_camera_config(SAMPLES / f"camera_{camera_id}.json")
        for camera_id in sorted({row["camera_id"] for row in rows})
    }
    keys = []
    for number, row in enumerate(rows, start=1):
        camera = cameras[row["camera_id"]]
        kind, frame = normalise_frame(
            json.dumps(row["message"]), camera, f"{camera.camera_id}/x:{number}"
        )
        assert kind == "frame", frame
        keys.append((frame["camera_id"], frame["frame_time"]))
    return rows, list(cameras.values()), keys


ROWS, CAMERAS, KEYS = scenario()
COMPLETION = [key for key in KEYS if key[0] == SCENARIOS["completion"]["camera_id"]][
    SCENARIOS["completion"]["frame"]
]


def completion_event(frame):
    detection = frame["detections"][0]
    identity = {
        "camera_id": frame["camera_id"],
        "event_type": RULE,
        "event_time": frame["frame_time"],
        "object_track_id": detection["object_track_id"],
        "related_track_id": None,
        "detector": "rule",
        "zone_id": None,
        "schema_version": frame["schema_version"],
        "config_version": CONFIGURATION["version"],
    }
    return {
        **identity,
        "event_id": event_id(**identity),
        "class_type": "Human",
        "anomaly": None,
        "bounding_box": detection["box"].copy(),
        "attributes": {},
    }


class Runtime:
    """The real runtime on temporary folders, with the stand-in installed."""

    def __init__(self, tmp_path, monkeypatch):
        self.module = adapter_module()
        self.monkeypatch = monkeypatch
        monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
        self.frames, self.out = tmp_path / "frames", tmp_path / "derived"
        self.seen, self.decided = [], []
        self.runtime = None

    def start(self):
        self.runtime = FrameRulesRuntime(
            self.frames, self.out, CAMERAS, ConfigurationStore()
        )
        assert RULE in self.runtime.adapters, "bag_handover was not discovered"
        assert RULE not in self.runtime.disabled_adapters
        adapter = self.runtime.adapters[RULE]
        self.monkeypatch.setattr(
            adapter, "configuration", lambda camera_id, store: dict(CONFIGURATION)
        )
        self.monkeypatch.setattr(adapter, "process", self.stand_in)
        return adapter

    def stand_in(self, frame, configuration):
        assert configuration == CONFIGURATION
        key = (frame["camera_id"], frame["frame_time"])
        self.seen.append(key)
        return [completion_event(frame)] if key == COMPLETION else []

    def write(self, rows):
        for row in rows:
            path = self.frames / str(row["camera_id"]) / BUFFER_NAME
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as sink:
                sink.write(json.dumps(row["message"]) + "\n")

    def step(self):
        found = self.runtime.step()[RULE]
        self.decided.extend(found)
        return found

    def published(self):
        path = self.out / "micro_event" / EVENT_FILE
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def checkpoint(self):
        return json.loads((self.out / "frame_detectors" / f"{RULE}.json").read_text())


def test_48_ct3_9_runtime_discovers_the_bag_handover_adapter(
    tmp_path, monkeypatch, caplog
):
    runtime = Runtime(tmp_path, monkeypatch)
    assert runtime.module.NAME == RULE
    assert runtime.module.EVENT_FILES == (EVENT_FILE,)

    with caplog.at_level(logging.INFO):
        runtime.start()

    assert runtime.runtime.adapter_files[RULE] == {EVENT_FILE}
    messages = [record.getMessage() for record in caplog.records]
    for camera in CAMERAS:
        assert f"frame adapter {RULE}: camera {camera.camera_id} start" in messages


def test_48_ct3_10_every_frame_of_every_camera_reaches_the_rule(tmp_path, monkeypatch):
    runtime = Runtime(tmp_path, monkeypatch)
    runtime.start()
    split = SCENARIOS["split"]

    for chunk in (ROWS[:3], ROWS[3:split], [], ROWS[split:]):
        runtime.write(chunk)
        runtime.step()

    assert sorted(runtime.seen) == sorted(KEYS), "a frame was lost or repeated"
    for camera in CAMERAS:
        assert [key for key in runtime.seen if key[0] == camera.camera_id] == [
            key for key in KEYS if key[0] == camera.camera_id
        ], "frames reached the rule out of capture order"


def test_48_ct3_11_result_is_published_on_the_completing_frame(tmp_path, monkeypatch):
    runtime = Runtime(tmp_path, monkeypatch)
    runtime.start()
    completing = KEYS.index(COMPLETION)

    for index, row in enumerate(ROWS):
        runtime.write([row])
        found = runtime.step()
        published = runtime.published()
        if index < completing:
            assert found == [] and published == [], f"published before row {index}"
        elif index == completing:
            assert len(found) == 1 and published == found
        else:
            assert found == [] and published == runtime.decided
    runtime.step()

    assert runtime.published() == runtime.decided
    assert [event["event_time"] for event in runtime.published()] == [COMPLETION[1]]


def test_48_ct3_12_restart_restores_the_committed_state(tmp_path, monkeypatch):
    split = SCENARIOS["split"]
    runtime = Runtime(tmp_path, monkeypatch)
    old = runtime.start()
    runtime.write(ROWS[:split])
    runtime.step()
    checkpoint = runtime.checkpoint()
    assert json.loads(json.dumps(old.export_state())) == checkpoint["state"]

    new = runtime.start()

    assert new is not old, "restart reused the previous detector"
    assert json.loads(json.dumps(new.export_state())) == checkpoint["state"]
    runtime.seen.clear()
    runtime.step()
    assert runtime.seen == [], "restart sent committed frames to the rule again"
    runtime.write(ROWS[split:])
    runtime.step()
    assert sorted(runtime.seen) == sorted(KEYS[split:])
    assert runtime.published() == runtime.decided
