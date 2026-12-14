"""#1013, cases 2 and 11 (FR-343 #998, FR-342 #997, FR-341 #996): the bag
handover event through the frame rules dispatcher (test issue #1106).
48-CT3-40 and 48-CT3-41.

The real FrameRulesRuntime runs the real adapter (#1011) and rule (#1009,
#1010) on the raw frames of tests/data/samples_data/ct3/bag-handover-1013.
DEFAULTS_DIR is a copy of config/defaults with that folder's
defaults/base/bag_handover.json, so the other rules keep their defaults. The
contract is the one in test_ct3_bag_handover_output.py.

Publication drops an event id it has already written, so the rule's own
suppression (FR-341) is read from what step() returns, as well as from the
published file. The frame reader is wrapped to add each detection's raw
carries_bag only where the normaliser has not, so these tests do not depend
on #1007 and still use its field once it lands. Both tests need a
bag_handover event, which only #1013 builds. The xfail is explicitly not
strict, because pyproject.toml sets xfail_strict = true and the runtime
only finds the adapter once #1011 adds it.
"""

import copy
import hashlib
import json
import shutil
from pathlib import Path

import pytest
from tests.python.ct3_bag_handover_support import sparse_handover_frames

from company1.config import load_camera_config
from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion import frame_buffer
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3/bag-handover-1013"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct3/bag-handover-1013/events.json").read_text()
)
DEFAULTS_FILE = SAMPLES / "defaults/base/bag_handover.json"
RULE = "bag_handover"
EVENT_FILE = "bag_handover.rule.jsonl"
BUFFER_NAME = "20261123T130000.000000Z.jsonl"
CAMERA = load_camera_config(SAMPLES / "camera_1.json")

pytestmark = pytest.mark.issue(1013)


def scenario_rows(scenario):
    rows = [
        json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
    ]
    chosen = [row for row in rows if row["scenario"] == scenario]
    assert len(chosen) == MANIFEST["scenarios"][scenario]["frame_count"]
    return chosen


def raw_bags():
    """carries_bag of every (frame_time, track id) in the raw messages."""
    bags = {}
    rows = [
        json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
    ]
    for number, row in enumerate(rows, start=1):
        kind, frame = normalise_frame(json.dumps(row["message"]), CAMERA, f"x:{number}")
        assert kind == "frame", frame
        for detection in row["message"]["params"]["data"]["detections"]:
            key = (frame["frame_time"], detection["object_track_id"])
            bags[key] = (detection.get("class") or {}).get("carries_bag")
    return bags


def expected_event(scenario):
    wanted = dict(EXPECTED[scenario])
    version = defaults_version()
    identity = {
        key: wanted[key]
        for key in (
            "camera_id",
            "object_track_id",
            "related_track_id",
            "event_type",
            "detector",
            "zone_id",
            "event_time",
        )
    }
    wanted["schema_version"] = 1
    wanted["config_version"] = version
    wanted["event_id"] = event_id(**identity, schema_version=1, config_version=version)
    return wanted


def defaults_version():
    defaults = json.loads(DEFAULTS_FILE.read_text())
    digest = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode())
    return digest.hexdigest()[:16]


def assert_event(event, scenario):
    wanted = expected_event(scenario)
    attributes = wanted.pop("attributes")
    assert {key: event.get(key) for key in wanted} == wanted
    assert {key: event["attributes"].get(key) for key in attributes} == attributes


