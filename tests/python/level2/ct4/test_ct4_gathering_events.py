"""#964: canonical Gathering events, owned files and crash-safe publication."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from tests.python import ct4_frames_only_support as bundle
from tests.python.ct1_support import frame_camera
from tests.python.ct4_gathering_event_support import (
    CASE,
    EXPECTED,
    produce,
)

from company1.derivation import frame_rules, watch
from company1.derivation.frame_detectors import gathering as live
from company1.rules.config import ConfigurationStore
from company1.statistics import run
from company1.store.event_id import event_id


@pytest.mark.issue(1214)
def test_48_ct4_100_publishes_from_frames_without_check(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    runtime = bundle.runtime(tmp_path, configuration, detector)
    bundle.append_frames(tmp_path, bundle.CASE["sequences"]["triple"])
    runtime.step()
    output = tmp_path / "derived/micro_event" / bundle.EXPECTED["frame_file"]
    events = (
        [json.loads(line) for line in output.read_text().splitlines()]
        if output.exists()
        else []
    )
    assert len(events) == 1, "ready frame baseline must publish without a saved check"
    event = events[0]
    assert event["event_type"] == "gathering"
    assert event["event_time"] == bundle.stamp(bundle.EXPECTED["confirmation_seconds"])
    assert event["attributes"]["track_ids"] == bundle.EXPECTED["held_members"]
    assert sorted(p.name for p in output.parent.glob("*gathering*.jsonl")) == [
        output.name
    ]
    # A restart reuses the committed cursor and episode, publishing no duplicate.
    runtime = frame_rules.FrameRulesRuntime(
        runtime.frames_dir, runtime.out, runtime.cameras, runtime.store
    )
    runtime.step()
    assert len(output.read_text().splitlines()) == 1
    assert not list((tmp_path / "baselines").rglob("track*"))


@pytest.mark.issue(1214)
def test_48_ct4_101_preserves_legacy_files_without_reading_them(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    folder = tmp_path / "baselines" / str(bundle.CASE["camera_id"]) / "gathering"
    folder.mkdir(parents=True)
    original = {}
    for name, value in bundle.CASE["legacy_files"].items():
        path = folder / name
        path.write_text(json.dumps(value))
        original[path] = path.read_bytes()
    event_path = tmp_path / "derived/micro_event" / bundle.EXPECTED["legacy_file"]
    event_path.parent.mkdir(parents=True)
    event_path.write_text(json.dumps(produce("track")) + "\n")
    original[event_path] = event_path.read_bytes()
    reads = []
    read_text, read_bytes = Path.read_text, Path.read_bytes

    def observe_text(path, *args, **kwargs):
        if path in original and path != event_path:
            reads.append(path)
        return read_text(path, *args, **kwargs)

    def observe_bytes(path, *args, **kwargs):
        if path in original and path != event_path:
            reads.append(path)
        return read_bytes(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", observe_text)
    monkeypatch.setattr(Path, "read_bytes", observe_bytes)
    events = bundle.feed(detector, bundle.CASE["sequences"]["triple"], configuration)
    assert reads == [], "obsolete check/track baseline must no longer be read"
    assert len(events) == 1
    assert {p: read_bytes(p) for p in original} == original


@pytest.mark.issue(1214)
def test_48_ct4_102_restores_legacy_frame_state_and_baseline(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch, legacy=True)
    sequence = bundle.CASE["sequences"]["triple"]
    bundle.feed(detector, sequence[:3], configuration)
    before = detector.baseline_snapshot(bundle.CASE["camera_id"])
    restored = live.Gathering()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    events = bundle.feed(restored, sequence[3:], configuration)
    assert len(events) == 1, "legacy comparison flags must not gate publication"
    after = restored.baseline_snapshot(bundle.CASE["camera_id"])
    assert after["baseline_id"] == before["baseline_id"]
    assert after["buckets"][0] == before["buckets"][0]
    assert (
        after["sample_counts"][bundle.EXPECTED["hour"]]
        == before["sample_counts"][bundle.EXPECTED["hour"]] + 1
    )


DATA = Path(__file__).resolve().parents[3] / "data"
FLOW = json.loads((DATA / "samples_data/ct4/gathering_publication.json").read_text())
FLOW_EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_publication.json").read_text()
)


def canonical_id(event):
    names = (
        "camera_id",
        "object_track_id",
        "event_type",
        "detector",
        "event_time",
        "schema_version",
        "config_version",
        "baseline_id",
        "related_track_id",
    )
    fields = {name: event.get(name) for name in names}
    fields["baseline_id"] = event["anomaly"]["baseline_id"]
    return event_id(**fields)


@pytest.mark.issue(881)
@pytest.mark.parametrize("path", ["frame"])
def test_47_ct4_120_canonical_payload(path):
    event = produce(path)
    expected = EXPECTED[path]
    assert {key: event[key] for key in expected} == expected
    assert event["event_id"] == canonical_id(event)
    reordered = list(reversed(CASE["detections"][path]["track_ids"]))
    assert produce(path, track_ids=reordered) == event
    mixed = produce(path, track_ids=CASE["mixed_case_members"])
    members = sorted(CASE["mixed_case_members"], key=str.lower)
    assert mixed["object_track_id"] == members[0]
    assert mixed["attributes"]["track_ids"] == members
    # The group box must enclose all people, not only the representative.
    assert event["bounding_box"] != CASE["representative_box"]


@pytest.mark.issue(881)
def test_47_ct4_121_stable_event_identity():
    original = produce("track")
    members = CASE["identity_members"]
    assert (
        produce("track", track_ids=members, size=len(members))["event_id"]
        == original["event_id"]
    )
    for key, value in CASE["identity_changes"].items():
        changed = produce("track", **{key: value})
        assert changed["event_id"] == canonical_id(changed)
        assert changed["event_id"] != original["event_id"], key


@pytest.mark.issue(881)
@pytest.mark.parametrize("path", ["frame"])
def test_47_ct4_123_idempotent_publication(tmp_path, path):
    first = produce(path)
    output = tmp_path / CASE["files"][path]
    original = (json.dumps(first, indent=None, separators=(", ", ": ")) + "\n").encode()
    output.write_bytes(original)
    second = produce(path, moment=CASE["later_moment"])
    retry = copy.deepcopy(first)
    retry["anomaly"]["value"] = CASE["retry_poison_size"]
    watch.publish(tmp_path, [retry, second, second], filename=output.name)
    saved = output.read_bytes()
    assert saved.startswith(original)
    assert [json.loads(line) for line in saved.splitlines()] == [first, second]


@pytest.mark.issue(881)
@pytest.mark.parametrize("when", ["before", "after"])
def test_47_ct4_124_frame_pending_recovery(tmp_path, monkeypatch, when):
    event = produce("frame")
    camera = frame_camera(camera_id=event["camera_id"])
    store = ConfigurationStore(tmp_path / "rules")
    out = tmp_path / "derived"
    runtime = frame_rules.FrameRulesRuntime(tmp_path / "frames", out, [camera], store)
    # A real durable runtime checkpoint at the producer handoff. No completed
    # track exists, and no scorer/baseline is consulted while retrying it.
    saved = {
        "state": runtime.adapters["gathering"].export_state(),
        "cameras": [],
        "pending": [event],
    }
    runtime._save_adapter("gathering", saved)
    output = out / "micro_event" / CASE["files"]["frame"]
    replace = watch.replace_snapshot

    def interrupted(path, data):
        if path == output:
            if when == "after":
                replace(path, data)
            raise OSError("injected Gathering publication interruption")
        return replace(path, data)

    with monkeypatch.context() as patch:
        patch.setattr(watch, "replace_snapshot", interrupted)
        runtime.step()
    checkpoint = json.loads(runtime._adapter_path("gathering").read_text())
    assert checkpoint["pending"] == [event]
    # Change today's saved values: retry must keep the original payload.
    store.save(camera.camera_id, "gathering", CASE["replacement_settings"])
    restarted = frame_rules.FrameRulesRuntime(tmp_path / "frames", out, [camera], store)
    restarted.step()
    first = output.read_bytes()
    restarted.step()
    assert output.read_bytes() == first
    assert [json.loads(line) for line in first.splitlines()] == [event]
    assert json.loads(restarted._adapter_path("gathering").read_text())["pending"] == []


@pytest.mark.issue(881)
@pytest.mark.parametrize("path", ["frame"])
def test_47_ct4_197_event_time_is_canonical_utc(path):
    for moment, expected in FLOW["canonical_moments"]:
        event = produce(path, moment=moment)
        assert event["event_time"] == expected
        assert event == produce(path, moment=expected)
        assert event["event_id"] == canonical_id(event)


@pytest.mark.issue(1214)
def test_48_ct4_115_statistical_run_leaves_historical_gathering_untouched(
    tmp_path, monkeypatch
):
    for name, folder in (
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
        ("DETECTOR_CONFIG_DIR", "statistics"),
    ):
        monkeypatch.setenv(name, str(tmp_path / folder))
    camera = tmp_path / "camera.json"
    camera.write_text(json.dumps(FLOW["camera"]))
    monkeypatch.setenv("CAMERA_CONFIG", str(camera))
    records = (
        tmp_path / "records" / str(FLOW["camera"]["camera_id"]) / "track_completed/v1"
    )
    records.mkdir(parents=True)
    (records / FLOW["records_file"]).write_text(
        "".join(json.dumps(record) + "\n" for record in FLOW["records"])
    )
    output = tmp_path / "derived/micro_event"
    output.mkdir(parents=True)
    legacy = output / CASE["files"]["track"]
    original = (json.dumps(produce("track")) + "\n").encode()
    legacy.write_bytes(original)
    state_path = output / "wrong_direction.statistical.state.json"
    checkpoint = copy.deepcopy(FLOW["legacy_statistical_state"])
    checkpoint["gathering_pending"] = [produce("track", moment=CASE["later_moment"])]
    state_path.write_text(json.dumps(checkpoint))
    args = SimpleNamespace(
        records=str(tmp_path / "records"),
        out=str(output.parent),
        once=True,
        snapshot=None,
    )
    run.run(args)
    assert legacy.read_bytes() == original
    state = json.loads(state_path.read_text())
    assert "gathering_pending" not in state
    assert all("gathering_episodes" not in entry for entry in state["cameras"].values())
    assert not (output / CASE["files"]["frame"]).exists()
