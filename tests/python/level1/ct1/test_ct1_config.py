"""Tests for #51 CT1: Camera configuration and runtime settings for ingestion,
and for the camera list of #317 CT1: FR-048 Capture every configured camera
into records.

Written before development (TDD); #51 and #317 are implemented, so their
tests are no longer marked xfail. The #317 tests start the processes
through their main functions, so they do not depend on the name of the parsing
function. 42-91 (the watcher refused several cameras) was removed when #321
made the watcher follow every camera. 42-126 (#324: STATUS_DIR in
.env.example) and 42-127 and 42-128 (#323: camera 2 is configured and listed)
are implemented. Imports of company1 stay inside the tests, so a missing
module fails the test instead of the whole test run.
"""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest
from tests.python.ct1_support import CAMERA_CONFIG, FRAME_CAMERA, ROOT, SECOND_CAMERA

SETTINGS = [
    "AXIS_USER",
    "AXIS_PASSWORD",
    "RAW_DIR",
    "VIDEO_BUFFER_DIR",
    "CAMERA_CONFIG",
]


@pytest.mark.issue(51)
def test_41_1_camera_config_gives_camera_channel_topics_and_host():
    from company1.config import load_camera_config

    camera = load_camera_config(CAMERA_CONFIG)

    # zones and thresholds in the same file belong to other teams; they are
    # ignored here, not rejected
    assert camera.version == "cfg-test-1"
    assert camera.camera_id == 7
    assert camera.host == "mock-camera.invalid"
    assert camera.channel_id == 1
    assert camera.capture_topics == [
        "com.axis.scene.frame.v1",
        "com.axis.scene.object_track.v1",
    ]


@pytest.mark.issue(51)
@pytest.mark.parametrize(
    "field", ["version", "camera_id", "host", "channel_id", "capture_topics"]
)
def test_41_2_camera_config_missing_a_field_is_rejected(tmp_path, field):
    from company1.config import load_camera_config

    config = json.loads(CAMERA_CONFIG.read_text())
    del config[field]
    path = tmp_path / f"without-{field}.json"
    path.write_text(json.dumps(config))

    with pytest.raises(ValueError, match=field):
        load_camera_config(path)


@pytest.mark.issue(51)
def test_41_3_camera_id_is_found_by_host():
    from company1.config import camera_id_for_host, load_camera_config

    cameras = [load_camera_config(CAMERA_CONFIG)]

    assert camera_id_for_host(cameras, "mock-camera.invalid") == 7
    assert camera_id_for_host(cameras, "other-camera.invalid") is None


@pytest.mark.issue(51)
def test_41_4_runtime_settings_come_from_the_environment(tmp_path):
    from company1.config import load_settings

    env = {
        "AXIS_USER": "fictional-user",
        "AXIS_PASSWORD": "fictional-password-123",
        "RAW_DIR": str(tmp_path / "raw"),
        "VIDEO_BUFFER_DIR": str(tmp_path / "video"),
        "CAMERA_CONFIG": str(CAMERA_CONFIG),
    }

    settings = load_settings(env)

    assert settings.axis_user == "fictional-user"
    assert settings.axis_password == "fictional-password-123"
    assert Path(settings.raw_dir) == tmp_path / "raw"
    assert Path(settings.video_buffer_dir) == tmp_path / "video"
    assert Path(settings.camera_config) == CAMERA_CONFIG
    # the password must never reach logs
    assert "fictional-password-123" not in repr(settings)
    assert "fictional-password-123" not in str(settings)


@pytest.mark.issue(51)
def test_41_5_env_example_lists_every_setting_and_env_is_ignored():
    lines = (ROOT / ".env.example").read_text().splitlines()
    names = {
        line.split("=", 1)[0].strip()
        for line in lines
        if "=" in line and not line.lstrip().startswith("#")
    }

    assert set(SETTINGS) <= names
    ignored = subprocess.run(
        ["git", "-C", str(ROOT), "check-ignore", "-q", ".env"], check=False
    )
    assert ignored.returncode == 0, ".env must be listed in .gitignore"


def camera_files(tmp_path, change):
    """Two camera config files, the second one changed by change(config)."""
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    first.write_text(CAMERA_CONFIG.read_text())
    config = json.loads(SECOND_CAMERA.read_text())
    change(config)
    second.write_text(json.dumps(config))
    return first, second


def start_records(monkeypatch, tmp_path):
    from company1.ingestion import records

    raw, rec = str(tmp_path / "raw"), str(tmp_path / "rec")
    monkeypatch.setattr(
        sys, "argv", ["records", "--raw", raw, "--records", rec, "--once"]
    )
    records.main()


def start_capture(monkeypatch, tmp_path):
    import aiohttp

    from company1.ingestion import capture

    monkeypatch.setenv("AXIS_USER", "fictional-user")
    monkeypatch.setenv("AXIS_PASSWORD", "fictional-password")
    monkeypatch.setenv("RAW_DIR", str(tmp_path / "raw"))

    def no_session(*args, **kwargs):
        raise AssertionError("capture connected to a camera")

    monkeypatch.setattr(aiohttp, "ClientSession", no_session)
    asyncio.run(capture.main())


def same_camera_id(config):
    config["camera_id"] = 7  # the id of CAMERA_CONFIG


def same_host(config):
    config["host"] = "mock-camera.invalid"  # the host of CAMERA_CONFIG


def without_host(config):
    del config["host"]


