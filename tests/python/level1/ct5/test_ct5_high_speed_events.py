"""#901, FR-192: High speed events in their own event files.

Test contract (test issue #952), derived from #901, data model 01 sections
4.2, 9.3 and 9.4, ADR 0022 and the Man down producer (#552); the developer
of #901 may revise it:

company1.derivation.high_speed provides
- high_speed_event(detection): the common event of data model 01, section
  4.2, without clip, reviewed_at or image_path, which the loader and API own.
  The detection carries camera_id, object_track_id (the frame track for the
  rule, the completed track for statistics), class_type (the retained class,
  Vehicle or Human), detector (rule or statistical), event_time,
  bounding_box, schema_version, config_version, confirmation_time, speed and
  threshold, plus baseline_id and percentile for statistics. event_time is
  written in UTC as YYYY-MM-DDThh:mm:ss.ffffffZ and event_id comes from
  company1.store.event_id, with baseline_id for statistics only. zone_id and
  related_track_id are null (ADR 0022). attributes holds confirmation_time,
  speed, speed_unit ("box heights per second", #1246) and threshold, plus
  baseline_id and percentile for statistics, passed on unchanged. A rule
  event's anomaly is null; a statistical event's anomaly is #929's. A
  detection without a track, with another detector or class, or a statistical
  one without baseline_id or percentile raises ValueError. The input is not
  changed.
- publish(out, events): adds rule events to
  <out>/micro_event/high_speed.rule.jsonl and statistical events to
  <out>/micro_event/high_speed.statistical.jsonl, keeps every published line
  and never adds an event_id twice, replacing each file whole and atomically
  (data model 01, section 9.4). One method's event never suppresses the
  other's.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_events.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_events.json").read_text()
)
MODULE = "company1.derivation.high_speed"
DETECTIONS = DATA["detections"]
FILES = EXPECTED["files"]


class MissingHighSpeedEvents(AssertionError):
    """The #901 production callable has not been implemented."""


