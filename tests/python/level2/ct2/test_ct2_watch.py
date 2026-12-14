"""#172 live records boundary; W-T 41-244–245 (test issue #181).

Exercise the existing --once CLI with RECORDS_DIR, CAMERA_CONFIG, RULES_DIR,
and DERIVED_DIR. Schema v1 is the current normaliser version. No new watcher
function signature or checkpoint JSON shape is prescribed. Reader/evaluator
spies delegate to real implementations; separate CLI calls reload the watcher
to discard module state. These are bounded integration tests, not the full
10-minute NFR-004 capacity check or #158 event-store/API integration.

W-T 42-168–173 (#321, developer-written) list two cameras in CAMERA_CONFIG:
each camera's own rule and cursor, no default rule with several cameras, one
camera's error not stopping the other, and the old single-cursor state.
"""

import copy
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/watch/cases.json"
pytestmark = [pytest.mark.issue(172)]


def append(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as sink:
        for item in items:
            sink.write(json.dumps(item) + "\n")


@pytest.fixture
def watcher(tmp_path, monkeypatch):
    from company1.derivation import rules
    from company1.ingestion import records
    from company1.rules.config import ConfigurationStore

    data = json.loads(DATA.read_text())
    records_dir = tmp_path / "records"
    out = tmp_path / "derived"
    out.mkdir()
    config = tmp_path / "camera.json"
    config.write_text(json.dumps(data["camera"]))
    monkeypatch.setenv("CAMERA_CONFIG", str(config))
    monkeypatch.setenv("RECORDS_DIR", str(records_dir))
    monkeypatch.setenv("DERIVED_DIR", str(out))
    monkeypatch.setenv("RAW_DIR", str(tmp_path / "unavailable-raw"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    store = ConfigurationStore()
    store.save(
        data["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in data["rule"].items() if k != "camera_id"},
    )
    calls, reads, events = [], [], []
    evaluate = rules.evaluate_track
    read = records.read_records

    def observe(record, saved_store):
        calls.append(copy.deepcopy(record))
        result = evaluate(record, saved_store)
        events.extend(copy.deepcopy(result))
        return result

    def observe_read(records_dir, camera_id, schema_version, cursor=None):
        reads.append((Path(records_dir), camera_id, schema_version, cursor))
        yield from read(records_dir, camera_id, schema_version, cursor)

    monkeypatch.setattr(rules, "evaluate_track", observe)
    monkeypatch.setattr(records, "read_records", observe_read)

    class Watcher:
        def file(self, hour="2026-10-06T09", camera=1, version=1):
            return (
                records_dir
                / str(camera)
                / "track_completed"
                / f"v{version}"
                / f"{hour}.jsonl"
            )

        def run(self, output=None):
            from company1.derivation import watch

            monkeypatch.setattr(
                sys,
                "argv",
                ["watch", "--once", "--out", str(output or out)],
            )
            importlib.reload(watch).main()

    instance = Watcher()
    instance.data = data
    instance.records_dir = records_dir
    instance.out = out
    instance.calls = calls
    instance.reads = reads
    instance.events = events
    instance.config = config
    yield instance
    monkeypatch.undo()
    from company1.derivation import watch

    importlib.reload(watch)


def ids(watcher):
    return [record["record_id"] for record in watcher.calls]


def test_41_244_watch_reads_records_only(watcher):
    record = watcher.data["records"][0]
    append(watcher.file(), [record])
    watcher.run()
    assert watcher.calls == [record]
    assert watcher.reads[0][:3] == (watcher.records_dir, 1, 1)
    assert "box" in watcher.calls[0]["payload"]["path"][0]
    assert "params" not in watcher.calls[0]


def test_41_245_watch_selects_camera_and_schema(watcher):
    selected = watcher.data["records"][0]
    other_camera = copy.deepcopy(selected)
    other_camera["camera_id"] = 2
    other_version = copy.deepcopy(selected)
    other_version["schema_version"] = 2
    append(watcher.file(), [selected])
    append(watcher.file(camera=2), [other_camera])
    append(watcher.file(version=2), [other_version])
    watcher.run()
    assert watcher.calls == [selected]
    assert all(call[1:3] == (1, 1) for call in watcher.reads)


def test_41_246_watch_follows_appends_and_hour_rotation(watcher):
    first, second, late = watcher.data["records"]
    append(watcher.file(), [first])
    watcher.run()
    assert ids(watcher) == [first["record_id"]]
    append(watcher.file(), [second])
    watcher.run()
    append(watcher.file(hour="2026-10-06T10"), [late])
    watcher.run()
    assert ids(watcher) == [r["record_id"] for r in (first, second, late)]
    assert late["payload"]["end_time"] < first["payload"]["end_time"]


def test_41_247_watch_resumes_own_cursor(watcher):
    first, second, _ = watcher.data["records"]
    ingestion_state = watcher.records_dir / "1/v1.state.json"
    ingestion_state.parent.mkdir(parents=True)
    ingestion_state.write_text(json.dumps(watcher.data["ingestion_state"]))
    before = ingestion_state.read_bytes()
    append(watcher.file(), [first])
    watcher.run()
    assert ids(watcher) == [first["record_id"]]
    assert (watcher.out / "watch_state.json").is_file()
    append(watcher.file(), [second])
    watcher.run()
    assert ids(watcher) == [first["record_id"], second["record_id"]]
    assert watcher.reads[-1][3] == (watcher.file().name, 1) or (
        watcher.reads[-1][3] == [watcher.file().name, 1]
    )
    assert ingestion_state.read_bytes() == before


def test_41_248_watch_deduplicates_record_ids(watcher, monkeypatch):
    from company1.ingestion import records

    first, second, _ = watcher.data["records"]
    append(watcher.file(), [first, first, second])
    watcher.run()
    assert ids(watcher) == [first["record_id"], second["record_id"]]
    real_read = records.read_records

    def older_cursor(records_dir, camera_id, schema_version, cursor=None):
        yield from real_read(records_dir, camera_id, schema_version, cursor=None)

    # Model at-least-once delivery from an older cursor without prescribing
    # how the watcher serialises its cursor or persistent dedupe state.
    monkeypatch.setattr(records, "read_records", older_cursor)
    watcher.run()
    assert ids(watcher) == [first["record_id"], second["record_id"]]


def test_41_249_watch_waits_for_complete_record(watcher):
    first, second, _ = watcher.data["records"]
    append(watcher.file(), [first])
    encoded = json.dumps(second)
    with watcher.file().open("a") as sink:
        sink.write(encoded[: len(encoded) // 2])
    watcher.run()
    assert ids(watcher) == [first["record_id"]]
    with watcher.file().open("a") as sink:
        sink.write(encoded[len(encoded) // 2 :] + "\n")
    watcher.run()
    watcher.run()
    assert ids(watcher) == [first["record_id"], second["record_id"]]


def test_41_250_follower_and_watch_account_for_input(watcher, tmp_path):
    from company1.config import load_camera_config
    from company1.ingestion.records import follow, read_records

    camera = watcher.data["camera"]
    raw = tmp_path / "raw"
    source = raw / camera["host"] / camera["capture_topics"][0] / "2026-10-06T09.jsonl"
    append(source, watcher.data["messages"][:2])
    invalid = json.loads(
        (ROOT / "tests/data/samples_data/ct1/normaliser/invalid-lines.json").read_text()
    )
    with source.open("a") as sink:
        sink.write(invalid["missing_field:path"] + "\n")
    follow(raw, watcher.records_dir, [load_camera_config(watcher.config)], once=True)
    delivered = [r for r, _ in read_records(watcher.records_dir, 1, 1)]
    rejections = [
        json.loads(line)
        for path in (watcher.records_dir / "1/rejections/v1").glob("*.jsonl")
        for line in path.read_text().splitlines()
    ]
    assert len(delivered) == 2
    assert len(rejections) == 1
    assert rejections[0]["reason"] == "missing_field:path"
    assert len(delivered) + len(rejections) == 3
    state = watcher.records_dir / "1/v1.state.json"
    before = state.read_bytes()
    # The watcher receives only records; the raw archive is unavailable to it.
    watcher.run()
    assert watcher.calls == delivered
    assert state.read_bytes() == before


def test_41_251_watch_runs_configured_detector(watcher):
    match, nonmatch, _ = watcher.data["records"]
    append(watcher.file(), [match, nonmatch])
    watcher.run()
    assert watcher.calls == [match, nonmatch]
    assert len(watcher.events) == 1
    event = watcher.events[0]
    assert event["object_track_id"] == match["payload"]["track_id"]
    assert event["detector"] == "rule"
    assert event["event_time"] == match["payload"]["path"][1]["t"]
    assert event["bounding_box"] == match["payload"]["path"][1]["box"]


@pytest.mark.parametrize(
    "checkpoint", json.loads(DATA.read_text())["legacy_checkpoints"]
)
def test_41_252_watch_refuses_old_checkpoint(watcher, checkpoint):
    append(watcher.file(), watcher.data["records"])
    state = watcher.out / "watch_state.json"
    state.write_text(json.dumps(checkpoint))
    before = state.read_bytes()
    with pytest.raises((ValueError, SystemExit)) as error:
        watcher.run()
    message = str(error.value).lower()
    assert "new" in message and ("--out" in message or "output director" in message)
    assert "replay" in message
    assert state.read_bytes() == before
    assert watcher.calls == []


def test_41_253_watch_replays_into_fresh_output(watcher, tmp_path):
    append(watcher.file(), watcher.data["records"])
    old_state = watcher.out / "watch_state.json"
    old_state.write_text(json.dumps(watcher.data["legacy_checkpoints"][0]))
    before = old_state.read_bytes()
    fresh = tmp_path / "fresh-output"
    watcher.run(fresh)
    assert watcher.calls == watcher.data["records"]
    assert (fresh / "watch_state.json").is_file()
    watcher.run(fresh)
    assert watcher.calls == watcher.data["records"]
    assert old_state.read_bytes() == before


CAMERAS = ROOT / "tests/data/samples_data/ct2/issue-321/cases.json"
HOUR = "2026-10-06T09.jsonl"


@pytest.fixture
def cameras(tmp_path, monkeypatch):
    """Two fictional cameras; list(*ids) sets CAMERA_CONFIG, run() runs --once."""
    data = json.loads(CAMERAS.read_text())
    configs = {}
    for camera in data["cameras"]:
        configs[camera["camera_id"]] = tmp_path / f"camera_{camera['camera_id']}.json"
        configs[camera["camera_id"]].write_text(json.dumps(camera))
    for name in ["RECORDS_DIR", "DERIVED_DIR", "RULES_DIR", "RAW_DIR"]:
        monkeypatch.setenv(name, str(tmp_path / name.lower()))

    class Cameras:
        out = tmp_path / "derived_dir"

        def list(self, *camera_ids):
            paths = [str(configs[camera_id]) for camera_id in camera_ids]
            monkeypatch.setenv("CAMERA_CONFIG", ",".join(paths))

        def save_rules(self, *camera_ids):
            from company1.rules.config import ConfigurationStore

            for rule in data["rules"]:
                if rule["camera_id"] in camera_ids:
                    ConfigurationStore().save(
                        rule["camera_id"],
                        "wrong_direction",
                        {k: v for k, v in rule.items() if k != "camera_id"},
                    )

        def append(self, camera_id, *numbers):
            path = tmp_path / f"records_dir/{camera_id}/track_completed/v1/{HOUR}"
            append(path, [data["records"][str(camera_id)][n] for n in numbers])

        def run(self):
            from company1.derivation import watch

            monkeypatch.setattr(sys, "argv", ["watch", "--once"])
            watch.main()

        def events(self):
            folder = self.out / "micro_event"
            return [
                (event["camera_id"], event["object_track_id"][-5:])
                for path in sorted(folder.glob("*.jsonl"))
                for event in map(json.loads, path.read_text().splitlines())
            ]

        def state(self):
            return json.loads((self.out / "watch_state.json").read_text())

    return Cameras()


@pytest.mark.issue(321)
def test_42_168_watch_evaluates_every_camera_with_its_own_rule(cameras):
    cameras.list(1, 2)
    cameras.save_rules(1, 2)
    cameras.append(1, 0, 1)
    cameras.append(2, 0, 1)
    cameras.run()
    # camera 1 fires left to right, camera 2 right to left, into one file
    assert cameras.events() == [(1, "10001"), (2, "20002")]
    assert [p.name for p in (cameras.out / "micro_event").iterdir()] == [
        "wrong_direction.rule.jsonl"
    ]


@pytest.mark.issue(321)
def test_42_169_watch_keeps_a_cursor_per_camera(cameras):
    cameras.save_rules(1, 2)
    cameras.list(1)
    cameras.append(1, 0)
    cameras.run()
    cameras.list(1, 2)
    cameras.append(1, 1)
    cameras.append(2, 0, 1)
    cameras.run()
    cameras.run()
    # camera 2, added later, starts from its first record; nothing repeats
    assert cameras.events() == [(1, "10001"), (2, "20002")]
    entries = cameras.state()["cameras"]
    assert sorted((e["camera_id"], e["cursor"]) for e in entries) == [
        (1, [HOUR, 2]),
        (2, [HOUR, 2]),
    ]


@pytest.mark.issue(321)
def test_42_170_camera_without_rule_gets_no_default_and_no_events(cameras):
    from company1.rules.config import ConfigurationStore

    cameras.list(1, 2)
    cameras.save_rules(1)
    cameras.append(1, 0, 1)
    cameras.append(2, 0, 1)
    cameras.run()
    assert ConfigurationStore().get(2, "wrong_direction") is None
    assert cameras.events() == [(1, "10001")]


@pytest.mark.issue(321)
def test_42_171_error_in_one_camera_is_logged_and_others_go_on(cameras, caplog):
    cameras.list(1, 2)
    cameras.save_rules(1, 2)
    cameras.append(1, 0)
    cameras.append(2, 1)
    cameras.out.mkdir()
    missing = {"camera_id": 1, "cursor": ["2026-10-06T08.jsonl", 1], "seen": {}}
    (cameras.out / "watch_state.json").write_text(json.dumps({"cameras": [missing]}))
    cameras.run()
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == [
        "camera 1: rule evaluation failed"
    ]
    assert cameras.events() == [(2, "20002")]


@pytest.mark.issue(321)
def test_42_172_old_single_cursor_state(cameras):
    cameras.save_rules(1, 2)
    cameras.append(1, 0, 1)
    cameras.out.mkdir()
    state = cameras.out / "watch_state.json"
    old = {"cursor": [HOUR, 1], "seen": {HOUR: ["3210000000010001"]}}
    state.write_text(json.dumps(old))
    before = state.read_bytes()

    cameras.list(1, 2)
    with pytest.raises(ValueError, match="replay"):
        cameras.run()
    assert state.read_bytes() == before

    # with one camera listed, the old cursor is that camera's: no replay
    cameras.list(1)
    cameras.run()
    assert cameras.events() == []
    assert cameras.state()["cameras"] == [
        {
            "camera_id": 1,
            "cursor": [HOUR, 2],
            "seen": {HOUR: ["3210000000010001", "3210000000010002"]},
        }
    ]


@pytest.mark.issue(321)
def test_42_173_record_that_fails_evaluation_is_skipped_once(
    cameras, monkeypatch, caplog
):
    from company1.derivation import rules

    bad = "3210000000010002"
    evaluate = rules.evaluate_track

    def failing(record, store):
        if record["record_id"] == bad:
            raise KeyError("payload")
        return evaluate(record, store)

    monkeypatch.setattr(rules, "evaluate_track", failing)
    cameras.list(1)
    cameras.save_rules(1)
    cameras.append(1, 0, 1)
    cameras.run()
    cameras.run()
    # the record before the bad one is written once, and the camera moves on
    assert cameras.events() == [(1, "10001")]
    assert cameras.state()["cameras"][0]["cursor"] == [HOUR, 2]
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == [
        f"camera 1: skipped record {bad}"
    ]