@pytest.mark.issue(317)
@pytest.mark.parametrize("start", [start_records, start_capture])
@pytest.mark.parametrize(
    "change, named",
    [
        (same_camera_id, ["first.json", "second.json"]),
        (same_host, ["first.json", "second.json"]),
        (without_host, ["second.json", "host"]),
    ],
)
def test_42_86_duplicate_camera_id_or_host_names_both_files(
    monkeypatch, tmp_path, start, change, named
):
    first, second = camera_files(tmp_path, change)
    monkeypatch.setenv("CAMERA_CONFIG", f"{first},{second}")

    with pytest.raises((ValueError, SystemExit)) as stopped:
        start(monkeypatch, tmp_path)

    message = str(stopped.value)
    for name in named:
        assert name in message
    # start-up stopped before anything was written
    assert not (tmp_path / "raw").exists()
    assert not (tmp_path / "rec").exists()


def env_example():
    """The settings of .env.example, by name."""
    lines = (ROOT / ".env.example").read_text().splitlines()
    return dict(
        line.split("=", 1)
        for line in lines
        if "=" in line and not line.lstrip().startswith("#")
    )


@pytest.mark.issue(324)
def test_42_126_status_dir_is_in_env_example():
    assert env_example().get("STATUS_DIR") == "data/live/status"


@pytest.mark.issue(323)
def test_42_127_second_camera_config_file():
    from company1.config import load_camera_config

    camera = load_camera_config(ROOT / "config/camera_2.json")

    assert camera.version == "cfg-v1"
    assert camera.camera_id == 2
    assert camera.host == "192.168.0.93"
    assert camera.channel_id == 1
    # #595 adds the frame topic, so only the track topic is checked here
    assert "com.axis.scene.object_track.v1" in camera.capture_topics


@pytest.mark.issue(323)
def test_42_128_both_cameras_are_listed():
    kustomization = (ROOT / "deployment/k8s/base/kustomization.yaml").read_text()

    # the lab computer reads .env, staging the base ConfigMap
    assert env_example()["CAMERA_CONFIG"] == "config/camera_1.json,config/camera_2.json"
    listed = [
        line.strip().removeprefix("- ")
        for line in kustomization.splitlines()
        if "CAMERA_CONFIG=" in line
    ]
    assert listed == [
        "CAMERA_CONFIG=/app/config/camera_1.json,/app/config/camera_2.json"
    ]


FRAME_TOPIC = "com.axis.scene.frame.v1"


@pytest.mark.issue(595)
@pytest.mark.parametrize("name", ["camera_1.json", "camera_2.json"])
def test_46_305_real_cameras_capture_frames_and_tracks(name):
    from company1.config import load_camera_config

    camera = load_camera_config(ROOT / "config" / name)

    assert FRAME_TOPIC in camera.capture_topics
    assert "com.axis.scene.object_track.v1" in camera.capture_topics


@pytest.mark.issue(595)
def test_46_306_static_frame_topic_is_refused(tmp_path):
    # SC-005 allows frame.v1, never the static frame topic
    from company1.config import load_camera_config

    config = json.loads(CAMERA_CONFIG.read_text())
    config["capture_topics"].append("com.axis.scene.frame.experimental.static.v0")
    path = tmp_path / "static.json"
    path.write_text(json.dumps(config))

    with pytest.raises(ValueError):
        load_camera_config(path)
    # frame.v1 itself is allowed (CAMERA_CONFIG lists it)
    assert FRAME_TOPIC in load_camera_config(CAMERA_CONFIG).capture_topics


@pytest.mark.issue(595)
def test_46_307_frames_dir_setting_defaults_to_the_live_folder():
    from company1.config import load_settings

    assert load_settings({}).frames_dir == "data/live/frames"
    assert load_settings({"FRAMES_DIR": "/tmp/frames"}).frames_dir == "/tmp/frames"
    assert env_example().get("FRAMES_DIR") == "data/live/frames"


@pytest.mark.issue(597)
def test_46_322_camera_image_is_optional_and_checked(tmp_path):
    from company1.config import load_camera_config

    assert load_camera_config(SECOND_CAMERA).image is None
    assert load_camera_config(FRAME_CAMERA).image == {"width": 2688, "height": 1512}
    bad = [
        {"width": 0, "height": 1512},
        {"width": 2688, "height": -1},
        {"width": 1.5, "height": 1512},
        {"width": "2688", "height": 1512},
        {"width": True, "height": 1512},
        {"width": 2688},
        {"height": 1512},
    ]
    for number, image in enumerate(bad):
        config = json.loads(FRAME_CAMERA.read_text())
        config["image"] = image
        path = tmp_path / f"bad-{number}.json"
        path.write_text(json.dumps(config))
        with pytest.raises(ValueError):
            load_camera_config(path)


@pytest.mark.issue(605)
@pytest.mark.parametrize("path", sorted((ROOT / "config").glob("camera_*.json")))
def test_46_353_real_camera_image_is_the_checked_size_or_absent(path):
    # #605: set only from the lab check (46-354), so a camera gets either the
    # stream's 2688 x 1512 or no image; passes while no camera has one yet
    image = json.loads(path.read_text()).get("image")
    if image is None:
        return
    assert image == {"width": 2688, "height": 1512}

    from tests.python.ct1_support import as_kind, frame_lines

    from company1.config import load_camera_config
    from company1.ingestion.normaliser import normalise_frame

    camera = load_camera_config(path)
    assert camera.image == image
    raw_ref = f"{camera.camera_id}/20261110T120000.000000Z.jsonl:1"
    kind, record = as_kind(normalise_frame(frame_lines()[1], camera, raw_ref))
    assert kind == "frame"
    assert record["image"] == image
    assert record["camera_id"] == camera.camera_id
