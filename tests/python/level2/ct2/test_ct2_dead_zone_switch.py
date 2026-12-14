"""#1181 (FR-294, #984): Dead Zone events switched on or off per camera, through
CT1's frame-detector runtime (test issue for #1181). 48-CT2-30 to 48-CT2-36.

The operator saves a setting that holds only enabled, saved here with
ConfigurationStore as PUT /cameras/{id}/rules/dead_zone saves it. Without a
saved setting events are off. While they are off every frame is processed and
learned as when they are on, including the visit state of FR-291 and FR-293,
but no event is published, not even later. A change applies from the next
frame the same runtime processes, without a restart, and resets nothing: the
runtime resets a camera when its configuration's version changes (#832), so
the checkpoint keeps the version main published with, and the detector state
equals that of a run with events always on. An event decided while events
were on and still pending is published once, with its event_id.

The runs use the Harness of the readiness tests (#1077), which saves
enabled: true for cameras 1 and 2; forget() removes it. The frames are the
share_7_0 case of publish.json (#1081) and the batches of switch.json, built
from the parts of restart.json (#1082), one buffer file per batch and camera
and one step per batch. A baseline is the camera's baseline_id and date-hour
aggregates in the adapter's exported state. dead-zone-1181-main.jsonl holds
the lines main published for share_7_0 before #1181. The tests are in their
own file, as the publish and restart tests are marked for #1081 and #1082.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_dead_zone import at, detection, record
from tests.python.level2.ct2.test_ct2_dead_zone_publish import PUBLISH
from tests.python.level2.ct2.test_ct2_dead_zone_readiness import Harness, api_module
from tests.python.level2.ct2.test_ct2_dead_zone_restart import RESTART
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

from company1.derivation import watch

ROOT = Path(__file__).resolve().parents[4]
SWITCH = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead_zone/switch.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-1181.json").read_text()
)["switch"]
MAIN_LINES = (
    (ROOT / "tests/data/expected_results/ct2/dead-zone-1181-main.jsonl")
    .read_text()
    .splitlines()
)
MAIN_VERSION = json.loads(MAIN_LINES[0])["config_version"]
SHARE_7_0 = (PUBLISH["parts"], PUBLISH["cases"]["share_7_0"])
BATCHES = [(RESTART["parts"] | SWITCH["parts"], batch) for batch in SWITCH["batches"]]
NAME = "dead_zone"
EVENT_FILE = "dead_zone.statistical.jsonl"
pytestmark = [
    pytest.mark.issue(1181),
]


def records(camera_id, parts, names):
    """The named parts' frame records for the camera in frame_time order."""
    planned = {}  # moment -> (detections, ended)

    def stream(spec, day=0):
        moment = at(spec["from"]) + timedelta(days=day)
        until = at(spec["until"]) + timedelta(days=day)
        while moment < until:
            planned.setdefault(moment, ([], []))
            moment += timedelta(seconds=spec["every"])

    for name in names:
        for step in parts[name]:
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


class Switches(Harness):
    """The readiness Harness, fed one batch per step to a running runtime."""

    def add(self, batch, cameras=(1,)):
        """Write the batch to a new buffer file of each camera."""
        parts, names = batch
        for camera_id in cameras:
            found = records(camera_id, parts, names)
            first = at(found[0]["frame_time"])
            path = self.detectors.frames / str(camera_id) / frame_name(first)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(raw_line(r) + "\n" for r in found))

    def step(self):
        if self.detectors.runtime is None:
            self.restart()
        self.detectors.runtime.step()

    def run(self, batches, cameras=(1,)):
        for batch in batches:
            self.add(batch, cameras)
            self.step()
        return self

    def switch(self, camera_id, enabled):
        """Save the camera's setting, as PUT .../rules/dead_zone."""
        self.detectors.store.save(camera_id, NAME, {"enabled": enabled})

    def lines(self):
        path = self.detectors.out / "micro_event" / EVENT_FILE
        return path.read_text().splitlines() if path.exists() else []

    def times(self, camera_id=1):
        return [
            at(event["event_time"])
            for event in map(json.loads, self.lines())
            if event["camera_id"] == camera_id
        ]

    def state(self):
        return self.detectors.runtime.adapters[NAME].export_state()

    def baseline(self, camera_id):
        (entry,) = (e for e in self.state()["baselines"] if e["camera_id"] == camera_id)
        return entry

    def position(self, camera_id):
        """The camera's committed position in the adapter's checkpoint."""
        path = self.detectors.out / "frame_detectors" / f"{NAME}.json"
        saved = json.loads(path.read_text())
        return next(e for e in saved["cameras"] if e["camera_id"] == camera_id)


@pytest.fixture
def make(tmp_path, monkeypatch):
    """Runs in their own folders, each finished before the next is made."""
    made = []

    def build(name, enabled=(1, 2)):
        # create_app's route annotations need the real datetime (#1077)
        monkeypatch.setattr(api_module, "datetime", datetime)
        made.append(Switches(tmp_path / name, monkeypatch))
        for camera_id in {1, 2} - set(enabled):
            made[-1].forget(camera_id)
        return made[-1]

    yield build
    for subject in made:
        subject.client.close()


