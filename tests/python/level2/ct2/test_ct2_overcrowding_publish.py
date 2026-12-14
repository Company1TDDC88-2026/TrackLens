"""#846, FR-260: Overcrowding events reach overcrowding.statistical.jsonl
(test issue #960). 47-CT2-85.

The frames go through CT1's frame-detector runtime (#832, #833) with its
Detectors harness, and the real overcrowding adapter of #848 finds them in
company1.derivation.frame_detectors. Its events carry the config_version of
config/defaults/overcrowding.json: the first 16 hex characters of the
SHA-256 of the defaults as JSON with sorted keys (#848). The test needs the
event of #844, the adapter of #848 and the event of #846, so it is xfail for
each of them.

The frames are the level 1 sequence published, written as the frame.v1
messages capture stores. The fields an event must have are those of the
level 1 tests of #846.

#1146 (test issue #1157), 48-CT2-11 to 48-CT2-17: the operator switches
Overcrowding events off or on per camera with a saved setting that holds only
enabled, saved here with ConfigurationStore as the API saves it. Without a
saved setting events are on. While they are off every frame is counted,
evaluated and learned, but no event is published, not even later. A change
applies from the next frame the same runtime processes, without a restart,
and resets nothing: the runtime resets a camera when its configuration's
version changes (#832), so the checkpoint keeps the defaults' version, and
the events published equal those of a run with events always on. The batches
are restart_active, restart_active_after and switch_again of the level 1
data, one buffer file each; their event times are in the expected file's
switch. The lines without a saved setting are those main published before
#1146, in overcrowding-1146-main.jsonl.
"""

import hashlib
import json
from datetime import datetime, timedelta

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_overcrowding import (
    EXPECTED,
    ORIGIN,
    ROOT,
    check_event,
    expected_id,
    offset,
    steps,
    text,
)
from tests.python.level2.ct1.test_ct1_frame_detectors import Detectors

from company1.derivation import watch

DEFAULTS = ROOT / "config/defaults/overcrowding.json"
NAME = "overcrowding"
EVENT_FILE = "overcrowding.statistical.jsonl"
SWITCH = EXPECTED["switch"]
BATCHES = ("restart_active", "restart_active_after", "switch_again")
MAIN_LINES = ROOT / "tests/data/expected_results/ct2/overcrowding-1146-main.jsonl"


def raw_line(record):
    """A frame record as the frame.v1 message capture stores, as CT1's
    frame_line writes it."""
    detections = []
    for found in record["detections"]:
        detection = {
            "object_track_id": found["object_track_id"],
            "bounding_box": found["box"],
        }
        if found["class_type"] is not None:
            detection["class"] = {
                "type": found["class_type"],
                "score": found["class_score"],
            }
        detections.append(detection)
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "method": "data-hub_v1:topicSample",
            "params": {
                "data": {
                    "channel_id": 1,
                    "timestamp": record["frame_time"],
                    "detections": detections,
                },
                "instance": {"channel_id": 1},
                "isHistorical": False,
                "subscriptionId": "subscription0",
                "timestamp": record["published_at"],
                "topic": "com.axis.scene.frame.v1",
            },
        }
    )


@pytest.mark.issue(844)
@pytest.mark.issue(846)
@pytest.mark.issue(848)
def test_47_ct2_85_an_event_is_published_to_overcrowding_statistical_jsonl(
    tmp_path, monkeypatch
):
    wanted = EXPECTED["published_event"]
    camera = wanted["camera_id"]
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=(camera,))
    records = [item for kind, item in steps("published") if kind == "frame"]
    first = datetime.fromisoformat(records[0]["frame_time"])
    path = detectors.frames / str(camera) / frame_name(first)
    path.parent.mkdir(parents=True)
    path.write_text("".join(raw_line(r) + "\n" for r in records))

    detectors.step()

    assert "overcrowding" in detectors.runtime.adapters
    published = detectors.out / "micro_event/overcrowding.statistical.jsonl"
    (event,) = map(json.loads, published.read_text().splitlines())
    baseline_id = event["anomaly"].get("baseline_id")
    assert isinstance(baseline_id, str) and baseline_id
    defaults = json.loads(DEFAULTS.read_text())
    version = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode())
    version = version.hexdigest()[:16]
    event_time = text(ORIGIN + timedelta(seconds=wanted["t"]))
    schema_version = wanted["schema_version"]
    check_event(event, camera, event_time, baseline_id, schema_version, version)
    assert event["event_id"] == expected_id(
        camera, event_time, baseline_id, schema_version, version
    )


