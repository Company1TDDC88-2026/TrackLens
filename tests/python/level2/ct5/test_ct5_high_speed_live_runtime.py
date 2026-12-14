"""#918, FR-186/185/251: the live High speed rule in the shared frame runtime.

Test contract (test issue #963), derived from #918, the frame adapter contract
(#832-#834, docs/deployment/README.md), ADR 0016 and ADR 0021; the developer
of #918 may revise it:

FrameRulesRuntime(frames_dir, out, cameras, store) discovers the "high_speed"
adapter (tests/python/level1/ct5/test_ct5_high_speed_live_rule.py has its
contract). Its configuration(camera_id, store) is the saved high_speed.json
unchanged when a class's rule_enabled is true, else None, and None without a
saved file. Rule events go only to <out>/micro_event/high_speed.rule.jsonl
through the runtime's publication; its checkpoint is
<out>/frame_detectors/high_speed.json. An existing high_speed.statistical.jsonl
never suppresses a rule event. A restart resumes from the committed state: no
event twice, none lost. For High speed, retrying an already published pending
event or replaying from a pre-#1015 checkpoint preserves the first stored
rule event for each camera and track.

Missing production code raises an explicit TDD assertion on invocation; the
runtime is imported only after that check.
"""

import importlib
import importlib.util
import json

import pytest
from tests.python.ct1_support import frame_camera
from tests.python.ct5_support import (
    LIVE,
    LIVE_EXPECTED,
    configuration,
    projected,
    raw_frame,
    timeline,
)

MODULE = "company1.derivation.frame_detectors.high_speed"
SHARED = "company1.derivation.high_speed"
EVENTS = LIVE_EXPECTED["events"]


class MissingLiveHighSpeed(AssertionError):
    """The #918 adapter, or the #916/#900/#901 code it composes, is pending."""


def adapter():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingLiveHighSpeed(f"#918 requires {MODULE}")
    try:
        module = importlib.import_module(MODULE)
    except ImportError as error:
        if error.name not in (MODULE, SHARED) and SHARED not in str(error):
            raise
        raise MissingLiveHighSpeed(f"#918 requires {MODULE} and {SHARED}") from error
    for name in ("NAME", "EVENT_FILES", "create"):
        if not hasattr(module, name):
            raise MissingLiveHighSpeed(f"#918 requires {MODULE}.{name}")
    return module


def store():
    adapter()
    from company1.rules.config import ConfigurationStore

    return ConfigurationStore()


def runtime(tmp_path, camera_ids):
    adapter()
    from company1.derivation.frame_rules import FrameRulesRuntime

    return FrameRulesRuntime(
        tmp_path / "frames", tmp_path / "derived", cameras(camera_ids), store()
    )


@pytest.fixture
def folders(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    return tmp_path


def cameras(camera_ids):
    return [
        frame_camera(camera_id=camera_id, host=f"mock-camera-{camera_id}.invalid")
        for camera_id in camera_ids
    ]


def write_frames(tmp_path, items):
    """Append the frame and rejected items to each camera's frame file; resets
    are the runtime's own."""
    for item in items:
        if item[0] == "reset":
            continue
        folder = tmp_path / "frames" / str(item[2])
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / LIVE["record_filename"]).open("a", encoding="utf-8") as out:
            out.write(raw_frame(item) + "\n")


def save_rule(tmp_path, camera_id, name):
    """Save the camera's high_speed.json as the configuration store does."""
    path = tmp_path / "rules/default" / str(camera_id) / "high_speed.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    saved = configuration(name) | {"camera_id": camera_id}
    path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")


def events_file(tmp_path, detector):
    return tmp_path / "derived" / "micro_event" / f"high_speed.{detector}.jsonl"


def checkpoint_file(tmp_path):
    return tmp_path / "derived" / "frame_detectors" / "high_speed.json"


def rule_events(tmp_path):
    path = events_file(tmp_path, "rule")
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def ordered(events):
    return sorted(events, key=lambda event: (event[3], event[0], event[1]))


@pytest.mark.issue(918)
def test_47_ct5_80_configuration_reads_saved_high_speed_rules_only(folders):
    detector = adapter().create()
    rules = store()
    assert detector.configuration(7, rules) is None
    assert not (folders / "rules").exists()
    save_rule(folders, 7, "standard")
    assert detector.configuration(7, rules) == rules.get(7, "high_speed")
    assert detector.configuration(9, rules) is None
    save_rule(folders, 7, "vehicle_only")
    assert detector.configuration(7, rules) == rules.get(7, "high_speed")
    save_rule(folders, 7, "disabled")
    assert detector.configuration(7, rules) is None
    rules.delete(7, "high_speed")
    assert detector.configuration(7, rules) is None


@pytest.mark.issue(918)
def test_47_ct5_81_runtime_registers_adapter_and_publishes_to_high_speed_rule_file(
    folders,
):
    write_frames(folders, timeline("one_event"))
    save_rule(folders, 7, "standard")
    shared = runtime(folders, [7])
    assert LIVE_EXPECTED["name"] in shared.adapters
    shared.step()
    assert projected(rule_events(folders)) == EVENTS["one_event"]
    assert checkpoint_file(folders).is_file()
    assert not events_file(folders, "statistical").exists()


