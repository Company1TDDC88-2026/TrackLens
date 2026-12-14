"""Adapted from TrackLens 018a7232: isolated, paced replay of anonymized metadata.

No services, files or dependency imports are started at module import time.
The pytest Level 3 wrapper owns assertions and JUnit output.
"""

import copy
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
SOURCE = ROOT / "tests/data/samples_data/derivation/hallway-3-away-3-toward.jsonl"
EXPECTED = ROOT / "tests/data/expected_results/replay/hallway-rule-events.json"
RULE = ROOT / "tests/data/samples_data/replay/hallway-rule.json"
CAMERA = ROOT / "tests/data/samples_data/replay/camera.json"
SITE_GENERATOR = ROOT / "tests/data/simulations_data/nightly/synthetic-site/generate.py"
RUN_S = 60
REPLAY_SPEED = 5
# The replay starts at least this long after the browser is ready, and only
# once the buffer holds the first Human clip's pre-roll (#414). The clip
# service's CLIP_PRE_S and the buffer's VIDEO_SEGMENT_S keep their defaults here.
REPLAY_LEAD_S = 2
CLIP_PRE_S = 5
SEGMENT_S = 1
# the fields of the shared event id (data model 01, section 9.3)
ID_FIELDS = (
    "camera_id",
    "object_track_id",
    "event_type",
    "detector",
    "zone_id",
    "event_time",
    "schema_version",
    "config_version",
)


def settings():
    """The replay's length, speed and input, read when it is planned.

    The defaults are the merge replay's. The nightly performance suite (#661)
    sets REPLAY_RUN_S, REPLAY_SPEED, REPLAY_SOURCE and REPLAY_EXPECTED.
    REPLAY_ALL_DETECTORS=1 (#1194) also starts the frame rules, which run
    Man down too (#1265), and the statistical run, fed with the frames of a synthetic site (REPLAY_SITE,
    an output folder of synthetic-site/generate.py) and scored against the
    baselines in REPLAY_BASELINE.
    The nightly stress suite (#1195) also sets REPLAY_CAMERAS, the number of
    hallway cameras replayed (camera_configs), and REPLAY_UI_USERS, the number
    of UI users polling the event feed (poll_feed).
    """
    return {
        "run_s": int(os.environ.get("REPLAY_RUN_S", RUN_S)),
        "speed": float(os.environ.get("REPLAY_SPEED", REPLAY_SPEED)),
        "source": Path(os.environ.get("REPLAY_SOURCE", SOURCE)),
        "expected": Path(os.environ.get("REPLAY_EXPECTED", EXPECTED)),
        "all_detectors": os.environ.get("REPLAY_ALL_DETECTORS") == "1",
        "site": os.environ.get("REPLAY_SITE"),
        "baseline": os.environ.get("REPLAY_BASELINE"),
        "cameras": int(os.environ.get("REPLAY_CAMERAS", 1)),
        "ui_users": int(os.environ.get("REPLAY_UI_USERS", 0)),
    }


def stream(camera_id):
    """The track updates of one camera: REPLAY_SOURCE for camera 1, else the
    hallway generator's stream-<id>.jsonl beside it (#1195)."""
    source = settings()["source"]
    return source if camera_id == 1 else source.with_name(f"stream-{camera_id}.jsonl")


def camera_configs():
    """The replay cameras' config files (#1195): camera 1 is the replay camera,
    cameras 2..REPLAY_CAMERAS the hallway generator's camera-<id>.json."""
    replay = settings()
    return [CAMERA] + [
        replay["source"].with_name(f"camera-{camera_id}.json")
        for camera_id in range(2, replay["cameras"] + 1)
    ]


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def moved(value, delta):
    return (
        (stamp(value) + delta).isoformat(timespec="microseconds").replace("+00:00", "Z")
    )


def shifted(value, delta):
    if isinstance(value, dict):
        return {
            key: shifted(item, delta)
            if key in {"timestamp", "start_time", "end_time", "event_time"}
            or isinstance(item, (dict, list))
            else item
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [shifted(item, delta) for item in value]
    if isinstance(value, str) and value.startswith("2026-09-25T"):
        return moved(value, delta)
    return value


def wait_for(predicate, seconds, message):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.1)
    raise AssertionError(message)


def http_ok(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except (OSError, ValueError):
        return False


def cameras_delivering():
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:8000/health/cameras", timeout=2
        ) as response:
            return all(
                c["metadata"]["ok"] and c["video"]["ok"] for c in json.load(response)
            )
    except (OSError, ValueError):
        return False


