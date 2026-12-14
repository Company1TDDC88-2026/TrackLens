"""#833 CT1: frame detectors publish to the event files they own (ADR 0021,
decision 4 and the runtime contract of 2026-11-16, point 4). 47-CT1-21 to
47-CT1-31 and 47-CT1-48; the loader's 47-CT1-32 to 47-CT1-34 are in
tests/python/level2/store/test_store_load.py.

They use #832's contract and harness (test_ct1_frame_detectors.py). Which
owned file an event goes to is the mapping proposed on #833 for the tests:

    an event returned by process goes to <out>/micro_event/
    <event_type>.<detector>.jsonl, from the event's own fields, unless the
    adapter module declares EVENT_FILE_BY_TYPE = {event_type: file}. That is
    how frame Gathering owns gathering_frames.statistical.jsonl while its
    events keep event_type gathering, and the completed-track path keeps
    gathering.statistical.jsonl.

    The file must be one of the adapter's EVENT_FILES. An event for any
    other file is refused with an ERROR naming the adapter and the file, and
    nothing is written there; the adapter's other events are still published.

    Publishing works as watch.publish today: every published line is kept,
    an event_id already published is dropped, nothing is rewritten when
    nothing is new, the snapshot is replaced atomically, and one that cannot
    be read whole is never replaced. The publisher adds no camera/track
    suppression; each adapter rearms itself.

The synthetic adapters returning events are the ct1_test_*_events,
ct1_test_gathering_frames, ct1_test_repeat, ct1_test_unowned and
ct1_test_vehicle_exit_entry modules in tests/python/ct1_frame_adapters/, with
_ct1_events.py. They log the events they return, so the published lines are
compared with what the adapter built. Frames are synthetic (R3), from
frame_detectors.json and detector_event_files.json in
tests/data/samples_data/ct1/.
"""

import json
import logging
from pathlib import Path

import pytest
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import (
    CAUSES,
    EXIT_ENTRY,
    RECOVERY,
    TRACKS,
    Recovery,
    file_of,
)
from tests.python.level2.ct1.test_ct1_frame_detectors import (
    CASE,
    Detectors,
    errors_naming,
    file_name,
    frame_line,
)

from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
EVENTS = json.loads(
    (ROOT / "tests/data/samples_data/ct1/detector_event_files.json").read_text()
)
IDENTITY = (
    "camera_id",
    "object_track_id",
    "event_type",
    "detector",
    "zone_id",
    "event_time",
    "schema_version",
    "config_version",
)

pytestmark = [pytest.mark.issue(833)]


def detectors(tmp_path, monkeypatch, adapters, cameras=(1, 2)):
    """#832's harness, with the shared part of the event adapters."""
    return Detectors(tmp_path, monkeypatch, ["_ct1_events", *adapters], cameras)


def write(detectors, camera, sequence, file=0):
    """A sequence of detector_event_files.json into the frame buffer."""
    for spec in EVENTS["sequences"][sequence]:
        detectors.write_line(camera, frame_line(spec), file)


def published(detectors):
    """Every snapshot's lines, parsed, by file name."""
    folder = detectors.out / "micro_event"
    return {
        path.name: [json.loads(line) for line in path.read_text().splitlines()]
        for path in sorted(folder.glob("*.jsonl"))
    }


def snapshot(detectors, name):
    return (detectors.out / "micro_event" / name).read_bytes()


def built(detectors, adapter):
    """The events the adapter returned, in order, the first of each id."""
    unique = {}
    for call in detectors.calls(adapter, "events"):
        for event in call["events"]:
            unique.setdefault(event["event_id"], event)
    return list(unique.values())


def returned_ids(detectors, adapter):
    """Every event_id the adapter returned, repeats included."""
    return [
        event["event_id"]
        for call in detectors.calls(adapter, "events")
        for event in call["events"]
    ]


def by_id(events):
    return sorted(events, key=lambda event: event["event_id"])


def canonical(event):
    return event_id(**{key: event[key] for key in IDENTITY})


