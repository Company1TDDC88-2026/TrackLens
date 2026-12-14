"""Query API tests, against the test event store (see conftest.py).

The video buffer holds one folder per camera, <VIDEO_BUFFER_DIR>/<camera_id>/
(#320), and the tests that read it no longer carry an xfail marker.

The event image (#328) and the detector filter (#327) are tested before
development and marked xfail until they exist.

42-113 and 42-114 (#326) check that every sprint-2 detector event is served
as written; they pass without a code change, so they carry no xfail marker.

42-123 to 42-125 (#324) check GET /health/cameras, and 46-351 (#600) its
frames entry, read from <STATUS_DIR>/<camera_id>.frames.json; camera 7 lists
the frame topic and camera 9 does not.
#324 does not say whether the per-camera entries come as a list or as a list
under one key, nor what metadata.since is for no_status and stale, so the
tests accept either shape and check since only where a status file gives it.
"""

import json
import shutil
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.store.load import INSERT, row, step  # noqa: E402

HEAD = "00000000-0000-0000-0000-00000000000a"
HUMAN = "00000000-0000-0000-0000-00000000000b"
DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/api"
CONFIG = DATA.parents[1] / "samples_data/ct1/config"
CAMERAS = f"{CONFIG / 'camera.json'},{CONFIG / 'camera_2.json'}"  # ids 7 and 9


@pytest.fixture
def client(test_url, tmp_path):
    (tmp_path / "evt1.mp4").write_bytes((DATA / "clip.txt").read_bytes())
    app = create_app(dsn=test_url, clips_dir=tmp_path, cors_origins=["http://ui"])
    with TestClient(app) as client:
        yield client


def store(conn, *events):
    with conn.cursor() as cur:
        cur.executemany(INSERT, [row(e) for e in events])


def event(event_id, track, kind, seconds, **changes):
    data = json.loads((DATA / "event.json").read_text())
    data.update(
        event_id=event_id,
        object_track_id=track,
        class_type=kind,
        event_time=f"2026-09-24T17:32:{seconds:02d}.234426Z",
    )
    data.update(changes)
    return data


def ids(response):
    assert response.status_code == 200, response.text
    return [e["event_id"] for e in response.json()["events"]]


@pytest.mark.issue(110)
def test_41_43_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.issue(110)
@pytest.mark.issue(320)
def test_41_44_video_health_needs_fresh_video(test_url, tmp_path, monkeypatch):
    monkeypatch.setenv("CAMERA_CONFIG", str(CONFIG / "camera.json"))
    app = create_app(dsn=test_url, clips_dir=tmp_path, video_dir=tmp_path)
    with TestClient(app) as client:
        assert client.get("/health/video").status_code == 503  # nothing yet

        camera = tmp_path / "7"
        camera.mkdir()
        (camera / "run-000001.ts").write_bytes((DATA / "segment.txt").read_bytes())
        index = camera / "run.csv"
        now = time.time()
        index.write_text(f"run-000001.ts,{now - 1},{now}\n")
        assert client.get("/health/video").json()["status"] == "ok"

        index.write_text(f"run-000001.ts,{now - 61},{now - 60}\n")
        assert client.get("/health/video").status_code == 503  # stopped


@pytest.mark.issue(110)
def test_41_45_event_has_the_data_model_shape(conn, client):
    store(conn, event("evt1", HUMAN, "Human", 26))

    body = client.get("/events/evt1").json()
    # the store's load time (#920), after event_time in the same format
    loaded_at = body.pop("loaded_at")
    assert len(loaded_at) == len(body["event_time"]) and loaded_at.endswith("Z")
    assert loaded_at > body["event_time"]
    # #1093 adds incident_id, checked in test_incidents.py (48-CT1-58)
    body.pop("incident_id", None)
    assert body == {
        "event_id": "evt1",
        "camera_id": 1,
        "object_track_id": HUMAN,
        "event_type": "wrong_direction",
        "event_time": "2026-09-24T17:32:26.234426Z",
        "reviewed_at": None,
        "class_type": "Human",
        "bounding_box": {"bottom": 0.99, "left": 0.93, "right": 0.99, "top": 0.83},
        "zone_id": "whole_frame",
        "related_track_id": None,
        "attributes": {"heading_degrees": 311.8, "linked_track_ids": []},
        "detector": None,
        "anomaly": None,
        "schema_version": None,
        "clip": {"status": "pending", "path": None, "start_time": None},
        "image_path": None,
        "config_version": "cfg-test",
    }


@pytest.mark.issue(110)
def test_41_46_unknown_event_is_404(client):
    assert client.get("/events/nope").status_code == 404


@pytest.mark.issue(110)
def test_41_47_timeline_is_newest_first_and_filters(conn, client):
    store(
        conn,
        event("a", HEAD, "Head", 10),
        event("b", HUMAN, "Human", 20),
        event("c", HUMAN, "Human", 30, camera_id=2),
    )

    assert ids(client.get("/events")) == ["c", "b", "a"]
    assert ids(client.get("/events?class_type=Human")) == ["c", "b"]
    assert ids(client.get("/events?camera_id=1")) == ["b", "a"]
    assert ids(client.get("/events?event_type=stopped")) == []
    assert ids(client.get("/events?limit=1")) == ["c"]
    window = "start=2026-09-24T17:32:10.234426Z&end=2026-09-24T17:32:30.234426Z"
    assert ids(client.get(f"/events?{window}")) == ["b", "a"]  # end is exclusive
    # a time without an offset is UTC
    assert ids(client.get("/events?start=2026-09-24T17:32:15")) == ["c", "b"]


@pytest.mark.issue(110)
def test_41_48_feed_follows_arrival_not_event_time(conn, client):
    # the Head track reports first; its Human track arrives later with an
    # earlier event_time, and a poll must still pick it up
    store(conn, event("head", HEAD, "Head", 30))
    first = client.get("/events/feed").json()
    assert [e["event_id"] for e in first["events"]] == ["head"]

    store(conn, event("human", HUMAN, "Human", 20))
    second = client.get(f"/events/feed?after={first['cursor']}").json()
    assert [e["event_id"] for e in second["events"]] == ["human"]

    third = client.get(f"/events/feed?after={second['cursor']}").json()
    assert third == {"events": [], "cursor": second["cursor"]}


@pytest.mark.issue(110)
def test_41_49_operator_feed_shows_humans_only_when_filtered(conn, client):
    store(conn, event("head", HEAD, "Head", 30), event("human", HUMAN, "Human", 20))
    feed = client.get("/events/feed?after=0&class_type=Human").json()
    assert [e["event_id"] for e in feed["events"]] == ["human"]
    assert feed["events"][0]["clip"]["status"] == "pending"
    assert ids(client.get("/events?class_type=Human")) == ["human"]


@pytest.mark.issue(110)
def test_41_50_feed_cursor_starts_from_now(conn, client):
    assert client.get("/events/feed/cursor").json() == {"cursor": 0}
    store(conn, event("old", HUMAN, "Human", 20))
    now = client.get("/events/feed/cursor").json()["cursor"]
    assert client.get(f"/events/feed?after={now}").json()["events"] == []

    store(conn, event("new", HEAD, "Head", 30))
    assert ids(client.get(f"/events/feed?after={now}")) == ["new"]


@pytest.mark.issue(110)
def test_41_51_clip_is_listed_and_served(conn, client):
    store(conn, event("evt1", HUMAN, "Human", 26))
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready', clip_path = 'clips/evt1.mp4',"
        " clip_start_time = '2026-09-24T17:32:21.234426Z'"
    )

    clip = client.get("/events/evt1").json()["clip"]
    assert clip == {
        "status": "ready",
        "path": "clips/evt1.mp4",
        "start_time": "2026-09-24T17:32:21.234426Z",
    }
    assert client.get(f"/{clip['path']}").content == b"fake video"
    assert client.get("/clips/missing.mp4").status_code == 404