def database_ready(dsn):
    import psycopg

    try:
        with psycopg.connect(dsn, connect_timeout=1):
            return True
    except psycopg.OperationalError:
        return False


def replay_plan(start_epoch, camera_id=1):
    """One camera's track updates, scheduled, with the expected events of
    that camera (#1195)."""
    from company1.store.event_id import event_id

    replay = settings()
    original = [json.loads(line) for line in stream(camera_id).read_text().splitlines()]
    origin = stamp(original[0]["params"]["timestamp"])
    messages = []
    all_events = []
    first_human = []
    golden = [
        event
        for event in json.loads(replay["expected"].read_text())
        if event["camera_id"] == camera_id
    ]
    for source in original:
        at = stamp(source["params"]["timestamp"])
        offset = (at - origin).total_seconds() / replay["speed"]
        if offset >= replay["run_s"]:
            continue
        delta = timedelta(seconds=start_epoch + offset - at.timestamp())
        message = shifted(copy.deepcopy(source), delta)
        old_id = message["params"]["data"]["id"]
        message["params"]["data"]["id"] = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"us001:0:{old_id}")
        )
        events = []
        for baseline in golden:
            if baseline["object_track_id"] != old_id:
                continue
            event = shifted(copy.deepcopy(baseline), delta)
            event["object_track_id"] = message["params"]["data"]["id"]
            event["event_id"] = event_id(**{key: event[key] for key in ID_FIELDS})
            events.append(event)
        all_events.extend(events)
        human_ids = [
            event["event_id"] for event in events if event["class_type"] == "Human"
        ]
        first_human.extend(human_ids)
        messages.append((start_epoch + offset, message, human_ids))
    human = sum(event["class_type"] == "Human" for event in golden)
    assert len(first_human) == human, (
        f"recording must contain {human} Human wrong-way events"
    )
    plan = {
        "first_cycle_human_events": first_human,
        "human_event_ids": [
            event["event_id"] for event in all_events if event["class_type"] == "Human"
        ],
        "all_event_ids": [event["event_id"] for event in all_events],
        "input_count": len(messages),
        "duration_s": replay["run_s"],
    }
    return messages, all_events, plan


def cameras_plan(start_epoch, cameras):
    """replay_plan of every camera, merged in time order (#1195). A message
    is (scheduled epoch, message, Human event ids, camera host)."""
    messages, events = [], []
    plan = {
        "first_cycle_human_events": [],
        "human_event_ids": [],
        "all_event_ids": [],
        "input_count": 0,
        "duration_s": settings()["run_s"],
    }
    for camera in cameras:
        planned, expected, part = replay_plan(start_epoch, camera.camera_id)
        messages += [(*item, camera.host) for item in planned]
        events += expected
        for key in ("first_cycle_human_events", "human_event_ids", "all_event_ids"):
            plan[key] += part[key]
        plan["input_count"] += part["input_count"]
    messages.sort(key=lambda item: item[0])
    return messages, events, plan


def frame_plan(start_epoch, camera_id):
    """The site's frames of one camera as [(scheduled epoch, line)] (#1194).

    A frame is scheduled like a track update: at its arrival's offset from the
    first frame divided by the speed. Its timestamps move to that time, so
    above speed 1 the frames' durations shrink by the speed.
    """
    replay = settings()
    frames = []
    origin = None
    for path in sorted((Path(replay["site"]) / "frames" / str(camera_id)).glob("*")):
        for line in path.read_text().splitlines():
            message = json.loads(line)
            params = message["params"]
            at = stamp(params["timestamp"])
            origin = origin or at
            offset = (at - origin).total_seconds() / replay["speed"]
            if offset >= replay["run_s"]:
                return frames
            delta = timedelta(seconds=start_epoch + offset - at.timestamp())
            params["timestamp"] = moved(params["timestamp"], delta)
            params["data"]["timestamp"] = moved(params["data"]["timestamp"], delta)
            frames.append(
                (start_epoch + offset, json.dumps(message, separators=(",", ":")))
            )
    return frames


