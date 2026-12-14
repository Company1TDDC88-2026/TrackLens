"""#885: saved Gathering settings across the real frame runtime."""

import copy
import json
from datetime import datetime
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_camera
from tests.python.level2.ct4.test_ct4_gathering_frame_confirmation import raw_frame

from company1.derivation.frame_rules import FrameRulesRuntime
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_settings_runtime.json").read_text()
)


class MissingSettingsIntegration(AssertionError):
    """A required Gathering baseline/scoring integration is not delivered."""


class Runtime:
    def __init__(self, root, monkeypatch):
        self.root = root
        for key, name in (
            ("RULES_DIR", "rules"),
            ("BASELINE_DIR", "baselines"),
            ("DERIVED_DIR", "derived"),
        ):
            monkeypatch.setenv(key, str(root / name))
        self.store = ConfigurationStore()
        self.values = copy.deepcopy(CASE["settings"])
        self.camera = CASE["camera"]
        self.other = CASE["other_camera"]
        self.cameras = [frame_camera(camera_id=c) for c in (self.camera, self.other)]
        for camera in (self.camera, self.other):
            self.save({}, camera)
        self.start()

    def save(self, changes, camera=None):
        camera = self.camera if camera is None else camera
        current = self.store.get(camera, "gathering") or self.values
        self.store.save(
            camera, "gathering", {k: current[k] for k in self.values} | changes
        )

    def start(self):
        self.runtime = FrameRulesRuntime(
            self.root / "frames", self.root / "derived", self.cameras, self.store
        )
        self.adapter = self.runtime.adapters["gathering"]

    def view(self, camera=None):
        inspect = getattr(self.adapter, "baseline_snapshot", None)
        if not callable(inspect):
            raise MissingSettingsIntegration(
                "#885 needs #877 baseline_snapshot to verify live settings"
            )
        return copy.deepcopy(inspect(self.camera if camera is None else camera))

    def feed(self, steps, camera=None):
        camera = self.camera if camera is None else camera
        folder = self.root / "frames" / str(camera)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / CASE["frame_file"]
        with path.open("a") as sink:
            for step in steps:
                sink.write(raw_frame(step) + "\n")
        return self.runtime.step().get("gathering", [])

    def group(self, offset=0, camera=None):
        return self.feed(
            [{**step, "t": step["t"] + offset} for step in CASE["sequence"]], camera
        )

    def published(self):
        path = self.root / "derived/micro_event/gathering_frames.statistical.jsonl"
        return path.read_bytes() if path.exists() else b""


@pytest.fixture
def live(tmp_path, monkeypatch):
    return Runtime(tmp_path, monkeypatch)


pytestmark = pytest.mark.issue(885)


def test_47_ct4_126_saved_settings_activation(live, monkeypatch):
    seen = []
    original = live.adapter.process

    def observe(frame, configuration):
        seen.append((frame["record_id"], copy.deepcopy(configuration)))
        return original(frame, configuration)

    monkeypatch.setattr(live.adapter, "process", observe)
    live.group()
    saved = live.store.get(live.camera, "gathering")
    draft = copy.deepcopy(saved) | CASE["tuning_change"]
    live.feed(CASE["next_frame"])
    assert seen[-1][1]["version"] == saved["version"]
    assert seen[-1][1]["gathering_percentile"] != draft["gathering_percentile"]
    live.save(CASE["tuning_change"])
    live.feed(CASE["after_save"])
    assert seen[-1][1]["version"] == live.store.get(live.camera, "gathering")["version"]


@pytest.mark.parametrize("change", CASE["definition_changes"])
def test_47_ct4_127_group_definition_rebuild(live, change):
    live.group()
    before = live.view()
    assert sum(before["sample_counts"]) > 0
    live.save(change)
    assert live.feed(CASE["after_save"]) == []
    after = live.view()
    assert after["baseline_id"] != before["baseline_id"]
    assert sum(after["sample_counts"]) == 0


