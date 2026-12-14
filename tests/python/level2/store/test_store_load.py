"""Loader tests, against the test event store (see conftest.py).

The migration test of #328 (image_path, revision 0007) is marked xfail until
that revision exists.
"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

pytest.importorskip("psycopg")

from company1.store.load import claim, step  # noqa: E402

DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/store"


def event(n, **changes):
    data = json.loads((DATA / "event.json").read_text())
    data.update(
        event_id=f"evt{n}",
        object_track_id=f"00000000-0000-0000-0000-00000000000{n}",
        event_time=f"2026-09-24T17:32:2{n}.234426Z",
    )
    data.update(changes)
    return data


def write(derived, *events, name="2026-09-24T17.jsonl", mode="a", tail=""):
    path = derived / "micro_event" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode) as f:
        f.writelines(json.dumps(e) + "\n" for e in events)
        f.write(tail)
    return path


def ids(conn):
    rows = conn.execute("SELECT event_id FROM micro_event ORDER BY event_id")
    return [r[0] for r in rows]


@pytest.mark.issue(110)
def test_41_33_loads_events_with_camera_time_and_json(conn, tmp_path):
    write(tmp_path, event(1), event(2))

    assert step(conn, tmp_path, log=lambda _: None) == 2

    time, box, attributes = conn.execute(
        "SELECT event_time, bounding_box, attributes FROM micro_event"
        " WHERE event_id = 'evt1'"
    ).fetchone()
    assert time == datetime(2026, 9, 24, 17, 32, 21, 234426, tzinfo=timezone.utc)
    assert box["left"] == 0.93
    assert attributes["heading_degrees"] == 311.8


@pytest.mark.issue(110)
def test_41_34_rerun_only_loads_new_lines(conn, tmp_path):
    write(tmp_path, event(1))
    step(conn, tmp_path, log=lambda _: None)
    write(tmp_path, event(2))

    assert step(conn, tmp_path, log=lambda _: None) == 1
    assert step(conn, tmp_path, log=lambda _: None) == 0
    assert ids(conn) == ["evt1", "evt2"]


@pytest.mark.issue(110)
def test_41_35_reloading_everything_duplicates_nothing(conn, tmp_path):
    # the watcher can re-emit events after a crash, and a wiped progress table
    # re-reads whole files; event_id keeps both from duplicating
    write(tmp_path, event(1), event(2), event(1))
    step(conn, tmp_path, log=lambda _: None)
    conn.execute("TRUNCATE load_progress")

    assert step(conn, tmp_path, log=lambda _: None) == 0
    assert ids(conn) == ["evt1", "evt2"]


@pytest.mark.issue(110)
def test_41_36_half_written_line_waits_for_the_rest(conn, tmp_path):
    line = json.dumps(event(2))
    write(tmp_path, event(1), tail=line[:20])
    assert step(conn, tmp_path, log=lambda _: None) == 1

    write(tmp_path, tail=line[20:] + "\n")
    assert step(conn, tmp_path, log=lambda _: None) == 1
    assert ids(conn) == ["evt1", "evt2"]


@pytest.mark.issue(110)
def test_41_37_reload_keeps_clip_filled_in_later(conn, tmp_path):
    write(tmp_path, event(1))
    step(conn, tmp_path, log=lambda _: None)
    conn.execute("UPDATE micro_event SET clip_path = 'clips/evt1.mp4'")
    conn.execute("TRUNCATE load_progress")

    step(conn, tmp_path, log=lambda _: None)
    clip = conn.execute("SELECT clip_path FROM micro_event").fetchone()[0]
    assert clip == "clips/evt1.mp4"


@pytest.mark.issue(110)
def test_41_38_regenerated_shorter_file_is_read_again(conn, tmp_path):
    write(tmp_path, event(1), event(2))
    step(conn, tmp_path, log=lambda _: None)
    write(tmp_path, event(3), mode="w")

    assert step(conn, tmp_path, log=lambda _: None) == 1
    assert ids(conn) == ["evt1", "evt2", "evt3"]


@pytest.mark.issue(110)
def test_41_39_regenerated_same_size_file_is_read_again(conn, tmp_path):
    path = write(tmp_path, event(1))
    step(conn, tmp_path, log=lambda _: None)
    size = path.stat().st_size
    write(tmp_path, event(2), mode="w")  # same length, different content
    assert path.stat().st_size == size
    bump_mtime(path)
    logged = []

    assert step(conn, tmp_path, log=logged.append) == 1
    assert ids(conn) == ["evt1", "evt2"]
    assert any("rewritten" in m for m in logged)


@pytest.mark.issue(110)
def test_41_40_touched_file_is_not_read_again(conn, tmp_path):
    path = write(tmp_path, event(1))
    step(conn, tmp_path, log=lambda _: None)
    bump_mtime(path)
    logged = []

    assert step(conn, tmp_path, log=logged.append) == 0
    assert logged == []


def bump_mtime(path):
    # a rewrite within the same clock tick could keep the old mtime
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))


@pytest.mark.issue(110)
def test_41_41_bad_line_is_skipped_and_logged(conn, tmp_path):
    write(tmp_path, event(1), tail="not json\n")
    write(tmp_path, event(2))
    logged = []

    assert step(conn, tmp_path, log=logged.append) == 2
    assert any("skipped bad event line" in m for m in logged)


@pytest.mark.issue(110)
def test_41_42_only_one_loader_can_claim_the_store(conn, test_url):
    import psycopg

    assert claim(conn)
    with psycopg.connect(test_url, autocommit=True) as second:
        assert not claim(second)
    conn.execute("SELECT pg_advisory_unlock_all()")  # as if the first one exited
    with psycopg.connect(test_url, autocommit=True) as second:
        assert claim(second)


CONTRACT_DATA = DATA.parents[0] / "ct1/detector-contract"
CONTRACT_CLIPS = json.loads((CONTRACT_DATA / "clips.json").read_text())


@pytest.mark.issue(158)
def test_41_288_migration_adds_detector_fields(migration_conn):
    columns = dict(
        migration_conn.execute(
            "SELECT column_name, data_type FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'micro_event'"
        ).fetchall()
    )
    assert {"detector", "anomaly", "schema_version", "source_file"} <= columns.keys()
    assert columns["anomaly"] == "jsonb"
    assert columns["schema_version"] == "integer"
    assert columns["detector"] in {"text", "character varying"}
    assert columns["source_file"] == "text"


@pytest.mark.issue(158)
@pytest.mark.parametrize("clip", CONTRACT_CLIPS, ids=lambda c: c["status"])
def test_41_291_identical_reload_preserves_rows_and_clips(conn, tmp_path, clip):
    supplied = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    path = write(tmp_path, supplied, name="wrong_direction.rule.jsonl", mode="w")
    step(conn, tmp_path, log=lambda _: None)
    conn.execute(
        "UPDATE micro_event SET clip_status=%s, clip_path=%s, clip_start_time=%s",
        (clip["status"], clip["path"], clip["start_time"]),
    )
    before = conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall()
    assert len(before) == 1
    conn.execute("TRUNCATE load_progress")
    bump_mtime(path)
    step(conn, tmp_path, log=lambda _: None)
    assert (
        conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall() == before
    )


@pytest.mark.issue(158)
def test_41_292_missing_file_changes_nothing(conn, tmp_path):
    supplied = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    path = write(tmp_path, supplied, name="wrong_direction.rule.jsonl", mode="w")
    step(conn, tmp_path, log=lambda _: None)
    before = conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall()
    assert len(before) == 1
    path.unlink()
    step(conn, tmp_path, log=lambda _: None)
    assert (
        conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall() == before
    )


@pytest.mark.issue(158)
@pytest.mark.parametrize("invalid", ["malformed", "missing-field", "incomplete"])
def test_41_293_invalid_snapshot_changes_nothing(conn, tmp_path, invalid):
    supplied = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    path = write(tmp_path, supplied, name="wrong_direction.rule.jsonl", mode="w")
    step(conn, tmp_path, log=lambda _: None)
    before = conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall()
    progress = conn.execute(
        "SELECT path, byte_offset, read_sha256 FROM load_progress"
    ).fetchall()
    assert len(before) == 1
    path.write_bytes((CONTRACT_DATA / "invalid" / f"{invalid}.jsonl").read_bytes())
    bump_mtime(path)
    messages = []
    step(conn, tmp_path, log=messages.append)
    assert (
        conn.execute("SELECT * FROM micro_event ORDER BY event_id").fetchall() == before
    )
    assert (
        conn.execute(
            "SELECT path, byte_offset, read_sha256 FROM load_progress"
        ).fetchall()
        == progress
    )
    assert any(
        any(
            word in str(m).lower()
            for word in ("invalid", "incomplete", "bad", "reject", "error", "fail")
        )
        for m in messages
    )


@pytest.mark.issue(158)
def test_41_294_reload_isolated_by_source_file(conn, tmp_path):
    supplied = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    other = json.loads((CONTRACT_DATA / "other.jsonl").read_text())
    path = write(tmp_path, supplied, name="wrong_direction.rule.jsonl", mode="w")
    write(tmp_path, other, name="stopped.rule.jsonl", mode="w")
    step(conn, tmp_path, log=lambda _: None)
    before = conn.execute(
        "SELECT * FROM micro_event WHERE event_id=%s", (other["event_id"],)
    ).fetchall()
    assert len(before) == 1
    # A configuration change produces a new ID; withdrawal is outside #158.
    supplied["event_id"] = supplied["event_id"] + "-new"
    supplied["config_version"] = supplied["config_version"] + "-new"
    write(tmp_path, supplied, name=path.name, mode="w")
    bump_mtime(path)
    step(conn, tmp_path, log=lambda _: None)
    assert supplied["event_id"] in ids(conn)
    assert (
        conn.execute(
            "SELECT * FROM micro_event WHERE event_id=%s", (other["event_id"],)
        ).fetchall()
        == before
    )


@pytest.mark.issue(158)
def test_41_295_event_and_progress_commit_together(conn, tmp_path):
    import psycopg

    supplied = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    write(tmp_path, supplied, name="wrong_direction.rule.jsonl", mode="w")
    conn.execute(
        "CREATE FUNCTION pg_temp.reject_progress() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fictional progress failure'; END $$"
    )
    conn.execute(
        "CREATE TRIGGER reject_progress BEFORE INSERT OR UPDATE ON load_progress FOR EACH ROW EXECUTE FUNCTION pg_temp.reject_progress()"
    )
    try:
        with pytest.raises(
            psycopg.errors.RaiseException, match="fictional progress failure"
        ):
            step(conn, tmp_path, log=lambda _: None)
        assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM load_progress").fetchone()[0] == 0
    finally:
        conn.execute("DROP TRIGGER reject_progress ON load_progress")
    step(conn, tmp_path, log=lambda _: None)
    assert ids(conn) == [supplied["event_id"]]
    assert conn.execute("SELECT count(*) FROM load_progress").fetchone()[0] == 1


WITHDRAWAL_DATA = DATA.parent / "ct1/event-withdrawal"


@pytest.mark.issue(190)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#190 not implemented yet"
)
def test_41_305_migration_adds_nullable_withdrawn_at(migration_conn):
    columns = {
        name: (kind, nullable)
        for name, kind, nullable in migration_conn.execute(
            "SELECT column_name,data_type,is_nullable FROM information_schema.columns WHERE table_schema='public' AND table_name='micro_event'"
        )
    }
    assert "withdrawn_at" in columns
    assert columns["withdrawn_at"] == ("timestamp with time zone", "YES")


@pytest.mark.issue(190)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#190 not implemented yet"
)
@pytest.mark.parametrize("replacement", ["reduced", "empty"])
def test_41_306_reload_withdraws_only_missing_file_events(conn, tmp_path, replacement):
    folder = tmp_path / "micro_event"
    folder.mkdir()
    primary = folder / "wrong_direction.rule.jsonl"
    primary.write_bytes((WITHDRAWAL_DATA / "initial.jsonl").read_bytes())
    (folder / "wrong_direction.statistical.jsonl").write_bytes(
        (WITHDRAWAL_DATA / "other.jsonl").read_bytes()
    )
    initial = [json.loads(line) for line in primary.read_text().splitlines()]
    other = json.loads((WITHDRAWAL_DATA / "other.jsonl").read_text())
    step(conn, tmp_path, log=lambda _: None)
    assert len(ids(conn)) == 3
    clip = json.loads((WITHDRAWAL_DATA / "clip.json").read_text())
    conn.execute(
        "UPDATE micro_event SET clip_status=%s,clip_path=%s,clip_start_time=%s",
        (clip["status"], clip["path"], clip["start_time"]),
    )
    evidence = tmp_path / clip["path"]
    evidence.parent.mkdir()
    evidence.write_bytes((DATA / "event.json").read_bytes())
    before = {
        row[0]["event_id"]: row[0]
        for row in conn.execute("SELECT row_to_json(e) FROM micro_event e")
    }
    primary.write_bytes((WITHDRAWAL_DATA / f"{replacement}.jsonl").read_bytes())
    bump_mtime(primary)
    step(conn, tmp_path, log=lambda _: None)
    after = {
        row[0]["event_id"]: row[0]
        for row in conn.execute("SELECT row_to_json(e) FROM micro_event e")
    }
    assert after.keys() == before.keys(), "withdrawal must retain rows"
    assert after[other["event_id"]] == before[other["event_id"]]
    retained = {
        json.loads(line)["event_id"]
        for line in (WITHDRAWAL_DATA / f"{replacement}.jsonl").read_text().splitlines()
    }
    for e in initial:
        row = after[e["event_id"]]
        assert row["clip_status"] == clip["status"] and row["clip_path"] == clip["path"]
        assert row["clip_start_time"] == before[e["event_id"]]["clip_start_time"]
        if e["event_id"] in retained:
            assert row == before[e["event_id"]]
        else:
            assert row.get("withdrawn_at") is not None
    assert evidence.read_bytes() == (DATA / "event.json").read_bytes()


CLIP_DATA = DATA.parent / "ct1/clip-preservation"
CLIP_SCENARIOS = json.loads((CLIP_DATA / "cases.json").read_text())
CLIP_STATES = [
    pytest.param(
        c,
        marks=pytest.mark.xfail(
            strict=True, raises=AssertionError, reason="#191 not implemented yet"
        )
        if c["status"] != "pending"
        else (),
        id=c["status"],
    )
    for c in CLIP_SCENARIOS["clips"]
]


def clip_replacement(conn, derived, case, clip):
    paths = set()
    for supplied in case["before"]:
        name = f"{supplied['event_type']}.{supplied['detector']}.jsonl"
        if name not in paths:
            write(derived, name=name, mode="w")
        write(derived, supplied, name=name)
        paths.add(name)
    step(conn, derived, log=lambda _: None)
    assert len(ids(conn)) == len(case["before"])
    conn.execute(
        "UPDATE micro_event SET clip_status=%s,clip_path=%s,clip_start_time=%s",
        (clip["status"], clip["path"], clip["start_time"]),
    )
    for name in paths:
        write(derived, name=name, mode="w")
    new_paths = set()
    for supplied in case["after"]:
        name = f"{supplied['event_type']}.{supplied['detector']}.jsonl"
        if name not in new_paths:
            write(derived, name=name, mode="w")
        write(derived, supplied, name=name)
        new_paths.add(name)
    for name in paths | new_paths:
        bump_mtime(derived / "micro_event" / name)


@pytest.mark.issue(191)
@pytest.mark.parametrize("case", CLIP_SCENARIOS["positive"], ids=lambda c: c["name"])
@pytest.mark.parametrize("clip", CLIP_STATES)
def test_41_311_replacement_inherits_matching_clip(conn, tmp_path, case, clip):
    clip_replacement(conn, tmp_path, case, clip)
    evidence = None
    if clip["path"]:
        evidence = tmp_path / clip["path"]
        evidence.parent.mkdir()
        evidence.write_bytes((DATA.parent / "api/clip.txt").read_bytes())
    step(conn, tmp_path, log=lambda _: None)
    new = case["after"][0]
    actual = conn.execute(
        "SELECT clip_status,clip_path,clip_start_time FROM micro_event WHERE event_id=%s",
        (new["event_id"],),
    ).fetchone()
    assert actual is not None
    expected_time = (
        datetime.fromisoformat(clip["start_time"]) if clip["start_time"] else None
    )
    assert actual == (clip["status"], clip["path"], expected_time)
    if evidence:
        assert evidence.read_bytes() == (DATA.parent / "api/clip.txt").read_bytes()
        assert not evidence.with_name(f"{new['event_id']}.mp4").exists()


@pytest.mark.issue(191)
@pytest.mark.parametrize("case", CLIP_SCENARIOS["mismatch"], ids=lambda c: c["name"])
def test_41_312_different_detection_does_not_inherit_clip(conn, tmp_path, case):
    clip = next(c for c in CLIP_SCENARIOS["clips"] if c["status"] == "ready")
    clip_replacement(conn, tmp_path, case, clip)
    step(conn, tmp_path, log=lambda _: None)
    new = case["after"][0]
    actual = conn.execute(
        "SELECT clip_status,clip_path,clip_start_time FROM micro_event WHERE event_id=%s",
        (new["event_id"],),
    ).fetchone()
    assert actual == ("pending", None, None)
    assert (
        conn.execute(
            "SELECT clip_path FROM micro_event WHERE event_id=%s",
            (case["before"][0]["event_id"],),
        ).fetchone()[0]
        == clip["path"]
    )


@pytest.mark.issue(191)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#191 not implemented yet"
)
def test_41_313_ambiguous_clip_match_stays_pending(conn, tmp_path):
    case = CLIP_SCENARIOS["ambiguous"]
    clip = next(c for c in CLIP_SCENARIOS["clips"] if c["status"] == "ready")
    clip_replacement(conn, tmp_path, case, clip)
    messages = []
    step(conn, tmp_path, log=messages.append)
    actual = conn.execute(
        "SELECT clip_status,clip_path FROM micro_event WHERE event_id=%s",
        (case["after"][0]["event_id"],),
    ).fetchone()
    assert actual == ("pending", None)
    assert any("ambig" in str(m).lower() for m in messages), (
        "ambiguous matching must be reported"
    )


def columns(conn):
    """micro_event's columns: name -> (data type, nullable, default)."""
    return {
        name: (kind, nullable, default)
        for name, kind, nullable, default in conn.execute(
            "SELECT column_name, data_type, is_nullable, column_default"
            " FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'micro_event'"
        )
    }


