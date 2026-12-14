"""#1220 / FR-307, FR-310 to FR-314, FR-316, FR-327: Sudden scatter events
from frames.

The real adapter, frame rules runtime and event file run on synthetic
frames. Each hour's baseline is first filled through judge_candidate with
fictional judged candidates (#1219), with events disabled, so the
scenario's candidate is scored against a known baseline. Seams:
tests/python/ct4_scatter_frame_support.py.
"""

import json

import pytest
from tests.python.ct4_scatter_frame_support import (
    CANDIDATES,
    EVENT_FILE,
    Runtime,
    fixture,
    frames,
    load_module,
    seed,
    stamp,
)

from company1.derivation import watch
from company1.store.event_id import event_id

SAMPLE = fixture("frame_events")
EXPECTED = fixture("frame_events", expected=True)
BASE = SAMPLE["base"]
CAMERA = CANDIDATES["camera_id"]
HOUR = fixture("frame_baseline", expected=True)["hour"]
SCENARIOS = SAMPLE["scenarios"]

pytestmark = pytest.mark.issue(1220)


@pytest.fixture
def module(monkeypatch, tmp_path):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    return load_module(1220)


def prepared(module, monkeypatch, tmp_path, seeds="ready", **changes):
    """A runtime with saved settings and a seeded adapter for its start."""
    h = Runtime(tmp_path, monkeypatch, module, CAMERA, SAMPLE["settings"] | changes)
    seeded = module.create()
    seed(
        seeded,
        h.configuration | {"enabled": False},
        CAMERA,
        SAMPLE["seed_base"],
        SAMPLE["seeds"][seeds],
        1220,
    )
    return h, seeded


def seeded_count(seeds):
    return sum(row[2] for row in SAMPLE["seeds"][seeds])


def until(name, end):
    return {**SCENARIOS[name], "end": end}


def after(name, start):
    return {**SCENARIOS[name], "start": start}


def assert_event(event, name, h):
    want = EXPECTED[name]
    assert event["event_type"] == "sudden_scatter"
    assert event["detector"] == "statistical"
    assert event["camera_id"] == CAMERA
    assert event["event_time"] == stamp(BASE, want["event_time"])
    assert event["object_track_id"] == want["object_track_id"]
    assert event["related_track_id"] is None
    assert event["attributes"]["track_ids"] == want["track_ids"]
    assert event["attributes"]["origin"] == pytest.approx(want["origin"], abs=1e-9)
    assert event["bounding_box"] == pytest.approx(want["bounding_box"], abs=1e-9)
    anomaly = event["anomaly"]
    for key, value in want["anomaly"].items():
        assert anomaly[key] == value, key
    assert anomaly["baseline_id"] == h.view()["baseline_id"]
    assert event["config_version"] == h.configuration["version"]
    _, frame = frames(SCENARIOS[name], base=BASE, camera_id=CAMERA)[0]
    assert event["schema_version"] == frame["schema_version"]
    assert event["event_id"] == event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type="sudden_scatter",
        detector="statistical",
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=anomaly["baseline_id"],
        related_track_id=None,
    )


def test_48_ct4_144_qualifying_candidate_publishes_one_canonical_event(
    module, monkeypatch, tmp_path
):
    h, seeded = prepared(module, monkeypatch, tmp_path)
    h.append(SCENARIOS["scatter3"], BASE)
    h.start(seeded)
    h.step()
    events = h.events()
    assert len(events) == 1
    assert_event(events[0], "scatter3", h)
    # Only the detector's own frame event file holds Sudden scatter events.
    for path in (h.out / "micro_event").glob("*.jsonl"):
        if path.name != EVENT_FILE:
            lines = [json.loads(line) for line in path.read_text().splitlines()]
            assert all(e["event_type"] != "sudden_scatter" for e in lines), path
    assert not (h.out / "micro_event" / "sudden_scatter.statistical.jsonl").exists()