class Runtime:
    """The real runtime and adapter on temporary folders."""

    def __init__(self, tmp_path, monkeypatch, defaults_file=DEFAULTS_FILE):
        defaults = tmp_path / "defaults"
        shutil.copytree(ROOT / "config/defaults", defaults)
        shutil.copy(defaults_file, defaults / "bag_handover.json")
        monkeypatch.setenv("DEFAULTS_DIR", str(defaults))
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
        ConfigurationStore().save(CAMERA.camera_id, RULE, {"enabled": True})
        bags, read_frames = raw_bags(), frame_buffer.read_frames

        def with_bags(frames_dir, camera, cursor=None):
            for kind, item, position in read_frames(frames_dir, camera, cursor):
                if kind == "frame":
                    for detection in item["detections"]:
                        key = (item["frame_time"], detection["object_track_id"])
                        detection.setdefault("carries_bag", bags.get(key))
                yield kind, item, position

        monkeypatch.setattr(frame_buffer, "read_frames", with_bags)
        self.frames, self.out = tmp_path / "frames", tmp_path / "derived"
        self.runtime = None

    def start(self):
        self.runtime = FrameRulesRuntime(
            self.frames, self.out, [CAMERA], ConfigurationStore()
        )
        assert RULE in self.runtime.adapters, "bag_handover was not discovered"
        assert RULE not in self.runtime.disabled_adapters

    def write(self, rows):
        path = self.frames / str(CAMERA.camera_id) / BUFFER_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            for row in rows:
                sink.write(json.dumps(row["message"]) + "\n")

    def step(self):
        assert RULE not in self.runtime.disabled_adapters
        return self.runtime.step()[RULE]

    def published(self):
        path = self.out / "micro_event" / EVENT_FILE
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]


def test_48_ct3_40_dispatcher_publishes_one_complete_handover(tmp_path, monkeypatch):
    runtime = Runtime(tmp_path, monkeypatch)
    runtime.start()
    runtime.write(scenario_rows("handover"))

    found = runtime.step()

    assert len(found) == 1, found
    assert_event(found[0], "handover")
    assert runtime.published() == found
    assert runtime.step() == [] and runtime.published() == found


@pytest.mark.parametrize("restart", [True, False])
def test_48_ct3_41_replayed_handover_is_not_published_again(
    tmp_path, monkeypatch, restart
):
    runtime = Runtime(tmp_path, monkeypatch)
    runtime.start()
    handover = scenario_rows("handover")
    runtime.write(handover)
    (first,) = runtime.step()
    if restart:
        runtime.start()
        assert runtime.step() == [], "restart published the handover again"

    runtime.write(handover)  # the camera clock steps back: the same frames again

    assert runtime.step() == [], "the replayed handover was decided again"
    assert runtime.published() == [first]
    runtime.write(scenario_rows("second-receiver"))
    (control,) = runtime.step()
    assert_event(control, "second-receiver")
    assert runtime.published() == [first, control]


def sparse_rows(case):
    """#1291's fictional frames as the camera's messages."""
    rows = []
    for frame in sparse_handover_frames(case)[1].values():
        message = copy.deepcopy(scenario_rows("handover")[0]["message"])
        message["params"]["timestamp"] = frame["published_at"]
        data = message["params"]["data"]
        data["timestamp"] = frame["frame_time"]
        data["detections"] = []
        for detection in frame["detections"]:
            kind = {"type": "Human", "score": detection["class_score"]}
            if detection["carries_bag"]:
                kind["carries_bag"] = True
            data["detections"].append(
                {
                    "object_track_id": detection["object_track_id"],
                    "bounding_box": detection["box"],
                    "class": kind,
                }
            )
        rows.append({"message": message})
    return rows


@pytest.mark.issue(1291)
def test_50_ct5_7_dispatcher_publishes_a_sparse_handover(tmp_path, monkeypatch):
    found = {}
    for case in ("handover", "giver-keeps"):
        runtime = Runtime(
            tmp_path / case, monkeypatch, ROOT / "config/defaults/bag_handover.json"
        )
        runtime.start()
        runtime.write(sparse_rows(case))
        found[case] = runtime.step()
        assert runtime.published() == found[case]
    (event,) = found["handover"]
    series, frames = sparse_handover_frames("handover")
    assert event["object_track_id"] == series["tracks"]["receiver"]
    assert event["attributes"]["giver_track_id"] == series["tracks"]["giver"]
    assert event["event_time"] == frames[5]["frame_time"]
    assert found["giver-keeps"] == []