@pytest.mark.issue(110)
def test_41_52_cors_allows_the_ui(client):
    response = client.get("/health", headers={"Origin": "http://ui"})
    assert response.headers["access-control-allow-origin"] == "http://ui"


@pytest.mark.issue(110)
def test_41_53_cors_default_is_the_ui_dev_server_only(test_url, monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    with TestClient(create_app(dsn=test_url)) as client:
        ui = client.get("/health", headers={"Origin": "http://localhost:5173"})
        other = client.get("/health", headers={"Origin": "http://evil.example"})
    assert ui.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers


CONTRACT_DATA = DATA.parents[0] / "ct1/detector-contract"


@pytest.mark.issue(158)
@pytest.mark.parametrize("detector", ["rule", "statistical"])
@pytest.mark.parametrize("endpoint", ["list", "feed", "detail"])
def test_41_289_detector_payload_round_trip(conn, client, tmp_path, detector, endpoint):
    source = CONTRACT_DATA / f"{detector}.jsonl"
    supplied = json.loads(source.read_text())
    folder = tmp_path / "micro_event"
    folder.mkdir()
    (folder / f"wrong_direction.{detector}.jsonl").write_bytes(source.read_bytes())
    step(conn, tmp_path, log=lambda _: None)
    assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == 1
    url = {
        "list": "/events",
        "feed": "/events/feed?after=0",
        "detail": f"/events/{supplied['event_id']}",
    }[endpoint]
    response = client.get(url)
    assert response.status_code == 200, response.text
    body = response.json()
    if endpoint != "detail":
        assert len(body["events"]) == 1
        body = body["events"][0]
    assert "source_file" not in body
    assert body["class_type"] == supplied["class_type"]
    assert body["clip"] == {"status": "pending", "path": None, "start_time": None}
    fields = ("detector", "anomaly", "schema_version", "attributes")
    assert {k: body.get(k) for k in fields} == {k: supplied[k] for k in fields}
    columns = {
        r[0]
        for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='micro_event'"
        )
    }
    assert "source_file" in columns
    assert conn.execute(
        "SELECT source_file FROM micro_event WHERE event_id=%s", (supplied["event_id"],)
    ).fetchone()[0]


@pytest.mark.issue(158)
def test_41_290_both_detectors_for_one_track(conn, client, tmp_path):
    folder = tmp_path / "micro_event"
    folder.mkdir()
    first = json.loads((CONTRACT_DATA / "rule.jsonl").read_text())
    later = json.loads((CONTRACT_DATA / "statistical.jsonl").read_text())
    assert first["object_track_id"] == later["object_track_id"]
    assert later["event_time"] < first["event_time"]
    (folder / "wrong_direction.rule.jsonl").write_bytes(
        (CONTRACT_DATA / "rule.jsonl").read_bytes()
    )
    step(conn, tmp_path, log=lambda _: None)
    received = client.get("/events/feed").json()
    assert [e["event_id"] for e in received["events"]] == [first["event_id"]]
    (folder / "wrong_direction.statistical.jsonl").write_bytes(
        (CONTRACT_DATA / "statistical.jsonl").read_bytes()
    )
    step(conn, tmp_path, log=lambda _: None)
    second = client.get(f"/events/feed?after={received['cursor']}").json()
    assert [e["event_id"] for e in second["events"]] == [later["event_id"]]
    assert second["events"][0]["anomaly"] == later["anomaly"]
    assert {e.get("detector") for e in client.get("/events").json()["events"]} == {
        "rule",
        "statistical",
    }


@pytest.mark.issue(158)
@pytest.mark.parametrize("status", ["pending", "ready", "partial", "unavailable"])
def test_41_296_api_compatibility_with_detector_fields(conn, client, status):
    supplied = json.loads((CONTRACT_DATA / "statistical.jsonl").read_text())
    other = json.loads((CONTRACT_DATA / "other.jsonl").read_text())
    store(conn, supplied, other)
    clip = next(
        c
        for c in json.loads((CONTRACT_DATA / "clips.json").read_text())
        if c["status"] == status
    )
    conn.execute(
        "UPDATE micro_event SET clip_status=%s, clip_path=%s, clip_start_time=%s WHERE event_id=%s",
        (clip["status"], clip["path"], clip["start_time"], supplied["event_id"]),
    )
    assert ids(client.get("/events?camera_id=1")) == [supplied["event_id"]]
    assert ids(client.get("/events?class_type=Human")) == [other["event_id"]]
    assert ids(client.get("/events?event_type=stopped")) == [other["event_id"]]
    body = client.get(f"/events/{supplied['event_id']}").json()
    assert body["class_type"] is None
    assert body["attributes"] == supplied["attributes"]
    assert body["clip"] == clip


SNAPSHOT_DATA = DATA.parents[0] / "ct1/camera-snapshot"
SNAPSHOT_SCENARIO = json.loads((SNAPSHOT_DATA / "scenario.json").read_text())


@pytest.fixture
def snapshot_environment(test_url, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CAMERA_CONFIG", str(SNAPSHOT_DATA / "camera.json"))
    monkeypatch.setenv("SNAPSHOT_DIR", str(tmp_path / "snapshots"))
    monkeypatch.setenv("VIDEO_BUFFER_DIR", str(tmp_path / "video"))
    monkeypatch.delenv("AXIS_USER", raising=False)
    monkeypatch.delenv("AXIS_PASSWORD", raising=False)
    monkeypatch.setattr(time, "time", lambda: SNAPSHOT_SCENARIO["now"])
    snapshot_dir = tmp_path / "snapshots"
    snapshot_dir.mkdir()
    target = snapshot_dir / f"{SNAPSHOT_SCENARIO['camera_id']}.jpg"
    target.write_bytes((SNAPSHOT_DATA / "red.jpg").read_bytes())
    video_dir = tmp_path / "video"
    camera_dir = video_dir / str(SNAPSHOT_SCENARIO["camera_id"])  # #320
    camera_dir.mkdir(parents=True)
    for filename, color in [("older.ts", "red"), ("newest.ts", "green")]:
        (camera_dir / filename).write_bytes(
            (SNAPSHOT_DATA / f"{color}.ts").read_bytes()
        )
    index = camera_dir / "fictional.csv"
    index.write_text(
        "".join(
            f"{s['file']},{SNAPSHOT_SCENARIO['now'] + s['start_offset']},{SNAPSHOT_SCENARIO['now'] + s['end_offset']}\n"
            for s in SNAPSHOT_SCENARIO["segments"]
        )
    )
    with TestClient(
        create_app(
            dsn=test_url,
            video_dir=video_dir,
            clips_dir=tmp_path / "clips",
            cors_origins=["http://ui"],
        ),
        raise_server_exceptions=False,
    ) as client:
        yield {
            "client": client,
            "target": target,
            "video": video_dir,
            "index": index,
            "root": tmp_path,
            "dsn": test_url,
        }


@pytest.fixture
def snapshot_ffmpeg(monkeypatch):
    import subprocess

    calls = []

    def run(command, *args, **kwargs):
        command = [str(x) for x in command]
        if Path(command[0]).name != "ffmpeg" or "-i" not in command:
            raise RuntimeError(f"unexpected snapshot command: {command[0]}")
        source = Path(command[command.index("-i") + 1])
        if source.name not in {"older.ts", "newest.ts"}:
            raise RuntimeError("snapshot must use a local buffered segment")
        image = (
            SNAPSHOT_DATA / ("green.jpg" if source.name == "newest.ts" else "red.jpg")
        ).read_bytes()
        calls.append(source.name)
        destination = command[-1]
        if destination not in {"-", "pipe:1"}:
            Path(destination).write_bytes(image)
        return subprocess.CompletedProcess(command, 0, stdout=image, stderr=b"")

    monkeypatch.setattr(subprocess, "run", run)
    return calls


@pytest.mark.issue(173)
@pytest.mark.parametrize("case", ["stored", "missing", "unknown"])
def test_41_297_snapshot_get_stored_or_missing(snapshot_environment, case):
    env = snapshot_environment
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    # Establish the route first; a missing route's generic 404 is not a pass.
    response = env["client"].get(url)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].split(";")[0] == "image/jpeg"
    assert response.content == env["target"].read_bytes()
    env["index"].unlink()  # GET must continue serving the stored image without video.
    if case == "missing":
        env["target"].unlink()
        assert env["client"].get(url).status_code == 404
    elif case == "unknown":
        other = env["target"].with_name(f"{SNAPSHOT_SCENARIO['unknown_camera_id']}.jpg")
        other.write_bytes(response.content)
        assert (
            env["client"]
            .get(f"/cameras/{SNAPSHOT_SCENARIO['unknown_camera_id']}/snapshot")
            .status_code
            == 404
        )
    else:
        assert env["client"].get(url).content == response.content