def test_47_ct1_21_legacy_publish_keeps_the_rule_file(tmp_path):
    from company1.derivation.watch import publish

    events_dir = tmp_path / "micro_event"
    events_dir.mkdir()
    existing = EVENTS["legacy_existing_line"]
    (events_dir / "wrong_direction.rule.jsonl").write_text(existing + "\n")
    wrong_way, tailgating = EVENTS["legacy_events"]

    publish(events_dir, [wrong_way, tailgating, wrong_way])

    first = {path.name: path.read_bytes() for path in events_dir.iterdir()}
    assert sorted(first) == ["tailgating.rule.jsonl", "wrong_direction.rule.jsonl"]
    assert first["wrong_direction.rule.jsonl"].decode().splitlines() == [
        existing,
        json.dumps(wrong_way),
    ]
    assert first["tailgating.rule.jsonl"].decode().splitlines() == [
        json.dumps(tailgating)
    ]
    inode = (events_dir / "wrong_direction.rule.jsonl").stat().st_ino

    publish(events_dir, [tailgating, {**wrong_way, "note": "same event_id"}])
    publish(events_dir, [])

    assert {path.name: path.read_bytes() for path in events_dir.iterdir()} == first
    assert (events_dir / "wrong_direction.rule.jsonl").stat().st_ino == inode


def test_47_ct1_22_a_rule_adapters_events_go_to_its_rule_file(tmp_path, monkeypatch):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_rule_events"])
    run.write(1, "mixed")
    run.write(2, "more")

    run.step()

    events = built(run, "ct1_test_rule_events")
    assert events, "the adapter returned no events"
    files = published(run)
    assert by_id(files["rule_probe.rule.jsonl"]) == by_id(events)
    for event in files["rule_probe.rule.jsonl"]:
        assert event["event_id"] == canonical(event)
    ids = {event["event_id"] for event in events}
    for name, lines in files.items():
        if name != "rule_probe.rule.jsonl":
            assert not ids & {event["event_id"] for event in lines}, name


def test_47_ct1_23_a_statistical_adapters_events_go_to_its_statistical_file(
    tmp_path, monkeypatch
):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_statistical_events"])
    run.write(1, "mixed")
    run.write(2, "more")

    run.step()

    events = built(run, "ct1_test_statistical_events")
    assert events, "the adapter returned no events"
    files = published(run)
    assert by_id(files["statistical_probe.statistical.jsonl"]) == by_id(events)
    assert {event["detector"] for event in events} == {"statistical"}
    assert "statistical_probe.rule.jsonl" not in files


def test_47_ct1_24_frame_gathering_owns_its_file_and_keeps_its_event_type(
    tmp_path, monkeypatch
):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_gathering_frames"])
    folder = run.out / "micro_event"
    folder.mkdir(parents=True)
    track_path = EVENTS["gathering"]["gathering.statistical.jsonl"]
    (folder / "gathering.statistical.jsonl").write_text(json.dumps(track_path) + "\n")
    before = snapshot(run, "gathering.statistical.jsonl")
    run.write(1, "mixed")
    run.write(2, "more")

    run.step()

    events = built(run, "ct1_test_gathering_frames")
    assert events, "the adapter returned no events"
    files = published(run)
    assert by_id(files["gathering_frames.statistical.jsonl"]) == by_id(events)
    assert {event["event_type"] for event in events} == {"gathering"}
    assert snapshot(run, "gathering.statistical.jsonl") == before
    assert "gathering.rule.jsonl" not in files
    assert "gathering_frames.rule.jsonl" not in files


def test_47_ct1_25_an_event_for_a_file_it_does_not_own_is_refused(
    tmp_path, monkeypatch, caplog
):
    caplog.set_level(logging.WARNING)
    run = detectors(tmp_path, monkeypatch, ["ct1_test_rule_events", "ct1_test_unowned"])
    # Distinct canonical IDs let the assertions identify the unauthorized writer.
    run.configure(EVENTS["unowned_configuration"])
    run.write(1, "mixed")

    run.step()

    events = built(run, "ct1_test_unowned")
    owned = [
        e
        for e in events
        if e["event_type"] == "unowned_probe" and e["detector"] == "rule"
    ]
    refused = {e["event_id"] for e in events} - {e["event_id"] for e in owned}
    assert owned and refused, "the adapter returned no events"
    files = published(run)
    assert by_id(files["unowned_probe.rule.jsonl"]) == by_id(owned)
    for name, lines in files.items():
        assert not refused & {event["event_id"] for event in lines}, name
    assert by_id(files["rule_probe.rule.jsonl"]) == by_id(
        built(run, "ct1_test_rule_events")
    )
    for name in (
        "unowned_probe.statistical.jsonl",
        "forbidden_zone.rule.jsonl",
        "rule_probe.rule.jsonl",
        "nobody_probe.rule.jsonl",
    ):
        assert errors_naming(caplog, name), f"no error names {name}"
    assert errors_naming(caplog, "ct1_test_unowned"), "no error names the adapter"
    assert "unowned_probe.statistical.jsonl" not in files
    assert "nobody_probe.rule.jsonl" not in files


