"""#1239 (test issue #1240): Tailgating on frames (FR-124, FR-125, FR-126,
FR-285; ADR 0021, update of 2026-11-30). 49-CT2-1 to 49-CT2-11.

Test contract: company1.derivation.frame_detectors.tailgating is a frame
rules adapter like bag_handover (ADR 0021, update of 2026-11-16): create()
returns the detector, configuration(camera_id, store) returns the camera's
saved tailgating configuration with its saved version, or None when it is
missing, disabled or lacks A, B, min_delta or max_delta (FR-285).
process(frame, configuration) returns the events decided on that frame,
reset(camera_id, cause) clears that camera's Tailgating state, and
export_state() and restore_state() carry it over a restart. The runtime
calls reset() on a new configuration version, on frames deleted before they
were read and on a step back in frame_time, so those causes are tested here
through reset(). The event file is tested through the real runtime in
level2/ct2/test_ct2_tailgating_frames_runtime.py.

The frames are synthetic (R3): raw frame.v1 messages built from
tests/data/samples_data/ct2/tailgating-frames-1239/scenarios.json and
normalised with normalise_frame. A track is at A, B, another cell or out of
the grid; the grid is 4 x 4 with A in row 3 and B in row 2. The adapter module
is imported inside the tests, so this file collects before #1239 adds it.

49-CT2-11 runs the watcher's --once CLI on the completed-track records of
tests/data/simulations_data/tailgating (camera 51, one Tailgating pair) with
a watch_state.json saved before #1239, which still holds window_from.
"""

import copy
import importlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct2/tailgating-frames-1239"
SCENARIOS = json.loads((SAMPLES / "scenarios.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct2/tailgating-frames-1239/events.json").read_text()
)
OLD_WATCH = json.loads((SAMPLES / "old-watch-state.json").read_text())
SIMULATION = DATA / "simulations_data/tailgating"
BASE_TIME = datetime.fromisoformat(SCENARIOS["base_time"])
TRACKS = SCENARIOS["tracks"]
BOXES = SCENARIOS["boxes"]
CAMERA, OTHER_CAMERA = SCENARIOS["cameras"]
RULE = "tailgating"

pytestmark = pytest.mark.issue(1239)


def create():
    # imported here, so this file collects before #1239 adds the module
    module = importlib.import_module("company1.derivation.frame_detectors.tailgating")
    return module.create()