@pytest.mark.issue(173)
@pytest.mark.issue(320)
def test_41_298_snapshot_post_replaces_stored_image(
    snapshot_environment, snapshot_ffmpeg
):
    env = snapshot_environment
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    previous = env["target"].read_bytes()
    response = env["client"].post(url)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].split(";")[0] == "image/jpeg"
    assert snapshot_ffmpeg == ["newest.ts"]
    assert response.content != previous
    assert response.content == (SNAPSHOT_DATA / "green.jpg").read_bytes()
    assert env["target"].read_bytes() == response.content
    assert env["client"].get(url).content == response.content
    assert [p.name for p in env["target"].parent.glob("*.jpg")] == [env["target"].name]


@pytest.mark.issue(173)
@pytest.mark.parametrize("case", ["unknown", "empty", "stale"])
def test_41_299_snapshot_post_rejects_unavailable_input(snapshot_environment, case):
    env = snapshot_environment
    camera = SNAPSHOT_SCENARIO["camera_id"]
    url = f"/cameras/{camera}/snapshot"
    assert env["client"].get(url).status_code == 200
    before = env["target"].read_bytes()
    if case == "unknown":
        assert (
            env["client"]
            .post(f"/cameras/{SNAPSHOT_SCENARIO['unknown_camera_id']}/snapshot")
            .status_code
            == 404
        )
    else:
        if case == "empty":
            env["index"].unlink()
        else:
            age = SNAPSHOT_SCENARIO["stale_seconds"]
            env["index"].write_text(
                f"newest.ts,{SNAPSHOT_SCENARIO['now'] - age - 1},{SNAPSHOT_SCENARIO['now'] - age}\n"
            )
        health = env["client"].get("/health/video")
        assert health.status_code == 503
        response = env["client"].post(url)
        assert response.status_code == 503, response.text
        assert response.json() == health.json()
    assert env["target"].read_bytes() == before


@pytest.mark.issue(173)
@pytest.mark.issue(320)
def test_41_300_snapshot_cache_revalidation(snapshot_environment, snapshot_ffmpeg):
    env = snapshot_environment
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    old = env["client"].get(url)
    assert old.status_code == 200
    assert "no-cache" in old.headers.get("cache-control", "")
    assert old.headers.get("etag") and old.headers.get("last-modified")
    replaced = env["client"].post(url)
    assert replaced.status_code == 200
    response = env["client"].get(url, headers={"If-None-Match": old.headers["etag"]})
    assert response.status_code == 200
    assert response.content == replaced.content != old.content
    assert response.headers["etag"] != old.headers["etag"]
    assert "no-cache" in response.headers.get("cache-control", "")
    assert response.headers.get("last-modified")


@pytest.mark.issue(173)
@pytest.mark.parametrize(
    "case",
    [
        pytest.param("default-directory", marks=pytest.mark.issue(320)),
        "failed-extraction",
    ],
)
def test_41_301_snapshot_storage_is_atomic(
    snapshot_environment, snapshot_ffmpeg, monkeypatch, case
):
    import subprocess

    env = snapshot_environment
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    if case == "default-directory":
        monkeypatch.delenv("SNAPSHOT_DIR")
        with TestClient(
            create_app(
                dsn=env["dsn"], video_dir=env["video"], clips_dir=env["root"] / "clips"
            ),
            raise_server_exceptions=False,
        ) as client:
            response = client.post(url)
            assert response.status_code == 200
            target = env["root"] / "data/snapshots" / env["target"].name
            assert target.read_bytes() == response.content
    else:
        assert env["client"].get(url).status_code == 200
        before = env["target"].read_bytes()

        def fail(command, *args, **kwargs):
            destination = str(command[-1])
            if destination not in {"-", "pipe:1"}:
                Path(destination).write_bytes(
                    (SNAPSHOT_DATA / "red.jpg").read_bytes()[:10]
                )
            raise subprocess.CalledProcessError(
                1, command, stderr=b"fictional extraction failure"
            )

        monkeypatch.setattr(subprocess, "run", fail)
        response = env["client"].post(url)
        assert response.status_code >= 400
        assert env["target"].read_bytes() == before
        assert env["client"].get(url).content == before


@pytest.mark.issue(173)
def test_41_302_snapshot_cors_allows_post(snapshot_environment):
    client = snapshot_environment["client"]
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    response = client.options(
        url, headers={"Origin": "http://ui", "Access-Control-Request-Method": "POST"}
    )
    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == "http://ui"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert (
        client.get(url, headers={"Origin": "http://ui"}).headers[
            "access-control-allow-origin"
        ]
        == "http://ui"
    )


@pytest.mark.issue(173)
def test_41_303_snapshot_survives_clip_cleanup(snapshot_environment):
    env = snapshot_environment
    url = f"/cameras/{SNAPSHOT_SCENARIO['camera_id']}/snapshot"
    response = env["client"].get(url)
    assert response.status_code == 200
    # No cleanup service exists yet; exercise directory separation only.
    clips = env["root"] / "clips"
    clips.mkdir()
    path = clips / env["target"].name
    path.write_bytes(response.content)
    for item in clips.iterdir():
        item.unlink()
    assert env["target"].read_bytes() == response.content
    assert env["client"].get(url).content == response.content


WITHDRAWAL_DATA = DATA.parent / "ct1/event-withdrawal"


@pytest.mark.issue(190)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#190 not implemented yet"
)
@pytest.mark.parametrize("endpoint", ["list", "feed", "detail"])
def test_41_307_withdrawn_event_and_clip_remain_accessible(
    conn, client, tmp_path, endpoint
):
    folder = tmp_path / "micro_event"
    folder.mkdir()
    path = folder / "wrong_direction.rule.jsonl"
    path.write_bytes((WITHDRAWAL_DATA / "initial.jsonl").read_bytes())
    supplied = [json.loads(line) for line in path.read_text().splitlines()][-1]
    step(conn, tmp_path, log=lambda _: None)
    clip = json.loads((WITHDRAWAL_DATA / "clip.json").read_text())
    evidence = tmp_path / Path(clip["path"]).name
    evidence.write_bytes((DATA / "clip.txt").read_bytes())
    conn.execute(
        "UPDATE micro_event SET clip_status=%s,clip_path=%s,clip_start_time=%s WHERE event_id=%s",
        (clip["status"], clip["path"], clip["start_time"], supplied["event_id"]),
    )
    path.write_bytes((WITHDRAWAL_DATA / "reduced.jsonl").read_bytes())
    step(conn, tmp_path, log=lambda _: None)
    url = {
        "list": "/events",
        "feed": "/events/feed?after=0",
        "detail": f"/events/{supplied['event_id']}",
    }[endpoint]
    response = client.get(url)
    assert response.status_code == 200
    body = response.json()
    if endpoint != "detail":
        body = next(e for e in body["events"] if e["event_id"] == supplied["event_id"])
    assert body["clip"] == clip
    assert client.get(f"/{clip['path']}").content == evidence.read_bytes()
    assert body.get("withdrawn_at") is not None