def prepare_detectors(base, site, baseline, camera_config, rules):
    """Folders and settings of the frame rules, Man down and the statistical
    run under base (#1194), as the environment they add.

    BASELINE_DIR is a copy of baseline. camera_config is a CAMERA_CONFIG list
    (#1195); each camera config gets the site's image size of its camera,
    without which Man down and the frame rules skip the camera. Under rules,
    each camera's forbidden zone is the site's and Man down is on.
    """
    from company1.rules.config import (
        MAN_DOWN_SETTINGS,
        ConfigurationStore,
        load_defaults,
    )

    site = Path(site)
    shutil.copytree(baseline, base / "baselines")
    zone = json.loads((site / "distributions.json").read_text())["forbidden_zone"]
    store = ConfigurationStore()
    store.dir = Path(rules) / "default"
    # off by default; its other settings keep their defaults
    defaults = load_defaults("man_down")
    paths = []
    for path in str(camera_config).split(","):
        config = json.loads(Path(path).read_text())
        camera_id = config["camera_id"]
        config["image"] = json.loads((site / f"camera-{camera_id}.json").read_text())[
            "image"
        ]
        paths.append(base / f"camera-{camera_id}.json")
        paths[-1].write_text(json.dumps(config))
        store.save(
            camera_id,
            "forbidden_zone",
            {
                "grid_resolution": zone["grid_resolution"],
                "forbidden_cells": zone["cells"],
            },
        )
        store.save(
            camera_id,
            "man_down",
            {name: defaults[name]["default"] for name in MAN_DOWN_SETTINGS}
            | {"enabled": True},
        )
    return {
        "CAMERA_CONFIG": ",".join(str(path) for path in paths),
        "FRAMES_DIR": str(base / "frames"),
        "BASELINE_DIR": str(base / "baselines"),
        "DETECTOR_CONFIG_DIR": str(base / "statistics"),
    }


def start_detectors(start, records, derived):
    """The detectors staging runs next to watch (#1194), as {name: process}.
    The frame rules run Man down too (#1265)."""
    return {
        "frame-rules": start(
            "frame-rules", [sys.executable, "-m", "company1.derivation.frame_rules"]
        ),
        "statistical": start(
            "statistical",
            [
                sys.executable,
                "-m",
                "company1.derivation.statistical",
                "run",
                "--records",
                str(records),
                "--out",
                str(derived),
            ],
        ),
    }


def check_detectors(detectors):
    """A detector that exits during the replay fails it with its log."""
    for name, process in detectors.items():
        code = process.poll()
        if code is not None:
            log = (REPORTS / f"deploy-{name}.log").read_text(errors="replace")
            raise RuntimeError(f"{name} exited with {code}; its log:\n{log[-4000:]}")


def published_ids(derived):
    """Event ids in the files the loader reads from <derived>/micro_event/."""
    from company1.store.load import HOURLY, SNAPSHOT

    ids = set()
    for path in (derived / "micro_event").glob("*.jsonl"):
        if SNAPSHOT.fullmatch(path.name) or HOURLY.fullmatch(path.name):
            text = path.read_text()
            for line in text[: text.rfind("\n") + 1].splitlines():
                if line.strip():
                    ids.add(json.loads(line)["event_id"])
    return ids


def stop(processes):
    """Stop every process group, newest first, and wait for each."""
    for process in reversed(processes):
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for process in reversed(processes):
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def pre_roll_s():
    """Video the buffer must hold when the replay starts.

    A Human track arrives about 20 s after it began, so the earliest Human
    event lies before the replay start; its clip needs CLIP_PRE_S before that.
    Two and a half segments more: the earliest listed segment may not be in
    the clip, and the half keeps the clip start off a segment boundary, where
    a clip a millisecond short of CLIP_PRE_S still counts as ready.
    """
    _, events, _ = replay_plan(0)
    earliest = min(
        stamp(event["event_time"]).timestamp()
        for event in events
        if event["class_type"] == "Human"
    )
    return CLIP_PRE_S - earliest + 2.5 * SEGMENT_S