def defaults_version():
    content = json.dumps(json.loads(DEFAULTS.read_text()), sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def add(detectors, sequence, cameras=(1,)):
    """Write a sequence's frames to a new buffer file of each camera."""
    records = [item for kind, item in steps(sequence) if kind == "frame"]
    first = datetime.fromisoformat(records[0]["frame_time"])
    for camera in cameras:
        path = detectors.frames / str(camera) / frame_name(first)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(raw_line(r) + "\n" for r in records))


def switch(detectors, camera, enabled):
    """Save the camera's Overcrowding setting, as PUT .../rules/overcrowding."""
    detectors.store.save(camera, NAME, {"enabled": enabled})


def lines(detectors):
    path = detectors.out / "micro_event" / EVENT_FILE
    return path.read_text().splitlines() if path.exists() else []


def times(detectors, camera=1):
    """The t of the event_time of each published event of the camera."""
    return [
        offset(event["event_time"])
        for event in map(json.loads, lines(detectors))
        if event["camera_id"] == camera
    ]


def only(found, wanted):
    """The lines whose event_time is at one of the wanted t."""
    return [line for line in found if offset(json.loads(line)["event_time"]) in wanted]


def position(detectors, camera):
    """The camera's committed position in the adapter's checkpoint."""
    path = detectors.out / "frame_detectors" / f"{NAME}.json"
    saved = json.loads(path.read_text())
    return next(e for e in saved["cameras"] if e["camera_id"] == camera)


def baseline(detectors, camera):
    """The camera's baseline: its id, samples per local hour and updated_at."""
    copy = detectors.runtime.adapters[NAME].detector.baseline_copy(camera)
    return {key: copy[key] for key in ("baseline_id", "sample_counts", "updated_at")}


def always_on(folder, monkeypatch, batches=BATCHES, cameras=(1,)):
    """The control: each batch in its own step, events on for every camera."""
    detectors = Detectors(folder, monkeypatch, [], cameras=cameras)
    for sequence in batches:
        add(detectors, sequence, cameras)
        detectors.step()
    return detectors


@pytest.mark.issue(1146)
def test_48_ct2_11_without_a_saved_setting_the_lines_are_those_of_main(
    tmp_path, monkeypatch
):
    # camera 1 has no saved setting, camera 2 a saved enabled: true
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=(1, 2))
    switch(detectors, 2, True)
    add(detectors, "published", cameras=(1, 2))

    detectors.step()

    assert lines(detectors) == MAIN_LINES.read_text().splitlines()
    for camera in (1, 2):
        assert position(detectors, camera)["version"] == defaults_version(), camera


@pytest.mark.issue(1146)
def test_48_ct2_12_events_off_writes_no_line_for_the_camera(tmp_path, monkeypatch):
    control = always_on(tmp_path / "on", monkeypatch, ("published",))
    assert times(control) == [EXPECTED["published_event"]["t"]]
    detectors = Detectors(tmp_path / "off", monkeypatch, [], cameras=(1,))
    switch(detectors, 1, False)
    add(detectors, "published")

    detectors.step()

    assert lines(detectors) == []
    found = position(detectors, 1)
    assert found["version"] == defaults_version()
    assert found["latest"] == position(control, 1)["latest"], "frames not processed"


@pytest.mark.issue(1146)
def test_48_ct2_13_events_off_learns_the_same_baseline(tmp_path, monkeypatch):
    control = always_on(tmp_path / "on", monkeypatch, ("published",))
    detectors = Detectors(tmp_path / "off", monkeypatch, [], cameras=(1,))
    switch(detectors, 1, False)
    add(detectors, "published")

    detectors.step()

    assert lines(control) and lines(detectors) == []
    learned = baseline(control, 1)
    assert sum(learned["sample_counts"]) > 0 and learned["updated_at"] is not None
    assert baseline(detectors, 1) == learned