@pytest.mark.issue(191)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#191 not implemented yet"
)
def test_41_315_api_preserves_inherited_clip_path(conn, client, tmp_path):
    data = DATA.parent / "ct1/clip-preservation"
    scenario = json.loads((data / "cases.json").read_text())
    case = scenario["positive"][0]
    clip = next(c for c in scenario["clips"] if c["status"] == "ready")
    old, new = case["before"][0], case["after"][0]
    folder = tmp_path / "micro_event"
    folder.mkdir()
    path = folder / f"{old['event_type']}.{old['detector']}.jsonl"
    path.write_text(json.dumps(old) + "\n")
    step(conn, tmp_path, log=lambda _: None)
    evidence = tmp_path / Path(clip["path"]).name
    evidence.write_bytes((DATA / "clip.txt").read_bytes())
    conn.execute(
        "UPDATE micro_event SET clip_status=%s,clip_path=%s,clip_start_time=%s",
        (clip["status"], clip["path"], clip["start_time"]),
    )
    path.write_text(json.dumps(new) + "\n")
    step(conn, tmp_path, log=lambda _: None)
    response = client.get(f"/events/{new['event_id']}")
    assert response.status_code == 200
    assert response.json()["clip"] == clip
    assert client.get(f"/{clip['path']}").content == evidence.read_bytes()


@pytest.mark.issue(317)
def test_42_92_query_api_serves_events_with_several_cameras_listed(
    conn, test_url, tmp_path, monkeypatch
):
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    store(conn, event("evt1", HUMAN, "Human", 1), event("evt2", HEAD, "Head", 2))

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        assert ids(client.get("/events")) == ["evt2", "evt1"]
        assert ids(client.get("/events/feed")) == ["evt1", "evt2"]
        assert client.get("/events/evt1").status_code == 200


def buffer_segment(video_dir, camera_id, age_s):
    """A camera folder whose newest segment ended age_s ago."""
    folder = video_dir / str(camera_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run-000001.ts").write_bytes((DATA / "segment.txt").read_bytes())
    end = time.time() - age_s
    (folder / "run.csv").write_text(f"run-000001.ts,{end - 1},{end}\n")


@pytest.mark.issue(320)
@pytest.mark.parametrize(
    "ages, missing",
    [({7: 0, 9: 0}, []), ({7: 0, 9: 60}, [9]), ({}, [7, 9])],
    ids=["both-fresh", "one-stale", "none"],
)
def test_42_96_video_health_names_every_camera_without_fresh_video(
    test_url, tmp_path, monkeypatch, ages, missing
):
    import re

    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    video = tmp_path / "video"
    video.mkdir()
    for camera_id, age_s in ages.items():
        buffer_segment(video, camera_id, age_s)

    app = create_app(dsn=test_url, clips_dir=tmp_path, video_dir=video)
    with TestClient(app) as client:
        response = client.get("/health/video")

    if not missing:
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "ok"
    else:
        assert response.status_code == 503
        detail = json.dumps(response.json())
        for camera_id in [7, 9]:
            named = re.search(rf"\b{camera_id}\b", detail) is not None
            assert named == (camera_id in missing), detail


@pytest.mark.issue(320)
def test_42_97_still_is_taken_and_served_for_every_listed_camera(
    snapshot_environment, monkeypatch
):
    import subprocess

    env = snapshot_environment
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{SNAPSHOT_DATA / 'camera.json'},{CONFIG / 'camera_2.json'}"
    )
    # camera 9's newest video is red, camera 7's is green
    other = env["video"] / "9"
    other.mkdir()
    (other / "newest.ts").write_bytes((SNAPSHOT_DATA / "red.ts").read_bytes())
    now = SNAPSHOT_SCENARIO["now"]
    (other / "fictional.csv").write_text(f"newest.ts,{now - 1},{now}\n")
    sources = []

    def run(command, *args, **kwargs):
        source = Path(command[command.index("-i") + 1])
        sources.append(source)
        green = source.read_bytes() == (SNAPSHOT_DATA / "green.ts").read_bytes()
        image = (SNAPSHOT_DATA / ("green.jpg" if green else "red.jpg")).read_bytes()
        return subprocess.CompletedProcess(command, 0, stdout=image, stderr=b"")

    monkeypatch.setattr(subprocess, "run", run)
    client = env["client"]

    for camera_id, color in [(7, "green"), (9, "red")]:
        url = f"/cameras/{camera_id}/snapshot"
        taken = client.post(url)
        assert taken.status_code == 200, taken.text
        assert taken.content == (SNAPSHOT_DATA / f"{color}.jpg").read_bytes()
        assert sources[-1].parent == env["video"] / str(camera_id)
        assert client.get(url).content == taken.content
    # a camera that is not listed
    assert client.post("/cameras/8/snapshot").status_code == 404
    assert client.get("/cameras/8/snapshot").status_code == 404


ROUTES = ["list", "feed", "detail"]
STAMP = r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$"  # the format of event_time


def shown(client, route, event_id):
    """The event as one route returns it."""
    if route == "detail":
        response = client.get(f"/events/{event_id}")
        assert response.status_code == 200, response.text
        return response.json()
    url = "/events" if route == "list" else "/events/feed"
    response = client.get(url)
    assert response.status_code == 200, response.text
    return next(e for e in response.json()["events"] if e["event_id"] == event_id)


@pytest.mark.issue(264)
@pytest.mark.parametrize("route", ROUTES)
def test_42_99_every_event_has_reviewed_at_null_until_marked(conn, client, route):
    store(conn, event("evt1", HUMAN, "Human", 1))

    body = shown(client, route, "evt1")

    assert "reviewed_at" in body
    assert body["reviewed_at"] is None


@pytest.mark.issue(264)
def test_42_100_put_reviewed_marks_the_event_once(conn, client):
    import re
    from datetime import datetime, timezone

    store(conn, event("evt1", HUMAN, "Human", 1), event("evt2", HEAD, "Head", 2))
    before_put = client.get("/events/evt1").json()
    asked = datetime.now(timezone.utc)

    first = client.put("/events/evt1/reviewed")

    answered = datetime.now(timezone.utc)
    assert first.status_code == 200, first.text
    marked = first.json()
    assert re.match(STAMP, marked["reviewed_at"])
    when = datetime.fromisoformat(marked["reviewed_at"].replace("Z", "+00:00"))
    assert asked <= when <= answered
    # reviewed_at is the only field the API changes
    assert {k: v for k, v in marked.items() if k != "reviewed_at"} == {
        k: v for k, v in before_put.items() if k != "reviewed_at"
    }
    # marking again keeps the first time
    again = client.put("/events/evt1/reviewed")
    assert again.status_code == 200, again.text
    assert again.json()["reviewed_at"] == marked["reviewed_at"]
    for route in ROUTES:
        assert shown(client, route, "evt1")["reviewed_at"] == marked["reviewed_at"]
        assert shown(client, route, "evt2")["reviewed_at"] is None


@pytest.mark.issue(264)
def test_42_101_marking_an_unknown_event_is_404(client):
    looked_up = client.get("/events/evt_unknown")

    marked = client.put("/events/evt_unknown/reviewed")

    # the same body as GET, so not the generic 404 of a missing route
    assert marked.status_code == 404
    assert marked.json() == looked_up.json()


