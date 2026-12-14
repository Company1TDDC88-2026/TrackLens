"""W-T 41-20: the 60-second smoke schedule can be verified without running services.
W-T 41-224: the replay guard allows CI runs only on main and in MRs targeting main.
W-T 46-458–459: the nightly ten-minute stream is deterministic and replays at its
recorded rate with the hallway rule (#661).
W-T 49-QA-1–4: the stream's load options (#1193). They are nightly checks of
nightly test data, so they run only in the nightly pipeline (--run-nightly).
W-T 49-QA-12–15: the replay's frames and extra detectors with
REPLAY_ALL_DETECTORS (#1194), also nightly checks.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from tests.ci import deploy
from tests.ci.deploy import (
    REPLAY_SPEED,
    RULE,
    RUN_S,
    SOURCE,
    camera_configs,
    cameras_plan,
    check_detectors,
    frame_plan,
    prepare_detectors,
    replay_plan,
    settings,
    stamp,
    start_detectors,
    stop,
    wait_for,
)

pytestmark = pytest.mark.issue(118)


@pytest.mark.issue(172)
def test_41_20_smoke_preserves_track_timing_and_unique_track_ids(tmp_path, monkeypatch):
    start = 1790600000
    messages, events, plan = replay_plan(start)
    original = [json.loads(line) for line in SOURCE.read_text().splitlines()]
    origin = stamp(original[0]["params"]["timestamp"])
    offsets = [
        (stamp(item["params"]["timestamp"]) - origin).total_seconds()
        for item in original
    ]
    scheduled = [item[0] for item in messages]
    assert len(messages) == plan["input_count"] == 24
    assert scheduled == sorted(scheduled)
    assert scheduled[0] == start
    assert scheduled[-1] < start + RUN_S
    assert scheduled == [start + offset / REPLAY_SPEED for offset in offsets]
    ids = [item[1]["params"]["data"]["id"] for item in messages]
    assert len(set(ids)) == len(ids)
    assert len(plan["first_cycle_human_events"]) == 3
    assert len(plan["human_event_ids"]) == 3
    assert len(set(event["event_id"] for event in events)) == len(events)
    assert all(
        start - 30 < stamp(event["event_time"]).timestamp() < start + RUN_S
        for event in events
    )

    for (_, message, _), source in zip(messages, original):
        shifted_track = message["params"]["data"]
        original_track = source["params"]["data"]
        received = stamp(message["params"]["timestamp"])
        original_received = stamp(source["params"]["timestamp"])
        for field in ("start_time", "end_time"):
            assert received - stamp(shifted_track[field]) == (
                original_received - stamp(original_track[field])
            )

    # Validate the frozen rule events through the same records boundary as CI.
    # replay_plan must never derive its expected events from the detector.
    watched = watch_offline(tmp_path, monkeypatch, messages)
    assert watched["records"] == 24
    assert not watched["rejections"]
    assert watched["processed"] == 24
    assert watched["events"] == events
    assert watched["processed_again"] == 0


ROOT = Path(__file__).resolve().parents[4]
TEN_MINUTES = ROOT / "tests/data/simulations_data/nightly/ten-minute-hallway"
REPLAY_CAMERA = ROOT / "tests/data/samples_data/replay/camera.json"
STREAM_SHA256 = (
    ROOT / "tests/data/expected_results/nightly/ten-minute-hallway-stream.sha256"
)


def watch_offline(tmp_path, monkeypatch, messages, camera_path=REPLAY_CAMERA):
    """Run the replay's messages through the records follower and watcher once."""
    from company1.config import load_camera_config
    from company1.derivation.watch import step
    from company1.ingestion.raw_store import append
    from company1.ingestion.records import follow, read_records
    from company1.rules.config import ConfigurationStore

    camera = load_camera_config(camera_path)
    assert set(camera.capture_topics) == {
        message["params"]["topic"] for _, message, _ in messages
    }, "replay camera topics must match the supplied metadata"
    raw, records, out = (tmp_path / name for name in ("raw", "records", "derived"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    store = ConfigurationStore()
    rule = json.loads(RULE.read_text())
    rule.pop("camera_id")
    store.save(camera.camera_id, "wrong_direction", rule)
    for _, message, _ in messages:
        append(
            raw, camera.host, json.dumps(message), stamp(message["params"]["timestamp"])
        )
    follow(raw, records, [camera], once=True)
    watched = {
        "records": len(list(read_records(records, camera.camera_id, 1))),
        "rejections": list(
            (records / f"{camera.camera_id}/rejections/v1").glob("*.jsonl")
        ),
        "processed": step(records, out, camera.camera_id, store, log=lambda _: None),
    }
    watched["events"] = [
        json.loads(line)
        for path in sorted((out / "micro_event").glob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]
    watched["processed_again"] = step(
        records, out, camera.camera_id, store, log=lambda _: None
    )
    return watched


def generate_ten_minutes(out, *options, check=True):
    return subprocess.run(
        [sys.executable, str(TEN_MINUTES / "generate.py"), "--out", str(out), *options],
        cwd=ROOT,
        check=check,
        capture_output=True,
        text=True,
    )


def ten_minutes(out, *options):
    generate_ten_minutes(out, *options)
    return out / "stream.jsonl", out / "expected-events.json"


def read_stream(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.mark.issue(661)
def test_46_458_ten_minute_stream_is_deterministic_and_complete(tmp_path):
    stream, expected = ten_minutes(tmp_path / "first")
    again = ten_minutes(tmp_path / "second")
    assert [stream.read_bytes(), expected.read_bytes()] == [
        path.read_bytes() for path in again
    ]

    messages = [json.loads(line) for line in stream.read_text().splitlines()]
    tracks = [message["params"]["data"] for message in messages]
    assert len(tracks) == 120
    assert len({track["id"] for track in tracks}) == 120
    assert {message["params"]["topic"] for message in messages} == {
        "com.axis.scene.object_track.v1"
    }
    # one track ends every 5 s, all within 600 s of camera time
    ends = [stamp(track["end_time"]) for track in tracks]
    assert {(b - a).total_seconds() for a, b in zip(ends, ends[1:])} == {5}
    assert (ends[-1] - stamp(tracks[0]["start_time"])).total_seconds() <= 600
    arrivals = [stamp(message["params"]["timestamp"]) for message in messages]
    assert (arrivals[-1] - arrivals[0]).total_seconds() < 600

    events = json.loads(expected.read_text())
    assert len(events) == 30
    assert [event["object_track_id"] for event in events] == [
        track["id"] for track in tracks[3::4]
    ]
    assert {(e["event_type"], e["detector"], e["class_type"]) for e in events} == {
        ("wrong_direction", "rule", "Human")
    }


@pytest.mark.issue(661)
def test_46_459_ten_minute_stream_replays_at_its_recorded_rate_with_the_rule(
    tmp_path, monkeypatch
):
    stream, expected = ten_minutes(tmp_path / "stream")
    monkeypatch.setenv("REPLAY_RUN_S", "600")
    monkeypatch.setenv("REPLAY_SPEED", "1")
    monkeypatch.setenv("REPLAY_SOURCE", str(stream))
    monkeypatch.setenv("REPLAY_EXPECTED", str(expected))
    start = 1790600000
    messages, events, plan = replay_plan(start)

    original = [json.loads(line) for line in stream.read_text().splitlines()]
    origin = stamp(original[0]["params"]["timestamp"])
    offsets = [
        (stamp(item["params"]["timestamp"]) - origin).total_seconds()
        for item in original
    ]
    assert len(messages) == plan["input_count"] == 120
    assert plan["duration_s"] == 600
    assert [item[0] for item in messages] == [start + offset for offset in offsets]
    assert messages[-1][0] < start + 600
    assert len(plan["human_event_ids"]) == len(plan["all_event_ids"]) == 30

    watched = watch_offline(tmp_path, monkeypatch, messages)
    assert watched["records"] == watched["processed"] == 120
    assert not watched["rejections"]
    assert watched["events"] == events
    assert watched["processed_again"] == 0


@pytest.mark.issue(1193)
@pytest.mark.nightly
def test_49_qa_1_default_options_keep_the_ten_minute_stream(tmp_path):
    stream, expected = ten_minutes(tmp_path / "default")
    explicit = ten_minutes(
        tmp_path / "explicit",
        *("--tracks-per-s", "0.2", "--cameras", "1", "--run-s", "600"),
    )
    assert [stream.read_bytes(), expected.read_bytes()] == [
        path.read_bytes() for path in explicit
    ]
    # the stream the performance suite replayed before the load options existed
    assert (
        hashlib.sha256(stream.read_bytes()).hexdigest()
        == STREAM_SHA256.read_text().split()[0]
    )
    assert sorted(path.name for path in stream.parent.iterdir()) == [
        "camera-1.json",
        "expected-events.json",
        "stream.jsonl",
    ]
    assert json.loads((stream.parent / "camera-1.json").read_text()) == json.loads(
        REPLAY_CAMERA.read_text()
    )
    assert len(json.loads(expected.read_text())) == 30


@pytest.mark.issue(1193)
@pytest.mark.nightly
def test_49_qa_2_tracks_per_second_and_run_length_set_the_load(tmp_path):
    stream, expected = ten_minutes(
        tmp_path / "load", "--tracks-per-s", "2", "--run-s", "30"
    )
    messages = read_stream(stream)
    tracks = [message["params"]["data"] for message in messages]
    # a track starts every 0.5 s and arrives 4.3 s later, before the 30 s end
    assert len(tracks) == 52
    starts = [stamp(track["start_time"]) for track in tracks]
    assert {(b - a).total_seconds() for a, b in zip(starts, starts[1:])} == {0.5}
    arrivals = [stamp(message["params"]["timestamp"]) for message in messages]
    assert (arrivals[-1] - starts[0]).total_seconds() < 30
    assert len({track["id"] for track in tracks}) == 52

    events = json.loads(expected.read_text())
    assert [event["object_track_id"] for event in events] == [
        track["id"] for track in tracks[3::4]
    ]


@pytest.mark.issue(1193)
@pytest.mark.nightly
def test_49_qa_3_every_camera_gets_a_stream_config_and_its_events(
    tmp_path, monkeypatch
):
    from company1.config import load_cameras

    out = tmp_path / "cameras"
    generate_ten_minutes(out, "--cameras", "3", "--tracks-per-s", "1", "--run-s", "60")
    configs = [out / f"camera-{camera_id}.json" for camera_id in (1, 2, 3)]
    cameras = load_cameras(",".join(str(path) for path in configs))
    assert [camera.camera_id for camera in cameras] == [1, 2, 3]
    assert [camera.host for camera in cameras] == [
        "hallway-camera.invalid",
        "hallway-camera-2.invalid",
        "hallway-camera-3.invalid",
    ]
    streams = [out / "stream.jsonl", out / "stream-2.jsonl", out / "stream-3.jsonl"]
    assert sorted(path.name for path in out.glob("stream*.jsonl")) == sorted(
        path.name for path in streams
    )
    expected = json.loads((out / "expected-events.json").read_text())
    ids = set()
    for camera, config, stream in zip(cameras, configs, streams):
        messages = read_stream(stream)
        ids |= {message["params"]["data"]["id"] for message in messages}
        events = [e for e in expected if e["camera_id"] == camera.camera_id]
        assert len(messages) == 56
        assert len(events) == 14
        # the expected events are the ones the watcher derives from this camera
        watched = watch_offline(
            tmp_path / f"watch-{camera.camera_id}",
            monkeypatch,
            [(None, message, None) for message in messages],
            config,
        )
        assert watched["records"] == watched["processed"] == 56
        assert not watched["rejections"]
        assert watched["events"] == events
    assert len(ids) == 3 * 56
    assert len(expected) == 3 * 14


@pytest.mark.issue(1193)
@pytest.mark.nightly
@pytest.mark.parametrize(
    ("option", "value"),
    [
        (option, value)
        for option in ("--tracks-per-s", "--cameras", "--run-s")
        for value in ("0", "-1", "abc")
    ]
    + [("--cameras", "1.5"), ("--run-s", "inf"), ("--run-s", "4")],
)
def test_49_qa_4_invalid_load_options_exit_with_code_2(tmp_path, option, value):
    result = generate_ten_minutes(tmp_path / "out", option, value, check=False)
    assert result.returncode == 2
    assert f"argument {option}:" in result.stderr
    assert not (tmp_path / "out").exists()


SITE_GENERATOR = ROOT / "tests/data/simulations_data/nightly/synthetic-site/generate.py"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """1.2 h of the synthetic site with one Forbidden zone and one Man down.

    Man down's size 3 lies at box ratio p2 / 3, about 0.7, under the default
    lying threshold 0.8; size 4 puts the walker in the forbidden rows.
    """
    out = tmp_path_factory.mktemp("synthetic-site") / "site"
    subprocess.run(
        [sys.executable, str(SITE_GENERATOR), "--out", str(out), "--days", "0.05"]
        + ["--inject", "forbidden_zone:4,man_down:3"],
        check=True,
    )
    return out


def without_timestamps(message):
    params = {key: value for key, value in message["params"].items()}
    params.pop("timestamp")
    params["data"] = {
        key: value for key, value in params["data"].items() if key != "timestamp"
    }
    return {**message, "params": params}


@pytest.mark.issue(1194)
@pytest.mark.nightly
def test_49_qa_12_frames_are_paced_like_track_updates(site, monkeypatch):
    monkeypatch.setenv("REPLAY_SITE", str(site))
    monkeypatch.setenv("REPLAY_SPEED", "2")
    monkeypatch.setenv("REPLAY_RUN_S", "30")
    start = 1790600000
    planned = frame_plan(start, 1)
    source = [
        json.loads(line)
        for path in sorted((site / "frames/1").iterdir())
        for line in path.read_text().splitlines()
    ]
    origin = stamp(source[0]["params"]["timestamp"])
    # 10 frames per second of site time; 60 s of it fit in 30 s at speed 2
    assert len(planned) == 600
    for (scheduled, line), original in zip(planned, source):
        message = json.loads(line)
        arrival = stamp(original["params"]["timestamp"])
        assert scheduled == start + (arrival - origin).total_seconds() / 2
        assert stamp(message["params"]["timestamp"]).timestamp() == pytest.approx(
            scheduled, abs=1e-6
        )
        # the frame keeps its time before arrival; nothing else changes
        assert stamp(message["params"]["timestamp"]) - stamp(
            message["params"]["data"]["timestamp"]
        ) == arrival - stamp(original["params"]["data"]["timestamp"])
        assert without_timestamps(message) == without_timestamps(original)
    assert any(
        "track_events" in json.loads(line)["params"]["data"] for _, line in planned
    )


@pytest.mark.issue(1194)
@pytest.mark.nightly
def test_49_qa_13_detectors_start_detect_and_stop(site, tmp_path, monkeypatch):
    monkeypatch.setattr(deploy, "REPORTS", tmp_path / "reports")
    deploy.REPORTS.mkdir()
    base, empty = tmp_path / "run", tmp_path / "no-baseline"
    rules, records, derived = (base / name for name in ("rules", "records", "derived"))
    for path in (empty, records, derived):
        path.mkdir(parents=True)
    env = {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "RULES_DIR": str(rules),
        "RECORDS_DIR": str(records),
        "DERIVED_DIR": str(derived),
        **prepare_detectors(base, site, empty, REPLAY_CAMERA, rules),
    }
    shutil.copytree(site / "frames/1", Path(env["FRAMES_DIR"]) / "1")
    processes = []

    def start(name, command):
        with (deploy.REPORTS / f"deploy-{name}.log").open("w") as log:
            processes.append(
                subprocess.Popen(
                    command,
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            )
        return processes[-1]

    def published(event_type):
        path = derived / "micro_event" / f"{event_type}.rule.jsonl"
        return (
            [json.loads(line) for line in path.read_text().splitlines()]
            if path.exists()
            else []
        )

    labels = {
        label["type"]: label for label in json.loads((site / "labels.json").read_text())
    }
    detectors = start_detectors(start, records, derived)
    try:
        assert list(detectors) == ["frame-rules", "statistical"]
        wait_for(
            lambda: (
                check_detectors(detectors)
                or all(published(event_type) for event_type in labels)
            ),
            60,
            "the injected Forbidden zone and Man down were not detected",
        )
        check_detectors(detectors)  # the statistical run has no baseline and goes on
    finally:
        stop(processes)
    assert all(process.returncode is not None for process in processes)
    for event_type, label in labels.items():
        for event in published(event_type):
            assert (
                stamp(label["start"])
                <= stamp(event["event_time"])
                <= stamp(label["end"])
            )


@pytest.mark.issue(1194)
@pytest.mark.nightly
def test_49_qa_14_a_detector_that_exits_fails_the_replay_with_its_log(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(deploy, "REPORTS", tmp_path)
    with (tmp_path / "deploy-man-down.log").open("w") as log:
        exited = subprocess.Popen(
            [sys.executable, "-c", "print('no camera image'); raise SystemExit(3)"],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    exited.wait()
    running = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    try:
        check_detectors({"frame-rules": running})
        with pytest.raises(
            RuntimeError, match=r"man-down exited with 3(?s:.*)no camera image"
        ):
            check_detectors({"frame-rules": running, "man-down": exited})
    finally:
        stop([running])


@pytest.mark.issue(1194)
@pytest.mark.nightly
@pytest.mark.parametrize(
    ("value", "all_detectors"),
    [(None, False), ("", False), ("0", False), ("true", False), ("1", True)],
)
def test_49_qa_15_only_replay_all_detectors_1_starts_the_other_detectors(
    monkeypatch, value, all_detectors
):
    if value is None:
        monkeypatch.delenv("REPLAY_ALL_DETECTORS", raising=False)
    else:
        monkeypatch.setenv("REPLAY_ALL_DETECTORS", value)
    assert settings()["all_detectors"] is all_detectors


@pytest.mark.issue(1195)
@pytest.mark.nightly
def test_49_qa_20_every_camera_is_replayed_under_its_host(tmp_path, monkeypatch):
    from company1.config import load_cameras

    out = tmp_path / "hallway"
    generate_ten_minutes(out, "--cameras", "3", "--run-s", "60")
    monkeypatch.delenv("REPLAY_CAMERAS", raising=False)
    assert camera_configs() == [deploy.CAMERA]
    for name, value in (
        ("REPLAY_SOURCE", out / "stream.jsonl"),
        ("REPLAY_EXPECTED", out / "expected-events.json"),
        ("REPLAY_RUN_S", "60"),
        ("REPLAY_SPEED", "1"),
        ("REPLAY_CAMERAS", "3"),
    ):
        monkeypatch.setenv(name, str(value))
    cameras = load_cameras(",".join(str(path) for path in camera_configs()))
    assert [camera.camera_id for camera in cameras] == [1, 2, 3]
    start = 1790600000
    messages, events, plan = cameras_plan(start, cameras)
    expected = json.loads((out / "expected-events.json").read_text())
    assert len(events) == len(expected) == plan["input_count"] // 4
    assert (
        plan["input_count"]
        == len(messages)
        == 3 * len(read_stream(out / "stream.jsonl"))
    )
    assert [item[0] for item in messages] == sorted(item[0] for item in messages)
    for camera in cameras:
        own = [item for item in messages if item[3] == camera.host]
        planned, camera_events, part = replay_plan(start, camera.camera_id)
        # the camera's own stream, scheduled as one camera alone
        assert [item[:3] for item in own] == planned
        assert [event["camera_id"] for event in camera_events] == [
            camera.camera_id
        ] * len(camera_events)
        assert len(camera_events) == len(
            [event for event in expected if event["camera_id"] == camera.camera_id]
        )
        assert set(part["human_event_ids"]) <= set(plan["human_event_ids"])
    assert len(set(plan["all_event_ids"])) == len(expected)

    # the detectors get every camera, each with its site image and its rules
    site = tmp_path / "site"
    subprocess.run(
        [sys.executable, str(SITE_GENERATOR), "--out", str(site)]
        + ["--cameras", "3", "--days", "0.001", "--frame-rate", "1"],
        check=True,
    )
    baseline, base, rules = (tmp_path / name for name in ("base-in", "run", "rules"))
    baseline.mkdir()
    base.mkdir()
    env = prepare_detectors(
        base, site, baseline, ",".join(str(p) for p in camera_configs()), rules
    )
    configured = load_cameras(env["CAMERA_CONFIG"])
    assert [(c.camera_id, c.host) for c in configured] == [
        (c.camera_id, c.host) for c in cameras
    ]
    for camera in configured:
        assert camera.image is not None
        assert sorted(
            path.name for path in (rules / "default" / str(camera.camera_id)).iterdir()
        ) == ["forbidden_zone.json", "man_down.json"]


@pytest.mark.issue(1195)
@pytest.mark.nightly
def test_49_qa_20_the_video_fan_out_serves_every_camera():
    import socket
    import threading

    source = socket.create_server(("127.0.0.1", 0))
    source_port = source.getsockname()[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    stopping = threading.Event()
    payload = bytes(range(256)) * 64
    try:
        deploy.fan_out(source_port, port, stopping)
        clients = [socket.create_connection(("127.0.0.1", port)) for _ in range(3)]
        source.settimeout(10)
        upstream, _ = source.accept()
        time.sleep(0.5)  # let the relay accept the three clients
        upstream.sendall(payload)
        for client in clients:
            client.settimeout(5)
            received = b""
            while len(received) < len(payload):
                received += client.recv(65536)
            assert received == payload
            client.close()
        upstream.close()
    finally:
        stopping.set()
        source.close()


@pytest.mark.issue(171)
@pytest.mark.parametrize(
    ("pipeline", "allowed"),
    [
        (
            {
                "CI_PIPELINE_SOURCE": "merge_request_event",
                "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "main",
            },
            True,
        ),
        ({"CI_PIPELINE_SOURCE": "push", "CI_COMMIT_BRANCH": "main"}, True),
        ({"CI_PIPELINE_SOURCE": "push", "CI_COMMIT_BRANCH": "171-feature"}, False),
        (
            {
                "CI_PIPELINE_SOURCE": "merge_request_event",
                "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "release",
            },
            False,
        ),
    ],
    ids=["main-mr", "main-push", "branch-push", "other-mr"],
)
def test_41_224_replay_guard_allows_only_main_and_main_mrs(pipeline, allowed):
    env = {key: value for key, value in os.environ.items() if not key.startswith("CI")}
    env.update(CI="true", **pipeline)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/python/level1/verification/test_ci_live_signoff.py",
            "--run-replay",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    if allowed:
        assert result.returncode == 0, output
    else:
        assert result.returncode == pytest.ExitCode.USAGE_ERROR, output
        assert "smoke replay is restricted" in output