@pytest.mark.issue(918)
def test_47_ct5_82_runtime_without_saved_or_enabled_rule_publishes_nothing(folders):
    write_frames(folders, timeline("one_event"))
    runtime(folders, [7]).step()
    assert not events_file(folders, "rule").exists()
    save_rule(folders, 7, "disabled")
    runtime(folders, [7]).step()
    assert not events_file(folders, "rule").exists()


@pytest.mark.issue(918)
def test_47_ct5_83_statistical_event_never_suppresses_rule_event(folders):
    statistical = events_file(folders, "statistical")
    statistical.parent.mkdir(parents=True)
    stored = LIVE["statistical_event"] | {"event_id": "0123456789abcdef"}
    statistical.write_text(json.dumps(stored) + "\n", encoding="utf-8")
    before = statistical.read_bytes()
    write_frames(folders, timeline("one_event"))
    save_rule(folders, 7, "standard")
    runtime(folders, [7]).step()
    assert projected(rule_events(folders)) == EVENTS["one_event"]
    assert statistical.read_bytes() == before


@pytest.mark.issue(918)
def test_47_ct5_84_restart_keeps_pending_confirmation_and_publishes_once(folders):
    save_rule(folders, 7, "standard")
    items = timeline("brief_dip")
    bounds = [0, *LIVE["restart_splits"], len(items)]
    for start, end in zip(bounds, bounds[1:]):
        write_frames(folders, items[start:end])
        runtime(folders, [7]).step()
    assert ordered(projected(rule_events(folders))) == ordered(EVENTS["brief_dip"])
    published = events_file(folders, "rule").read_bytes()
    runtime(folders, [7]).step()
    assert events_file(folders, "rule").read_bytes() == published


@pytest.mark.issue(918)
def test_47_ct5_85_two_cameras_publish_to_one_file_with_their_own_settings(folders):
    write_frames(folders, timeline("cameras"))
    chosen = LIVE["scenarios"]["cameras"]["configurations"]
    for camera_id, name in chosen.items():
        save_rule(folders, int(camera_id), name)
    runtime(folders, [7, 9]).step()
    events = rule_events(folders)
    assert ordered(projected(events)) == ordered(EVENTS["cameras"])
    for event in events:
        expected = configuration(chosen[str(event["camera_id"])])["version"]
        assert event["config_version"] == expected


@pytest.mark.issue(1015)
def test_high_speed_rule_stores_only_the_first_event_after_a_full_stop(folders):
    save_rule(folders, 7, "issue_1015")
    write_frames(folders, timeline("stop_then_speed"))
    runtime(folders, [7]).step()
    assert projected(rule_events(folders)) == EVENTS["stop_then_speed"]


@pytest.mark.issue(1015)
def test_high_speed_restart_after_publication_before_checkpoint_ack(
    folders, monkeypatch
):
    save_rule(folders, 7, "issue_1015")
    items = timeline("stop_then_speed")
    split = next(i for i, item in enumerate(items) if item[1] > 0.5)
    write_frames(folders, items[:split])
    shared = runtime(folders, [7])
    save_checkpoint = shared._save_adapter
    rule_file = events_file(folders, "rule")

    def fail_acknowledgement(name, saved):
        if name == "high_speed" and not saved["pending"] and rule_file.exists():
            raise OSError("snapshot published before checkpoint acknowledgement")
        save_checkpoint(name, saved)

    monkeypatch.setattr(shared, "_save_adapter", fail_acknowledgement)
    shared.step()
    published = rule_file.read_bytes()
    checkpoint = checkpoint_file(folders)
    assert projected(rule_events(folders)) == EVENTS["stop_then_speed"]
    assert json.loads(checkpoint.read_text())["pending"] == rule_events(folders)

    write_frames(folders, items[split:])
    restarted = runtime(folders, [7])
    assert restarted.step()["high_speed"] == []
    assert json.loads(checkpoint.read_text())["pending"] == []
    assert rule_file.read_bytes() == published


@pytest.mark.issue(1015)
def test_high_speed_replay_from_legacy_rearmed_checkpoint_keeps_first_event(folders):
    save_rule(folders, 7, "issue_1015")
    items = timeline("stop_then_speed")
    write_frames(folders, [item for item in items if item[1] <= 3])
    runtime(folders, [7]).step()
    rule_file = events_file(folders, "rule")
    published = rule_file.read_bytes()
    (first,) = rule_events(folders)

    # Pre-#1015 checkpoints could show an inactive rule after a stop even
    # though its event was already stored. Rewind the cursor to replay frames.
    checkpoint = checkpoint_file(folders)
    saved = json.loads(checkpoint.read_text())
    key = f"{first['camera_id']}:{first['object_track_id']}"
    saved["state"]["episodes"]["rules"][key]["active"] = False
    saved["state"]["tracks"][key]["active"] = False
    saved["cameras"][0].update(cursor=None, latest=None)
    checkpoint.write_text(json.dumps(saved), encoding="utf-8")

    save_rule(folders, 7, "issue_1015_replay")
    (candidate,) = runtime(folders, [7]).step()["high_speed"]
    assert candidate["event_id"] != first["event_id"]
    assert candidate["event_time"] != first["event_time"]
    assert candidate["config_version"] != first["config_version"]
    assert rule_file.read_bytes() == published
