"""Testing lifecycle, source and export against the real event store."""

import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from urllib.parse import urlsplit

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402
from psycopg.errors import UniqueViolation  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.store.load import step  # noqa: E402

DATA = Path(__file__).resolve().parents[4] / "tests/data"
BASE = json.loads((DATA / "mocks_data/api/event.json").read_text())
GATHERING = json.loads(
    (DATA / "expected_results/ct4/gathering_events.json").read_text()
)
CASES = json.loads((DATA / "simulations_data/testing-sessions.json").read_text())
RUNS = "/test-sessions"


def ok(response):
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def operator(conn, test_url, tmp_path, monkeypatch):
    monkeypatch.setenv("TESTING_PAGE_ENABLED", "1")
    # Also runs against main before the prototype table exists.
    if conn.execute("SELECT to_regclass('test_session')").fetchone()[0]:
        conn.execute("TRUNCATE test_session")
    with TestClient(
        create_app(dsn=test_url, clips_dir=tmp_path),
        base_url=CASES["operator_address"],
    ) as client:
        yield client


@pytest.fixture
def publish(conn, tmp_path):
    derived = tmp_path / "derived"
    folder = derived / "micro_event"
    folder.mkdir(parents=True)

    def load(name, *, copies=None, **changes):
        specimen = CASES["detections"][name]
        event = BASE | GATHERING.get(name, {}) | specimen["event"] | changes
        rows = (
            [event]
            if copies is None
            else [
                event | {"event_id": f"{event['event_id']}-{i}"} for i in range(copies)
            ]
        )
        with (folder / specimen["source_file"]).open("a", encoding="utf-8") as out:
            for row in rows:
                out.write(json.dumps(row) + "\n")
        assert step(conn, derived, log=lambda _: None) == len(rows)
        return rows

    return load


def start(client):
    return ok(client.post(RUNS))


def end(client, run):
    return ok(client.post(f"{RUNS}/{run['id']}/end"))


def detail(client, run):
    return ok(client.get(f"{RUNS}/{run['id']}"))


def export(client, run):
    response = client.get(f"{RUNS}/{run['id']}/export.csv")
    assert response.status_code == 200, response.text
    return response


def rows(response):
    reader = csv.DictReader(io.StringIO(response.content.decode("utf-8")))
    assert ",".join(reader.fieldnames) == CASES["header"]
    return list(reader)


@pytest.mark.issue(1180)
def test_testing_is_disabled_by_default(test_url, monkeypatch):
    monkeypatch.delenv("TESTING_PAGE_ENABLED", raising=False)
    with TestClient(create_app(dsn=test_url)) as client:
        assert ok(client.get("/features/testing")) == {"enabled": False}
        assert client.get(RUNS).status_code == 404
        assert client.post(RUNS).status_code == 404
        assert client.delete(f"{RUNS}/1").status_code == 404


@pytest.mark.issue(1180)
def test_concurrent_starts_share_one_run_and_end_is_repeatable(operator, publish, conn):
    barrier = Barrier(2)

    def simultaneous_start():
        barrier.wait(timeout=5)
        return start(operator)

    with ThreadPoolExecutor(max_workers=2) as executor:
        one = executor.submit(simultaneous_start)
        two = executor.submit(simultaneous_start)
        first = one.result(timeout=10)
        assert two.result(timeout=10) == first
    assert ok(operator.get(RUNS)) == {"active": first, "completed": []}
    assert first["ended_at"] is None and first["end_seq"] is None
    with pytest.raises(UniqueViolation):
        conn.execute(
            "INSERT INTO test_session (start_seq) VALUES (%s)", (first["start_seq"],)
        )

    finished = end(operator, first)
    publish("later")
    next_run = start(operator)
    assert next_run["id"] != first["id"]
    assert end(operator, first) == finished
    assert ok(operator.get(RUNS))["active"] == next_run


