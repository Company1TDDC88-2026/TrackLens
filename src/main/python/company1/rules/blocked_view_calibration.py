"""The file interface between the Query API and the blocked-view detector."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import time
from uuid import uuid4


def request_path(rules_dir, camera_id):
    return Path(rules_dir) / str(camera_id) / "blocked_view.calibration.json"


def status_path(status_dir, camera_id):
    return Path(status_dir) / f"{camera_id}.blocked_view.json"


def read_json(path):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return None


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(json.dumps(value).encode())
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def request_capture(rules_dir, camera_id):
    request_id = uuid4().hex
    write_json(
        request_path(rules_dir, camera_id),
        {"id": request_id, "confirmed_at": time()},
    )
    return request_id
