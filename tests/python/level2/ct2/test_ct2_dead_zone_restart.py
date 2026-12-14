"""#1082 (FR-293, #983): the Dead Zone Detector restores its committed state
after a restart and clears only visit and first-sighting state on a camera
reset (test issue #1112). 48-CT2-1 to 48-CT2-5.

Integration tests through CT1's frame-detector runtime (#832 to #834), with
#834's Recovery harness under the Harness of the #1077 readiness tests:
synthetic frame.v1 lines on cameras 1 and 2, one buffer file per batch. A
restart is a new FrameRulesRuntime with the same out. The runtime commits the
adapter's export_state() with its cursor and pending events, publishes the
pending events first at the next start and gives the state back to
restore_state() (#834). Approved test contract (ADR 0021 decision 7 and
runtime contract points 1 and 6):

    company1.derivation.frame_detectors.dead_zone
        export_state() is JSON and covers every camera: the date-hour
        aggregates, the learned position, the interval in progress, the
        active visit and the tracks already seen. restore_state() of it gives
        the same decisions as a run without the restart.
      .reset(camera_id, cause)
        for config_version, backwards_time and missing_buffer: clears that
        camera's active visit and tracks already seen only. Its date-hour
        aggregates and learned position, the pending events and the other
        cameras' state are kept, so the same continuing Human track gives a
        new event in a ready Dead Zone hour.

The state's layout is the adapter's own, so the tests compare a run with a
restart or a crash against the same frames without one: the published
dead_zone.statistical.jsonl must be byte-identical, and so must what a later
restart restores. Each test also checks the event times in the expected file,
so a detector that publishes nothing does not pass. Rearming follows #1080: a
visit rearms when a healthy interval with an empty occupancy sample closes,
and a track seen before that, absent or not, gives no event after it while it
has not ended. The reset test calls reset() on the runtime's adapter between
two steps: that the runtime calls it for each cause is #834's (47-CT1-42,
47-CT1-47), and Dead Zone has no saved rule to change a configuration version
with. A test is marked for #1082 only: its code needs #1076 to #1081, which
#1082 is blocked by. A missing adapter raises MissingDeadZoneReadiness.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_dead_zone import at, detection, record
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import (
    CAUSES,
    POINTS,
    Crash,
    Recovery,
    point_index,
)
from tests.python.level2.ct2.test_ct2_dead_zone_readiness import (
    CAMERA,
    Harness,
    api_module,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

ROOT = Path(__file__).resolve().parents[4]
RESTART = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead_zone/restart.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-restart.json").read_text()
)
EVENT_FILE = "dead_zone.statistical.jsonl"
OTHER = 2
pytestmark = [
    pytest.mark.issue(1082),
]


def records(camera_id, parts):
    """The parts' frame records for the camera in frame_time order."""
    planned = {}  # moment -> (detections, ended)

    def stream(spec, day=0):
        moment = at(spec["from"]) + timedelta(days=day)
        until = at(spec["until"]) + timedelta(days=day)
        while moment < until:
            planned.setdefault(moment, ([], []))
            moment += timedelta(seconds=spec["every"])

    for part in parts:
        for step in RESTART["parts"][part]:
            if "stream" in step:
                stream(step["stream"])
            elif "daily" in step:
                for day in range(step["daily"]["days"]):
                    stream(step["daily"], day)
            else:
                found = [detection(*pair) for pair in step.get("detections", [])]
                planned[at(step["at"])] = (found, step.get("ended", []))
    return [
        record(camera_id, moment, found, ended, number)
        for number, (moment, (found, ended)) in enumerate(sorted(planned.items()), 1)
    ]


def times(values):
    return [at(value) for value in values]


