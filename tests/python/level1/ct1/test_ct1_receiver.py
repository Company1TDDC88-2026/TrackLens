"""Concurrent receiver appends (#710, FR-183, IF-008), without HTTP packages."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from company1 import config
from company1.ingestion import receiver as module

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct1/receiver/receiver.json").read_text()
)
pytestmark = pytest.mark.issue(710)


def test_47_ct1_113_concurrent_appends_accept_only_one_at_the_same_offset(
    tmp_path, monkeypatch
):
    settings = config.load_settings({"RAW_DIR": str(tmp_path / "raw")})
    cameras = [config.load_camera_config(ROOT / path) for path in CASE["cameras"]]
    store = module.Receiver(settings, cameras)
    target = store.target("/uplink/" + CASE["paths"]["raw"])
    data = CASE["lines"]["first"].encode()
    first_write, second_write, release = (threading.Event() for _ in range(3))
    write_all = module.write_all

    def held_write(file, data):
        if first_write.is_set():
            second_write.set()
        first_write.set()
        assert release.wait(5)
        write_all(file, data)

    def append():
        try:
            return 200, store.put(target, data, 0, None)
        except module.Refused as error:
            return error.status, error.answer

    monkeypatch.setattr(module, "write_all", held_write)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(append)
        assert first_write.wait(5)
        second = pool.submit(append)
        try:
            assert not second_write.wait(0.05)
        finally:
            release.set()
        results = [first.result(5), second.result(5)]
    assert results == [
        (200, {"size": len(data)}),
        (409, {"error": "offset_mismatch", "size": len(data)}),
    ]
    assert target[1].read_bytes() == data