def api(name):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedEvents(f"#901 requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingHighSpeedEvents(f"#901 requires {MODULE}.{name}")
    return getattr(module, name)


def high_speed_event(detection):
    return api("high_speed_event")(detection)


def publish(out, events):
    return api("publish")(out, events)


def detection(name):
    return copy.deepcopy(DETECTIONS[name])


def built(*names):
    return [high_speed_event(detection(name)) for name in names]


def path_of(out, detector):
    return out / "micro_event" / FILES[detector]


def lines_of(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def files(directory):
    return {
        path.name: path.read_bytes() for path in directory.iterdir() if path.is_file()
    }


def canonical_id(event):
    baseline = event["attributes"].get("baseline_id")
    return event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type=EXPECTED["event_type"],
        detector=event["detector"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=baseline if event["detector"] == "statistical" else None,
    )


@pytest.mark.issue(901)
@pytest.mark.parametrize("name", ["rule_vehicle", "rule_human"])
def test_47_ct5_28_rule_event_has_the_stored_shape(name):
    given = detection(name)
    event = high_speed_event(given)
    assert given == DETECTIONS[name]
    assert set(event) == set(EXPECTED["event_fields"])
    without_id = {key: value for key, value in event.items() if key != "event_id"}
    assert without_id == EXPECTED["events"][name]
    assert event["attributes"]["speed_unit"] == EXPECTED["speed_unit"]
    assert event["bounding_box"] is not given["bounding_box"]


@pytest.mark.issue(901)
@pytest.mark.parametrize("name", ["statistical_vehicle", "statistical_human"])
def test_47_ct5_29_statistical_event_has_baseline_fields(name):
    given = detection(name)
    event = high_speed_event(given)
    assert given == DETECTIONS[name]
    assert set(event) == set(EXPECTED["event_fields"])
    skipped = {"event_id", "anomaly"}
    shown = {key: value for key, value in event.items() if key not in skipped}
    assert shown == EXPECTED["events"][name]
    assert event["object_track_id"] == given["object_track_id"]


@pytest.mark.issue(901)
def test_47_ct5_30_event_id_is_canonical_and_deterministic():
    for name in ("rule_vehicle", "statistical_vehicle"):
        event = high_speed_event(detection(name))
        assert event["event_id"] == canonical_id(event)
        assert high_speed_event(detection(name))["event_id"] == event["event_id"]
        for field, value in DATA["id_changes"].items():
            if field == "baseline_id" and name.startswith("rule"):
                continue
            changed = detection(name) | {field: value}
            other = high_speed_event(changed)
            assert other["event_id"] != event["event_id"], (name, field)
            assert other["event_id"] == canonical_id(other)


@pytest.mark.issue(901)
@pytest.mark.parametrize("value", [None, "", "missing"])
@pytest.mark.parametrize("name", ["rule_vehicle", "statistical_vehicle"])
def test_47_ct5_31_event_without_track_reference_is_refused(name, value):
    given = detection(name)
    if value == "missing":
        del given["object_track_id"]
    else:
        given["object_track_id"] = value
    with pytest.raises(ValueError):
        high_speed_event(given)


@pytest.mark.issue(901)
def test_47_ct5_32_unsupported_or_incomplete_events_are_refused():
    for name in ("rule_vehicle", "statistical_vehicle"):
        for value in DATA["unsupported_detectors"]:
            with pytest.raises(ValueError):
                high_speed_event(detection(name) | {"detector": value})
        for value in DATA["unsupported_classes"]:
            with pytest.raises(ValueError):
                high_speed_event(detection(name) | {"class_type": value})
    for field in DATA["statistical_fields"]:
        missing = detection("statistical_vehicle")
        del missing[field]
        with pytest.raises(ValueError):
            high_speed_event(missing)
        with pytest.raises(ValueError):
            high_speed_event(detection("statistical_vehicle") | {field: None})


@pytest.mark.issue(901)
def test_47_ct5_33_rule_and_statistical_events_go_to_their_own_files(tmp_path):
    events = built(
        "rule_vehicle",
        "statistical_vehicle",
        "rule_other_camera",
        "statistical_other_camera",
        "rule_human",
    )
    publish(tmp_path, events)
    folder = tmp_path / "micro_event"
    assert sorted(files(folder)) == sorted(FILES.values())
    for detector in FILES:
        stored = lines_of(path_of(tmp_path, detector))
        assert stored == [event for event in events if event["detector"] == detector]
    cameras = {event["camera_id"] for event in lines_of(path_of(tmp_path, "rule"))}
    assert cameras == {7, 9}


@pytest.mark.issue(901)
def test_47_ct5_34_republishing_a_stored_event_id_adds_no_line(tmp_path, monkeypatch):
    first = built("rule_vehicle", "statistical_vehicle")
    publish(tmp_path, first)
    folder = tmp_path / "micro_event"
    before = files(folder)
    replaced = []
    real_replace = os.replace

    def counted(source, destination):
        replaced.append(destination)
        return real_replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", counted)
        publish(tmp_path, built("rule_vehicle", "statistical_vehicle"))
    assert files(folder) == before
    assert replaced == []
    (later,) = built("rule_human")
    publish(tmp_path, built("rule_vehicle") + [later])
    rule = path_of(tmp_path, "rule")
    assert rule.read_bytes().startswith(before[FILES["rule"]])
    assert lines_of(rule) == [first[0], later]
    assert files(folder)[FILES["statistical"]] == before[FILES["statistical"]]


@pytest.mark.issue(901)
def test_47_ct5_35_methods_never_suppress_each_other(tmp_path):
    same = DATA["same_object"]
    rule = high_speed_event(detection(same["rule"]))
    statistical = high_speed_event(copy.deepcopy(same["statistical"]))
    assert rule["event_time"] == statistical["event_time"]
    assert rule["event_id"] != statistical["event_id"]
    publish(tmp_path, [rule, statistical])
    assert lines_of(path_of(tmp_path, "rule")) == [rule]
    assert lines_of(path_of(tmp_path, "statistical")) == [statistical]


@pytest.mark.issue(901)
def test_47_ct5_36_event_files_are_replaced_atomically(tmp_path, monkeypatch):
    publish(tmp_path, built("rule_vehicle"))
    folder = tmp_path / "micro_event"
    final = path_of(tmp_path, "rule")
    before = files(folder)
    calls = []
    real_fsync, real_replace = os.fsync, os.replace

    def synced(fd):
        calls.append("sync")
        return real_fsync(fd)

    def replaced(source, destination):
        assert Path(destination) == final
        assert Path(source).parent == final.parent
        calls.append("replace")
        return real_replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", synced)
        patch.setattr(os, "replace", replaced)
        publish(tmp_path, built("rule_human"))
    assert calls[:2] == ["sync", "replace"]
    after = files(folder)

    def interrupted(source, destination):
        raise OSError("injected High speed event write failure")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupted)
        with pytest.raises(OSError, match="injected High speed"):
            publish(tmp_path, built("rule_other_camera"))
    assert files(folder) == after
    assert set(after) == set(before)


@pytest.mark.issue(901)
def test_47_ct5_37_unreadable_event_file_is_never_replaced(tmp_path):
    folder = tmp_path / "micro_event"
    folder.mkdir()
    final = path_of(tmp_path, "rule")
    final.write_text(DATA["unfinished_file"], encoding="utf-8")
    before = files(folder)
    with pytest.raises(ValueError):
        publish(tmp_path, built("rule_vehicle"))
    assert files(folder) == before
