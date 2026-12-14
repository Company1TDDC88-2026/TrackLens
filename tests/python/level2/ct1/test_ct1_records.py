"""Tests for #125 CT1: Store track_completed records and rejections as files,
and 42-85 for #317 CT1: FR-048 Capture every configured camera into records.

Written before development (TDD); #125 is implemented, so none is marked
xfail. company1.ingestion.records has
  RecordWriter(records_dir, clock) with write_record(record) and
    write_rejection(rejection), where clock() gives the current UTC time,
  read_records(records_dir, camera_id, schema_version, cursor=None), yielding
    (record, cursor) where a cursor is (file name, records read),
  is_sealed(records_dir, camera_id, schema_version, hour, now), and
  follow(raw_dir, records_dir, cameras, interval=0.1, once=False), running
    the normaliser (#114) over a raw store into records files; once=True is
    the replay,
and company1.config's settings have records_dir from RECORDS_DIR. Imports of
company1 stay inside the tests, so a missing module fails the test instead of
the whole test run.

The file layout, the clock rules, sealing and the cursor follow ADR 0009 and
the acceptance criteria of #125. The tests write their raw stores directly as
<raw>/<host>/<topic>/<hour>.jsonl, so they do not need capture's raw store
(#154). Where #125 leaves something open, the tests assume: an hour is its
file-name string, a file shorter than its cursor raises ValueError, and a
taken lock raises SystemExit or OSError.

#317 is implemented, so its test is no longer marked xfail. It runs
records.main, so it does not depend on the name of the parsing function.

42-116 to 42-118 are for #205 CT1: Keep an unfinished append-file line from
corrupting the next record. The writers end an unfinished last line first,
and read_records logs an invalid line and goes on.
42-117 runs CT2's watcher on the records and rule of CT2's watch test data,
read only.
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest
from tests.python.ct1_support import (
    DATA,
    HALLWAY_CAMERA,
    HALLWAY_HOST,
    HALLWAY_SECOND_CAMERA,
    HALLWAY_SECOND_HOST,
    TRACKS,
    UNFINISHED,
    hallway_lines,
)

RECORDS = DATA / "samples_data/ct1/records"
WATCH_CASES = DATA / "samples_data/ct2/watch/cases.json"

HOUR_13 = "1/track_completed/v1/2026-09-25T13.jsonl"
HOUR_14 = "1/track_completed/v1/2026-09-25T14.jsonl"
FOLLOW = """
import sys
from company1.config import load_camera_config
from company1.ingestion.records import follow
follow(sys.argv[1], sys.argv[2], [load_camera_config(sys.argv[3])])
"""


def load(name):
    return [json.loads(line) for line in (RECORDS / name).read_text().splitlines()]


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def clock_at(stamp):
    return lambda: datetime.fromisoformat(stamp)


def write_all(records_dir, records, at="2026-09-25T14:05:00+00:00"):
    from company1.ingestion.records import RecordWriter

    writer = RecordWriter(records_dir, clock_at(at))
    for record in records:
        writer.write_record(record)
    return writer


def read(records_dir, cursor=None):
    from company1.ingestion.records import read_records

    return list(read_records(records_dir, 1, 1, cursor))


def track_ids(raw_lines):
    return [json.loads(line)["params"]["data"]["id"] for line in raw_lines]


def raw_file(raw_dir, hour="2026-09-25T13", host=HALLWAY_HOST):
    path = raw_dir / host / TRACKS / f"{hour}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def add_raw(raw_dir, raw_lines, hour="2026-09-25T13", host=HALLWAY_HOST):
    with open(raw_file(raw_dir, hour, host), "a") as f:
        f.write("".join(line + "\n" for line in raw_lines))


def replay(raw_dir, records_dir):
    from company1.config import load_camera_config
    from company1.ingestion.records import follow

    follow(raw_dir, records_dir, [load_camera_config(HALLWAY_CAMERA)], once=True)


def tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_text() for p in root.rglob("*.jsonl")
    }


def written_track_ids(path):
    """The track ids of the complete lines in a records file."""
    if not path.exists():
        return []
    complete = path.read_text().split("\n")[:-1]
    return [json.loads(line)["payload"]["track_id"] for line in complete]


@pytest.mark.issue(125)
def test_41_130_records_and_rejections_go_to_camera_kind_and_hour_files(tmp_path):
    from company1.ingestion.records import RecordWriter

    records, rejections = load("records.jsonl"), load("rejections.jsonl")
    writer = RecordWriter(tmp_path, clock_at("2026-09-25T14:05:00+00:00"))

    writer.write_record(records[0])
    # flushed after every record: readable while the writer is still open
    assert lines(tmp_path / HOUR_13) == records[:1]
    for record in records[1:]:
        writer.write_record(record)
    for rejection in rejections:
        writer.write_rejection(rejection)

    assert lines(tmp_path / HOUR_13) == records[:2]
    assert lines(tmp_path / HOUR_14) == records[2:]
    assert lines(tmp_path / "1/rejections/v1/2026-09-25T13.jsonl") == rejections[:1]
    # unknown_camera has no camera id, so it goes under the rejection's host
    unknown = "unknown/other-camera.invalid/rejections/v1/2026-09-25T13.jsonl"
    assert lines(tmp_path / unknown) == rejections[1:]


@pytest.mark.issue(125)
def test_41_131_writer_never_reopens_an_earlier_hour(tmp_path):
    records = load("records.jsonl")
    late = dict(records[0], record_id="0000000000000001")
    late["published_at"] = "2026-09-25T13:59:59.000000Z"  # steps back an hour

    write_all(tmp_path, records + [late])

    assert lines(tmp_path / HOUR_13) == records[:2]
    assert lines(tmp_path / HOUR_14) == records[2:] + [late]


@pytest.mark.issue(125)
def test_41_159_writer_never_opens_an_hour_far_ahead_of_the_clock(tmp_path):
    records = load("records.jsonl")
    now, ahead = records[0], records[2]  # published 13:58:01 and 14:00:02

    # 14:00 starts more than 10 min after the clock: a camera running ahead
    write_all(tmp_path / "ahead", [now, ahead], at="2026-09-25T13:49:59+00:00")
    write_all(tmp_path / "on_time", [now, ahead], at="2026-09-25T13:50:00+00:00")

    assert lines(tmp_path / "ahead" / HOUR_13) == [now, ahead]
    assert not (tmp_path / "ahead" / HOUR_14).exists()
    assert lines(tmp_path / "on_time" / HOUR_13) == [now]
    assert lines(tmp_path / "on_time" / HOUR_14) == [ahead]


@pytest.mark.issue(125)
def test_41_160_hour_is_sealed_by_a_later_file_or_by_caught_up_at(tmp_path):
    from company1.ingestion.records import is_sealed

    now = datetime.now(timezone.utc)
    later = now + timedelta(hours=2)

    # a writer that never caught up with a raw store seals only by a later file
    write_all(tmp_path / "behind", load("records.jsonl"))
    assert is_sealed(tmp_path / "behind", 1, 1, "2026-09-25T13", later)
    assert not is_sealed(tmp_path / "behind", 1, 1, "2026-09-25T14", later)

    # caught up long after the hour ended: sealed without a later file
    add_raw(tmp_path / "old", hallway_lines())
    replay(tmp_path / "old", tmp_path / "caught_up")
    assert is_sealed(tmp_path / "caught_up", 1, 1, "2026-09-25T13", now)

    # caught up during the hour and then stopped: the clock alone seals nothing
    messages = [json.loads(line) for line in hallway_lines()[:2]]
    for message in messages:
        message["params"]["timestamp"] = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    hour = now.strftime("%Y-%m-%dT%H")
    add_raw(tmp_path / "new", [json.dumps(m) for m in messages], hour)
    replay(tmp_path / "new", tmp_path / "stopped")
    assert len(lines(tmp_path / f"stopped/1/track_completed/v1/{hour}.jsonl")) == 2
    assert not is_sealed(tmp_path / "stopped", 1, 1, hour, later)


@pytest.mark.issue(125)
def test_41_132_reader_follows_a_cursor_and_waits_for_half_written_lines(tmp_path):
    records = load("records.jsonl")
    write_all(tmp_path, records)

    found = read(tmp_path)
    assert [r for r, _ in found] == records  # file name order is arrival order
    after_two = found[1][1]
    assert [r for r, _ in read(tmp_path, after_two)] == records[2:]

    extra = dict(records[4], record_id="0000000000000002")
    text = json.dumps(extra)
    with open(tmp_path / HOUR_14, "a") as f:
        f.write(text[:40])  # the writer is half way through a line
    last = found[-1][1]
    assert read(tmp_path, last) == []
    with open(tmp_path / HOUR_14, "a") as f:
        f.write(text[40:] + "\n")
    assert [r for r, _ in read(tmp_path, last)] == [extra]


@pytest.mark.issue(125)
def test_41_133_cursor_behind_gives_repeats_never_gaps(tmp_path):
    records = load("records.jsonl")
    write_all(tmp_path, records)
    found = read(tmp_path)
    seen = [r["record_id"] for r, _ in found[:4]]

    # a consumer that saw four records resumes from an older cursor
    again = [r["record_id"] for r, _ in read(tmp_path, found[0][1])]

    assert again == [r["record_id"] for r in records[1:]]
    assert set(seen) | set(again) == {r["record_id"] for r in records}


@pytest.mark.issue(125)
def test_41_161_file_shorter_than_its_cursor_is_an_error(tmp_path):
    records = load("records.jsonl")
    write_all(tmp_path, records)
    last = read(tmp_path)[-1][1]  # three records read from the 14 o'clock file

    # files are never rewritten, so this must not be skipped past
    (tmp_path / HOUR_14).write_text(json.dumps(records[2]) + "\n")

    with pytest.raises(ValueError):
        read(tmp_path, last)


@pytest.mark.issue(125)
def test_41_162_second_writer_for_a_camera_and_version_is_refused(tmp_path):
    records = load("records.jsonl")
    first = write_all(tmp_path, records[:1])  # holds the lock while it lives

    with pytest.raises((SystemExit, OSError)):
        write_all(tmp_path, records[1:2])

    first.write_record(records[1])
    assert lines(tmp_path / HOUR_13) == records[:2]
    # another version of the same camera has its own lock and folder
    version_2 = dict(records[1], schema_version=2)
    write_all(tmp_path, [version_2])
    assert lines(tmp_path / "1/track_completed/v2/2026-09-25T13.jsonl") == [version_2]


@pytest.mark.issue(125)
def test_41_134_replay_gives_identical_files_in_records_dir(tmp_path):
    from company1.config import load_settings

    assert (
        load_settings({"RECORDS_DIR": "/data/records"}).records_dir == "/data/records"
    )
    add_raw(tmp_path / "raw", hallway_lines())

    for name in ["first", "second"]:
        replay(tmp_path / "raw", tmp_path / name)

    assert tree(tmp_path / "first") == tree(tmp_path / "second")
    ids = [r["record_id"] for r, _ in read(tmp_path / "first")]
    assert len(ids) == len(set(ids)) == 24


@pytest.mark.issue(125)
def test_41_163_follower_catches_up_then_follows_the_raw_store(tmp_path):
    raw_lines = hallway_lines()
    raw_dir, records_dir = tmp_path / "raw", tmp_path / "records"
    add_raw(raw_dir, raw_lines[12:20], "2026-09-25T14")
    add_raw(raw_dir, raw_lines[:12], "2026-09-25T13")
    command = [sys.executable, "-c", FOLLOW, raw_dir, records_dir, HALLWAY_CAMERA]

    def wait_for(count, timeout_s):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline and follower.poll() is None:
            if len(written_track_ids(records_dir / HOUR_13)) >= count:
                return True
            time.sleep(0.01)
        return False

    follower = subprocess.Popen(command)
    try:
        # catches up from the start of the raw store, files in name order
        assert wait_for(20, timeout_s=10)
        assert written_track_ids(records_dir / HOUR_13) == track_ids(raw_lines[:20])
        add_raw(raw_dir, raw_lines[20:21], "2026-09-25T14")
        # one poll step is 0.1 s; the margin keeps the test stable in CI
        assert wait_for(21, timeout_s=1.0)
        assert follower.poll() is None  # still following
    finally:
        follower.terminate()
        follower.wait(5)
    assert written_track_ids(records_dir / HOUR_13) == track_ids(raw_lines[:21])


@pytest.mark.issue(125)
def test_41_164_restarted_follower_resumes_from_its_saved_position(tmp_path):
    raw_lines = hallway_lines()
    raw_dir, records_dir = tmp_path / "raw", tmp_path / "records"
    add_raw(raw_dir, raw_lines[:12])
    replay(raw_dir, records_dir)
    before = tree(records_dir)

    replay(raw_dir, records_dir)
    assert tree(records_dir) == before  # nothing is appended again

    add_raw(raw_dir, raw_lines[12:20])
    add_raw(raw_dir, raw_lines[20:], "2026-09-25T14")
    replay(raw_dir, records_dir)

    assert written_track_ids(records_dir / HOUR_13) == track_ids(raw_lines)
    for name, text in before.items():
        assert (records_dir / name).read_text().startswith(text)


@pytest.mark.issue(317)
def test_42_85_records_follower_writes_every_listed_camera(monkeypatch, tmp_path):
    from company1.ingestion import records

    raw_lines = hallway_lines()
    raw_dir, records_dir = tmp_path / "raw", tmp_path / "records"
    add_raw(raw_dir, raw_lines[:12])
    add_raw(raw_dir, raw_lines[12:], host=HALLWAY_SECOND_HOST)
    add_raw(raw_dir, raw_lines[:1], host="unlisted-camera.invalid")
    monkeypatch.setenv("CAMERA_CONFIG", f"{HALLWAY_CAMERA},{HALLWAY_SECOND_CAMERA}")
    monkeypatch.setattr(
        sys,
        "argv",
        ["records", "--raw", str(raw_dir), "--records", str(records_dir), "--once"],
    )

    records.main()

    second = records_dir / "2/track_completed/v1/2026-09-25T13.jsonl"
    assert written_track_ids(records_dir / HOUR_13) == track_ids(raw_lines[:12])
    assert written_track_ids(second) == track_ids(raw_lines[12:])
    assert {r["camera_id"] for r in lines(records_dir / HOUR_13)} == {1}
    assert {r["camera_id"] for r in lines(second)} == {2}
    # a host in no listed file is still rejected
    [unknown] = (records_dir / "unknown/unlisted-camera.invalid").rglob("*.jsonl")
    assert [r["reason"] for r in lines(unknown)] == ["unknown_camera"]


@pytest.mark.issue(205)
def test_42_116_record_writer_ends_an_unfinished_last_line(tmp_path):
    before = (UNFINISHED / "records.jsonl").read_bytes()  # ends without a newline
    path = tmp_path / HOUR_13
    path.parent.mkdir(parents=True)
    path.write_bytes(before)
    record = load("records.jsonl")[1]  # published in hour 13

    write_all(tmp_path, [record]).close()

    # the fragment keeps its own line; nothing is truncated or rewritten
    assert path.read_bytes() == before + b"\n" + json.dumps(record).encode() + b"\n"


@pytest.mark.issue(205)
def test_42_117_watcher_keeps_a_snapshot_with_an_unfinished_last_line(
    tmp_path, monkeypatch
):
    from company1.derivation import watch
    from company1.rules.config import ConfigurationStore

    cases = json.loads(WATCH_CASES.read_text())
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    store = ConfigurationStore()
    store.save(
        cases["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in cases["rule"].items() if k != "camera_id"},
    )
    name = "2026-10-06T09.jsonl"
    records_dir, out = tmp_path / "records", tmp_path / "derived"
    folder = records_dir / "1/track_completed/v1"
    folder.mkdir(parents=True)
    (folder / name).write_text("".join(json.dumps(r) + "\n" for r in cases["records"]))
    before = (UNFINISHED / "micro_event.jsonl").read_bytes()  # no newline at the end
    events = out / "micro_event/wrong_direction.rule.jsonl"
    events.parent.mkdir(parents=True)
    events.write_bytes(before)

    with pytest.raises(ValueError, match="unfinished"):
        watch.step(records_dir, out, 1, store, log=lambda _: None)

    # a published line is never lost, and the records are read again next time
    assert events.read_bytes() == before
    assert not (out / "watch_state.json").exists()


@pytest.mark.issue(205)
def test_42_118_read_records_logs_an_invalid_line_and_goes_on(tmp_path, capsys, caplog):
    import re

    records = load("records.jsonl")
    path = tmp_path / HOUR_13
    path.parent.mkdir(parents=True)
    path.write_bytes((UNFINISHED / "invalid-in-middle.jsonl").read_bytes())
    name = path.name

    found = read(tmp_path)

    # line 2 is invalid: it is skipped, but still counted by the cursors
    assert found == [(records[0], (name, 1)), (records[2], (name, 3))]
    out = capsys.readouterr()
    log = out.out + out.err + caplog.text
    # a line naming the file and line 2, apart from the digits in the path
    assert any(
        name in line
        and re.search(r"\b2\b", line.replace(str(path), "").replace(name, ""))
        for line in log.splitlines()
    ), log
    assert read(tmp_path, (name, 1)) == [(records[2], (name, 3))]
    assert read(tmp_path, (name, 2)) == [(records[2], (name, 3))]


@pytest.mark.issue(594)
def test_46_304_records_older_than_the_learning_window_are_kept(tmp_path):
    # FR-081: a learning window of 7 days needs 8 days of records; nothing in
    # ingestion deletes records, so this passes on main (no xfail)
    raw_dir, records_dir = tmp_path / "raw", tmp_path / "records"
    now = datetime.now(timezone.utc)
    nine_days_ago = (now - timedelta(days=9)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    old = [dict(r, published_at=nine_days_ago) for r in load("records.jsonl")]
    write_all(records_dir, old, at=now.isoformat()).close()
    before = tree(records_dir)
    (old_name,) = before
    old_file = records_dir / old_name
    stamp = (now - timedelta(days=9)).timestamp()
    os.utime(old_file, (stamp, stamp))

    add_raw(raw_dir, hallway_lines()[:5], now.strftime("%Y-%m-%dT%H"))
    replay(raw_dir, records_dir)

    assert old_file.is_file()
    assert old_file.read_text().startswith(before[old_name])
    assert len(written_track_ids(old_file)) >= len(old)


@pytest.mark.issue(1244)
def test_record_reader_yields_before_loading_a_large_hour(tmp_path):
    import runpy
    import tracemalloc

    from company1.ingestion.records import read_records

    data = runpy.run_path(str(DATA / "simulations_data/ct3/memory/generate.py"))
    spec = data["SPEC"]
    data["write_records"](tmp_path, max(spec["history_sizes"]))
    records = read_records(tmp_path, 1, 1)
    tracemalloc.start()
    try:
        record, cursor = next(records)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        records.close()
        tracemalloc.stop()

    assert record["record_id"] == f"{0:016x}"
    assert cursor[1] == 1
    assert peak < spec["reader_peak_bytes"]


@pytest.mark.issue(1244)
def test_follower_checkpoint_failure_repeats_into_the_last_two_files(
    tmp_path, monkeypatch
):
    import runpy
    from collections import defaultdict

    from company1.config import load_camera_config
    from company1.ingestion import records

    fixture = runpy.run_path(str(DATA / "simulations_data/ct3/memory/generate.py"))
    case = fixture["SPEC"]["recovery"]
    raw_dir, records_dir = tmp_path / "raw", tmp_path / "records"
    add_raw(raw_dir, list(fixture["recovery_messages"]()), case["raw_hour"])
    path = raw_file(raw_dir, case["raw_hour"])
    cameras = [load_camera_config(HALLWAY_CAMERA)]

    writer = records.RecordWriter(records_dir, clock_at(case["clock"]))
    try:
        follower = records.follower_for(writer, records_dir, cameras, HALLWAY_HOST)
        with monkeypatch.context() as patch:

            def fail_checkpoint(*args):
                raise OSError("injected follower checkpoint failure")

            patch.setattr(records, "save_state", fail_checkpoint)
            with pytest.raises(OSError, match="checkpoint failure"):
                records.follow_file(
                    writer, raw_dir, HALLWAY_HOST, path, cameras, follower
                )
    finally:
        writer.close()

    first = list(records.read_records(records_dir, 1, 1))
    assert sorted({position[0] for _, position in first}) == case["record_files"]

    writer = records.RecordWriter(records_dir, clock_at(case["clock"]))
    try:
        follower = records.follower_for(writer, records_dir, cameras, HALLWAY_HOST)
        assert records.follow_file(
            writer, raw_dir, HALLWAY_HOST, path, cameras, follower
        )
    finally:
        writer.close()

    positions = defaultdict(list)
    for record, position in records.read_records(records_dir, 1, 1):
        positions[record["record_id"]].append(position[0])
    assert len(positions) == len(first)
    for files in positions.values():
        assert len(files) == 2
        assert set(files) <= set(case["record_files"])
        assert files[-1] == case["record_files"][-1]