@pytest.mark.issue(264)
def test_42_102_mark_survives_restart_and_reload(conn, test_url, tmp_path):
    import os

    derived = tmp_path / "derived"
    path = derived / "micro_event" / "wrong_direction.rule.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(event("evt1", HUMAN, "Human", 1)) + "\n")
    step(conn, derived, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        marked = client.put("/events/evt1/reviewed").json()["reviewed_at"]

    # the loader reads the event's file again from the start
    conn.execute("TRUNCATE load_progress")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        for route in ROUTES:
            assert shown(client, route, "evt1")["reviewed_at"] == marked


@pytest.mark.issue(264)
def test_42_103_no_route_clears_the_mark(conn, client):
    store(conn, event("evt1", HUMAN, "Human", 1))
    marked = client.put("/events/evt1/reviewed")
    assert marked.status_code == 200, marked.text
    first = marked.json()["reviewed_at"]

    deleted = client.delete("/events/evt1/reviewed")
    unmarked = client.put(
        "/events/evt1/reviewed", json={"reviewed": False, "reviewed_at": None}
    )

    assert not 200 <= deleted.status_code < 300
    assert first is not None
    assert unmarked.json().get("reviewed_at", first) == first
    assert client.get("/events/evt1").json()["reviewed_at"] == first


@pytest.mark.issue(264)
def test_concurrent_review_marks_keep_first_timestamp_and_feed_cursor(conn, client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    store(conn, event("evt1", HUMAN, "Human", 1))
    sql = "SELECT to_jsonb(micro_event) FROM micro_event WHERE event_id = 'evt1'"
    before = conn.execute(sql).fetchone()[0]
    cursor = client.get("/events/feed/cursor").json()["cursor"]
    ready = Barrier(2, timeout=5)

    def mark():
        ready.wait()
        response = client.put("/events/evt1/reviewed")
        assert response.status_code == 200, response.text
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(mark)
        second = workers.submit(mark)
        marked = first.result(timeout=10)
        assert second.result(timeout=10) == marked

    assert marked["reviewed_at"] is not None
    assert client.get("/events/evt1").json() == marked
    after = conn.execute(sql).fetchone()[0]
    assert after.pop("reviewed_at") is not None
    before.pop("reviewed_at")
    assert after == before
    assert client.get("/events/feed/cursor").json() == {"cursor": cursor}
    assert client.get(f"/events/feed?after={cursor}").json() == {
        "events": [],
        "cursor": cursor,
    }


@pytest.mark.issue(949)
def test_47_ct1_125_deleted_event_leaves_every_route(conn, client):
    store(conn, event("evt1", HUMAN, "Human", 1), event("evt2", HUMAN, "Human", 2))

    deleted = client.delete("/events/evt1")

    assert deleted.status_code == 204, deleted.text
    assert ids(client.get("/events")) == ["evt2"]
    assert ids(client.get("/events/feed?after=0")) == ["evt2"]
    # also with a filter, which is part of the same condition
    assert ids(client.get("/events?class_type=Human")) == ["evt2"]
    assert ids(client.get("/events/feed?after=0&class_type=Human")) == ["evt2"]
    assert client.get("/events/evt1").status_code == 404
    assert client.get("/events/evt2").status_code == 200


@pytest.mark.issue(949)
def test_47_ct1_126_deletion_removes_the_clip_and_image(conn, client, tmp_path):
    store(conn, event("evt1", HUMAN, "Human", 1), event("evt2", HUMAN, "Human", 2))
    clip = (DATA / "clip.txt").read_bytes()
    image = (DATA.parent / "ct1/camera-snapshot/green.jpg").read_bytes()
    for event_id in ("evt1", "evt2"):  # tmp_path is the client's CLIPS_DIR
        (tmp_path / f"{event_id}.mp4").write_bytes(clip)
        (tmp_path / f"{event_id}.jpg").write_bytes(image)
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready',"
        " clip_path = 'clips/' || event_id || '.mp4',"
        " image_path = 'clips/' || event_id || '.jpg'"
    )
    before = client.get("/events/evt2").json()

    deleted = client.delete("/events/evt1")

    assert deleted.status_code == 204, deleted.text
    assert not (tmp_path / "evt1.mp4").exists()
    assert not (tmp_path / "evt1.jpg").exists()
    paths = "SELECT clip_path, image_path FROM micro_event WHERE event_id = 'evt1'"
    assert conn.execute(paths).fetchone() == (None, None)
    # the other event keeps its files and its paths
    assert (tmp_path / "evt2.mp4").read_bytes() == clip
    assert (tmp_path / "evt2.jpg").read_bytes() == image
    assert client.get("/events/evt2").json() == before
    assert client.get("/clips/evt2.jpg").content == image


@pytest.mark.issue(949)
def test_47_ct1_127_deleted_or_unknown_event_is_404(conn, client):
    store(conn, event("evt1", HUMAN, "Human", 1))
    assert client.delete("/events/evt1").status_code == 204

    assert client.delete("/events/evt1").status_code == 404
    assert client.delete("/events/evt_unknown").status_code == 404
    assert client.put("/events/evt1/reviewed").status_code == 404


@pytest.mark.issue(949)
def test_47_ct1_128_reload_does_not_bring_a_deleted_event_back(
    conn, test_url, tmp_path
):
    import os

    derived = tmp_path / "derived"
    path = derived / "micro_event" / "wrong_direction.rule.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(
            json.dumps(event(event_id, HUMAN, "Human", second)) + "\n"
            for event_id, second in (("evt1", 1), ("evt2", 2))
        )
    )
    step(conn, derived, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        deleted = client.delete("/events/evt1")
        assert deleted.status_code == 204, deleted.text

    # the loader reads the event's file again from the start
    conn.execute("TRUNCATE load_progress")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        assert ids(client.get("/events")) == ["evt2"]
        assert ids(client.get("/events/feed?after=0")) == ["evt2"]
        assert client.get("/events/evt1").status_code == 404


@pytest.mark.issue(949)
def test_47_ct1_129_clip_service_skips_a_deleted_pending_event(
    conn, client, tmp_path, monkeypatch
):
    from company1.video import clips
    from company1.video.segments import Segment

    store(conn, event("gone", HUMAN, "Human", 1), event("kept", HUMAN, "Human", 2))
    deleted = client.delete("/events/gone")
    assert deleted.status_code == 204, deleted.text
    # video covers every window, so both clips could be cut now
    video = [Segment(path=tmp_path / "run-000001.ts", start=0, end=4e9)]
    monkeypatch.setattr(clips.segments, "read", lambda folder: video)
    cut, framed = [], []
    monkeypatch.setattr(clips, "cut", lambda chosen, target: cut.append(target.name))
    monkeypatch.setattr(
        clips, "frame", lambda clip, offset, box: framed.append(clip.name) or b""
    )

    clips.step(conn, tmp_path / "buffer", tmp_path, now=4e9, log=lambda _: None)

    assert cut == ["kept.mp4"]
    assert framed == ["kept.mp4"]  # no image for the deleted event either
    image = "SELECT image_path FROM micro_event WHERE event_id = 'gone'"
    assert conn.execute(image).fetchone() == (None,)


# #1118 CT1-SC013-02 Delete all events (test issue #1145).
# DELETE /events marks every event that is not yet deleted, as
# DELETE /events/{id} does (#949): deleted_at set, clip_path and image_path
# null, clips/<id>.mp4 and .jpg removed, all in one transaction. It answers
# 200 {"deleted": <n>}. A file that cannot be deleted rolls everything back
# and answers 500. The rows stay, so a reload does not bring the events back.
# Today DELETE /events answers 405, so every test fails until #1118.

DELETE_ALL = "/events"
ALL_THREE = ("evt1", "evt2", "evt3")


def three_on_two_cameras(conn, client):
    """evt1 and evt2 on camera 1, evt3 on camera 2; evt1 already deleted."""
    store(
        conn,
        event("evt1", HUMAN, "Human", 1),
        event("evt2", HUMAN, "Human", 2),
        event("evt3", HEAD, "Head", 3, camera_id=2),
    )
    deleted = client.delete("/events/evt1")
    assert deleted.status_code == 204, deleted.text


@pytest.mark.issue(1118)
def test_48_ct1_25_delete_all_answers_the_count_and_empties_every_route(conn, client):
    three_on_two_cameras(conn, client)

    deleted = client.delete(DELETE_ALL)

    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"deleted": 2}
    assert ids(client.get("/events")) == []
    assert ids(client.get("/events/feed?after=0")) == []
    for event_id in ALL_THREE:
        assert client.get(f"/events/{event_id}").status_code == 404, event_id
        assert client.put(f"/events/{event_id}/reviewed").status_code == 404
    # the rows are kept as markers (#949), with no file paths left
    rows = conn.execute(
        "SELECT event_id, deleted_at IS NOT NULL, clip_path, image_path"
        " FROM micro_event ORDER BY event_id"
    ).fetchall()
    assert rows == [(event_id, True, None, None) for event_id in ALL_THREE]


