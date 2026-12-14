"""#1288, FR-401/404/410/411: a new Blocked camera view reference.
49-CT5-60 to 49-CT5-73 (test issue #1310).

Test contract, derived from #1288, FR-410 (#1277) and ADR 0024 (decisions 5, 7
and 8), on top of the Runtime of #1287 (test issue #1309). The developer of
#1288 may revise it:

- Runtime(..., status_dir=...) writes each camera's status after every step,
  also when the check is disabled or nothing is saved, to
  <status_dir>/<camera_id>.blocked_view.json: camera_id, state (no_reference,
  calibrating, insufficient_reference or ready) and updated_at (ISO 8601 with
  a timezone). The ADR names the file and the states, not the keys.
- The request is <store.dir>/<camera_id>/blocked_view.calibration.json, with
  the key id. The step that first sees a new id takes the first of its 15
  samples; the step with the 15th has the result in its status.

The cases are fictional, in tests/data/samples_data/ct5/
blocked_view_calibration.json, and their results in tests/data/
expected_results/ct5/. A case that expects no event first checks that the
confirm case of #1287 gives one. Missing production code raises
MissingCalibration.
"""

import copy
import inspect
import json
import uuid
from datetime import datetime
from pathlib import Path

import pytest
from tests.python.ct5_support import blocked_view_pixels
from tests.python.level1.ct5.test_ct5_blocked_view_episodes import (
    CAMERA,
    DATA,
    NO_OBSERVATION,
    ROOT,
    TYPE,
    Episodes,
    control,
    expanded,
    runtime_class,
)

CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct5/blocked_view_calibration.json").read_text()
)["cases"]
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/blocked_view_calibration.json").read_text()
)

pytestmark = [
    pytest.mark.issue(1288),
]


class MissingCalibration(AssertionError):
    """The #1288 calibration of Blocked camera view is not implemented."""


class Calibration(Episodes):
    """One calibration case. store replaces the stub store in
    the tests through the API."""

    def __init__(self, folder, name, *, out=None, camera=CAMERA, store=None):
        self.own = CASES[name]
        self.real_store = store
        self.rules = folder / "rules"
        self.status_dir = folder / "status"
        self.states = []
        super().__init__(
            folder, self.own.get("base", "confirm"), out=out, camera=camera
        )
        self.name = name

    def start(self):
        if self.real_store is not None:
            self.store = self.real_store
        else:
            self.store.dir = self.rules
        runtime = runtime_class()
        if "status_dir" not in inspect.signature(runtime).parameters:
            raise MissingCalibration("#1288 requires Runtime(..., status_dir=...)")
        self.runtime = runtime(
            self.cameras,
            self.buffer_dir,
            self.out,
            self.state,
            self.store,
            decode=self.decode,
            status_dir=self.status_dir,
        )

    def decode(self, path):
        path = Path(path)
        buffer = self.buffers[int(path.parent.name)]
        if buffer.scenes.get(path.name) == "moved":
            return blocked_view_pixels("clear")[::-1]
        return buffer.decode(path)

    def entries(self):
        result = []
        for entry in expanded(self.own["samples"]):
            if isinstance(entry, str):
                result.append(dict.fromkeys(self.cameras, entry))
            elif "each" in entry:
                kinds = [expanded([entry["each"][str(c)]]) for c in self.cameras]
                result += [
                    dict(zip(self.cameras, row, strict=True))
                    for row in zip(*kinds, strict=True)
                ]
            else:
                result.append(entry)
        return result

    def deliver(self, entry):
        if "request" in entry:
            self.request(entry["request"])
        elif "restart" in entry:
            self.start()
        elif "look" in entry:
            self.states.append({str(c): self.status(c)["state"] for c in self.cameras})
        else:
            super().deliver(entry)

    def request(self, camera_id):
        path = self.rules / str(camera_id) / f"{TYPE}.calibration.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"id": uuid.uuid4().hex}))

    def status(self, camera_id):
        path = self.status_dir / f"{camera_id}.{TYPE}.json"
        assert path.exists(), f"no status file for camera {camera_id}"
        return json.loads(path.read_text())

    def calibrate(self):
        if self.own.get("calibrated", True):
            return super().calibrate()
        self.at = 0
        return self

    def check(self):
        assert self.found() == EXPECTED["events"].get(self.name, [])
        assert self.states == EXPECTED["states"].get(self.name, [])
        return self

    def versions(self):
        return [e["attributes"]["reference_version"] for e in self.published()]


def run(folder, name):
    return Calibration(folder / name, name).run().check()


