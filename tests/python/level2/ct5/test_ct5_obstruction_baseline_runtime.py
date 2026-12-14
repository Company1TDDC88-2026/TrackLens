"""#1169, FR-198: Camera obstruction's baseline in the frame rules runtime.
48-CT5-38 to 48-CT5-41 (test issue #1176).

Test contract, derived from #1169, ADR 0021 decisions 6 and 7 and the
checkpoint protocol of #832-#834 (docs/deployment/README.md), with the
adapter contract of tests/python/level1/ct5/test_ct5_obstruction_baseline.py.
The developer of #1169 may revise it:

The runtime commits the adapter's export_state() under DERIVED_DIR in
frame_detectors/camera_obstruction.json, with each camera's cursor. The
adapter writes the reader copy of each camera's baseline from committed
state only, as one JSON file under <BASELINE_DIR>/<camera_id>/camera_obstruction/,
with the content of baseline_copy(camera_id), and never reads it back. A
restart restores the committed state, and a crash or failed step before or
after the commit counts no window twice. A reset and the enabled setting
survive a restart.

The frames go through CT1's FrameRulesRuntime with #834's Recovery harness,
written as the frame.v1 messages capture stores, for cameras 1 and 2 of
CT1's camera configs. The runtime gets the level 1 stub store, since saving
camera_obstruction.json is #1170's. A step happens before each save and
check of a case, and at its steps; one more frame inside the open window
then lets the adapter write the copies of the committed state.
"""

import json
from datetime import datetime, timedelta

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct5.test_ct5_obstruction_baseline import (
    ADAPTER,
    EXPECTED,
    NAME,
    cameras,
    case,
    check_copy,
    record,
    required,
    start,
    store_of,
    timeline,
)
from tests.python.level2.ct1.test_ct1_frame_detector_recovery import Crash, Recovery
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

pytestmark = [
    pytest.mark.issue(1169),
]


class Runs(Recovery):
    """#834's harness for the real camera_obstruction adapter: its
    checkpoint is the "state" of the faults."""

    def __init__(self, folder, monkeypatch, name):
        required(ADAPTER, "create")
        self.name = name
        super().__init__(folder, monkeypatch, [], cameras=tuple(cameras(name)))
        self.adapters = [NAME]
        self.store = store_of(name)
        self.pending = {camera_id: [] for camera_id in cameras(name)}
        self.checks = {}
        self.steps = 0
        self.last = 0

    def adapter(self):
        assert self.runtime is not None and NAME in self.runtime.adapters, (
            f"the runtime has no {NAME} adapter (#1169)"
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

    def advance(self, restart=False, fault=None):
        """One step over the written frames: in this runtime, after a
        restart, or with a fault at the checkpoint and its recovery."""
        self.flush()
        if restart:
            self.start()
        if fault == "crash_after_checkpoint":
            self.arm(Crash(), kind="state", when="after")
            self.crash_step()
            self.arm()
            self.step()
        elif fault == "crash_before_checkpoint":
            self.arm(Crash(), kind="state", when="before")
            self.crash_step()
            self.arm()
            self.step()
        elif fault == "failed_step":
            self.arm(OSError("fictional checkpoint failure"), kind="state")
            self.step()
            self.arm()
            self.step()
        else:
            self.step()
        self.steps += 1

    def run(self, restart=False, fault=None, fault_step=1):
        """The case's timeline, then one frame inside the open window."""
        cuts = list(case(self.name).get("steps", []))

        def advance():
            chosen = fault if self.steps == fault_step else None
            self.advance(restart=restart, fault=chosen)

        for seconds, kind, camera_id, value in timeline(self.name):
            while cuts and seconds >= cuts[0]:
                advance()
                cuts.pop(0)
            if kind == "frame":
                self.pending[camera_id].append(value)
                self.last = seconds
            elif kind == "save":
                advance()
                self.store.save(camera_id, value)
            elif kind == "check":
                advance()
                self.checks[value] = {
                    c: json.loads(json.dumps(self.adapter().baseline_copy(c)))
                    for c in self.pending
                }
            else:
                raise AssertionError(f"{kind} is not used in the runtime tests")
        advance()
        self.settle(2)
        return self

    def settle(self, seconds):
        """One empty frame per camera, seconds after the last, and a step."""
        moment = start(self.name) + timedelta(seconds=self.last + seconds)
        for camera_id in self.pending:
            self.pending[camera_id].append(record(camera_id, moment, [], 10_000))
        self.advance()

    def copy_file(self, camera_id):
        folder = self.baselines / str(camera_id) / NAME
        files = sorted(folder.glob("*.json")) if folder.exists() else []
        assert len(files) == 1, f"camera {camera_id} copy files: {files}"
        return files[0]

    def copy(self, camera_id):
        return json.loads(self.copy_file(camera_id).read_text(encoding="utf-8"))


def test_48_ct5_38_checkpoint_under_derived_and_copy_under_baseline_dir(
    tmp_path, monkeypatch
):
    name = "learn"
    expected = EXPECTED["copies"][name]["1"]
    runs = Runs(tmp_path, monkeypatch, name).run()

    saved = json.loads((runs.out / "frame_detectors" / f"{NAME}.json").read_text())
    assert saved["state"] == json.loads(json.dumps(runs.adapter().export_state()))
    copy = runs.copy(1)
    check_copy(copy, expected, 1)
    assert copy["baseline_id"] == runs.adapter().baseline_copy(1)["baseline_id"]

    # The copy is for readers only: a changed copy is not restored from.
    runs.copy_file(1).write_text(
        json.dumps({**copy, "baseline_id": "tampered", "sample_counts": [99] * 24})
    )
    runs.start()
    runs.settle(4)
    restored = json.loads(json.dumps(runs.adapter().baseline_copy(1)))
    check_copy(restored, expected, 1)
    assert restored["baseline_id"] == copy["baseline_id"]


def test_48_ct5_39_restart_gives_same_baseline_as_uninterrupted(tmp_path, monkeypatch):
    name = "learn"
    straight = Runs(tmp_path / "straight", monkeypatch, name).run()
    restarted = Runs(tmp_path / "restarted", monkeypatch, name).run(restart=True)

    assert restarted.copy(1) == straight.copy(1)
    check_copy(restarted.copy(1), EXPECTED["copies"][name]["1"], 1)
    assert json.loads(json.dumps(restarted.adapter().export_state())) == json.loads(
        json.dumps(straight.adapter().export_state())
    )


@pytest.mark.parametrize(
    "fault", ["crash_after_checkpoint", "crash_before_checkpoint", "failed_step"]
)
def test_48_ct5_40_retry_after_failure_counts_each_frame_once(
    tmp_path, monkeypatch, fault
):
    name = "learn"
    runs = Runs(tmp_path, monkeypatch, name).run(fault=fault, fault_step=1)
    check_copy(runs.copy(1), EXPECTED["copies"][name]["1"], 1)


@pytest.mark.parametrize("name", ["reset_enabled", "reset_disabled"])
def test_48_ct5_41_reset_and_enabled_state_survive_restart(tmp_path, monkeypatch, name):
    # Every step runs in a new runtime, restored from the checkpoint.
    runs = Runs(tmp_path, monkeypatch, name).run(restart=True)
    checks = EXPECTED["checks"][name]
    for label, expected in checks.items():
        for camera, spec in expected.items():
            check_copy(runs.checks[label][int(camera)], spec, int(camera))
    final = checks[list(checks)[-1]]
    for camera, spec in final.items():
        check_copy(runs.copy(int(camera)), spec, int(camera))
    assert runs.store.get(1, NAME)["enabled"] is True