def down_revision(revision):
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[4]
    script = ScriptDirectory.from_config(Config(str(root / "alembic.ini")))
    return script.get_revision(revision).down_revision


@pytest.mark.issue(264)
def test_42_98_migration_adds_nullable_reviewed_at(migration_conn):
    assert down_revision("0006") == "0005"
    # nullable without a default, so every existing row gets null
    assert columns(migration_conn)["reviewed_at"] == (
        "timestamp with time zone",
        "YES",
        None,
    )


@pytest.mark.issue(328)
def test_42_104_migration_adds_nullable_image_path(migration_conn):
    assert down_revision("0007") == "0006"
    assert columns(migration_conn)["image_path"] == ("text", "YES", None)


class Recording:
    """The test connection, keeping the SQL of every statement sent through it,
    whether through conn.execute or a cursor."""

    def __init__(self, conn):
        self.conn = conn
        self.sql = []

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def keep(self, query):
        text = query.as_string(self.conn) if hasattr(query, "as_string") else query
        self.sql.append(text.decode() if isinstance(text, bytes) else str(text))

    def execute(self, query, *args, **kwargs):
        self.keep(query)
        return self.conn.execute(query, *args, **kwargs)

    def cursor(self, *args, **kwargs):
        return RecordingCursor(self.conn.cursor(*args, **kwargs), self)