def test_owned_override_rejects_wrong_detector_kind(tmp_path, monkeypatch, caplog):
    import importlib

    caplog.set_level(logging.WARNING)
    run = detectors(tmp_path, monkeypatch, ["ct1_test_unowned"], cameras=(1,))
    adapter = importlib.import_module(
        "company1.derivation.frame_detectors.ct1_test_unowned"
    )
    monkeypatch.setattr(
        adapter,
        "EVENT_FILE_BY_TYPE",
        {"unowned_probe": adapter.EVENT_FILES[0]},
        raising=False,
    )
    run.write(1, "mixed")

    run.step()

    expected = [
        event
        for event in built(run, adapter.NAME)
        if event["event_type"] == "unowned_probe" and event["detector"] == "rule"
    ]
    assert expected
    assert published(run) == {adapter.EVENT_FILES[0]: expected}
    assert errors_naming(caplog, adapter.NAME)
    assert errors_naming(caplog, adapter.EVENT_FILES[0])


def test_47_ct1_26_every_line_already_published_is_kept(tmp_path, monkeypatch):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_rule_events"], cameras=(1,))
    folder = run.out / "micro_event"
    folder.mkdir(parents=True)
    existing = EVENTS["existing_rule_line"] + "\n"
    (folder / "rule_probe.rule.jsonl").write_text(existing)
    run.write(1, "mixed")

    run.step()
    first = snapshot(run, "rule_probe.rule.jsonl")
    run.write(1, "more", file=1)
    run.step()
    second = snapshot(run, "rule_probe.rule.jsonl")

    assert first.startswith(existing.encode())
    assert second.startswith(first)
    assert second != first, "the new frames' events are missing"
    lines = [json.loads(line) for line in second.splitlines()[1:]]
    assert by_id(lines) == by_id(built(run, "ct1_test_rule_events"))


def test_47_ct1_27_a_published_event_id_is_not_published_again(tmp_path, monkeypatch):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_repeat"])
    run.write(1, "mixed")
    run.write(2, "more")
    run.step()
    run.write(1, "more", file=1)
    run.step()
    after = snapshot(run, "repeat_probe.rule.jsonl")

    run.step()
    run.start()  # a restart
    run.step()

    assert snapshot(run, "repeat_probe.rule.jsonl") == after
    lines = [json.loads(line) for line in after.splitlines()]
    first = built(run, "ct1_test_repeat")
    assert by_id(lines) == by_id(first)  # the first payload of each id
    assert sorted(line["camera_id"] for line in lines) == [1, 2]
    ids = returned_ids(run, "ct1_test_repeat")
    assert len(ids) > len(set(ids)), "the adapter returned no event twice"


def test_47_ct1_28_the_publisher_adds_no_camera_or_track_suppression(
    tmp_path, monkeypatch
):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_rule_events"], cameras=(1,))
    run.write(1, "step_back")  # a backwards_time reset after two frames

    run.step()

    lines = published(run)["rule_probe.rule.jsonl"]
    track = CASE["tracks"]["h"]
    humans = [
        d
        for f in run.buffer(1)
        for d in f["detections"]
        if d["class_type"] == "Human" and d["object_track_id"] == track
    ]
    assert len(humans) == 3
    assert [(e["camera_id"], e["object_track_id"]) for e in lines] == [
        (1, track)
    ] * len(humans)
    assert len({e["event_id"] for e in lines}) == len(humans)


def test_47_ct1_29_snapshots_are_replaced_atomically(tmp_path, monkeypatch):
    run = detectors(
        tmp_path,
        monkeypatch,
        ["ct1_test_rule_events", "ct1_test_statistical_events"],
        cameras=(1,),
    )
    folder = run.out / "micro_event"
    run.write(1, "mixed")
    run.step()
    inode = (folder / "rule_probe.rule.jsonl").stat().st_ino
    first = snapshot(run, "rule_probe.rule.jsonl")

    run.write(1, "more", file=1)
    run.step()

    assert snapshot(run, "rule_probe.rule.jsonl").startswith(first)
    assert (folder / "rule_probe.rule.jsonl").stat().st_ino != inode, (
        "the snapshot was written in place, not replaced"
    )
    assert [p.name for p in folder.iterdir() if not p.name.endswith(".jsonl")] == []

    with (folder / "rule_probe.rule.jsonl").open("a") as sink:
        sink.write(EVENTS["unfinished_line"])
    unfinished = snapshot(run, "rule_probe.rule.jsonl")
    statistical = snapshot(run, "statistical_probe.statistical.jsonl")
    write(run, 1, "later", file=2)
    run.step()

    assert snapshot(run, "rule_probe.rule.jsonl") == unfinished
    after = snapshot(run, "statistical_probe.statistical.jsonl")
    assert after.startswith(statistical) and after != statistical, (
        "the other adapter's file was not published"
    )
    assert [p.name for p in folder.iterdir() if not p.name.endswith(".jsonl")] == []