def fan_out(source_port, port, stopping):
    """Copy the video source on source_port to every client of port (#1195).

    The buffer records every camera from the one VIDEO_SOURCE, and ffmpeg's
    listen=1 serves one client. A client that falls 2 s behind is dropped; the
    buffer then connects again and joins the stream where it is.
    """
    import socket

    server = socket.create_server(("127.0.0.1", port))
    server.settimeout(0.1)
    clients = []
    lock = threading.Lock()

    def accept():
        with server:
            while not stopping.is_set():
                try:
                    client, _ = server.accept()
                except TimeoutError:
                    continue
                client.settimeout(2)
                with lock:
                    clients.append(client)

    def relay():
        end = time.monotonic() + 10
        while True:
            try:
                upstream = socket.create_connection(("127.0.0.1", source_port))
                break
            except OSError:
                if time.monotonic() > end or stopping.wait(0.1):
                    return
        with upstream:
            upstream.settimeout(1)
            while not stopping.is_set():
                try:
                    chunk = upstream.recv(65536)
                except TimeoutError:
                    continue
                if not chunk:
                    return
                with lock:
                    for client in list(clients):
                        try:
                            client.sendall(chunk)
                        except OSError:
                            clients.remove(client)
                            client.close()

    for target in (accept, relay):
        threading.Thread(target=target, daemon=True).start()


def poll_feed(seen, stopping):
    """One UI user (#1195): polls GET /events/feed every 500 ms from the
    current cursor, as the UI does, and keeps the epoch ms at which each event
    id was first answered in seen, shared by every user."""
    api = "http://127.0.0.1:8000/events/feed"
    cursor = None
    while not stopping.wait(0.5):
        try:
            if cursor is None:
                with urllib.request.urlopen(f"{api}/cursor", timeout=2) as response:
                    cursor = json.load(response)["cursor"]
                continue
            with urllib.request.urlopen(f"{api}?after={cursor}", timeout=2) as response:
                feed = json.load(response)
        except (OSError, ValueError):
            continue
        now_ms = time.time() * 1000
        for event in feed["events"]:
            seen.setdefault(event["event_id"], now_ms)
        cursor = feed["cursor"]


def generate_site(out, *options):
    """An output folder of the synthetic site generator (#1196)."""
    subprocess.run(
        [sys.executable, str(SITE_GENERATOR), "--out", str(out), *options],
        cwd=ROOT,
        check=True,
    )
    return out


def build_baseline(normal, work):
    """The site's normal day, as the deployment guide builds a baseline: its
    records, then the Wrong way and Long dwell baselines of camera 1 over every
    hour, with the default statistics settings. Never a live BASELINE_DIR."""
    baselines = work / "baselines"
    (baselines / "1").mkdir(parents=True)
    env = {
        **os.environ,
        "CAMERA_CONFIG": str(normal / "camera-1.json"),
        "RAW_DIR": str(normal / "raw"),
        "RECORDS_DIR": str(work / "records"),
        "RULES_DIR": str(work / "rules"),
        "DETECTOR_CONFIG_DIR": str(work / "statistics"),
        "BASELINE_DIR": str(baselines),
    }
    python = [sys.executable, "-m"]
    subprocess.run(
        [*python, "company1.ingestion.records", "--once"], env=env, check=True
    )
    for event_type, name in (
        ("wrong_direction", "direction.json"),
        ("long_dwell", "track_duration_s.hourly.json"),
    ):
        subprocess.run(
            [*python, "company1.statistics.run", "baseline"]
            + ["--records", env["RECORDS_DIR"], "--camera", "1"]
            + ["--from", "2026-10-05T00", "--to", "2026-10-06T00"]
            + ["--dataset", "synthetic-site-seed-2", "--event-type", event_type]
            + ["--out", str(baselines / "1" / name)],
            env=env,
            check=True,
        )
    return baselines