@pytest.mark.parametrize("change", CASE["compatible_changes"])
def test_47_ct4_128_compatible_settings_reuse_samples(live, change):
    live.group()
    before = live.view()
    live.save(change)
    live.feed(CASE["after_save"])
    after = live.view()
    for key in ("baseline_id", "sample_counts", "size_counts"):
        assert after[key] == before[key]


def test_47_ct4_129_incompatible_baseline_replacement(live):
    live.group()
    before = live.view()
    live.save(CASE["timezone_change"])
    live.feed(CASE["after_save"])
    after = live.view()
    assert after["baseline_id"] != before["baseline_id"]
    assert after["timezone"] == CASE["timezone_change"]["timezone"]
    assert sum(after["sample_counts"]) == 0
    # Gathering is Human-only: no invented class-grouping configuration field.


def test_47_ct4_130_learning_window_resize(live):
    live.group()
    before = live.view()
    live.save({"learning_window_days": CASE["window_sizes"][1]})
    # After shortening, a one-day bucket remains at its exact expiry and expires
    # one microsecond later. Empty frames advance frame time without samples.
    for stamp, retained in CASE["window_boundary"]:
        step = {
            "t": (
                datetime.fromisoformat(stamp) - datetime.fromisoformat(CASE["origin"])
            ).total_seconds(),
            "layout": "empty",
        }
        live.feed([step])
        assert sum(live.view()["sample_counts"]) == retained
    live.save({"learning_window_days": CASE["window_sizes"][0]})
    live.feed(CASE["after_window"])
    assert live.view()["baseline_id"] == before["baseline_id"]
    assert sum(live.view()["sample_counts"]) == 0, (
        "extension reconstructed discarded frames"
    )


def test_47_ct4_133_restart_preserves_history(live):
    live.group()
    before = live.view()
    checkpoint = copy.deepcopy(live.runtime.adapter_checkpoints["gathering"])
    # Seed the documented producer/runtime handoff, then change current settings.
    # Recovery must publish these already-decided original values unchanged.
    cursors = {c["camera_id"]: c["cursor"] for c in checkpoint["cameras"]}
    pending = [copy.deepcopy(CASE["pending_event"])]
    checkpoint["pending"] = pending
    live.runtime._save_adapter("gathering", checkpoint)
    live.save(CASE["tuning_change"])
    published = live.published()
    live.start()
    live.runtime.step()
    assert live.view() == before
    assert live.published().startswith(published)
    restored = live.runtime.adapter_checkpoints["gathering"]
    assert restored["pending"] == []
    assert {c["camera_id"]: c["cursor"] for c in restored["cameras"]} == cursors
    if pending:
        events = [json.loads(line) for line in live.published().splitlines()]
        assert all(event in events for event in pending)
    # A continuity reset preserves learning aggregates/cursor; detection state
    # may reset. Check durable state after the reset and a second restart.
    live.adapter.reset(live.camera, "missing_buffer")
    assert live.view() == before
    live.runtime.step()
    live.start()
    assert live.view() == before


def test_47_ct4_135_rebuild_isolation(live):
    live.group()
    live.group(camera=live.other)
    before = live.view(live.other)
    live.save(CASE["definition_changes"][0])
    live.feed(CASE["after_save"])
    assert live.view(live.other) == before
    live.group(offset=CASE["next_group_offset"], camera=live.other)
    assert sum(live.view(live.other)["sample_counts"]) > sum(before["sample_counts"])
    assert live.other in live.runtime.adapter_positions["gathering"]
    assert all(
        live.other in live.runtime.saved[rule]
        for rule in ("forbidden_zone", "long_dwell")
    )


@pytest.mark.parametrize("change", CASE["definition_changes"])
def test_saved_definition_replaces_frame_baseline_after_restart(live, change):
    live.group()
    before = live.view()
    live.save(change)
    live.start()
    live.feed(CASE["after_save"])
    after = live.view()
    assert after["baseline_id"] != before["baseline_id"]
    assert sum(after["sample_counts"]) == 0
    live.start()
    assert live.view() == after
