"""#847, FR-286: Overcrowding restores its state after a restart (test issue
#961). 47-CT2-86 to 47-CT2-90.

The frames go through CT1's frame-detector runtime (#832 to #834) with #834's
Recovery harness, and the real overcrowding adapter of #848. A restart is a
new FrameRulesRuntime with the same out. The runtime commits the adapter's
export_state() with its cursor and pending events and gives it back to
restore_state() at the next start (#834). This issue owns what Overcrowding
puts in that state, per camera: the high intervals in a row with the first
high observation, whether an event is active, the open interval, the tracks
seen as Human (FR-253) and the baseline with its learned position (FR-255).

The state's layout is the adapter's own, so the tests compare a run with a
restart against the same frames in one runtime without one: the published
overcrowding.statistical.jsonl must be byte-identical, and so must what a
later restart restores. Each test also checks the event times in the
expected file, so a detector that publishes nothing does not pass, and none
depends on whether an observation is returned when its frame arrives or when
its interval closes.

The frames are the restart_ sequences of the level 1 data, written as the
frame.v1 messages capture stores, one buffer file per batch, for camera 1 of
CT1's camera configs. The markers follow the level 1 convention: an issue
marker for every issue whose code the checks need, and an xfail marker for
each of them except one that its other issues are blocked by.
"""

import copy
import hashlib
import importlib
import json
from datetime import datetime, timedelta

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_overcrowding import (
    EXPECTED,
    ORIGIN,
    check_event,
    offset,
    steps,
    text,
)
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import (
    POINTS,
    Crash,
    Recovery,
    point_index,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import DEFAULTS, raw_line

NAME = "overcrowding"
EVENT_FILE = "overcrowding.statistical.jsonl"
CAMERA = EXPECTED["published_event"]["camera_id"]
RESTART = EXPECTED["restart"]


class Restarts(Recovery):
    """#834's harness for the real overcrowding adapter on camera 1: its
    checkpoint is the "state" and its event file the "events" of the faults."""

    def __init__(self, tmp_path, monkeypatch):
        super().__init__(tmp_path, monkeypatch, [], cameras=(CAMERA,))
        self.adapters = [NAME]
        self.event_files = {EVENT_FILE}

    def add(self, sequence):
        """Write a sequence's frames to a new buffer file named by its first."""
        records = [item for kind, item in steps(sequence) if kind == "frame"]
        first = datetime.fromisoformat(records[0]["frame_time"])
        path = self.frames / str(CAMERA) / frame_name(first)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(raw_line(r) + "\n" for r in records))
        return records

    def adapter(self):
        assert self.runtime is not None and NAME in self.runtime.adapters, (
            f"the runtime has no {NAME} adapter (#848)"
        )
        return self.runtime.adapters[NAME]

    def committed(self):
        """What a restart restores: a new runtime's state before it steps."""
        self.start()
        return self.adapter().export_state()

    def times(self):
        """The t of each published event's event_time."""
        return [offset(event["event_time"]) for event in self.published(EVENT_FILE)]

    def event_bytes(self):
        path = self.out / "micro_event" / EVENT_FILE
        return path.read_bytes() if path.exists() else None


def run(folder, monkeypatch, sequence, restart):
    """sequence, then its _after in a second step, with or without a restart
    between them. Returns the harness and the times published before it."""
    detectors = Restarts(folder, monkeypatch)
    detectors.add(f"restart_{sequence}")
    detectors.step()
    before = detectors.times()
    if restart:
        detectors.start()
    detectors.add(f"restart_{sequence}_after")
    detectors.step()
    return detectors, before


def same_as_without_restart(tmp_path, monkeypatch, sequence):
    clean, _ = run(tmp_path / "clean", monkeypatch, sequence, restart=False)
    restarted, before = run(tmp_path / "restart", monkeypatch, sequence, restart=True)

    wanted = RESTART[sequence]
    assert before == wanted["before"]
    assert restarted.times() == wanted["after"]
    assert restarted.event_bytes() == clean.event_bytes()
    assert restarted.committed() == clean.committed()
    return restarted


@pytest.mark.issue(844)
@pytest.mark.issue(845)
@pytest.mark.issue(846)
@pytest.mark.issue(847)
@pytest.mark.issue(848)
def test_47_ct2_86_an_active_event_is_not_reported_again_after_a_restart(
    tmp_path, monkeypatch
):
    # The event of 1000 is active at the restart. After it, 1030 is missing,
    # which ends the run of high intervals but not the event (FR-259), so
    # 1040 and 1050 give no event. 1060 is low and ends it; 1070 starts the
    # next one.
    same_as_without_restart(tmp_path, monkeypatch, "active")