class Restarts(Harness):
    """The readiness Harness on #834's Recovery: the Dead Zone checkpoint is
    the "state" and its event file the "events" of the faults."""

    runtime_harness = Recovery

    def __init__(self, tmp_path, monkeypatch):
        super().__init__(tmp_path, monkeypatch)
        self.detectors.adapters = [self.module.NAME]
        self.detectors.event_files = set(self.module.EVENT_FILES)

    def add(self, camera_id, parts):
        """Write the batch to a new buffer file named by its first frame."""
        found = records(camera_id, parts)
        path = (
            self.detectors.frames
            / str(camera_id)
            / frame_name(at(found[0]["frame_time"]))
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(raw_line(r) + "\n" for r in found))
        return found

    def step(self):
        self.detectors.step()
        self.adapter()

    def adapter(self):
        runtime = self.detectors.runtime
        assert runtime is not None and self.module.NAME in runtime.adapters, (
            f"the runtime has no {self.module.NAME} adapter (#1077)"
        )
        return runtime.adapters[self.module.NAME]

    def in_file(self):
        """The published events in file order, each event_id once."""
        return self.detectors.published(EVENT_FILE)

    def times(self, camera_id=CAMERA):
        return [
            at(event["event_time"])
            for event in self.in_file()
            if event["camera_id"] == camera_id
        ]

    def event_bytes(self):
        path = self.detectors.out / "micro_event" / EVENT_FILE
        return path.read_bytes() if path.exists() else None

    def committed(self):
        """What a restart restores: a new runtime's state before it steps."""
        self.detectors.start()
        return self.adapter().export_state()


@pytest.fixture
def make(tmp_path, monkeypatch):
    """Restarts in their own folders. A run is finished before the next is
    made: each one sets the environment and wraps os.replace for itself."""
    made = []

    def build(name):
        # create_app's route annotations need the real datetime (#1077)
        monkeypatch.setattr(api_module, "datetime", datetime)
        made.append(Restarts(tmp_path / name, monkeypatch))
        return made[-1]

    yield build
    for subject in made:
        subject.client.close()


def run(make, name, case, restart):
    """The case's before batch, then its after batch in a second step, with
    or without a restart between them."""
    subject = make(name)
    spec = RESTART["restarts"][case]
    subject.add(CAMERA, spec["before"])
    subject.step()
    before = subject.times()
    if restart:
        subject.detectors.start()
    subject.add(CAMERA, spec["after"])
    subject.step()
    return {
        "before": before,
        "after": subject.times(),
        "bytes": subject.event_bytes(),
        "state": subject.committed(),
    }


def same_as_without_restart(make, case):
    clean = run(make, "clean", case, restart=False)
    restarted = run(make, "restart", case, restart=True)

    wanted = EXPECTED["restarts"][case]
    assert restarted["before"] == times(wanted["before"])
    assert restarted["after"] == times(wanted["after"])
    assert restarted["bytes"] == clean["bytes"]
    assert restarted["state"] == clean["state"]


@pytest.mark.parametrize(
    "case", ["open_date_hour", "open_interval", "seen_after_rearm"]
)
def test_48_ct2_1_the_restored_state_decides_as_an_uninterrupted_run(make, case):
    # open_date_hour: the 7th prior date is observed only with the aggregate
    # of its first half. open_interval: the 02:30:10 interval's sample (p1)
    # is occupied, so it does not rearm the visit and p2 at 02:30:24 belongs
    # to it. seen_after_rearm: p1, seen before the rearm at 02:30:20, gives
    # no event at 02:30:24. Only p3 or p2 at 02:31:00 alerts again.
    same_as_without_restart(make, case)


def test_48_ct2_2_a_restart_during_a_visit_gives_no_event_until_it_rearms(make):
    # p1 is in view at the restart. p1 and a new p2 at 02:30:06 give no event;
    # the empty 02:30:10 interval rearms the visit at 02:30:20, and p3 at
    # 02:31:00 gives the second event.
    same_as_without_restart(make, "active_visit")


def test_48_ct2_3_the_state_is_json_covers_every_camera_and_round_trips(make):
    detectors = make("round_trip")
    spec = RESTART["round_trip"]
    for camera_id in (CAMERA, OTHER):
        detectors.add(camera_id, spec[str(camera_id)]["before"])
    detectors.step()
    original = detectors.adapter()
    state = original.export_state()

    assert json.loads(json.dumps(state, allow_nan=False)) == state, "not JSON"
    create = importlib.import_module(type(original).__module__).create
    assert create().export_state() != state, "the state holds nothing"
    restored = create()
    restored.restore_state(json.loads(json.dumps(state)))
    assert restored.export_state() == state
    detectors.detectors.start()  # a restart restores the committed state
    assert detectors.adapter().export_state() == state

    found = {}
    for camera_id in (CAMERA, OTHER):
        after = detectors.add(camera_id, spec[str(camera_id)]["after"])
        frames = detectors.detectors.buffer(camera_id)[-len(after) :]
        configuration = original.configuration(camera_id, detectors.detectors.store)
        for label, subject in (("original", original), ("restored", restored)):
            found.setdefault(label, {})[camera_id] = [
                event
                for frame in frames
                for event in subject.process(copy.deepcopy(frame), configuration)
            ]
    for camera_id in (CAMERA, OTHER):
        wanted = times(EXPECTED["round_trip"][str(camera_id)])
        events = found["original"][camera_id]
        assert [at(e["event_time"]) for e in events] == wanted, camera_id
    assert found["restored"] == found["original"]
    assert restored.export_state() == original.export_state()