@pytest.mark.issue(1118)
def test_48_ct1_26_delete_all_removes_every_clip_and_image(conn, client, tmp_path):
    store(
        conn,
        event("evt1", HUMAN, "Human", 1),
        event("evt2", HUMAN, "Human", 2),
        event("evt3", HEAD, "Head", 3, camera_id=2),
    )
    clip = (DATA / "clip.txt").read_bytes()
    image = (DATA.parent / "ct1/camera-snapshot/green.jpg").read_bytes()
    for event_id in ALL_THREE:  # tmp_path is the client's CLIPS_DIR
        (tmp_path / f"{event_id}.mp4").write_bytes(clip)
        (tmp_path / f"{event_id}.jpg").write_bytes(image)
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready',"
        " clip_path = 'clips/' || event_id || '.mp4',"
        " image_path = 'clips/' || event_id || '.jpg'"
    )
    other = tmp_path / "other.mp4"  # a file of no event
    other.write_bytes(clip)

    deleted = client.delete(DELETE_ALL)

    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"deleted": 3}
    for event_id in ALL_THREE:
        assert not (tmp_path / f"{event_id}.mp4").exists(), event_id
        assert not (tmp_path / f"{event_id}.jpg").exists(), event_id
    assert other.read_bytes() == clip


@pytest.mark.issue(1118)
def test_48_ct1_27_delete_all_on_an_empty_store_answers_zero(client):
    deleted = client.delete(DELETE_ALL)

    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"deleted": 0}


@pytest.mark.issue(1118)
def test_48_ct1_28_a_file_that_cannot_be_deleted_rolls_everything_back(
    conn, test_url, tmp_path
):
    store(
        conn,
        event("evt1", HUMAN, "Human", 1),
        event("evt2", HUMAN, "Human", 2),
        event("evt3", HEAD, "Head", 3, camera_id=2),
    )
    # a folder in place of evt2's clip: unlink fails on it
    blocked = tmp_path / "evt2.mp4"
    blocked.mkdir()
    (blocked / "keep.txt").write_text("not a clip")
    app = create_app(dsn=test_url, clips_dir=tmp_path)

    with TestClient(app, raise_server_exceptions=False) as client:
        deleted = client.delete(DELETE_ALL)

        assert deleted.status_code == 500, deleted.text
        assert sorted(ids(client.get("/events"))) == list(ALL_THREE)
        for event_id in ALL_THREE:
            assert client.get(f"/events/{event_id}").status_code == 200
    marked = "SELECT count(*) FROM micro_event WHERE deleted_at IS NOT NULL"
    assert conn.execute(marked).fetchone() == (0,)


@pytest.mark.issue(1118)
def test_48_ct1_29_reload_brings_back_no_event_deleted_by_delete_all(
    conn, test_url, tmp_path
):
    import os

    derived = tmp_path / "derived"
    path = derived / "micro_event" / "wrong_direction.rule.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(
            json.dumps(event(event_id, HUMAN, "Human", second)) + "\n"
            for event_id, second in (("evt1", 1), ("evt2", 2))
        )
    )
    step(conn, derived, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        deleted = client.delete(DELETE_ALL)
        assert deleted.status_code == 200, deleted.text
        assert deleted.json() == {"deleted": 2}

    # the rule publishes one new event to the same file, and the loader
    # reads the changed file again from the start
    with path.open("a") as out:
        out.write(json.dumps(event("evt4", HUMAN, "Human", 4)) + "\n")
    conn.execute("TRUNCATE load_progress")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        assert ids(client.get("/events")) == ["evt4"]
        assert ids(client.get("/events/feed?after=0")) == ["evt4"]
        assert client.get("/events/evt1").status_code == 404
        assert client.get("/events/evt2").status_code == 404


@pytest.mark.issue(1118)
def test_48_ct1_30_an_event_stored_after_delete_all_is_listed(conn, client):
    three_on_two_cameras(conn, client)
    deleted = client.delete(DELETE_ALL)
    assert deleted.status_code == 200, deleted.text

    store(conn, event("evt4", HUMAN, "Human", 4, camera_id=2))

    assert ids(client.get("/events")) == ["evt4"]
    assert ids(client.get("/events/feed?after=0")) == ["evt4"]
    assert client.get("/events/evt4").status_code == 200


# #1160 CT1-SC013-03 Select and delete events (test issue #1163).
# POST /events/delete {"event_ids": [...]} does to each listed event what
# DELETE /events/{id} does (#949), in one transaction, and answers 200
# {"deleted": <events marked>}. Unknown or already deleted ids are skipped
# and not counted; an empty or missing event_ids is 422 {"errors": [...]}.
# A file that cannot be deleted rolls the request back and answers 500.
# Today the route does not exist, so every test fails until #1160.

DELETE_SELECTED = "/events/delete"


def three_events(conn):
    """evt1 and evt2 on camera 1, evt3 on camera 2."""
    store(
        conn,
        event("evt1", HUMAN, "Human", 1),
        event("evt2", HUMAN, "Human", 2),
        event("evt3", HEAD, "Head", 3, camera_id=2),
    )


@pytest.mark.issue(1160)
def test_48_ct1_84_delete_selected_answers_the_count_and_keeps_the_rest(conn, client):
    three_events(conn)

    deleted = client.post(DELETE_SELECTED, json={"event_ids": ["evt1", "evt3"]})

    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"deleted": 2}
    assert ids(client.get("/events")) == ["evt2"]
    assert ids(client.get("/events/feed?after=0")) == ["evt2"]
    assert client.get("/events/evt1").status_code == 404
    assert client.get("/events/evt3").status_code == 404
    assert client.get("/events/evt2").status_code == 200
    # the rows are kept as markers (#949)
    rows = conn.execute(
        "SELECT event_id, deleted_at IS NOT NULL FROM micro_event ORDER BY event_id"
    ).fetchall()
    assert rows == [("evt1", True), ("evt2", False), ("evt3", True)]


@pytest.mark.issue(1160)
def test_48_ct1_85_delete_selected_removes_only_their_clips_and_images(
    conn, client, tmp_path
):
    three_events(conn)
    clip = (DATA / "clip.txt").read_bytes()
    image = (DATA.parent / "ct1/camera-snapshot/green.jpg").read_bytes()
    for event_id in ALL_THREE:  # tmp_path is the client's CLIPS_DIR
        (tmp_path / f"{event_id}.mp4").write_bytes(clip)
        (tmp_path / f"{event_id}.jpg").write_bytes(image)
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready',"
        " clip_path = 'clips/' || event_id || '.mp4',"
        " image_path = 'clips/' || event_id || '.jpg'"
    )
    before = client.get("/events/evt2").json()

    deleted = client.post(DELETE_SELECTED, json={"event_ids": ["evt1", "evt3"]})

    assert deleted.status_code == 200, deleted.text
    for event_id in ("evt1", "evt3"):
        assert not (tmp_path / f"{event_id}.mp4").exists(), event_id
        assert not (tmp_path / f"{event_id}.jpg").exists(), event_id
    paths = (
        "SELECT event_id, clip_path, image_path FROM micro_event"
        " WHERE event_id IN ('evt1', 'evt3') ORDER BY event_id"
    )
    assert conn.execute(paths).fetchall() == [
        ("evt1", None, None),
        ("evt3", None, None),
    ]
    # evt2 keeps its files and its paths
    assert (tmp_path / "evt2.mp4").read_bytes() == clip
    assert (tmp_path / "evt2.jpg").read_bytes() == image
    assert client.get("/events/evt2").json() == before


