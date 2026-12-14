"""Receiver failure recovery, concurrency and boundaries (#710, ADR 0020).

47-CT1-114 to 47-CT1-124 supplement the tester's unchanged level-2 assertions.
The write/fsync failures here are portable; the level-2 shim also checks the
real subprocess on Linux. All uploads come from the synthetic receiver fixture.
"""

import errno
import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from company1 import config
from company1.ingestion import frame_buffer
from company1.ingestion import receiver as module

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct1/receiver/receiver.json").read_text()
)
UNIT = CASE["unit"]
pytestmark = pytest.mark.issue(710)


def url(kind, moment=UNIT["now"]):
    name = datetime.fromtimestamp(moment, timezone.utc).strftime(
        frame_buffer.TIME_FORMAT
    )
    return "/uplink/" + CASE["paths"][kind].replace("{frame}", name)


def body(kind, following=False):
    if kind in CASE["append_kinds"]:
        return CASE["lines"]["next" if following else "first"].encode()
    key = kind if kind in CASE["files"] else "status"
    if following:
        key += "_other" if kind == "segment" else "_next"
    return CASE["files"][key].encode()


def put(client, kind, *, following=False, offset=0, moment=None, path=None):
    moment = UNIT["now"] if moment is None else moment
    path = url(kind, moment) if path is None else path
    if kind in CASE["append_kinds"]:
        return client.put(f"{path}?offset={offset}", content=body(kind, following))
    return client.put(
        path, content=body(kind, following), headers={"X-Mtime": str(moment)}
    )