def test_47_ct1_30_one_adapter_publishes_exit_and_entry_for_one_person(
    tmp_path, monkeypatch
):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_vehicle_exit_entry"], (1,))
    write(run, 1, "vehicle")

    run.step()

    exit_, entry = built(run, "ct1_test_vehicle_exit_entry")
    assert (exit_["event_type"], entry["event_type"]) == (
        "vehicle_exit",
        "vehicle_entry",
    )
    files = published(run)
    assert files["vehicle_exit.rule.jsonl"] == [exit_]
    assert files["vehicle_entry.rule.jsonl"] == [entry]
    person, vehicle = CASE["tracks"]["h"], CASE["tracks"]["v"]
    for event in (exit_, entry):
        assert (event["camera_id"], event["object_track_id"]) == (1, person)
        assert event["attributes"]["vehicle_track_id"] == vehicle
        assert event["event_id"] == canonical(event)
    assert exit_["event_id"] != entry["event_id"]
    assert exit_["event_time"] < entry["event_time"]


def test_47_ct1_31_exit_and_entry_published_again_add_no_duplicate(
    tmp_path, monkeypatch
):
    run = detectors(tmp_path, monkeypatch, ["ct1_test_vehicle_exit_entry"], (1,))
    write(run, 1, "vehicle")
    run.step()
    names = ("vehicle_exit.rule.jsonl", "vehicle_entry.rule.jsonl")
    before = {name: snapshot(run, name) for name in names}

    run.step()
    run.start()  # a restart: the new instance gives both events again
    write(run, 1, "vehicle", file=1)  # the same frames, read again
    run.step()

    assert {name: snapshot(run, name) for name in names} == before
    ids = returned_ids(run, "ct1_test_vehicle_exit_entry")
    assert len(set(ids)) == 2
    assert all(ids.count(i) >= 2 for i in ids), "the events were not returned again"
    for name in names:
        assert len(before[name].splitlines()) == 1, name


@pytest.mark.parametrize("case", ["restart", *CAUSES])
def test_47_ct1_48_exit_and_entry_history_survives_restarts_and_resets(
    tmp_path, monkeypatch, case
):
    detectors = Recovery(tmp_path, monkeypatch, [EXIT_ENTRY], cameras=(1, 2))
    detectors.write(1, "ct3_a")
    detectors.write(2, "iso_a")
    detectors.step()
    for file, sequence in ((1, "ct3_b"), (2, "ct3_c")):
        if case == "config_version":
            detectors.configure({EXIT_ENTRY: {"1": {"version": f"v{file + 1}"}}})
        if case == "missing_buffer":
            (detectors.frames / "1" / file_name(file - 1)).unlink()
        if case == "restart" or file == 2:
            detectors.start()
        back = "_back" if case == "backwards_time" else ""
        detectors.write(1, sequence + back, file=file)
        if file == 1:
            detectors.write(2, "iso_b", file=1)
        detectors.step()
    detectors.start()
    detectors.step()

    events = detectors.published("ct1_test_entry.rule.jsonl") + detectors.published(
        "ct1_test_exit.rule.jsonl"
    )
    expected = RECOVERY["ct3_expected"]["restart" if case == "restart" else "reset"]
    for camera, want in ((1, expected), (2, RECOVERY["iso_expected"])):
        got = [
            [
                file_of(e["raw_ref"]),
                e["event_type"].removeprefix("ct1_test_"),
                TRACKS[e["object_track_id"]],
            ]
            for e in events
            if e["camera_id"] == camera
        ]
        pairs = [(kind, track) for _, kind, track in got]
        assert len(pairs) == len(set(pairs)), (camera, "emitted twice", got)
        assert sorted(got) == sorted(want), camera
    assert detectors.resets(EXIT_ENTRY) == ([] if case == "restart" else [case] * 2)
    assert detectors.resets(EXIT_ENTRY, camera=2) == []