@pytest.mark.issue(1180)
@pytest.mark.parametrize("action", ["start", "end"])
def test_boundary_uses_feed_cursor_while_loader_is_in_flight(
    operator, publish, conn, action
):
    committed = ok(operator.get("/events/feed/cursor"))["cursor"]
    active = start(operator) if action == "end" else None

    with conn.transaction():
        publish("frame")
        assert ok(operator.get("/events/feed/cursor"))["cursor"] == committed
        if action == "start":
            active = start(operator)
            assert active["start_seq"] == committed
        else:
            finished = end(operator, active)
            assert finished["end_seq"] == committed

    if action == "start":
        finished = end(operator, active)
        assert finished["end_seq"] == ok(operator.get("/events/feed/cursor"))["cursor"]
        expected = [CASES["detections"]["frame"]["event"]["event_id"]]
    else:
        expected = []
    assert [e["event_id"] for e in detail(operator, finished)["events"]] == expected


@pytest.mark.issue(1107)
def test_48_ct1_76_export_is_utf8_and_named_for_the_test(operator, publish):
    run = start(operator)
    event = publish("later")[0]
    response = export(operator, end(operator, run))

    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        response.headers["content-disposition"]
        == f'attachment; filename="test-{run["id"]}.csv"'
    )
    (record,) = rows(response)
    assert record["event_id"] == event["event_id"]
    assert record["detection_topic"] == "track"  # a legacy watcher hourly file
    assert record["detection_method"] == "rule-based"


@pytest.mark.issue(1107)
@pytest.mark.issue(1180)
def test_48_ct1_77_exports_adjacent_runs_in_sequence_across_cameras(operator, publish):
    publish("before")
    first = start(operator)
    frame = publish("frame")[0]
    track = publish("track", event_time="2026-09-23T08:00:00.123456Z")[0]
    first = end(operator, first)
    publish("between", event_time=first["started_at"])
    second = start(operator)
    later = publish("later")[0]
    second = end(operator, second)

    listed = ok(operator.get(RUNS))["completed"]
    assert [session["id"] for session in listed] == [second["id"], first["id"]]
    assert [session["detection_count"] for session in listed] == [1, 2]
    found = rows(export(operator, first))
    assert [r["event_id"] for r in found] == [frame["event_id"], track["event_id"]]
    assert [r["camera_id"] for r in found] == ["1", "2"]
    assert [r["event_time"] for r in found] == [
        frame["event_time"],
        track["event_time"],
    ]
    assert all(r["event_type"] == "gathering" for r in found)
    assert [r["event_id"] for r in rows(export(operator, second))] == [
        later["event_id"]
    ]


@pytest.mark.issue(1107)
@pytest.mark.issue(1182)
def test_48_ct1_78_gathering_sources_and_methods_agree_with_the_list(
    operator, publish, conn
):
    run = start(operator)
    publish("frame")
    publish("track")
    publish("unknown")
    legacy = publish("later")[0]
    conn.execute(
        "UPDATE micro_event SET source_file = NULL WHERE event_id = %s",
        (legacy["event_id"],),
    )
    run = end(operator, run)
    shown = detail(operator, run)["events"]
    exported = rows(export(operator, run))

    assert [(e["detection_topic"], e["detection_method"]) for e in shown] == [
        ("frame", "statistical"),
        ("track", "statistical"),
        (None, None),
        (None, "rule-based"),
    ]
    for event, row in zip(shown, exported, strict=True):
        assert row["event_id"] == event["event_id"]
        assert row["detection_topic"] == (event["detection_topic"] or "")
        assert row["detection_method"] == (event["detection_method"] or "")


@pytest.mark.issue(1107)
@pytest.mark.issue(1180)
def test_48_ct1_79_events_deletion_updates_count_list_and_export(operator, publish):
    run = start(operator)
    removed = publish("frame")[0]["event_id"]
    kept = publish("track")[0]["event_id"]
    run = end(operator, run)
    assert detail(operator, run)["session"]["detection_count"] == 2

    assert operator.delete(f"/events/{removed}").status_code == 204

    assert ok(operator.get(RUNS))["completed"][0]["detection_count"] == 1
    reopened = detail(operator, run)
    assert reopened["session"]["detection_count"] == 1
    assert [row["event_id"] for row in reopened["events"]] == [kept]
    assert [row["event_id"] for row in rows(export(operator, run))] == [kept]