def times(values):
    return [at(value) for value in values]


def only(lines, wanted):
    return [line for line in lines if at(json.loads(line)["event_time"]) in wanted]


def test_48_ct2_30_without_a_saved_setting_no_line_is_written(make):
    control = make("on").run([SHARE_7_0])
    assert control.lines(), "the control publishes the share_7_0 event"

    off = make("off", enabled=()).run([SHARE_7_0])

    assert off.lines() == []
    found = off.position(1)
    assert found["version"] == MAIN_VERSION
    assert found["latest"] == control.position(1)["latest"], "frames not processed"


def test_48_ct2_31_saved_enabled_gives_the_lines_of_main(make):
    # camera 1 has enabled: true saved, camera 2 no saved setting
    subject = make("mixed", enabled=(1,)).run([SHARE_7_0], cameras=(1, 2))

    assert subject.lines() == MAIN_LINES
    for camera_id in (1, 2):
        assert subject.position(camera_id)["version"] == MAIN_VERSION, camera_id


def test_48_ct2_32_events_off_learns_the_same_baseline(make):
    control = make("on").run([SHARE_7_0])
    off = make("off", enabled=()).run([SHARE_7_0])

    assert control.lines() and off.lines() == []
    learned = control.baseline(1)
    assert learned["date_hours"], "the control learned nothing"
    assert off.baseline(1) == learned


def test_48_ct2_33_off_and_on_apply_from_the_next_frame_without_a_reset(make):
    # 02:30 is published while on, 02:31 decided while off, 02:45 after on
    control = make("control").run(BATCHES)
    assert control.times() == times(EXPECTED["all_on"])
    subject = make("switched").run(BATCHES[:1])
    runtime = subject.detectors.runtime

    subject.switch(1, False)
    subject.run(BATCHES[1:2])
    assert subject.times() == times(EXPECTED["all_on"][:1])
    assert subject.position(1)["version"] == MAIN_VERSION
    subject.switch(1, True)
    subject.run(BATCHES[2:])

    assert subject.detectors.runtime is runtime, "no restart"
    assert subject.times() == times(EXPECTED["on_off_on"])
    assert subject.lines() == only(control.lines(), times(EXPECTED["on_off_on"]))
    assert subject.position(1)["version"] == MAIN_VERSION
    assert subject.state() == control.state(), "the baseline or visit was reset"


def test_48_ct2_34_an_event_decided_while_off_stays_unpublished_and_suppressed(make):
    # 02:30 is decided while off. After on, p1 and the new p2 at 02:30:06
    # still belong to that visit and give no event, which they would after a
    # reset; p3 at 02:31, after the empty 02:30:10 interval rearms it, does.
    control = make("control").run(BATCHES[:2])
    subject = make("switched", enabled=(2,)).run(BATCHES[:1])
    assert subject.lines() == []

    subject.switch(1, True)
    subject.run(BATCHES[1:2])

    assert subject.times() == times(EXPECTED["off_on"])
    assert subject.lines() == only(control.lines(), times(EXPECTED["off_on"]))
    assert subject.state() == control.state()


@pytest.mark.parametrize("restart", [False, True], ids=["next-step", "restart"])
def test_48_ct2_35_a_pending_event_is_published_once_after_switching_off(
    make, monkeypatch, restart
):
    control = make("control").run(BATCHES[:1])
    real = watch.publish
    failed = []

    def fail_in_first_step(events_dir, events, *, filename=None):
        # the step retries for each camera, so every try of that step fails
        if filename == EVENT_FILE and failing:
            failed.extend(e for e in events if e not in failed)
            raise OSError("fictional failed publish")
        return real(events_dir, events, filename=filename)

    subject = make("pending")
    monkeypatch.setattr(watch, "publish", fail_in_first_step)
    failing = True
    subject.run(BATCHES[:1])
    failing = False
    assert [at(event["event_time"]) for event in failed] == times(
        EXPECTED["all_on"][:1]
    )
    assert subject.lines() == []

    subject.switch(1, False)
    subject.add(BATCHES[1])  # would decide 02:31
    if restart:
        subject.restart()
    subject.step()
    subject.step()

    assert subject.lines() == control.lines()
    (event,) = map(json.loads, subject.lines())
    assert event["event_id"] == failed[0]["event_id"]


def test_48_ct2_36_events_on_for_camera_1_leave_camera_2_unchanged(make):
    control = make("both_on").run(BATCHES[:2], cameras=(1, 2))
    both_off = make("both_off", enabled=()).run(BATCHES[:2], cameras=(1, 2))

    subject = make("camera_1", enabled=(1,)).run(BATCHES[:2], cameras=(1, 2))

    assert subject.times(2) == []
    camera_1 = [line for line in control.lines() if json.loads(line)["camera_id"] == 1]
    assert subject.lines() == camera_1
    assert subject.baseline(2) == both_off.baseline(2)
