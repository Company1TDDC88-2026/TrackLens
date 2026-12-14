"""Camera config and runtime settings for ingestion.

A camera config file says which camera to use and what to record: version,
camera_id, host, channel_id and capture_topics, and the optional image size
that frame records copy (ADR 0018). Zones and thresholds in the
same file belong to derivation and are ignored here. CAMERA_CONFIG (default
config/camera_1.json) lists one or more of them separated by commas, and every
process reads it with load_cameras (AD-19).

Credentials and directories come from the environment: AXIS_USER,
AXIS_PASSWORD, RAW_DIR, FRAMES_DIR, RECORDS_DIR, VIDEO_BUFFER_DIR, STATUS_DIR,
CAMERA_CONFIG. See .env.example.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

CAMERA_FIELDS = ("version", "camera_id", "host", "channel_id", "capture_topics")
NO_CREDENTIALS = "AXIS_USER and AXIS_PASSWORD must be set, see .env.example"


@dataclass(frozen=True)
class CameraConfig:
    version: str
    camera_id: int
    host: str
    channel_id: int
    capture_topics: list
    image: dict | None = None


@dataclass(frozen=True)
class Settings:
    axis_user: str
    axis_password: str = field(repr=False)  # never in logs
    raw_dir: str
    records_dir: str
    video_buffer_dir: str
    status_dir: str
    camera_config: str
    frames_dir: str = "data/live/frames"


def load_camera_config(path):
    config = json.loads(Path(path).read_text())
    missing = [name for name in CAMERA_FIELDS if name not in config]
    if missing:
        raise ValueError(f"camera config {path} is missing {', '.join(missing)}")
    if "com.axis.scene.frame.experimental.static.v0" in config["capture_topics"]:
        raise ValueError(f"camera config {path} lists the forbidden static frame topic")
    return CameraConfig(
        **{name: config[name] for name in CAMERA_FIELDS},
        image=image_of(config.get("image"), path),
    )


def image_of(image, path):
    """{"width", "height"} in positive whole numbers, or None when unset."""
    if image is None:
        return None
    sides = ("width", "height")
    if not isinstance(image, dict) or not all(
        type(image.get(side)) is int and image[side] > 0 for side in sides
    ):
        raise ValueError(
            f"camera config {path} has an image that is not positive whole"
            f" width and height: {image!r}"
        )
    return {side: image[side] for side in sides}


def load_cameras(value):
    """Every camera of CAMERA_CONFIG, a comma-separated list of camera config
    files. Two files with the same camera_id or host are refused."""
    paths = [path.strip() for path in value.split(",") if path.strip()]
    cameras = [load_camera_config(path) for path in paths]
    seen = {}
    for path, camera in zip(paths, cameras):
        for key in [("camera_id", camera.camera_id), ("host", camera.host)]:
            if key in seen:
                raise ValueError(
                    f"camera configs {seen[key]} and {path} have the same {key[0]}"
                    f" {key[1]}"
                )
            seen[key] = path
    return cameras


def camera_id_for_host(cameras, host):
    """The id of the camera at host, or None for an unknown host."""
    return next((c.camera_id for c in cameras if c.host == host), None)


def load_settings(env):
    return Settings(
        axis_user=env.get("AXIS_USER", ""),
        axis_password=env.get("AXIS_PASSWORD", ""),
        raw_dir=env.get("RAW_DIR", "data/real/raw"),
        records_dir=env.get("RECORDS_DIR", "data/real/records"),
        video_buffer_dir=env.get("VIDEO_BUFFER_DIR", "data/live/video"),
        status_dir=env.get("STATUS_DIR", "data/live/status"),
        camera_config=env.get("CAMERA_CONFIG", "config/camera_1.json"),
        frames_dir=env.get("FRAMES_DIR", "data/live/frames"),
    )