def at(seconds):
    return (BASE_TIME + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def frames(name, camera_id=CAMERA):
    """The scenario's normalised frames in time order, one per time step."""
    by_time = {}
    for short, points in SCENARIOS["scenarios"][name]["tracks"].items():
        for seconds, where, class_type in points:
            detection = {
                "object_track_id": TRACKS[short],
                "bounding_box": dict(BOXES[where]),
            }
            if class_type is not None:
                detection["class"] = {"type": class_type, "score": 0.9}
            by_time.setdefault(seconds, []).append(detection)
    camera = load_camera_config(SAMPLES / f"camera_{camera_id}.json")
    result = []
    for number, seconds in enumerate(sorted(by_time), start=1):
        message = {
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
        kind, frame = normalise_frame(json.dumps(message), camera, f"x:{number}")
        assert kind == "frame", frame
        result.append(frame)
    return result


def split(frames_list):
    """The frames before and from the scenario's split time."""
    limit = BASE_TIME + timedelta(seconds=SCENARIOS["split_time"])
    before = [f for f in frames_list if datetime.fromisoformat(f["frame_time"]) < limit]
    return before, frames_list[len(before) :]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    return ConfigurationStore()


def configured(store, camera_id=CAMERA, **overrides):
    """Save the camera's configuration and return the adapter's view of it."""
    store.save(camera_id, RULE, SCENARIOS["configuration"] | overrides)
    configuration = create().configuration(camera_id, store)
    assert configuration is not None
    return configuration


def scenario_configuration(store, name, camera_id=CAMERA):
    return configured(
        store, camera_id, **SCENARIOS["scenarios"][name].get("configuration", {})
    )


def run(detector, frames_list, configuration):
    """Each returned event with the frame_time of the frame that returned it."""
    found = []
    for frame in frames_list:
        for event in detector.process(copy.deepcopy(frame), configuration):
            found.append((frame["frame_time"], event))
    return found


def assert_events(found, name, configuration, camera_id=CAMERA):
    wanted = EXPECTED["scenarios"][name]
    assert len(found) == len(wanted), [event for _, event in found]
    for (frame_time, event), expected in zip(found, wanted, strict=True):
        identity = {
            "camera_id": camera_id,
            "object_track_id": TRACKS[expected["follower"]],
            "event_type": EXPECTED["event_type"],
            "detector": EXPECTED["detector"],
            "event_time": expected["event_time"],
            "config_version": configuration["version"],
        }
        assert {key: event.get(key) for key in identity} == identity
        assert event["related_track_id"] is None
        assert event["bounding_box"] == BOXES[expected["box"]]
        assert event["attributes"]["leader_track_id"] == TRACKS[expected["leader"]]
        assert event["attributes"]["time_difference_s"] == pytest.approx(
            expected["time_difference_s"]
        )
        # the id leaves out the leader (FR-126, ADR 0022)
        assert event["event_id"] == event_id(
            **identity, schema_version=event["schema_version"]
        )
        # decided on the follower's passage frame, not later
        assert datetime.fromisoformat(frame_time) == datetime.fromisoformat(
            expected["event_time"]
        )


def write_saved(store, camera_id, rule):
    path = store.path(camera_id, RULE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rule, indent=2) + "\n")


def test_49_ct2_1_configuration_follows_the_saved_file(store):
    detector = create()
    assert detector.configuration(CAMERA, store) is None, "no saved file"

    version = store.save(CAMERA, RULE, SCENARIOS["configuration"])
    configuration = detector.configuration(CAMERA, store)
    assert configuration["version"] == version
    for key in SCENARIOS["unconfigured_keys"]:
        assert configuration[key] == SCENARIOS["configuration"][key]

    replacement = store.save(
        CAMERA, RULE, SCENARIOS["configuration"] | SCENARIOS["replacement"]
    )
    configuration = detector.configuration(CAMERA, store)
    assert replacement != version
    assert configuration["version"] == replacement
    assert configuration["min_delta"] == SCENARIOS["replacement"]["min_delta"]

    store.save(CAMERA, RULE, SCENARIOS["configuration"] | {"enabled": False})
    assert detector.configuration(CAMERA, store) is None

    # a file saved before A, B, min_delta and max_delta existed (FR-285)
    for missing in SCENARIOS["unconfigured_keys"]:
        rule = {"version": "1239000000000001", "camera_id": CAMERA}
        rule |= {k: v for k, v in SCENARIOS["configuration"].items() if k != missing}
        write_saved(store, CAMERA, rule)
        assert detector.configuration(CAMERA, store) is None, f"without {missing}"


def test_49_ct2_2_follower_passage_gives_one_event(store):
    configuration = scenario_configuration(store, "one-leader")

    found = run(create(), frames("one-leader"), configuration)

    assert_events(found, "one-leader", configuration)


def test_49_ct2_3_person_latched_after_leaving_a_still_passes(store):
    configuration = scenario_configuration(store, "latched-after-a")

    found = run(create(), frames("latched-after-a"), configuration)

    assert_events(found, "latched-after-a", configuration)


def test_49_ct2_4_track_without_b_after_a_has_no_passage(store):
    configuration = scenario_configuration(store, "no-b-after-a")

    assert run(create(), frames("no-b-after-a"), configuration) == []


@pytest.mark.parametrize("name", ["delta-min", "delta-max", "below-min", "above-max"])
def test_49_ct2_5_delta_limits_are_inclusive(store, name):
    configuration = scenario_configuration(store, name)

    found = run(create(), frames(name), configuration)

    assert_events(found, name, configuration)


def test_49_ct2_6_two_leaders_give_one_event_naming_the_latest(store):
    configuration = scenario_configuration(store, "two-leaders")

    found = run(create(), frames("two-leaders"), configuration)

    assert_events(found, "two-leaders", configuration)


def test_49_ct2_7_passages_in_the_same_frame_are_never_paired(store):
    configuration = scenario_configuration(store, "same-frame")
    assert configuration["min_delta"] == 0

    assert run(create(), frames("same-frame"), configuration) == []


def test_49_ct2_8_a_track_passes_at_most_once(store):
    configuration = scenario_configuration(store, "passes-once")

    found = run(create(), frames("passes-once"), configuration)

    assert_events(found, "passes-once", configuration)


@pytest.mark.parametrize("cause", SCENARIOS["reset_causes"])
def test_49_ct2_9_reset_clears_only_that_cameras_passages(store, cause):
    configurations = {
        camera_id: scenario_configuration(store, "one-leader", camera_id)
        for camera_id in (CAMERA, OTHER_CAMERA)
    }
    parts = {
        camera_id: split(frames("one-leader", camera_id))
        for camera_id in (CAMERA, OTHER_CAMERA)
    }
    detector = create()
    for camera_id, (before, _) in parts.items():
        assert run(detector, before, configurations[camera_id]) == []

    detector.reset(CAMERA, cause)

    after = {
        camera_id: run(detector, parts[camera_id][1], configurations[camera_id])
        for camera_id in (CAMERA, OTHER_CAMERA)
    }
    assert after[CAMERA] == [], "the leader's passage survived the reset"
    assert_events(
        after[OTHER_CAMERA], "one-leader", configurations[OTHER_CAMERA], OTHER_CAMERA
    )


def exported(detector):
    return json.loads(json.dumps(detector.export_state()))


def test_49_ct2_10_state_round_trips_through_json(store):
    configuration = scenario_configuration(store, "one-leader")
    before, after = split(frames("one-leader"))
    original = create()
    assert run(original, before, configuration) == []
    state = exported(original)

    restored = create()
    restored.restore_state(copy.deepcopy(state))

    assert exported(restored) == state
    found = run(restored, after, configuration)
    assert_events(found, "one-leader", configuration)
    assert found == run(original, after, configuration)
    assert exported(restored) == exported(original)


@pytest.fixture
def watcher(tmp_path, monkeypatch):
    camera_id = OLD_WATCH["camera"]["camera_id"]
    camera_path = tmp_path / f"camera_{camera_id}.json"
    camera_path.write_text(json.dumps(OLD_WATCH["camera"]))
    shutil.copytree(
        SIMULATION / "records" / str(camera_id), tmp_path / "records" / str(camera_id)
    )
    shutil.copytree(
        SIMULATION / "rules/default" / str(camera_id),
        tmp_path / "rules/default" / str(camera_id),
    )
    out = tmp_path / "derived"
    out.mkdir()
    (out / "watch_state.json").write_text(json.dumps(OLD_WATCH["state"]))
    monkeypatch.setenv("CAMERA_CONFIG", str(camera_path))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("RAW_DIR", str(tmp_path / "unavailable-raw"))
    monkeypatch.delenv("DERIVED_DIR", raising=False)
    monkeypatch.setattr(sys, "argv", ["watch", "--once", "--out", str(out)])
    yield out
    monkeypatch.undo()
    from company1.derivation import watch

    importlib.reload(watch)


def test_49_ct2_11_old_watcher_state_loads_and_gives_no_tailgating(watcher):
    from company1.derivation import watch

    importlib.reload(watch).main()

    state = json.loads((watcher / "watch_state.json").read_text())
    (entry,) = state["cameras"]
    assert entry["cursor"] == OLD_WATCH["cursor_after"]
    assert not (watcher / "micro_event" / EXPECTED["old_event_file"]).exists(), (
        "the watcher still evaluates Tailgating"
    )
