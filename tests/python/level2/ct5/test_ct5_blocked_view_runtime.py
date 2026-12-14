"""#1287, FR-405/406/407/409/412: Blocked camera view episodes across
restarts, in its own process, in the event store and next to Camera
obstruction. 49-CT5-53 to 49-CT5-59 (test issue #1309).

Test contract, as in tests/python/level1/ct5/test_ct5_blocked_view_episodes.py,
plus, for the developer of #1287 to revise:

- A new Runtime on the same state file is a restart.
- python -m company1.video.blocked_view --once --state <file> samples every
  camera in CAMERA_CONFIG once and exits. Buffer, settings and events are in
  VIDEO_BUFFER_DIR, RULES_DIR and DERIVED_DIR. The state names each camera's
  last processed segment by its file name.

49-CT5-57 needs ffmpeg. 49-CT5-58 and the loader cases of 49-CT5-59 need
the event store (docker compose up -d). 49-CT5-59 runs Camera obstruction's
events through the real frame rules runtime, with the harness of #1165's tests.
"""

import json
import os
import shutil
import subprocess
import sys
import time

import pytest
from tests.python.ct5_support import BLOCKED_VIEW
from tests.python.level1.ct5.test_ct5_blocked_view_episodes import (
    CAMERA,
    DATA,
    EXPECTED,
    ROOT,
    TYPE,
    Episodes,
)

pytestmark = [
    pytest.mark.issue(1287),
]

REPLACE = os.replace


class Crash(BaseException):
    """The process stops here; not an Exception, so nothing handles it."""


class Replacements:
    """os.replace with one fault: error is raised before or after the first
    replacement of target."""

    def __init__(self, monkeypatch, target, error, when="before", occurrence=1):
        self.target, self.error, self.when = os.path.realpath(target), error, when
        self.remaining = occurrence
        self.fired = False
        monkeypatch.setattr(os, "replace", self.replace)

    def replace(self, src, dst, *args, **kwargs):
        if os.path.realpath(dst) == self.target:
            self.remaining -= 1
        hit = not self.fired and self.remaining == 0
        if hit:
            self.fired = True
            if self.when == "before":
                raise self.error
        REPLACE(src, dst, *args, **kwargs)
        if hit:
            raise self.error


def lists(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from lists(item)
    elif isinstance(value, list):
        yield value
        for item in value:
            yield from lists(item)


def test_49_ct5_53_restart_at_every_sample_gives_the_same_events(tmp_path):
    straight = Episodes(tmp_path / "straight", "story").run().check()
    restarted = Episodes(tmp_path / "restarted", "story").run(restart=True).check()
    assert restarted.event_bytes() == straight.event_bytes()
    assert list(restarted.seen.values()) == list(straight.seen.values())


def test_49_ct5_54_restart_while_covered_takes_no_new_reference(tmp_path):
    # the cover lasts longer than a calibration
    name = "long_cover_then_second"
    episodes = Episodes(tmp_path, name).run(restart=True).check()
    first, second = episodes.published()
    versions = [e["attributes"]["reference_version"] for e in (first, second)]
    assert versions[0] == versions[1]


def test_49_ct5_55_state_is_one_file_replaced_atomically(tmp_path, monkeypatch):
    episodes = Episodes(tmp_path, "two_cameras").calibrate()
    entries = episodes.entries()
    for entry in entries[:2]:
        episodes.deliver(entry)
    folder = episodes.state.parent
    assert [path for path in folder.rglob("*") if path.is_file()] == [episodes.state]
    before = episodes.state.read_bytes()
    pixels = BLOCKED_VIEW["width"] * BLOCKED_VIEW["height"]
    assert all(len(found) < pixels for found in lists(json.loads(before)))

    with monkeypatch.context() as patch:
        fault = Replacements(patch, episodes.state, Crash("state"))
        with pytest.raises(Crash):
            episodes.deliver(entries[2])
        assert fault.fired
    assert episodes.state.read_bytes() == before

    # the old state is whole: both cameras go on from it
    episodes.start()
    episodes.runtime.step(episodes.now)
    for entry in entries[3:]:
        episodes.deliver(entry)
    assert sorted(episodes.found()) == EXPECTED["events"]["two_cameras"]


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize(
    "written, occurrence, pruned",
    [
        ("state", 1, False),
        ("events", 1, False),
        ("events", 1, True),
        ("state", 2, True),
    ],
    ids=["checkpoint", "publication", "publication-after-retention", "acknowledgement"],
)
def test_49_ct5_56_crash_around_publishing_loses_and_repeats_no_event(
    tmp_path, monkeypatch, written, when, occurrence, pruned
):
    episodes = Episodes(tmp_path, "confirm").calibrate()
    *pending, confirming = episodes.entries()
    for entry in pending:
        episodes.deliver(entry)
    target = episodes.state
    if written == "events":
        target = episodes.out / "micro_event" / f"{TYPE}.rule.jsonl"
    with monkeypatch.context() as patch:
        fault = Replacements(patch, target, Crash(written), when, occurrence)
        with pytest.raises(Crash):
            episodes.deliver(confirming)
        assert fault.fired

    episodes.start()
    if pruned:
        episodes.buffers[CAMERA].prune()
        episodes.sample({CAMERA: "cover"})
    else:
        episodes.runtime.step(episodes.now)
    episodes.check()
    for _ in range(4):  # still covered: the same episode
        episodes.sample({CAMERA: "cover"})
    episodes.check()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="no ffmpeg")