def run():
    import psycopg

    from company1.config import load_cameras
    from company1.ingestion.capture import STATUS_REFRESH_S, Status
    from company1.ingestion.frame_buffer import append as append_frame
    from company1.ingestion.raw_store import append
    from company1.rules.config import ConfigurationStore
    from company1.video.segments import read as read_segments

    replay = settings()
    # The UI test expects only the planned wrong-way events, so it does not run
    # with every detector (#1194), whose other events it would also list.
    ui = not replay["all_detectors"]
    source_count = sum(
        len(stream(camera_id).read_text().splitlines())
        for camera_id in range(1, replay["cameras"] + 1)
    )
    REPORTS.mkdir(exist_ok=True)
    for name in (
        "browser-ready",
        "replay-done",
        "ui-observed.json",
        "replay-plan.json",
    ):
        (REPORTS / name).unlink(missing_ok=True)
    dsn = os.environ["DATABASE_URL"]
    if not dsn.endswith("/tracklens_ci"):
        raise RuntimeError("deploy test requires the isolated tracklens_ci database")
    processes = []
    handles = []
    detectors = {}
    metrics = {"checks": {}}
    checks = metrics["checks"]
    with tempfile.TemporaryDirectory(prefix="tracklens-ci-") as temp:
        base = Path(temp)
        raw, records, rules, derived, video, clip_dir = (
            base / x for x in ("raw", "records", "rules", "derived", "video", "clips")
        )
        for path in (raw, records, rules, derived, video, clip_dir):
            path.mkdir()
        env = {
            **os.environ,
            "PYTHONUNBUFFERED": "1",
            "DATABASE_URL": dsn,
            "RAW_DIR": str(raw),
            "RECORDS_DIR": str(records),
            "RULES_DIR": str(rules),
            "DERIVED_DIR": str(derived),
            "VIDEO_BUFFER_DIR": str(video),
            "CLIPS_DIR": str(clip_dir),
            "STATUS_DIR": str(base / "status"),
            "CAMERA_CONFIG": ",".join(str(path) for path in camera_configs()),
            "CLIP_INTERVAL_S": "0.1",
            "VIDEO_KEEP_S": "120",
            "API_HOST": "127.0.0.1",
            "API_PORT": "8000",
            "CORS_ORIGINS": "http://127.0.0.1:4173",
        }
        if replay["all_detectors"]:
            env.update(
                prepare_detectors(
                    base,
                    replay["site"],
                    replay["baseline"],
                    env["CAMERA_CONFIG"],
                    rules,
                )
            )
            frames = Path(env["FRAMES_DIR"])
        cameras = load_cameras(env["CAMERA_CONFIG"])
        store = ConfigurationStore()
        store.dir = rules / "default"
        rule = json.loads(RULE.read_text())
        rule.pop("camera_id")
        for camera in cameras:
            store.save(camera.camera_id, "wrong_direction", rule)
        # capture is not started, so its status files are written here: the
        # replay's cameras are connected for GET /health/cameras (#325)
        statuses = [Status(env["STATUS_DIR"], camera.camera_id) for camera in cameras]
        for camera_status in statuses:
            camera_status.set(True)
        stop_status = threading.Event()

        def refresh_status():
            while not stop_status.wait(STATUS_REFRESH_S):
                for camera_status in statuses:
                    camera_status.write()

        threading.Thread(target=refresh_status, daemon=True).start()

        def start(name, command, cwd=ROOT):
            log = (REPORTS / f"deploy-{name}.log").open("w")
            handles.append(log)
            process = subprocess.Popen(
                command,
                cwd=cwd,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            processes.append(process)
            return process

        try:
            wait_for(lambda: database_ready(dsn), 30, "PostgreSQL did not start")
            subprocess.run(
                [str(Path(sys.executable).parent / "alembic"), "upgrade", "head"],
                cwd=ROOT,
                env=env,
                check=True,
                stdout=(REPORTS / "deploy-migrate.log").open("w"),
            )
            port = 18554
            # More cameras than one each record the source through fan_out.
            source_port = port + 1 if len(cameras) > 1 else port
            # Flush synthetic packets promptly: batching distorts the buffer
            # arrival timestamps relative to the encoded frame durations.
            start(
                "video-source",
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-re",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=size=320x180:rate=15",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-tune",
                    "zerolatency",
                    "-g",
                    "15",
                    "-f",
                    "mpegts",
                    "-flush_packets",
                    "1",
                    "-muxdelay",
                    "0",
                    "-muxpreload",
                    "0",
                    f"tcp://127.0.0.1:{source_port}?listen=1",
                ],
            )
            if source_port != port:
                fan_out(source_port, port, stop_status)
            env["VIDEO_SOURCE"] = f"tcp://127.0.0.1:{port}"
            start("buffer", [sys.executable, "-m", "company1.video.buffer"])
            start("records", [sys.executable, "-m", "company1.ingestion.records"])
            start("watch", [sys.executable, "-m", "company1.derivation.watch"])
            if replay["all_detectors"]:
                detectors = start_detectors(start, records, derived)
            start("loader", [sys.executable, "-m", "company1.store.load"])
            start("clips", [sys.executable, "-m", "company1.video.clips"])
            start("api", [sys.executable, "-m", "company1.api.app"])
            start(
                "ui",
                [
                    "npm",
                    "exec",
                    "--",
                    "vite",
                    "preview",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "4173",
                ],
                ROOT / "src/frontend",
            )
            wait_for(
                lambda: http_ok("http://127.0.0.1:8000/health"), 30, "API health failed"
            )
            wait_for(lambda: http_ok("http://127.0.0.1:4173/"), 30, "UI health failed")
            wait_for(
                lambda: http_ok("http://127.0.0.1:8000/health/video"),
                30,
                "video health failed",
            )
            wait_for(cameras_delivering, 30, "camera health failed")
            checks["deployment"] = "passed"
            # The UI users start from the feed's current end, before the replay.
            seen = {}
            stop_users = threading.Event()
            users = [
                threading.Thread(target=poll_feed, args=(seen, stop_users), daemon=True)
                for _ in range(replay["ui_users"])
            ]
            for user in users:
                user.start()

            plan_path = REPORTS / "replay-plan.json"
            ready_path, done_path = REPORTS / "browser-ready", REPORTS / "replay-done"
            observed_path = REPORTS / "ui-observed.json"
            if ui:
                browser_env = {
                    **env,
                    "CI": "true",
                    "TRACKLENS_UI_URL": "http://127.0.0.1:4173",
                    "TRACKLENS_REPLAY_PLAN": str(plan_path),
                    "TRACKLENS_BROWSER_READY": str(ready_path),
                    "TRACKLENS_REPLAY_DONE": str(done_path),
                    "TRACKLENS_UI_OBSERVED": str(observed_path),
                    "TRACKLENS_REPLAY_S": str(replay["run_s"]),
                    "PLAYWRIGHT_JUNIT_OUTPUT_FILE": str(REPORTS / "deployed-ui.xml"),
                    "PLAYWRIGHT_JSON_OUTPUT_FILE": str(
                        REPORTS / "deployed-ui-results.json"
                    ),
                }
                browser_log = (REPORTS / "deploy-browser.log").open("w")
                handles.append(browser_log)
                browser = subprocess.Popen(
                    ["npm", "run", "test:deployed"],
                    cwd=ROOT / "tests/frontend",
                    env=browser_env,
                    stdout=browser_log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                processes.append(browser)
                wait_for(ready_path.exists, 30, "browser did not become ready")
            # The browser reads the plan after it is ready, so the replay need
            # not wait a fixed time for the browser to start.
            segments = []

            def recording():
                segments[:] = read_segments(video / str(cameras[0].camera_id))
                return segments

            wait_for(recording, 30, "video buffer recorded nothing")
            start_epoch = max(
                time.time() + REPLAY_LEAD_S, segments[0].start + pre_roll_s()
            )
            messages, events, plan = cameras_plan(start_epoch, cameras)
            # A frame line takes the place of a track message, with None for
            # ids and its camera's id for the host.
            schedule = messages
            if replay["all_detectors"]:
                schedule = sorted(
                    messages
                    + [
                        (scheduled, line, None, camera.camera_id)
                        for camera in cameras
                        for scheduled, line in frame_plan(start_epoch, camera.camera_id)
                    ],
                    key=lambda item: item[0],
                )
            written = plan_path.with_suffix(".tmp")
            written.write_text(json.dumps(plan, indent=2))
            written.replace(plan_path)

            targets = {
                event["event_id"]: (
                    event["camera_id"],
                    stamp(event["event_time"]).timestamp() + 5,
                )
                for event in events
                if event["class_type"] == "Human"
            }
            measured = {event_id: {} for event_id in targets}
            stop_probe = threading.Event()

            def probe():
                with psycopg.connect(dsn, autocommit=True) as conn:
                    while not stop_probe.wait(0.1):
                        ends = {}
                        for camera in cameras:
                            latest = read_segments(video / str(camera.camera_id))
                            ends[camera.camera_id] = latest[-1].end if latest else 0
                        now_ms = time.time() * 1000
                        for event_id, (camera_id, target) in targets.items():
                            item = measured[event_id]
                            if ends[camera_id] >= target:
                                item.setdefault("video_complete_ms", now_ms)
                        for event_id, status, path in conn.execute(
                            "SELECT event_id, clip_status, clip_path FROM micro_event WHERE class_type='Human'"
                        ).fetchall():
                            item = measured.get(event_id)
                            if (
                                item is not None
                                and "ready_ms" not in item
                                and status in {"ready", "partial"}
                                and path
                                and http_ok(f"http://127.0.0.1:8000/{path}")
                            ):
                                item.setdefault("ready_ms", now_ms)

            thread = threading.Thread(target=probe, daemon=True)
            thread.start()
            input_lags = []
            schedule_lags = []  # track updates and frames
            try:
                with (REPORTS / "replay-inputs.jsonl").open("w") as inputs:
                    for scheduled, message, ids, target in schedule:
                        check_detectors(detectors)
                        delay = scheduled - time.time()
                        if delay > 0:
                            time.sleep(delay)
                        schedule_lags.append(max(0, time.time() - scheduled))
                        if ids is None:
                            append_frame(
                                frames,
                                target,
                                message,
                                datetime.now(timezone.utc),
                            )
                            continue
                        input_lags.append(max(0, time.time() - scheduled))
                        sent_ms = time.time() * 1000
                        append(
                            raw,
                            target,
                            json.dumps(message, separators=(",", ":")),
                            datetime.fromtimestamp(sent_ms / 1000, timezone.utc),
                        )
                        for event_id in ids:
                            measured[event_id]["input_ms"] = sent_ms
                            inputs.write(
                                json.dumps({"event_id": event_id, "input_ms": sent_ms})
                                + "\n"
                            )
                        inputs.flush()
                    end_epoch = start_epoch + replay["run_s"]
                    while time.time() < end_epoch:
                        check_detectors(detectors)
                        time.sleep(max(0, min(0.1, end_epoch - time.time())))
                load_duration_s = time.time() - start_epoch

                def loaded():
                    check_detectors(detectors)
                    with psycopg.connect(dsn) as conn:
                        stored = {
                            row[0]
                            for row in conn.execute("SELECT event_id FROM micro_event")
                        }
                    if not replay["all_detectors"]:
                        return stored == set(plan["all_event_ids"])
                    # Every detector's published events, not only the planned ones.
                    return set(plan["all_event_ids"]) | published_ids(derived) <= stored

                wait_for(loaded, 30, "some derived events were not stored")
                wait_for(
                    lambda: all("ready_ms" in item for item in measured.values()),
                    30,
                    "some Human clips were not playable",
                )
                try:
                    wait_for(
                        lambda: (
                            sum(
                                "heading " in line
                                for line in (REPORTS / "deploy-watch.log")
                                .read_text()
                                .splitlines()
                            )
                            == len(messages)
                        ),
                        10,
                        "watcher did not process every track",
                    )
                except AssertionError:
                    pass  # The capacity check below records the exact count.
                try:
                    # every event is stored now, so the next poll answers it
                    wait_for(
                        lambda: not users or set(targets) <= set(seen),
                        5,
                        "the UI users did not see every event",
                    )
                except AssertionError:
                    pass  # The latency check below records the missing ones.
                if ui:
                    done_path.write_text("done\n")
                    try:
                        browser.wait(timeout=60)
                    except subprocess.TimeoutExpired:
                        os.killpg(browser.pid, signal.SIGTERM)
                        try:
                            browser.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            os.killpg(browser.pid, signal.SIGKILL)
                            browser.wait()
            finally:
                stop_probe.set()
                stop_users.set()
                thread.join(timeout=5)
                for user in users:
                    user.join(timeout=5)
                (REPORTS / "replay-measurements.json").write_text(
                    json.dumps(measured, indent=2) + "\n"
                )

            observed = (
                json.loads(observed_path.read_text())
                if ui and observed_path.exists()
                else {}
            )
            if not ui and users:
                # Without the browser (#1195), an event is notified when a UI
                # user's poll first answers it, and its clip is available when
                # the probe could fetch it.
                observed = {
                    "notifications": seen,
                    "clip_available": {
                        event_id: item["ready_ms"]
                        for event_id, item in measured.items()
                        if "ready_ms" in item
                    },
                }
            with psycopg.connect(dsn) as conn:
                clip_rows = conn.execute(
                    "SELECT event_id, clip_status, clip_path, clip_start_time "
                    "FROM micro_event WHERE class_type = 'Human'"
                ).fetchall()
                if replay["all_detectors"]:
                    metrics["events_by_detector"] = {
                        f"{event_type}.{detector}": count
                        for event_type, detector, count in conn.execute(
                            "SELECT event_type, detector, count(*) FROM micro_event "
                            "GROUP BY event_type, detector "
                            "ORDER BY event_type, detector"
                        )
                    }
            clips_by_id = {row[0]: row[1:] for row in clip_rows}
            coverage = []
            coverage_measurements = metrics["offline_clip_coverage_measurements"] = []
            for event in events:
                if event["class_type"] != "Human":
                    continue
                status, path, start = clips_by_id.get(
                    event["event_id"], (None, None, None)
                )
                detail = {
                    "event_id": event["event_id"],
                    "clip_status": status,
                    "event_time": event["event_time"],
                    "clip_start_time": start.isoformat() if start else None,
                    "passed": False,
                }
                coverage_measurements.append(detail)
                if status != "ready" or not path or not start:
                    coverage.append(False)
                    continue
                event_epoch = stamp(event["event_time"]).timestamp()
                duration = float(
                    subprocess.run(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "format=duration",
                            "-of",
                            "csv=p=0",
                            str(clip_dir / Path(path).name),
                        ],
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip()
                )
                pre_s = event_epoch - start.timestamp()
                # Synthetic video is 15 fps; the final frame is quantized to 1/15 s.
                coverage.append(5 <= pre_s <= 6.5 and duration >= pre_s + 5 - 1 / 15)
                detail.update(
                    {
                        "pre_s": pre_s,
                        "duration_s": duration,
                        "post_s": duration - pre_s,
                        "passed": coverage[-1],
                    }
                )
            notification_s = [
                (observed["notifications"][event_id] - item["input_ms"]) / 1000
                for event_id, item in measured.items()
                if event_id in observed.get("notifications", {}) and "input_ms" in item
            ]
            # NFR-002 (#25) counts from the later of the video and the event's track.
            clip_s = [
                (
                    observed["clip_available"][event_id]
                    - max(item["video_complete_ms"], item["input_ms"])
                )
                / 1000
                for event_id, item in measured.items()
                if "video_complete_ms" in item
                and "input_ms" in item
                and event_id in observed.get("clip_available", {})
            ]
            watch_lines = (REPORTS / "deploy-watch.log").read_text().splitlines()
            processed = sum("heading " in line for line in watch_lines)
            metrics.update(
                {
                    "input_updates": len(messages),
                    "processed_updates": processed,
                    "load_duration_s": round(load_duration_s, 2),
                    "max_input_schedule_lag_s": round(max(input_lags), 3),
                    "max_schedule_lag_s": round(max(schedule_lags), 3),
                    "expected_events": len(events),
                    "human_events": len(plan["human_event_ids"]),
                    "notification_latency_s": notification_s,
                    "notification_max_s": max(notification_s, default=None),
                    "clip_latency_s": clip_s,
                    "clip_max_s": max(clip_s, default=None),
                    "offline_clip_coverage": coverage,
                    "offline_alignment_note": "Host-timed synthetic video; physical-camera alignment pending",
                }
            )
            if ui:
                checks["detection_and_ui"] = (
                    "passed"
                    if browser.returncode == 0
                    and set(observed.get("notifications", {}))
                    == set(plan["human_event_ids"])
                    else "browser replay failed"
                )
                browser_report = REPORTS / "deployed-ui-results.json"
                if browser_report.exists():
                    metrics["browser_results"] = json.loads(browser_report.read_text())
            checks["clip_coverage"] = (
                "passed"
                if len(coverage) == len(targets) and all(coverage)
                else "clip coverage failed"
            )
            metrics["measurements"] = measured
            metrics["ui_observed"] = observed
            checks["notification_latency"] = (
                "passed"
                if len(notification_s) == len(targets)
                and all(0 <= x <= 1 for x in notification_s)
                else "one or more notifications exceeded 1 s"
            )
            checks["clip_latency"] = (
                "passed"
                if len(clip_s) == len(targets) and all(0 <= x <= 2 for x in clip_s)
                else "one or more clips exceeded 2 s"
            )
            if not ui:
                checks["detection_and_ui"] = (
                    "skipped: no UI test with REPLAY_ALL_DETECTORS"
                )
                if not users:
                    for check in ("notification_latency", "clip_latency"):
                        checks[check] = (
                            "skipped: no UI test or UI users with REPLAY_ALL_DETECTORS"
                        )
            checks["processing_capacity"] = (
                "passed"
                if processed == len(messages)
                and len(messages) == source_count
                and load_duration_s >= replay["run_s"]
                and max(input_lags) <= 1
                else "dropped updates or smoke replay missed its schedule"
            )
        finally:
            stop_status.set()
            stop(processes)
            if detectors:
                metrics["detector_processes"] = {
                    name: process.returncode for name, process in detectors.items()
                }
            for handle in handles:
                handle.close()
    return metrics