@pytest.mark.issue(1160)
def test_48_ct1_86_unknown_or_deleted_ids_are_skipped_and_not_counted(conn, client):
    three_events(conn)
    assert client.delete("/events/evt1").status_code == 204

    skipped = client.post(DELETE_SELECTED, json={"event_ids": ["evt1", "evt_unknown"]})

    assert skipped.status_code == 200, skipped.text
    assert skipped.json() == {"deleted": 0}
    assert sorted(ids(client.get("/events"))) == ["evt2", "evt3"]

    # with one deletable event among them, only that one is counted
    mixed = client.post(
        DELETE_SELECTED, json={"event_ids": ["evt1", "evt2", "evt_unknown"]}
    )

    assert mixed.status_code == 200, mixed.text
    assert mixed.json() == {"deleted": 1}
    assert ids(client.get("/events")) == ["evt3"]


@pytest.mark.issue(1160)
@pytest.mark.parametrize("body", [{"event_ids": []}, {}], ids=["empty", "missing"])
def test_48_ct1_87_empty_or_missing_event_ids_is_422(conn, client, body):
    three_events(conn)

    refused = client.post(DELETE_SELECTED, json=body)

    assert refused.status_code == 422, refused.text
    errors = refused.json()["errors"]
    assert isinstance(errors, list) and errors, refused.text
    assert sorted(ids(client.get("/events"))) == list(ALL_THREE)


@pytest.mark.issue(1160)
def test_48_ct1_88_a_file_that_cannot_be_deleted_rolls_the_selection_back(
    conn, test_url, tmp_path
):
    three_events(conn)
    clip = (DATA / "clip.txt").read_bytes()
    (tmp_path / "evt1.mp4").write_bytes(clip)
    # a folder in place of evt3's clip: unlink fails on it
    blocked = tmp_path / "evt3.mp4"
    blocked.mkdir()
    (blocked / "keep.txt").write_text("not a clip")
    conn.execute(
        "UPDATE micro_event SET clip_status = 'ready',"
        " clip_path = 'clips/' || event_id || '.mp4'"
        " WHERE event_id IN ('evt1', 'evt3')"
    )
    app = create_app(dsn=test_url, clips_dir=tmp_path)

    with TestClient(app, raise_server_exceptions=False) as client:
        deleted = client.post(DELETE_SELECTED, json={"event_ids": ["evt1", "evt3"]})

        assert deleted.status_code == 500, deleted.text
        assert sorted(ids(client.get("/events"))) == list(ALL_THREE)
        for event_id in ALL_THREE:
            assert client.get(f"/events/{event_id}").status_code == 200
    marked = "SELECT count(*) FROM micro_event WHERE deleted_at IS NOT NULL"
    assert conn.execute(marked).fetchone() == (0,)
    paths = "SELECT clip_path FROM micro_event WHERE event_id = 'evt1'"
    assert conn.execute(paths).fetchone() == ("clips/evt1.mp4",)