@pytest.mark.issue(1107)
def test_48_ct1_80_ready_and_partial_clips_link_the_players_recording(
    operator, publish, conn, tmp_path
):
    run = start(operator)
    expected = {}
    for name, specimen in CASES["detections"].items():
        event_id = publish(name)[0]["event_id"]
        status, path = specimen.get("clip", ("pending", None))
        conn.execute(
            "UPDATE micro_event SET clip_status = %s, clip_path = %s WHERE event_id = %s",
            (status, path, event_id),
        )
        expected[event_id] = path if status in ("ready", "partial") and path else ""
        if expected[event_id]:
            (tmp_path / Path(path).name).write_text(event_id, encoding="utf-8")

    found = {row["event_id"]: row for row in rows(export(operator, end(operator, run)))}
    assert found.keys() == expected.keys()
    for event_id, path in expected.items():
        url = found[event_id]["clip_url"]
        if path:
            assert ok(operator.get(f"/events/{event_id}"))["clip"]["path"] == path
            assert url == f"{CASES['operator_address']}/{path}"
            assert operator.get(urlsplit(url).path).text == event_id
        else:
            assert url == ""
        stored_incident = conn.execute(
            "SELECT to_jsonb(e)->>'incident_id' FROM micro_event AS e WHERE event_id = %s",
            (event_id,),
        ).fetchone()[0]
        assert found[event_id]["incident_id"] == (stored_incident or "")


@pytest.mark.issue(1107)
@pytest.mark.issue(1180)
def test_48_ct1_81_empty_run_keeps_its_boundaries_and_exports_only_header(
    operator, conn
):
    before = conn.execute("SELECT clock_timestamp()").fetchone()[0]
    run = start(operator)
    finished = end(operator, run)
    after = conn.execute("SELECT clock_timestamp()").fetchone()[0]
    assert run["start_seq"] == finished["end_seq"] == 0
    start_time = datetime.fromisoformat(run["started_at"])
    end_time = datetime.fromisoformat(finished["ended_at"])
    assert end_time.utcoffset() == timedelta(0)
    assert before <= start_time <= end_time <= after
    assert detail(operator, finished)["events"] == []
    assert ok(operator.get(RUNS))["completed"][0]["detection_count"] == 0
    assert export(operator, finished).text.splitlines() == [CASES["header"]]


@pytest.mark.issue(1107)
def test_48_ct1_82_exports_the_whole_run_beyond_1000_detections(operator, publish):
    run = start(operator)
    expected = publish("frame", copies=CASES["many"])
    run = end(operator, run)

    ids = [event["event_id"] for event in expected]
    assert [event["event_id"] for event in detail(operator, run)["events"]] == ids
    assert [row["event_id"] for row in rows(export(operator, run))] == ids


@pytest.mark.issue(1180)
@pytest.mark.issue(1096)
def test_delete_completed_run_preserves_events_clips_and_other_runs(
    operator, publish, conn, tmp_path
):
    first = start(operator)
    original = publish("frame")[0]["event_id"]
    _, clip_path = CASES["detections"]["frame"]["clip"]
    (tmp_path / Path(clip_path).name).write_text(original, encoding="utf-8")
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready', clip_path = %s WHERE event_id = %s",
        (clip_path, original),
    )
    first = end(operator, first)
    first_csv = export(operator, first)

    second = start(operator)
    second_event = publish("track")[0]["event_id"]
    second = end(operator, second)
    third = start(operator)
    assert second["id"] == first["id"] + 1
    assert third["id"] == second["id"] + 1

    first_path = f"{RUNS}/{first['id']}"
    deleted = operator.delete(first_path)
    assert deleted.status_code == 204, deleted.text
    assert deleted.content == b""
    assert conn.execute("SELECT id FROM test_session ORDER BY id").fetchall() == [
        (second["id"],),
        (third["id"],),
    ]
    assert operator.get(first_path).status_code == 404
    assert operator.get(f"{first_path}/export.csv").status_code == 404
    assert operator.delete(first_path).status_code == 404
    assert [row["event_id"] for row in rows(first_csv)] == [original]

    assert operator.delete(f"{RUNS}/{third['id']}").status_code == 409
    assert ok(operator.get(RUNS)) == {
        "active": third,
        "completed": [{**second, "detection_count": 1}],
    }
    assert [event["event_id"] for event in detail(operator, second)["events"]] == [
        second_event
    ]
    assert [row["event_id"] for row in rows(export(operator, second))] == [second_event]

    assert ok(operator.get(f"/events/{original}"))["clip"]["path"] == clip_path
    assert operator.get(f"/{clip_path}").text == original