@pytest.mark.issue(844)
@pytest.mark.issue(846)
@pytest.mark.issue(847)
@pytest.mark.issue(848)
def test_47_ct2_87_a_high_interval_pending_at_a_restart_starts_the_event(
    tmp_path, monkeypatch
):
    # 1000 is high before the restart and 1010 after it: the event is
    # generated after the restart with the event_time of 1000.
    same_as_without_restart(tmp_path, monkeypatch, "one_high")


@pytest.mark.issue(839)
@pytest.mark.issue(841)
@pytest.mark.issue(844)
@pytest.mark.issue(846)
@pytest.mark.issue(847)
@pytest.mark.issue(848)
def test_47_ct2_88_human_memory_and_the_baseline_survive_a_restart(
    tmp_path, monkeypatch
):
    # p1 to p3 are seen as Human at 995, between two observations, before the
    # restart, and without a class after it. They are counted only if the
    # Human memory was restored, and the hour is ready only with the
    # restored baseline of 100 samples.
    restarted = same_as_without_restart(tmp_path, monkeypatch, "memory")

    (event,) = restarted.published(EVENT_FILE)
    baseline_id = event["anomaly"].get("baseline_id")
    assert isinstance(baseline_id, str) and baseline_id
    defaults = json.loads(DEFAULTS.read_text())
    version = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode())
    event_time = text(ORIGIN + timedelta(seconds=RESTART["memory"]["after"][0]))
    schema_version = EXPECTED["published_event"]["schema_version"]
    check_event(
        event,
        CAMERA,
        event_time,
        baseline_id,
        schema_version,
        version.hexdigest()[:16],
    )


@pytest.mark.issue(847)
@pytest.mark.issue(848)
def test_47_ct2_89_the_state_is_json_and_round_trips(tmp_path, monkeypatch):
    detectors = Restarts(tmp_path, monkeypatch)
    detectors.add("restart_active")
    detectors.step()
    original = detectors.adapter()
    state = original.export_state()

    assert json.loads(json.dumps(state, allow_nan=False)) == state, "not JSON"
    create = importlib.import_module(type(original).__module__).create
    assert create().export_state() != state, "the state holds nothing"
    restored = create()
    restored.restore_state(json.loads(json.dumps(state)))
    assert restored.export_state() == state
    detectors.start()  # a restart restores the committed state
    assert detectors.adapter().export_state() == state

    after = detectors.add("restart_active_after")
    frames = detectors.buffer(CAMERA)[-len(after) :]
    configuration = original.configuration(CAMERA, detectors.store)
    found = {}
    for label, subject in (("original", original), ("restored", restored)):
        found[label] = [
            event
            for frame in frames
            for event in subject.process(copy.deepcopy(frame), configuration)
        ]
    assert [offset(e["event_time"]) for e in found["original"]] == (
        RESTART["active"]["after"][len(RESTART["active"]["before"]) :]
    )
    assert found["restored"] == found["original"]
    assert restored.export_state() == original.export_state()


@pytest.mark.issue(844)
@pytest.mark.issue(846)
@pytest.mark.issue(847)
@pytest.mark.issue(848)
@pytest.mark.parametrize("point, when", POINTS)
def test_47_ct2_90_a_crash_between_the_writes_loses_and_repeats_no_event(
    tmp_path, monkeypatch, point, when
):
    # The second step decides the event of 1000. The process stops before or
    # after the commit of the state with the cursor, the event file's
    # replacement or the acknowledgement, and restarts.
    clean = Restarts(tmp_path / "clean", monkeypatch)
    clean.add("restart_one_high")
    clean.step()
    clean.add("restart_crash_step")
    clean.arm()
    clean.step()
    index = point_index(clean.sequence[clean.armed :], point)
    clean.add("restart_crash_after")
    clean.step()
    assert clean.times() == RESTART["crash"]

    detectors = Restarts(tmp_path / "crash", monkeypatch)
    detectors.add("restart_one_high")
    detectors.step()
    detectors.add("restart_crash_step")
    detectors.arm(Crash(f"{when} {point}"), index=index, when=when)
    detectors.crash_step()
    assert detectors.fault is None, "the process did not stop"
    detectors.step()  # a new runtime: the restart
    detectors.add("restart_crash_after")
    detectors.step()

    assert detectors.event_bytes() == clean.event_bytes()  # each event once
    assert detectors.committed() == clean.committed()  # nothing learned twice