@pytest.mark.parametrize("case", sorted(SAMPLE["not_qualifying"]))
def test_48_ct4_145_non_qualifying_candidate_is_learned_without_event(
    module, monkeypatch, tmp_path, case
):
    spec = SAMPLE["not_qualifying"][case]
    h, seeded = prepared(module, monkeypatch, tmp_path, seeds=spec["seeds"])
    h.append(SCENARIOS[spec["scenario"]], BASE)
    h.start(seeded)
    h.step()
    assert h.events() == []
    assert h.count(HOUR) == seeded_count(spec["seeds"]) + 1


def test_48_ct4_146_disabled_camera_learns_without_event(module, monkeypatch, tmp_path):
    h, seeded = prepared(module, monkeypatch, tmp_path, enabled=False)
    h.append(SCENARIOS["scatter3"], BASE)
    h.start(seeded)
    h.step()
    assert h.events() == []
    assert h.count(HOUR) == seeded_count("ready") + 1


@pytest.mark.parametrize("restart", [False, True])
def test_48_ct4_147_repeat_within_r_origin_and_t_window_is_suppressed(
    module, monkeypatch, tmp_path, restart
):
    # {B, C, D} ends at 3.5 s and is judged at 6.5 s; {A, B, C}, 0.09 away,
    # ends at 4 s and is judged at 7 s.
    h, seeded = prepared(module, monkeypatch, tmp_path)
    if restart:
        h.append(until("repeat", SAMPLE["restart_after"]), BASE)
        h.start(seeded)
        h.step()
        assert len(h.events()) == 1
        h.start()
        h.append(after("repeat", SAMPLE["restart_after"] + 0.5), BASE)
    else:
        h.append(SCENARIOS["repeat"], BASE)
        h.start(seeded)
    h.step()
    events = h.events()
    assert len(events) == 1
    assert_event(events[0], "repeat", h)
    assert h.count(HOUR) == seeded_count("ready") + EXPECTED["repeat"]["judged"]


def test_48_ct4_148_crash_after_publication_republishes_same_payload(
    module, monkeypatch, tmp_path
):
    h, seeded = prepared(module, monkeypatch, tmp_path)
    h.append(SCENARIOS["scatter3"], BASE)
    h.start(seeded)
    output = h.out / "micro_event" / EVENT_FILE
    replace = watch.replace_snapshot

    def interrupted(path, data):
        result = replace(path, data)
        if path == output:
            raise OSError("fictional crash before acknowledgement")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(watch, "replace_snapshot", interrupted)
        h.step()
    pending = json.loads(h.checkpoint.read_text())["pending"]
    assert len(pending) == 1
    learned = h.count(HOUR)
    assert learned == seeded_count("ready") + 1
    # Today's settings differ: the retry keeps the decided payload.
    h.save(**SAMPLE["replacement_settings"])
    h.start()
    h.step()
    h.step()
    assert h.events() == pending
    assert json.loads(h.checkpoint.read_text())["pending"] == []
    assert h.count(HOUR) == learned


def test_48_ct4_149_reprocessed_candidate_keeps_event_id_one_store_row(
    module, monkeypatch, tmp_path, conn
):
    from company1.store.load import step as load

    h, seeded = prepared(module, monkeypatch, tmp_path)
    h.append(until("scatter3", SAMPLE["checkpoint_after"]), BASE)
    h.start(seeded)
    h.step()
    committed = h.checkpoint.read_bytes()
    h.append(after("scatter3", SAMPLE["checkpoint_after"] + 0.5), BASE)
    h.step()
    first = h.events()
    assert len(first) == 1
    load(conn, h.out, log=lambda _: None)
    # A restart from the checkpoint before the candidate was judged.
    h.checkpoint.write_bytes(committed)
    h.start()
    h.step()
    assert h.events() == first
    load(conn, h.out, log=lambda _: None)
    rows = conn.execute(
        "SELECT count(*) FROM micro_event WHERE event_id = %s",
        (first[0]["event_id"],),
    ).fetchone()[0]
    assert rows == 1