@pytest.mark.parametrize("point, when", POINTS)
def test_48_ct2_4_a_crash_between_the_writes_loses_and_repeats_no_event(
    make, point, when
):
    # The second step decides the event of 02:30:00. The process stops before
    # or after the commit of the state with the cursor, the event file's
    # replacement or the acknowledgement, and restarts.
    spec = RESTART["crash"]
    clean = make("clean")
    clean.add(CAMERA, spec["first"])
    clean.step()
    clean.add(CAMERA, spec["step"])
    clean.detectors.arm()
    clean.step()
    sequence = clean.detectors.sequence[clean.detectors.armed :]
    index = point_index(sequence, point)
    clean.add(CAMERA, spec["after"])
    clean.step()
    assert clean.times() == times(EXPECTED["crash"])
    wanted = {"events": clean.in_file(), "bytes": clean.event_bytes()}
    wanted["state"] = clean.committed()

    detectors = make("crash")
    detectors.add(CAMERA, spec["first"])
    detectors.step()
    detectors.add(CAMERA, spec["step"])
    detectors.detectors.arm(Crash(f"{when} {point}"), index=index, when=when)
    detectors.detectors.crash_step()
    assert detectors.detectors.fault is None, "the process did not stop"
    detectors.step()  # a new runtime: the restart
    assert detectors.in_file()[:1] == wanted["events"][:1]  # the same event_id
    detectors.add(CAMERA, spec["after"])
    detectors.step()

    assert detectors.event_bytes() == wanted["bytes"]  # each event once
    assert detectors.committed() == wanted["state"]  # nothing learned twice


def reset_run(make, name, cause):
    """Camera 2's visit, then camera 1's in a step that stops before its
    publication. With a cause, camera 1 is reset at the restart."""
    spec = RESTART["reset"]
    subject = make(name)
    for camera_id in (CAMERA, OTHER):
        subject.add(camera_id, spec["first"][str(camera_id)])
    subject.step()
    subject.add(CAMERA, spec["step"][str(CAMERA)])
    if cause is None:
        subject.step()
    else:
        subject.detectors.arm(Crash("before publishing"), kind="events")
        subject.detectors.crash_step()
        subject.detectors.start()
        subject.adapter().reset(CAMERA, cause)
    for camera_id in (CAMERA, OTHER):
        subject.add(camera_id, spec["after"][str(camera_id)])
    subject.step()
    return subject.in_file()


def order(events):
    return [[event["camera_id"], at(event["event_time"])] for event in events]


@pytest.mark.parametrize("cause", CAUSES)
def test_48_ct2_5_a_reset_clears_only_the_cameras_visit_and_seen_tracks(make, cause):
    wanted = EXPECTED["reset"]
    clean = reset_run(make, "clean", None)
    assert order(clean) == [[c, at(t)] for c, t in wanted["without_reset"]]

    published = reset_run(make, "reset", cause)

    assert order(published) == [[c, at(t)] for c, t in wanted["published"]]
    # the pending event of camera 1 is published first and unchanged
    assert published[1] == clean[1]
    # p1 continues after the reset and alerts again, from the kept baseline
    first, again = (e for e in published if e["camera_id"] == CAMERA)
    assert again["anomaly"]["baseline_id"] == first["anomaly"]["baseline_id"]
    count = again["anomaly"]["baseline_sample_count"]
    assert count == wanted["baseline_sample_count"]
    # camera 2's visit is kept: p2 at 02:30:06 gives no event, p3 after the
    # rearm does, as without the reset
    others = [e for e in published if e["camera_id"] == OTHER]
    assert others == [e for e in clean if e["camera_id"] == OTHER]