def test_49_ct5_57_process_checks_every_camera_in_camera_config(tmp_path):
    from tests.python.level2.ct5.test_ct5_blocked_view_decode import segment

    video = segment("clear")
    cameras = (DATA["camera"], DATA["other_camera"])
    for camera_id in cameras:
        rules = tmp_path / "rules/default" / str(camera_id)
        rules.mkdir(parents=True)
        saved = {"version": "fictional", "camera_id": camera_id, **DATA["settings"]}
        (rules / f"{TYPE}.json").write_text(json.dumps(saved))
        folder = tmp_path / "buffer" / str(camera_id)
        folder.mkdir(parents=True)
        (folder / f"camera-{camera_id}.ts").write_bytes(video)
    # indexed last, and ending after the process has started
    end = time.time() + 2
    for camera_id in cameras:
        index = tmp_path / "buffer" / str(camera_id) / "run.csv"
        index.write_text(f"camera-{camera_id}.ts,{end - 1},{end}\n")

    config = ROOT / "tests/data/samples_data/ct1/config"
    state = tmp_path / "state" / "blocked_view.json"
    result = subprocess.run(
        [sys.executable, "-m", "company1.video.blocked_view"]
        + ["--once", "--state", str(state)],
        env=os.environ
        | {
            "CAMERA_CONFIG": f"{config / 'camera.json'},{config / 'camera_2.json'}",
            "VIDEO_BUFFER_DIR": str(tmp_path / "buffer"),
            "RULES_DIR": str(tmp_path / "rules"),
            "DERIVED_DIR": str(tmp_path / "derived"),
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    content = state.read_text()
    for camera_id in cameras:
        assert f"camera-{camera_id}.ts" in content


def test_49_ct5_58_event_is_loaded_and_served_once_with_null_track(
    conn, test_url, tmp_path
):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.store.load import step

    episodes = Episodes(tmp_path, "rearm").calibrate()
    entries = episodes.entries()
    for entry in entries[:4]:
        episodes.deliver(entry)
    step(conn, episodes.out, log=lambda _: None)
    for entry in entries[4:]:  # recovery and a second episode
        episodes.deliver(entry)
    step(conn, episodes.out, log=lambda _: None)
    episodes.check()
    written = {event["event_id"]: event for event in episodes.published()}

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        response = client.get("/events", params={"event_type": TYPE})
    assert response.status_code == 200, response.text
    served = response.json()["events"]
    assert sorted(event["event_id"] for event in served) == sorted(written)
    for event in served:
        source = written[event["event_id"]]
        for field in (
            *("camera_id", "event_type", "detector", "event_time"),
            *("bounding_box", "attributes", "config_version"),
            *EXPECTED["null_fields"],
        ):
            assert event[field] == source[field], field


@pytest.mark.parametrize(
    "visual, statistical",
    [("confirm", "unsaved"), ("disabled", "confirm"), ("confirm", "confirm")],
    ids=["visual_only", "statistical_only", "both"],
)
@pytest.mark.parametrize("load_events", [False, True], ids=["runtime", "loader"])
def test_49_ct5_59_visual_and_statistical_checks_publish_independently(
    tmp_path, monkeypatch, request, visual, statistical, load_events
):
    conn = request.getfixturevalue("conn") if load_events else None
    from tests.python.level2.ct5.test_ct5_obstruction_episodes_runtime import (
        EVENT_FILE,
        Runs,
        expected_times,
    )

    (tmp_path / "statistical").mkdir()
    runs = Runs(tmp_path / "statistical", monkeypatch, statistical)
    [camera] = runs.pending
    episodes = Episodes(tmp_path / "visual", visual, out=runs.out, camera=camera)
    episodes.calibrate()
    entries = episodes.entries()
    for entry in entries[:2]:
        episodes.deliver(entry)
    runs.run()  # the statistical check confirms during the visual streak
    for entry in entries[2:]:
        episodes.deliver(entry)
    runs.step()  # and goes on after the visual event

    expected = [event[1:] for event in EXPECTED["events"][visual]]
    assert [event[1:] for event in episodes.found()] == expected
    times = expected_times(statistical)
    assert runs.times() == times
    statistical_events = runs.published(EVENT_FILE)
    assert len(statistical_events) == len(times)
    if conn is not None:
        from company1.store.load import step

        visual_events = episodes.published()
        assert step(conn, runs.out, log=lambda _: None) == len(visual_events) + len(
            times
        )
        assert step(conn, runs.out, log=lambda _: None) == 0
        assert set(
            conn.execute("SELECT event_id, event_type, detector FROM micro_event")
        ) == {
            (event["event_id"], event["event_type"], event["detector"])
            for event in visual_events + statistical_events
        }