def files(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.fixture
def receiver(tmp_path):
    settings = config.load_settings(
        {
            "RAW_DIR": str(tmp_path / "raw"),
            "FRAMES_DIR": str(tmp_path / "frames"),
            "VIDEO_BUFFER_DIR": str(tmp_path / "video"),
            "STATUS_DIR": str(tmp_path / "status"),
        }
    )
    cameras = [config.load_camera_config(ROOT / path) for path in CASE["cameras"]]
    logs = []

    def now():
        return UNIT["now"]

    store = module.Receiver(settings, cameras, now=now, log=logs.append)
    app = module.create_app(settings, cameras, now=now, log=logs.append)
    with TestClient(app) as client:
        yield SimpleNamespace(
            store=store,
            client=client,
            root=tmp_path,
            logs=logs,
            settings=settings,
            cameras=cameras,
        )


@pytest.mark.parametrize("kind", CASE["append_kinds"])
@pytest.mark.parametrize("existed", [False, True])
def test_47_ct1_114_a_partial_append_on_a_full_volume_is_rolled_back(
    receiver, monkeypatch, kind, existed
):
    if existed:
        assert put(receiver.client, kind).status_code == 200
    before = files(receiver.root)

    def full(file, data):
        file.write(data[: CASE["full_after_bytes"]])
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    monkeypatch.setattr(module, "write_all", full)
    response = put(
        receiver.client, kind, following=True, offset=len(body(kind)) if existed else 0
    )
    assert response.status_code == 507
    assert response.json() == {"error": "full"}
    assert files(receiver.root) == before


@pytest.mark.parametrize(
    "kind,existed",
    [
        (kind, existed)
        for kind in CASE["whole_kinds"]
        for existed in (False, True)
        if kind != "segment" or not existed
    ],
)
def test_47_ct1_115_a_partial_whole_file_on_a_full_volume_keeps_the_previous_file(
    receiver, monkeypatch, kind, existed
):
    if existed:
        assert put(receiver.client, kind).status_code == 200
    before = files(receiver.root)

    def full(file, data):
        file.write(data[: CASE["full_after_bytes"]])
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    monkeypatch.setattr(module, "write_all", full)
    response = put(receiver.client, kind, following=True)
    assert response.status_code == 507
    assert response.json() == {"error": "full"}
    assert files(receiver.root) == before


@pytest.mark.parametrize("existed", [False, True])
def test_47_ct1_116_a_failed_directory_sync_after_rename_restores_the_previous_file(
    receiver, monkeypatch, existed
):
    if existed:
        assert put(receiver.client, "index").status_code == 200
    path = receiver.store.target(url("index"))[1]
    previous_mtime = path.stat().st_mtime if existed else None
    before = files(receiver.root)
    sync = module.sync_directory
    failed = False

    def full(folder):
        nonlocal failed
        if not failed and path.exists() and path.read_bytes() == body("index", True):
            failed = True
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        sync(folder)

    monkeypatch.setattr(module, "sync_directory", full)
    response = put(receiver.client, "index", following=True)
    assert failed
    assert response.status_code == 507
    assert response.json() == {"error": "full"}
    assert files(receiver.root) == before
    if existed:
        assert path.stat().st_mtime == previous_mtime


@pytest.mark.parametrize("existed", [False, True])
def test_47_ct1_117_a_full_volume_reported_by_fsync_rolls_back_the_append(
    receiver, monkeypatch, existed
):
    if existed:
        assert put(receiver.client, "raw").status_code == 200
    before = files(receiver.root)
    sync = os.fsync
    failed = False

    def full(fd):
        nonlocal failed
        if not failed and stat.S_ISREG(os.fstat(fd).st_mode):
            failed = True
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
        sync(fd)

    monkeypatch.setattr(module.os, "fsync", full)
    response = put(
        receiver.client,
        "raw",
        following=True,
        offset=len(body("raw")) if existed else 0,
    )
    assert failed
    assert response.status_code == 507
    assert response.json() == {"error": "full"}
    assert files(receiver.root) == before


@pytest.mark.parametrize("kind", ["frames", "segment"])
@pytest.mark.parametrize("age", UNIT["expiry_s"])
def test_47_ct1_118_expiry_is_strictly_older_than_590_seconds(receiver, kind, age):
    response = put(receiver.client, kind, moment=UNIT["now"] - age)
    if age == min(UNIT["expiry_s"]):
        assert response.status_code == 200
        assert len(files(receiver.root)) == 1
    else:
        assert response.status_code == 422
        assert response.json() == {"error": "expired"}
        assert files(receiver.root) == {}


@pytest.mark.parametrize("kind", ["frames", *CASE["whole_kinds"]])
@pytest.mark.parametrize("ahead", UNIT["ahead_s"])
def test_47_ct1_119_clock_refusal_starts_above_five_seconds_and_logs_the_difference(
    receiver, kind, ahead
):
    response = put(receiver.client, kind, moment=UNIT["now"] + ahead)
    if ahead == min(UNIT["ahead_s"]):
        assert response.status_code == 200
    else:
        assert response.status_code == 422
        assert response.json() == {"error": "clock"}
        assert files(receiver.root) == {}
        assert len(receiver.logs) == 1
        assert float(receiver.logs[0].split("ahead_s=")[1]) == pytest.approx(ahead)


@pytest.mark.parametrize("kind", [*CASE["append_kinds"], *CASE["whole_kinds"]])
def test_47_ct1_120_a_symlink_cannot_escape_the_destination_folder(
    receiver, tmp_path, kind
):
    target = receiver.store.target(url(kind))[1]
    target.parent.mkdir(parents=True, exist_ok=True)
    outside = tmp_path.parent / (tmp_path.name + ".outside")
    outside.write_bytes(body(kind))
    target.symlink_to(outside)
    response = put(receiver.client, kind, following=True)
    assert response.status_code == 404
    assert response.json() == {"error": "unknown_path"}
    assert outside.read_bytes() == body(kind)


@pytest.mark.parametrize("extra", UNIT["extra_bytes"])
def test_47_ct1_121_request_bodies_are_limited_to_eight_mib(receiver, extra):
    size = UNIT["max_bytes"] + extra
    data = UNIT["limit_fill"].encode() * (size - 1) + b"\n"
    response = receiver.client.put(f"{url('raw')}?offset=0", content=data)
    if extra:
        assert response.status_code == 413
        assert files(receiver.root) == {}
    else:
        assert response.status_code == 200
        assert response.json() == {"size": size}
        assert receiver.store.target(url("raw"))[1].read_bytes() == data


def test_47_ct1_122_startup_removes_abandoned_whole_file_temporaries(receiver):
    paths = []
    for kind in ("segment", "status"):
        target = receiver.store.target(url(kind))[1]
        target.parent.mkdir(parents=True, exist_ok=True)
        for name in UNIT["abandoned_names"]:
            path = target.with_name(name)
            path.write_bytes(body(kind))
            paths.append(path)
    app = module.create_app(
        receiver.settings, receiver.cameras, now=lambda: UNIT["now"]
    )
    with TestClient(app):
        assert not any(path.exists() for path in paths)


def test_47_ct1_123_raw_hour_names_are_not_subject_to_the_clock_check(receiver):
    path = "/uplink/" + UNIT["future_raw"]
    response = receiver.client.put(f"{path}?offset=0", content=body("raw"))
    assert response.status_code == 200
    assert response.json() == {"size": len(body("raw"))}


@pytest.mark.parametrize(
    "offset",
    [
        *UNIT["invalid_offsets"],
        UNIT["oversized_offset_digit"] * UNIT["oversized_offset_digits"],
    ],
)
def test_47_ct1_124_malformed_offsets_are_refused_without_writing(receiver, offset):
    response = receiver.client.put(f"{url('raw')}?offset={offset}", content=body("raw"))
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}
    assert files(receiver.root) == {}
    assert len(receiver.logs) == 1


@pytest.mark.issue(1262)
@pytest.mark.parametrize("kind", [*CASE["append_kinds"], *CASE["whole_kinds"]])
def test_49_ct1_22_a_full_quota_answers_full_like_a_full_disk(
    receiver, monkeypatch, kind
):
    """Staging's claim reports a full volume as EDQUOT, not ENOSPC."""

    def over_quota(file, data):
        file.write(data[: CASE["full_after_bytes"]])
        raise OSError(errno.EDQUOT, os.strerror(errno.EDQUOT))

    monkeypatch.setattr(module, "write_all", over_quota)
    response = put(receiver.client, kind)
    assert response.status_code == 507
    assert response.json() == {"error": "full"}
    assert files(receiver.root) == {}