def test_49_ct5_60_fifteen_samples_after_the_request_give_a_new_reference(tmp_path):
    control(tmp_path)
    run(tmp_path, "fifteen")


@pytest.mark.parametrize("reason", NO_OBSERVATION)
def test_49_ct5_61_missing_unreadable_repeated_and_stale_samples_are_not_counted(
    tmp_path, reason
):
    run(tmp_path, f"invalid_{reason}")


@pytest.mark.parametrize("name", ["moved_then_cover", "moved_then_clear"])
def test_49_ct5_62_success_monitors_against_the_new_reference(tmp_path, name):
    run(tmp_path, name)


def test_49_ct5_63_success_ends_the_open_episode_and_keeps_its_event(tmp_path):
    episodes = Calibration(tmp_path, "success_open").calibrate()
    entries = episodes.entries()
    for entry in entries[:4]:
        episodes.deliver(entry)
    written = episodes.event_bytes()
    assert len(written.splitlines()) == 1
    for entry in entries[4:-4]:  # the calibration
        episodes.deliver(entry)
        assert episodes.event_bytes() == written
    for entry in entries[-4:]:
        episodes.deliver(entry)
    episodes.check()
    assert episodes.event_bytes().splitlines()[0] == written.splitlines()[0]
    first, second = episodes.versions()
    assert first != second


@pytest.mark.parametrize("name", ["failure_open", "failure_closed"])
def test_49_ct5_64_failure_keeps_the_reference_and_the_open_episode(tmp_path, name):
    episodes = run(tmp_path, name)
    first, second = episodes.versions()
    assert first == second
    usable = [e["attributes"]["usable_regions"] for e in episodes.published()]
    assert usable == [12, 12]


def test_49_ct5_65_retry_after_failure_succeeds(tmp_path):
    run(tmp_path, "retry")


@pytest.mark.parametrize("name", ["pending_failure", "pending_success", "recovering"])
def test_49_ct5_66_calibration_pauses_events_and_resets_both_streaks(tmp_path, name):
    run(tmp_path, name)


@pytest.mark.parametrize("name", ["disabled", "unsaved"])
def test_49_ct5_67_disabled_or_unsaved_camera_can_be_calibrated(tmp_path, name):
    control(tmp_path)
    episodes = Calibration(tmp_path / name, name)
    before = copy.deepcopy(episodes.store.saved)
    episodes.run().check()
    assert episodes.store.saved == before


def test_49_ct5_68_failure_without_a_reference_gives_no_events_until_a_retry(tmp_path):
    run(tmp_path, "no_reference")


@pytest.mark.parametrize("name", ["settings_changed", "settings_identical"])
def test_49_ct5_69_changed_settings_recalibrate_and_an_identical_save_does_not(
    tmp_path, name
):
    run(tmp_path, name)


@pytest.mark.parametrize("name", ["settings_open", "settings_open_manual"])
def test_49_ct5_70_settings_recalibration_waits_for_the_open_episode(tmp_path, name):
    run(tmp_path, name)


def test_49_ct5_71_each_request_is_handled_once_and_a_newer_one_starts_again(
    tmp_path, monkeypatch
):
    run(tmp_path, "newer_request")

    episodes = Calibration(tmp_path / "superseded", "crash").calibrate()
    *pending, final = episodes.entries()
    for entry in pending:
        episodes.deliver(entry)

    def supersede(path):
        episodes.request(CAMERA)
        return episodes.decode(path)

    with monkeypatch.context() as patch:
        patch.setattr(episodes.runtime, "decode", supersede)
        episodes.deliver(final)

    camera = json.loads(episodes.state.read_text())["cameras"][str(CAMERA)]
    assert camera["episode"]["open_event_id"] == episodes.published()[0]["event_id"]
    for _ in range(DATA["calibration_samples"] - 1):
        episodes.sample({CAMERA: "moved"})
    assert episodes.status(CAMERA)["state"] == "calibrating"
    episodes.sample({CAMERA: "moved"})
    assert episodes.status(CAMERA)["state"] == "ready"


def test_49_ct5_72_another_camera_goes_on_during_calibration(tmp_path):
    run(tmp_path, "two_cameras")


def test_49_ct5_73_status_file_follows_the_four_states(tmp_path):
    episodes = run(tmp_path, "states")
    status = episodes.status(CAMERA)
    assert status["camera_id"] == CAMERA
    assert datetime.fromisoformat(status["updated_at"]).tzinfo is not None
    # nothing is left of the temporary file
    names = [path.name for path in episodes.status_dir.iterdir()]
    assert names == [f"{CAMERA}.{TYPE}.json"]
