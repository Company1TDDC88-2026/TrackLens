"""#1165, FR-199/202/203/204/210: Camera obstruction episodes in the frame
rules runtime. 48-CT5-56 to 48-CT5-58 (test issue #1183).

Test contract, derived from #1165, the checkpoint and pending-publication
protocol of #832-#834 (docs/deployment/README.md) and the adapter contract of
tests/python/level1/ct5/test_ct5_obstruction_episodes.py. The developer of
#1165 may revise it:

The runtime commits the adapter's export_state() with each camera's cursor
and the pending events, then publishes the events to
<DERIVED_DIR>/micro_event/camera_obstruction.statistical.jsonl and
acknowledges them. The adapter keeps its pending streak, active episode and
published events in that state, so a restart, a settings change or a crash
before or after any of the three writes publishes each event once, with the
same ID and bytes as a run without them. event_time and confirmation_time
come from the frames' frame_time.

The frames go through CT1's FrameRulesRuntime with #834's Recovery harness,
written as the frame.v1 messages capture stores, for camera 1 of CT1's camera
configs, with the level 1 stub store, since saving camera_obstruction.json is
#1170's. The runtime steps at the case's steps, before each save and after
the last frame; one more frame then steps it once more.
"""

import json
from datetime import datetime

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct5.test_ct5_obstruction_episodes import (
    EXPECTED,
    NAME,
    adapter_instance,
    cameras,
    case,
    record,
    seconds_of,
    stamp,
    store_of,
    timeline,
)
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import (
    POINTS,
    Crash,
    Recovery,
    point_index,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

EVENT_FILE = "camera_obstruction.statistical.jsonl"

pytestmark = [
    pytest.mark.issue(1165),
]


class Runs(Recovery):
    """#834's harness for the real camera_obstruction adapter: its
    checkpoint is the "state" and its event file the "events" of the
    faults."""

    def __init__(self, folder, monkeypatch, name):
        adapter_instance()
        self.name = name
        super().__init__(folder, monkeypatch, [], cameras=tuple(cameras(name)))
        self.adapters = [NAME]
        self.event_files = {EVENT_FILE}
        self.store = store_of(name)
        self.pending = {camera_id: [] for camera_id in cameras(name)}
        self.last = 0
        self.probed = None

    def adapter(self):
        assert self.runtime is not None and NAME in self.runtime.adapters, (
            f"the runtime has no {NAME} adapter (#1165)"
        )
        return self.runtime.adapters[NAME]

    def flush(self):
        """Write each camera's pending frames to a new frame file."""
        for camera_id, records in self.pending.items():
            if not records:
                continue
            first = datetime.fromisoformat(records[0]["frame_time"])
            path = self.frames / str(camera_id) / frame_name(first)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(raw_line(r) + "\n" for r in records))
            records.clear()

    def advance(self, restart=False, last=None):
        """One step over the written frames, in this runtime or after a
        restart; last steps instead when given."""
        self.flush()
        if restart:
            self.start()
        if last is None:
            self.step()
        else:
            last(self)

    def run(self, restart=False, last=None):
        """The case's timeline with a step at each of its steps and save,
        the last step over its remaining frames, then one more frame."""
        cuts = list(case(self.name).get("steps", []))
        for seconds, kind, camera_id, value in timeline(self.name):
            while cuts and seconds >= cuts[0]:
                self.advance(restart)
                cuts.pop(0)
            if kind == "frame":
                self.pending[camera_id].append(value)
                self.last = seconds
            elif kind == "save":
                self.advance(restart)
                self.store.save(camera_id, value)
            else:
                raise AssertionError(f"{kind} is not used in the runtime tests")
        self.advance(restart, last)
        for camera_id in self.pending:
            self.pending[camera_id].append(record(camera_id, self.last + 2, [], 10_000))
        self.advance(restart)
        return self

    def times(self):
        """[event_time, confirmation_time] of each published event, in
        seconds after origin."""
        return [
            [
                seconds_of(event["event_time"]),
                seconds_of(event["attributes"]["confirmation_time"]),
            ]
            for event in self.published(EVENT_FILE)
        ]

    def event_bytes(self):
        path = self.out / "micro_event" / EVENT_FILE
        return path.read_bytes() if path.exists() else None

    def restored(self):
        """The state a restart restores, before it steps."""
        self.start()
        return json.loads(json.dumps(self.adapter().export_state()))


def expected_times(name):
    return [[event[1], event[2]] for event in EXPECTED["events"][name]]


def test_48_ct5_56_runtime_publishes_event_with_frame_times(tmp_path, monkeypatch):
    # Steps at 310 s and 320 s are inside the streak; the restarted run has
    # a new runtime at every step.
    name = "confirm"
    straight = Runs(tmp_path / "straight", monkeypatch, name).run()
    restarted = Runs(tmp_path / "restarted", monkeypatch, name).run(restart=True)

    assert straight.times() == expected_times(name)
    [event] = straight.published(EVENT_FILE)
    first, confirmed = EXPECTED["events"][name][0][1:]
    assert event["event_time"] == stamp(first)
    assert event["attributes"]["confirmation_time"] == stamp(confirmed)
    assert event["object_track_id"] is None
    assert restarted.event_bytes() == straight.event_bytes()


@pytest.mark.parametrize("point, when", POINTS)
def test_48_ct5_57_crash_between_checkpoint_and_publish_loses_and_repeats_no_event(
    tmp_path, monkeypatch, point, when
):
    # The last step confirms the event. The process stops before or after
    # the commit of the state with the cursor, the event file's replacement
    # or the acknowledgement, and restarts.
    name = "confirm"

    def probe(runs):
        runs.arm()
        runs.step()
        runs.probed = runs.sequence[runs.armed :]

    clean = Runs(tmp_path / "clean", monkeypatch, name).run(last=probe)
    index = point_index(clean.probed, point)

    def crash(runs):
        runs.arm(Crash(f"{when} {point}"), index=index, when=when)
        runs.crash_step()
        assert runs.fault is None, "the process did not stop"
        runs.step()  # a new runtime: the restart

    crashed = Runs(tmp_path / "crash", monkeypatch, name).run(last=crash)

    assert crashed.times() == expected_times(name)
    assert crashed.event_bytes() == clean.event_bytes()  # each event once
    assert crashed.restored() == clean.restored()  # nothing decided twice


def test_48_ct5_58_episode_across_settings_change_then_recovery_and_second_episode(
    tmp_path, monkeypatch
):
    # The first episode is confirmed at 330 s; a percentile change is saved
    # at 345 s during it and every step restarts the runtime. The window
    # with a track at 370 s re-arms, and zeros from 380 s confirm a second
    # episode under the new version.
    name = "settings_then_second_episode"
    confirm = Runs(tmp_path / "confirm", monkeypatch, "confirm").run()
    runs = Runs(tmp_path / "settings", monkeypatch, name).run(restart=True)

    assert runs.times() == expected_times(name)
    first, second = runs.published(EVENT_FILE)  # distinct IDs, checked there
    assert runs.event_bytes().splitlines()[0] == confirm.event_bytes().splitlines()[0]
    assert second["config_version"] == runs.store.get(1, NAME)["version"]
    assert second["config_version"] != first["config_version"]