@pytest.mark.issue(1160)
def test_48_ct1_89_reload_brings_back_no_selected_event(conn, test_url, tmp_path):
    import os

    derived = tmp_path / "derived"
    path = derived / "micro_event" / "wrong_direction.rule.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(
            json.dumps(event(event_id, HUMAN, "Human", second)) + "\n"
            for event_id, second in (("evt1", 1), ("evt2", 2), ("evt3", 3))
        )
    )
    step(conn, derived, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        deleted = client.post(DELETE_SELECTED, json={"event_ids": ["evt1", "evt3"]})
        assert deleted.status_code == 200, deleted.text

    # the loader reads the same snapshot file again from the start
    conn.execute("TRUNCATE load_progress")
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    step(conn, derived, log=lambda _: None)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        assert ids(client.get("/events")) == ["evt2"]
        assert ids(client.get("/events/feed?after=0")) == ["evt2"]
        assert client.get("/events/evt1").status_code == 404
        assert client.get("/events/evt3").status_code == 404


@pytest.mark.issue(328)
@pytest.mark.parametrize("route", ROUTES)
def test_42_108_api_returns_and_serves_the_image(conn, client, tmp_path, route):
    store(conn, event("evt1", HUMAN, "Human", 1))
    assert shown(client, route, "evt1")["image_path"] is None

    image = (DATA.parent / "ct1/camera-snapshot/green.jpg").read_bytes()
    (tmp_path / "evt1.jpg").write_bytes(image)  # the client's CLIPS_DIR
    conn.execute("UPDATE micro_event SET image_path = 'clips/evt1.jpg'")

    path = shown(client, route, "evt1")["image_path"]
    assert path == "clips/evt1.jpg"
    served = client.get(f"/{path}")
    assert served.status_code == 200
    assert served.content == image


FILTER_DATA = json.loads(
    (CONFIG.parent / "detector-filter/events.json").read_text()
)  # CONFIG is samples_data/ct1/config


def stored_filter_events(conn):
    store(conn, *FILTER_DATA["events"])
    return {e["event_id"]: e for e in FILTER_DATA["events"]}


def filtered(client, route, **params):
    url = "/events" if route == "list" else "/events/feed"
    return set(ids(client.get(url, params=params)))


@pytest.mark.issue(327)
@pytest.mark.parametrize("detector", ["rule", "statistical"])
@pytest.mark.parametrize("route", ["list", "feed"])
def test_42_109_detector_filter_returns_only_that_detector(
    conn, client, route, detector
):
    events = stored_filter_events(conn)

    found = filtered(client, route, detector=detector)

    assert found == {i for i, e in events.items() if e.get("detector") == detector}


@pytest.mark.issue(327)
def test_42_110_detector_combines_with_every_filter(conn, client):
    stored_filter_events(conn)
    interval = FILTER_DATA["interval"]

    timeline = filtered(
        client,
        "list",
        camera_id=1,
        event_type="long_dwell",
        detector="statistical",
        start=interval["start"],
        end=interval["end"],
    )
    feed = filtered(
        client,
        "feed",
        camera_id=1,
        event_type="long_dwell",
        class_type="Human",
        detector="statistical",
    )
    rules = filtered(client, "list", camera_id=1, detector="rule")

    assert timeline == {"evt_stat_dwell_cam1", "evt_stat_dwell_cam1_head"}
    assert feed == {"evt_stat_dwell_cam1", "evt_stat_dwell_cam1_late"}
    assert rules == {"evt_rule_dwell_cam1", "evt_rule_wrong_way_cam1"}


@pytest.mark.issue(327)
@pytest.mark.parametrize("route", ["list", "feed"])
def test_42_111_without_detector_every_event_is_returned(conn, client, route):
    events = stored_filter_events(conn)

    # including the event loaded before #158, whose detector is null
    assert filtered(client, route) == set(events)


@pytest.mark.issue(327)
@pytest.mark.parametrize("value", ["manual", "Rule", ""])
@pytest.mark.parametrize("route", ["/events", "/events/feed"])
def test_42_112_other_detector_value_is_422(conn, client, route, value):
    stored_filter_events(conn)

    assert client.get(route, params={"detector": value}).status_code == 422
    # as an invalid camera_id does
    assert client.get(route, params={"camera_id": "x"}).status_code == 422


SPRINT_2_FILES = [
    "long_dwell.rule.jsonl",
    "forbidden_zone.rule.jsonl",
    "long_dwell.statistical.jsonl",
]


def load_sprint_2(conn, derived, names=SPRINT_2_FILES):
    """Load the detector files as the loader finds them, keyed by event_id."""
    folder = derived / "micro_event"
    folder.mkdir(parents=True, exist_ok=True)
    supplied = {}
    for name in names:
        source = CONTRACT_DATA / name
        (folder / name).write_bytes(source.read_bytes())
        event = json.loads(source.read_text())
        supplied[event["event_id"]] = event
    step(conn, derived, log=lambda _: None)
    return supplied


@pytest.mark.issue(326)
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("name", SPRINT_2_FILES)
def test_42_113_sprint_2_events_are_served_as_written(
    conn, client, tmp_path, name, route
):
    [(event_id, supplied)] = load_sprint_2(conn, tmp_path / "derived", [name]).items()

    body = shown(client, route, event_id)

    # every key the detector wrote comes back unchanged
    assert {key: body.get(key) for key in supplied} == supplied
    assert "source_file" not in body


@pytest.mark.issue(326)
def test_42_114_sprint_2_events_survive_restart_and_reload(conn, test_url, tmp_path):
    import os

    derived = tmp_path / "derived"
    supplied = load_sprint_2(conn, derived)
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        before = client.get("/events").json()["events"]
    assert {e["event_id"] for e in before} == set(supplied)

    # the loader reads every file again from the start
    conn.execute("TRUNCATE load_progress")
    for path in (derived / "micro_event").iterdir():
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    step(conn, derived, log=lambda _: None)

    assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == 3
    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        assert client.get("/events").json()["events"] == before
        for event_id, event in supplied.items():
            body = client.get(f"/events/{event_id}").json()
            assert {key: body.get(key) for key in event} == event


STATUSES = json.loads((DATA.parent / "ct1/camera-status/statuses.json").read_text())


def write_status(status_dir, camera_id, name, age_s=0.0, suffix=""):
    """A status file as capture writes it, last written age_s ago; suffix
    ".frames" gives the frame connection's file (#600)."""
    from datetime import datetime, timedelta, timezone

    written = datetime.now(timezone.utc) - timedelta(seconds=age_s)
    body = {
        "camera_id": camera_id,
        **STATUSES[name],
        "updated_at": written.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    status_dir.mkdir(parents=True, exist_ok=True)
    (status_dir / f"{camera_id}{suffix}.json").write_text(json.dumps(body))


def camera_health(test_url, tmp_path, monkeypatch):
    """GET /health/cameras for cameras 7 and 9, as {camera_id: entry}, in order."""
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.setenv("STATUS_DIR", str(tmp_path / "status"))
    app = create_app(dsn=test_url, clips_dir=tmp_path, video_dir=tmp_path / "video")
    with TestClient(app) as client:
        response = client.get("/health/cameras")
    assert response.status_code == 200, response.text
    body = response.json()
    if isinstance(body, dict):  # a list under one key
        [body] = [value for value in body.values() if isinstance(value, list)]
    assert [entry["camera_id"] for entry in body] == [7, 9]  # ordered by camera_id
    return {entry["camera_id"]: entry for entry in body}


@pytest.mark.issue(324)
def test_42_123_health_cameras_reports_every_camera(test_url, tmp_path, monkeypatch):
    for camera_id in [7, 9]:
        write_status(tmp_path / "status", camera_id, "connected")
        buffer_segment(tmp_path / "video", camera_id, age_s=0)

    cameras = camera_health(test_url, tmp_path, monkeypatch)

    for entry in cameras.values():
        assert entry["metadata"] == {
            "ok": True,
            "since": STATUSES["connected"]["since"],
            "reason": None,
            "http_status": None,
        }
        assert entry["video"]["ok"] is True
        assert 0 <= entry["video"]["age_s"] <= 5


@pytest.mark.issue(324)
@pytest.mark.parametrize(
    "case, ok, reason",
    [
        ("refused", False, "refused"),
        ("no-file", False, "no_status"),
        ("stale", False, "stale"),  # last written 20 s ago
        ("recent", True, None),  # last written 10 s ago
        ("stopped-old", False, "stopped"),  # a clean stop, last written 20 s ago
    ],
)
def test_42_124_metadata_not_delivering_and_why(
    test_url, tmp_path, monkeypatch, case, ok, reason
):
    write_status(tmp_path / "status", 7, "connected")
    if case == "refused":
        write_status(tmp_path / "status", 9, "refused")
    elif case == "stopped-old":
        write_status(tmp_path / "status", 9, "stopped", age_s=20)
    elif case != "no-file":
        write_status(
            tmp_path / "status", 9, "connected", age_s=20 if case == "stale" else 10
        )

    cameras = camera_health(test_url, tmp_path, monkeypatch)

    metadata = cameras[9]["metadata"]
    assert (metadata["ok"], metadata["reason"]) == (ok, reason)
    if case in ("refused", "stopped-old"):  # the file's own state
        assert metadata["since"] == STATUSES[reason]["since"]
    assert metadata["http_status"] == (401 if case == "refused" else None)
    assert cameras[7]["metadata"]["ok"] is True


@pytest.mark.issue(324)
@pytest.mark.parametrize("video", ["old", "none"])
def test_42_125_video_not_delivering(test_url, tmp_path, monkeypatch, video):
    for camera_id in [7, 9]:
        write_status(tmp_path / "status", camera_id, "connected")
    buffer_segment(tmp_path / "video", 7, age_s=0)
    if video == "old":
        buffer_segment(tmp_path / "video", 9, age_s=6)

    cameras = camera_health(test_url, tmp_path, monkeypatch)

    assert cameras[9]["video"]["ok"] is False
    if video == "old":
        assert 5.5 <= cameras[9]["video"]["age_s"] <= 7.5
    else:
        assert cameras[9]["video"]["age_s"] is None
    assert cameras[7]["video"]["ok"] is True


@pytest.mark.issue(600)
@pytest.mark.parametrize(
    "case, ok, reason",
    [
        ("connected", True, None),
        ("frame_timeout", False, "frame_timeout"),
        ("no-file", False, "no_status"),
        ("stale", False, "stale"),  # last written 20 s ago
        ("stopped-old", False, "stopped"),
    ],
)
def test_46_351_frames_entry_reads_the_frame_status(
    test_url, tmp_path, monkeypatch, case, ok, reason
):
    for camera_id in [7, 9]:
        write_status(tmp_path / "status", camera_id, "connected")
    if case == "stale":
        write_status(tmp_path / "status", 7, "connected", age_s=20, suffix=".frames")
    elif case == "stopped-old":
        write_status(tmp_path / "status", 7, "stopped", age_s=20, suffix=".frames")
    elif case != "no-file":
        write_status(tmp_path / "status", 7, case, suffix=".frames")

    cameras = camera_health(test_url, tmp_path, monkeypatch)

    frames = cameras[7]["frames"]
    assert set(frames) == {"ok", "since", "reason", "http_status"}
    assert (frames["ok"], frames["reason"], frames["http_status"]) == (ok, reason, None)
    if case in ("connected", "frame_timeout", "stopped-old"):
        assert frames["since"] == STATUSES[reason or "connected"]["since"]
    if case == "no-file":
        assert frames["since"] is None
    # the track status is untouched, and a camera without the topic has none
    assert cameras[7]["metadata"]["ok"] is True
    assert cameras[9]["frames"] is None


def storage_health(test_url, tmp_path, monkeypatch, level):
    """GET /health/storage with disk_usage answering the level of
    disk-usage.json, and the folder it was asked about."""
    usage = json.loads((DATA / "disk-usage.json").read_text())
    asked = []

    def disk_usage(path):
        asked.append(Path(path))
        return SimpleNamespace(total=usage["total"], **usage[level])

    monkeypatch.setattr(shutil, "disk_usage", disk_usage)
    # no clip yet, so the clip folder does not exist
    app = create_app(dsn=test_url, clips_dir=tmp_path / "clips")
    with TestClient(app) as client:
        return client.get("/health/storage"), usage, asked


@pytest.mark.issue(1262)
def test_49_ct1_23_storage_health_reports_the_volume_and_the_database(
    test_url, tmp_path, monkeypatch
):
    response, usage, asked = storage_health(
        test_url, tmp_path, monkeypatch, "below_warning"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["data"] == {
        "used_bytes": usage["below_warning"]["used"],
        "total_bytes": usage["total"],
        "percent": usage["below_warning"]["percent"],
    }
    assert isinstance(body["database_bytes"], int) and body["database_bytes"] > 0
    assert asked == [tmp_path]  # the clip folder's volume


@pytest.mark.issue(1262)
def test_49_ct1_24_storage_health_warns_from_80_percent(
    test_url, tmp_path, monkeypatch
):
    response, usage, _ = storage_health(test_url, tmp_path, monkeypatch, "at_warning")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "full"
    assert body["data"]["percent"] == usage["at_warning"]["percent"]
    assert body["database_bytes"] > 0