class RecordingCursor:
    def __init__(self, cursor, recording):
        self.cursor = cursor
        self.recording = recording

    def __getattr__(self, name):
        return getattr(self.cursor, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self.cursor.__exit__(*exc)

    def __iter__(self):
        return iter(self.cursor)

    def execute(self, query, *args, **kwargs):
        self.recording.keep(query)
        return self.cursor.execute(query, *args, **kwargs)

    def executemany(self, query, *args, **kwargs):
        self.recording.keep(query)
        return self.cursor.executemany(query, *args, **kwargs)


def progress_reads(sql):
    """The statements that read load_progress, not the ones that save it."""
    return [
        s
        for s in sql
        if "load_progress" in s
        and not s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]


def many(derived, count, snapshots=10):
    """count event files with one event each: snapshots named a.rule.jsonl,
    b.rule.jsonl, ... and hourly files from 2026-09-01T00 on."""
    paths = []
    for n in range(count):
        supplied = event(
            1,
            event_id=f"evt390-{n}",
            object_track_id=f"00000000-0000-4000-8000-{n:012d}",
            event_time=f"2026-09-01T00:00:{n % 60:02d}.000000Z",
        )
        if n < snapshots:
            name = f"{chr(ord('a') + n)}.rule.jsonl"
        else:
            hour = datetime(2026, 9, 1, tzinfo=timezone.utc) + timedelta(hours=n)
            name = f"{hour:%Y-%m-%dT%H}.jsonl"
        paths.append(write(derived, supplied, name=name, mode="w"))
    return paths


def count_reads(monkeypatch, derived):
    """Record every event file opened from now on."""
    folder = (derived / "micro_event").resolve()
    opened = []
    real_open, real_path_open = open, Path.open

    def seen(file):
        if isinstance(file, (str, bytes, os.PathLike)):
            if Path(os.fsdecode(file)).resolve().parent == folder:
                opened.append(Path(os.fsdecode(file)).name)

    def counting_open(file, *args, **kwargs):
        seen(file)
        return real_open(file, *args, **kwargs)

    def counting_path_open(self, *args, **kwargs):
        seen(self)
        return real_path_open(self, *args, **kwargs)

    monkeypatch.setattr("builtins.open", counting_open)
    monkeypatch.setattr(Path, "open", counting_path_open)
    return opened


def saved(conn, path):
    return conn.execute(
        "SELECT byte_offset, mtime_ns FROM load_progress WHERE path = %s",
        (str(path.resolve()),),
    ).fetchone()


@pytest.mark.issue(390)
def test_45_17_pass_over_unchanged_files_reads_progress_once(
    conn, tmp_path, monkeypatch
):
    many(tmp_path, 300)
    assert step(conn, tmp_path, log=lambda _: None) == 300
    recording = Recording(conn)
    opened = count_reads(monkeypatch, tmp_path)

    assert step(recording, tmp_path, log=lambda _: None) == 0
    assert opened == []
    assert len(recording.sql) == 1, f"{len(recording.sql)} statements in one pass"
    assert progress_reads(recording.sql) == recording.sql


@pytest.mark.issue(390)
def test_45_18_changed_files_load_as_before_with_one_progress_read(conn, tmp_path):
    paths = many(tmp_path, 300)
    step(conn, tmp_path, log=lambda _: None)
    appended, rewritten, rejected = paths[-1], paths[0], paths[1]
    rejected_progress = saved(conn, rejected)
    write(tmp_path, event(1, event_id="evt390-appended"), name=appended.name)
    added = write(
        tmp_path, event(2, event_id="evt390-added"), name="2026-12-01T00.jsonl"
    )
    write(
        tmp_path, event(3, event_id="evt390-rewritten"), name=rewritten.name, mode="w"
    )
    rejected.write_bytes((CONTRACT_DATA / "invalid" / "malformed.jsonl").read_bytes())
    for path in (appended, rewritten, rejected):
        bump_mtime(path)
    recording = Recording(conn)
    logged = []

    assert step(recording, tmp_path, log=logged.append) == 3
    assert f"{appended.name}  1 events read, 1 new" in logged  # read on from offset
    assert {"evt390-appended", "evt390-added", "evt390-rewritten"} <= set(ids(conn))
    for path in (appended, added, rewritten):
        stat = path.stat()
        assert saved(conn, path) == (stat.st_size, stat.st_mtime_ns)
    assert saved(conn, rejected) == rejected_progress
    assert "evt390-1" in ids(conn)
    assert any(m.startswith(f"rejected {rejected.name}") for m in logged)
    reads = progress_reads(recording.sql)
    assert len(reads) == 1, f"{len(reads)} load_progress reads in one pass"


@pytest.mark.issue(390)
def test_45_19_progress_is_read_from_the_database_every_pass(conn, tmp_path, test_url):
    import psycopg

    for hour in ("00", "01", "02"):
        name = f"2026-09-24T{hour}.jsonl"
        write(
            tmp_path,
            event(1, event_id=f"evt{hour}a"),
            event(2, event_id=f"evt{hour}b"),
            name=name,
        )
    step(conn, tmp_path, log=lambda _: None)
    reset = tmp_path / "micro_event" / "2026-09-24T01.jsonl"
    conn.execute("DELETE FROM micro_event WHERE source_file = %s", (reset.name,))
    conn.execute("DELETE FROM load_progress WHERE path = %s", (str(reset.resolve()),))

    assert step(conn, tmp_path, log=lambda _: None) == 2
    assert len(ids(conn)) == 6
    with psycopg.connect(test_url, autocommit=True) as restarted:
        assert step(restarted, tmp_path, log=lambda _: None) == 0


@pytest.mark.issue(390)
def test_45_20_files_load_in_name_order(conn, tmp_path):
    names = [
        "2026-09-24T09.jsonl",
        "2026-09-24T10.jsonl",
        "2026-09-25T00.jsonl",
        "stopped.rule.jsonl",
        "wrong_direction.statistical.jsonl",
    ]
    for n, name in reversed(list(enumerate(names, 1))):
        write(tmp_path, event(n), name=name, mode="w")

    step(conn, tmp_path, log=lambda _: None)
    order = conn.execute("SELECT source_file FROM micro_event ORDER BY seq")
    assert [r[0] for r in order] == names


@pytest.mark.issue(593)
def test_46_303_two_track_and_man_down_events_are_loaded_and_served(
    conn, tmp_path, test_url
):
    # FR-143 end to end: may pass without code changes (#593), so no xfail
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    written = json.loads((DATA / "fr143-events.json").read_text())["files"]
    for name, line in written.items():
        write(tmp_path, line, name=name)

    assert step(conn, tmp_path, log=lambda _: None) == 3

    fields = ("event_type", "detector", "related_track_id", "attributes")
    expected = {e["event_id"]: {k: e[k] for k in fields} for e in written.values()}
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        for route in ("/events", "/events/feed"):
            response = client.get(route)
            assert response.status_code == 200, response.text
            served = {
                e["event_id"]: {k: e[k] for k in fields}
                for e in response.json()["events"]
            }
            assert served == expected, route


@pytest.mark.issue(833)
def test_47_ct1_32_detector_files_from_the_frame_runtime_are_stored_once(
    conn, tmp_path, monkeypatch
):
    from tests.python.level2.ct1.test_ct1_detector_event_files import (
        detectors,
        published,
    )

    run = detectors(
        tmp_path,
        monkeypatch,
        [
            "ct1_test_rule_events",
            "ct1_test_statistical_events",
            "ct1_test_gathering_frames",
            "ct1_test_repeat",
        ],
    )
    run.write(1, "mixed")
    run.write(2, "more")
    run.step()
    step(conn, run.out, log=lambda _: None)
    run.write(1, "more", file=1)
    run.step()
    run.start()  # a restart
    run.step()
    step(conn, run.out, log=lambda _: None)
    conn.execute("TRUNCATE load_progress")  # every file is read again

    assert step(conn, run.out, log=lambda _: None) == 0
    files = published(run)
    for name in (
        "rule_probe.rule.jsonl",
        "statistical_probe.statistical.jsonl",
        "gathering_frames.statistical.jsonl",
        "repeat_probe.rule.jsonl",
    ):
        assert files.get(name), f"{name} was not published"
    expected = sorted(
        (event["event_id"], event["event_type"], event["detector"], name)
        for name, lines in files.items()
        for event in lines
    )
    rows = conn.execute(
        "SELECT event_id, event_type, detector, source_file FROM micro_event"
    ).fetchall()
    assert sorted(rows) == expected


@pytest.mark.issue(833)
def test_47_ct1_33_vehicle_exit_and_entry_are_both_stored_once(
    conn, tmp_path, monkeypatch
):
    from tests.python.level2.ct1.test_ct1_detector_event_files import (
        detectors,
        published,
    )
    from tests.python.level2.ct1.test_ct1_detector_event_files import (
        write as write_frames,
    )

    run = detectors(tmp_path, monkeypatch, ["ct1_test_vehicle_exit_entry"], (1,))
    write_frames(run, 1, "vehicle")
    run.step()

    assert step(conn, run.out, log=lambda _: None) == 2
    run.start()  # a restart: the adapter gives both events again
    write_frames(run, 1, "vehicle", file=1)
    run.step()
    assert step(conn, run.out, log=lambda _: None) == 0

    files = published(run)
    events = files["vehicle_exit.rule.jsonl"] + files["vehicle_entry.rule.jsonl"]
    rows = conn.execute(
        "SELECT event_id, camera_id, object_track_id::text, event_type,"
        " attributes, source_file FROM micro_event ORDER BY event_time"
    ).fetchall()
    assert rows == [
        (
            event["event_id"],
            event["camera_id"],
            event["object_track_id"],
            event["event_type"],
            event["attributes"],
            f"{event['event_type']}.rule.jsonl",
        )
        for event in events
    ]


@pytest.mark.issue(833)
def test_47_ct1_34_both_gathering_files_are_loaded(conn, tmp_path):
    # works before #833: the loader accepts any <name>.statistical.jsonl
    cases = Path(__file__).resolve().parents[4] / "tests/data/samples_data/ct1"
    files = json.loads((cases / "detector_event_files.json").read_text())["gathering"]
    for name, line in files.items():
        write(tmp_path, line, name=name)

    assert step(conn, tmp_path, log=lambda _: None) == 2
    assert step(conn, tmp_path, log=lambda _: None) == 0
    rows = conn.execute(
        "SELECT event_id, event_type, detector, source_file FROM micro_event"
    ).fetchall()
    assert sorted(rows) == sorted(
        (event["event_id"], "gathering", "statistical", name)
        for name, event in files.items()
    )


@pytest.mark.issue(1167)
def test_48_ct5_17_migration_makes_object_track_id_nullable(migration_conn):
    # a forward migration after 0008 (FR-212, ADR 0022 decision 5)
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = Path(__file__).resolve().parents[4]
    script = ScriptDirectory.from_config(Config(str(root / "alembic.ini")))
    assert script.get_current_head() != "0008"
    # the type and its index stay; only NOT NULL goes
    assert columns(migration_conn)["object_track_id"] == ("uuid", "YES", None)
    assert migration_conn.execute(
        "SELECT 1 FROM pg_indexes WHERE indexname = 'micro_event_track'"
    ).fetchone()


@pytest.mark.issue(1180)
def test_upgrade_preserves_prototype_testing_sessions(migration_conn, test_url):
    from urllib.parse import urlsplit

    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[4]
    config = Config(str(root / "alembic.ini"))
    target = urlsplit(test_url)._replace(path=f"/{migration_conn.info.dbname}").geturl()
    config.set_main_option("sqlalchemy.url", target.replace("%", "%%"))

    # Reproduce the prototype's 0009: test_session exists, track IDs are required.
    migration_conn.execute(
        "ALTER TABLE micro_event ALTER COLUMN object_track_id SET NOT NULL"
    )
    command.stamp(config, "0009")
    session = migration_conn.execute(
        "INSERT INTO test_session (start_seq) VALUES (0) RETURNING *"
    ).fetchone()
    command.upgrade(config, "0010")

    assert migration_conn.execute("SELECT * FROM test_session").fetchall() == [session]
    assert columns(migration_conn)["object_track_id"] == ("uuid", "YES", None)


@pytest.mark.issue(1244)
def test_large_snapshot_load_uses_bounded_batches(conn, tmp_path):
    import runpy
    import tracemalloc

    fixture = runpy.run_path(
        str(DATA.parents[1] / "simulations_data/ct3/memory/generate.py")
    )
    spec = fixture["SPEC"]
    count = max(spec["history_sizes"])
    path = tmp_path / "micro_event/wrong_direction.statistical.jsonl"
    fixture["write_events"](path, count)
    tracemalloc.start()
    try:
        inserted = step(conn, tmp_path, log=lambda _: None)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert inserted == count
    assert len(ids(conn)) == count
    assert peak < spec["loader_peak_bytes"]


@pytest.mark.issue(1244)
def test_invalid_tail_after_many_rows_changes_no_rows_or_progress(conn, tmp_path):
    import runpy

    fixture = runpy.run_path(
        str(DATA.parents[1] / "simulations_data/ct3/memory/generate.py")
    )
    path = tmp_path / "micro_event/wrong_direction.statistical.jsonl"
    fixture["write_events"](path, min(fixture["SPEC"]["history_sizes"]))
    with path.open("a") as output:
        output.write(fixture["SPEC"]["invalid_tail"])

    assert step(conn, tmp_path, log=lambda _: None) == 0
    assert ids(conn) == []
    assert conn.execute("SELECT count(*) FROM load_progress").fetchone()[0] == 0


@pytest.mark.issue(1244)
def test_snapshot_replacement_between_passes_keeps_one_version(
    conn, tmp_path, monkeypatch
):
    from company1.store import load

    name = "wrong_direction.statistical.jsonl"
    path = write(tmp_path, event(1), name=name, mode="w")
    original_size = path.stat().st_size
    original_row = load.row
    replaced = False

    def replace_after_open(value, source_file=None):
        nonlocal replaced
        if not replaced:
            replacement = write(
                tmp_path, event(1), event(2), name="replacement.jsonl", mode="w"
            )
            os.replace(replacement, path)
            replaced = True
        return original_row(value, source_file)

    monkeypatch.setattr(load, "row", replace_after_open)
    assert step(conn, tmp_path, log=lambda _: None) == 1
    assert ids(conn) == ["evt1"]
    assert (
        conn.execute("SELECT byte_offset FROM load_progress").fetchone()[0]
        == original_size
    )
    assert step(conn, tmp_path, log=lambda _: None) == 1
    assert ids(conn) == ["evt1", "evt2"]