@pytest.mark.issue(1146)
def test_48_ct2_14_off_and_on_apply_from_the_next_frame_without_a_reset(
    tmp_path, monkeypatch
):
    # 1000 is published while on, 1070 is decided while off, 1110 after on
    control = always_on(tmp_path / "control", monkeypatch)
    assert times(control) == SWITCH["all_on"]
    detectors = Detectors(tmp_path / "switched", monkeypatch, [], cameras=(1,))
    add(detectors, BATCHES[0])
    detectors.step()
    runtime = detectors.runtime
    assert times(detectors) == SWITCH["all_on"][:1]

    switch(detectors, 1, False)
    add(detectors, BATCHES[1])
    detectors.step()
    assert times(detectors) == SWITCH["all_on"][:1]
    assert position(detectors, 1)["version"] == defaults_version()
    switch(detectors, 1, True)
    add(detectors, BATCHES[2])
    detectors.step()

    assert detectors.runtime is runtime, "no restart"
    assert times(detectors) == SWITCH["on_off_on"]
    assert lines(detectors) == only(lines(control), SWITCH["on_off_on"])
    versions = {json.loads(line)["config_version"] for line in lines(detectors)}
    assert versions == {defaults_version()}
    assert position(detectors, 1)["version"] == defaults_version()
    assert baseline(detectors, 1) == baseline(control, 1)


@pytest.mark.issue(1146)
def test_48_ct2_15_an_event_decided_while_off_stays_unpublished_and_active(
    tmp_path, monkeypatch
):
    # 1000 is decided while off and still active after on: 1040 and 1050
    # give no event (FR-259), which they would after a reset; 1070 does.
    control = always_on(tmp_path / "control", monkeypatch, BATCHES[:2])
    detectors = Detectors(tmp_path / "switched", monkeypatch, [], cameras=(1,))
    switch(detectors, 1, False)
    add(detectors, BATCHES[0])
    detectors.step()
    assert lines(detectors) == []

    switch(detectors, 1, True)
    add(detectors, BATCHES[1])
    detectors.step()

    assert times(detectors) == SWITCH["off_on"]
    assert lines(detectors) == only(lines(control), SWITCH["off_on"])


@pytest.mark.issue(1146)
@pytest.mark.parametrize("restart", [False, True], ids=["next-step", "restart"])
def test_48_ct2_16_a_pending_event_is_published_once_after_switching_off(
    tmp_path, monkeypatch, restart
):
    control = always_on(tmp_path / "control", monkeypatch, BATCHES[:1])
    real = watch.publish
    failed = []

    def fail_once(events_dir, events, *, filename=None):
        if filename == EVENT_FILE and not failed:
            failed.extend(events)
            raise OSError("fictional failed publish")
        return real(events_dir, events, filename=filename)

    detectors = Detectors(tmp_path / "pending", monkeypatch, [], cameras=(1,))
    monkeypatch.setattr(watch, "publish", fail_once)
    add(detectors, BATCHES[0])
    detectors.step()
    assert [offset(event["event_time"]) for event in failed] == SWITCH["all_on"][:1]
    assert lines(detectors) == []

    switch(detectors, 1, False)
    add(detectors, BATCHES[1])  # would decide 1070
    if restart:
        detectors.start()
    detectors.step()
    detectors.step()

    assert lines(detectors) == lines(control)
    (event,) = map(json.loads, lines(detectors))
    assert event["event_id"] == failed[0]["event_id"]


@pytest.mark.issue(1146)
def test_48_ct2_17_events_off_for_camera_1_leave_camera_2_unchanged(
    tmp_path, monkeypatch
):
    control = always_on(tmp_path / "on", monkeypatch, ("published",), (1, 2))
    assert times(control, 2) == [EXPECTED["published_event"]["t"]]
    detectors = Detectors(tmp_path / "off", monkeypatch, [], cameras=(1, 2))
    switch(detectors, 1, False)
    add(detectors, "published", cameras=(1, 2))

    detectors.step()

    assert times(detectors, 1) == []
    camera_2 = [line for line in lines(control) if json.loads(line)["camera_id"] == 2]
    assert lines(detectors) == camera_2
    for camera in (1, 2):
        assert baseline(detectors, camera) == baseline(control, camera), camera
