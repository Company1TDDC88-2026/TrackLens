"""#877 / FR-222: decided frame-baseline checkpoint and copy behavior.

Use the real #874 adapter, normaliser/reader and #834 durable runtime. Proposed
internal inspection seams, for review (not public/state/copy format decisions):
 adapter.baseline_snapshot(camera_id) -> view with baseline_id, camera_id,
 timezone, input='frame', sample_counts[24] and size_counts[24] histograms.
 module.read_frame_baseline_copy(baseline_dir, camera_id) -> mapping with
 baseline (same view), manifest (baseline_id/camera_id/input/timezone view),
 baseline_path and manifest_path. The reader may normalize any storage format.

The architect-decided buckets expire by latest frame_time, strictly after the
local hour end plus the configured number of 24-hour days. Window changes
preserve identity and never reconstruct discarded data. The inspection view
adds buckets: a list of date/hour/size_counts mappings; this normalized test
projection does not pin the internal subtree, external filename or copy hook.
Two idle steps permit an eventual copy of the last committed state through
the existing runtime contract, without inventing a post-commit callback.
"""

import copy
import importlib
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_camera
from tests.python.level2.ct4.test_ct4_gathering_frame_confirmation import raw_frame

from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLE = json.loads(
    (DATA / "samples_data/ct4/gathering_frame_baseline.json").read_text()
)
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_frame_baseline.json").read_text()
)
MODULE = "company1.derivation.frame_detectors.gathering"


class MissingGatheringFrameBaseline(AssertionError):
    """An owned frame baseline adapter/inspection entry point is pending."""


def baseline_view(value):
    # Ignore extra provenance/status fields; no storage/schema layout is pinned.
    return {
        key: copy.deepcopy(value[key])
        for key in (
            "baseline_id",
            "camera_id",
            "timezone",
            "input",
            "sample_counts",
            "size_counts",
        )
    }


class Frames:
    def __init__(self, module, tmp_path, monkeypatch):
        self.module, self.root = module, tmp_path
        self.frames = tmp_path / "frames"
        self.out = tmp_path / "derived"
        self.baselines = tmp_path / "baselines"
        self.settings = {
            c: copy.deepcopy(SAMPLE["settings"])
            for c in (SAMPLE["camera_id"], SAMPLE["other_camera_id"])
        }
        self.files = {}
        self.cameras = [frame_camera(camera_id=c) for c in self.settings]
        original = module.create

        def create():
            detector = original()
            if not callable(getattr(detector, "baseline_snapshot", None)):
                raise MissingGatheringFrameBaseline(
                    "#877 requires baseline_snapshot inspection view"
                )
            monkeypatch.setattr(
                detector,
                "configuration",
                lambda camera_id, store: copy.deepcopy(self.settings[camera_id]),
            )
            return detector

        # Check missing seams outside the runtime, which logs import failures.
        create()
        if not callable(getattr(module, "read_frame_baseline_copy", None)):
            raise MissingGatheringFrameBaseline(
                "#877 requires read_frame_baseline_copy inspection reader"
            )
        monkeypatch.setattr(module, "create", create)
        self.runtime = None
        self.zero_id = None

    def append(self, case, camera=None, offset=0):
        camera = SAMPLE["camera_id"] if camera is None else camera
        steps = [{**s, "t": s["t"] + offset} for s in SAMPLE["sequences"][case]]
        if camera not in self.files:
            moment = datetime.fromisoformat("2026-11-17T10:00:00.000000Z") + timedelta(
                seconds=steps[0]["t"]
            )
            path = (
                self.frames / str(camera) / moment.strftime("%Y%m%dT%H%M%S.%fZ.jsonl")
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            self.files[camera] = path
        with self.files[camera].open("a") as output:
            for step in steps:
                output.write(raw_frame(step) + "\n")

    def start(self):
        self.runtime = FrameRulesRuntime(
            self.frames, self.out, self.cameras, ConfigurationStore(self.root / "rules")
        )
        assert self.module.NAME in self.runtime.adapters
        return self.runtime

    def step(self):
        return self.runtime.step()

    def view(self, camera=None):
        camera = SAMPLE["camera_id"] if camera is None else camera
        return baseline_view(
            self.runtime.adapters[self.module.NAME].baseline_snapshot(camera)
        )

    def count(self, camera=None):
        return sum(self.view(camera)["sample_counts"])

    @property
    def checkpoint(self):
        return self.out / "frame_detectors" / f"{self.module.NAME}.json"

    def copy(self, camera=None, optional=False):
        camera = SAMPLE["camera_id"] if camera is None else camera
        try:
            info = copy.deepcopy(
                self.module.read_frame_baseline_copy(self.baselines, camera)
            )
            info["baseline"] = baseline_view(info["baseline"])
            return info
        except FileNotFoundError:
            if optional:
                return None
            raise

    def flush_copy(self):
        self.step()
        self.step()
        return self.copy()

    def bootstrap(self, confirm=True):
        self.append("start")
        self.start()
        self.step()
        self.zero_id = self.view()["baseline_id"]
        if confirm:
            self.append("confirm")
            self.step()
        return self


@pytest.fixture
def frames(monkeypatch, tmp_path):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name not in (MODULE, "company1.statistics.gathering"):
            raise
        raise MissingGatheringFrameBaseline(f"#877 requires {MODULE}") from error
    if not callable(getattr(module, "create", None)):
        raise MissingGatheringFrameBaseline(f"#877 requires {MODULE}.create")
    return Frames(module, tmp_path, monkeypatch)


def assert_one(view, hour=EXPECTED["hour"]):
    assert view["input"] == EXPECTED["input"]
    assert len(view["sample_counts"]) == len(view["size_counts"]) == 24
    assert sum(view["sample_counts"]) == 1
    assert view["sample_counts"][hour] == 1
    assert view["size_counts"][hour] == EXPECTED["size_counts"]
    assert view["baseline_id"]


pytestmark = [pytest.mark.issue(877)]


def test_47_ct4_79_confirmed_group_is_learned_once_by_camera_and_local_moment_hour(
    frames,
):
    h = frames.bootstrap()
    assert_one(h.view())
    h.append("later")
    h.step()
    h.step()
    assert_one(h.view())


def test_47_ct4_80_unconfirmed_group_does_not_add_a_baseline_sample(frames):
    h = frames.bootstrap(confirm=False)
    h.append("unconfirmed")
    h.step()
    assert h.count() == 0


def test_47_ct4_81_restart_resumes_after_committed_cursor_without_double_learning(
    frames,
):
    h = frames.bootstrap()
    before = copy.deepcopy(h.view())
    saved = json.loads(h.checkpoint.read_text())
    camera = next(c for c in saved["cameras"] if c["camera_id"] == SAMPLE["camera_id"])
    assert camera["cursor"] == [h.files[SAMPLE["camera_id"]].name, 4]
    h.start()
    h.step()
    assert h.view() == before
    h.append("later")
    h.step()
    assert h.view() == before


@pytest.mark.parametrize("damage", ["remove", "corrupt"])
def test_47_ct4_82_external_copy_is_never_restart_authority(frames, damage):
    h = frames.bootstrap()
    info = h.flush_copy()
    before = copy.deepcopy(h.view())
    path = Path(info["baseline_path"])
    if damage == "remove":
        path.unlink()
    else:
        path.write_text('{"fictional_poison":true,"samples":999999}\n')
    h.start()
    h.step()
    assert h.view() == before
    repaired = h.flush_copy()
    assert repaired["baseline"] == before


def test_47_ct4_83_lost_checkpoint_starts_new_empty_baseline_without_raw_rebuild(
    frames, monkeypatch
):
    from company1.ingestion import records

    h = frames.bootstrap()
    info = h.flush_copy()
    old = h.view()["baseline_id"]
    h.checkpoint.unlink()
    for path in h.files.values():
        path.unlink()
    h.files.clear()

    def forbidden(*args, **kwargs):
        raise AssertionError(
            "Expired frame baselines cannot rebuild from completed tracks"
        )

    original_reader = records.read_records
    for name, module in list(sys.modules.items()):
        if name.startswith("company1.") and module is not None:
            for attribute, value in list(vars(module).items()):
                if value is original_reader:
                    monkeypatch.setattr(module, attribute, forbidden)
    h.append("empty")
    h.start()
    h.step()
    assert h.count() == 0
    assert h.view()["baseline_id"] not in (old, h.zero_id)
    assert Path(info["baseline_path"]).is_relative_to(h.baselines)


def test_47_ct4_84_timezone_change_starts_empty_with_new_baseline_identity(frames):
    h = frames.bootstrap()
    old = h.view()["baseline_id"]
    h.settings[SAMPLE["camera_id"]].update(SAMPLE["compatibility"]["timezone"])
    h.append("empty")
    h.step()
    assert h.count() == 0
    assert h.view()["baseline_id"] != old
    assert h.view()["timezone"] == "UTC"


def test_47_ct4_85_percentile_and_minimum_count_change_reuse_frame_baseline(frames):
    h = frames.bootstrap()
    old = copy.deepcopy(h.view())
    h.settings[SAMPLE["camera_id"]].update(SAMPLE["compatibility"]["thresholds"])
    h.append("empty")
    h.step()
    assert_one(h.view())
    assert h.view()["baseline_id"] == old["baseline_id"]
    assert h.view()["size_counts"] == old["size_counts"]


def test_47_ct4_86_two_cameras_keep_independent_counts_and_local_hours(frames):
    h = frames.bootstrap()
    other = SAMPLE["other_camera_id"]
    offset = SAMPLE["other_camera_offset"]
    # Candidate starts before the hour boundary; its confirmation moment
    # falls in the next hour, which must own the learned sample.
    h.append("start", other, offset)
    h.append("confirm", other, offset)
    h.step()
    assert_one(h.view())
    assert_one(h.view(other), EXPECTED["other_hour"])
    assert h.view(other)["camera_id"] == other
    h.flush_copy()
    h.step()
    assert_one(h.copy(other)["baseline"], EXPECTED["other_hour"])


@pytest.mark.parametrize("when", ["before", "after"])
def test_47_ct4_87_checkpoint_failure_keeps_learning_and_cursor_consistent(
    frames, monkeypatch, when
):
    h = frames.bootstrap(confirm=False)
    h.append("confirm")
    original = os.replace
    fired = []

    def replace(src, dst, *args, **kwargs):
        hit = Path(dst) == h.checkpoint and not fired
        if hit:
            fired.append(True)
            if when == "before":
                raise OSError("fictional checkpoint failure before replace")
        result = original(src, dst, *args, **kwargs)
        if hit:
            raise OSError("fictional checkpoint failure after replace")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", replace)
        h.step()
    assert fired
    assert h.count() == (0 if when == "before" else 1)
    info = h.copy(optional=True)
    if info is not None:
        assert sum(info["baseline"]["sample_counts"]) <= h.count()
    h.start()
    h.step()
    h.flush_copy()
    assert_one(h.view())
    assert h.copy()["baseline"] == h.view()


@pytest.mark.parametrize("when", ["before", "after"])
def test_47_ct4_88_interrupted_copy_update_retries_from_authoritative_state(
    frames, monkeypatch, when
):
    h = frames.bootstrap(confirm=False)
    h.append("confirm")
    original = os.replace
    fired = []

    def replace(src, dst, *args, **kwargs):
        hit = Path(dst).is_relative_to(h.baselines) and not fired
        if hit:
            fired.append(True)
            if when == "before":
                raise OSError("fictional external-copy failure")
        result = original(src, dst, *args, **kwargs)
        if hit:
            raise OSError("fictional external-copy failure after replace")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", replace)
        h.step()
        h.step()
    assert fired
    h.start()
    h.step()
    info = h.flush_copy()
    assert_one(h.view())
    assert info["baseline"] == h.view()
    assert info["manifest"]["baseline_id"] == h.view()["baseline_id"]


def test_47_ct4_89_checkpoint_and_copies_live_on_persistent_storage(frames):
    h = frames.bootstrap()
    saved = json.loads(h.checkpoint.read_text())

    assert isinstance(saved["state"], dict)
    assert_one(h.view())
    assert not h.checkpoint.is_relative_to(h.frames)
    info = h.flush_copy()
    for key in ("baseline_path", "manifest_path"):
        path = Path(info[key])
        assert path.is_file()
        assert path.is_relative_to(h.baselines / str(SAMPLE["camera_id"]) / "gathering")
        assert not path.is_relative_to(h.frames)


def test_47_ct4_90_pruned_frame_buffer_does_not_erase_committed_baseline(frames):
    h = frames.bootstrap()
    before = copy.deepcopy(h.view())
    for path in h.files.values():
        path.unlink()
    h.start()
    h.step()
    assert h.view() == before


@pytest.mark.parametrize(
    "cause", ["missing_buffer", "backwards_time", "config_version"]
)
def test_47_ct4_91_continuity_reset_preserves_compatible_learned_aggregates(
    frames, cause
):
    h = frames.bootstrap()
    before = copy.deepcopy(h.view())
    h.runtime.adapters[h.module.NAME].reset(SAMPLE["camera_id"], cause)
    assert h.view() == before


def test_47_ct4_92_pending_event_baseline_and_cursor_share_real_durable_checkpoint(
    frames, monkeypatch
):
    h = frames.bootstrap(confirm=False)
    detector = h.runtime.adapters[h.module.NAME]
    original = getattr(detector, "judge_group", None)
    if not callable(original):
        raise MissingGatheringFrameBaseline("#877 requires #874 judge_group handoff")
    pending = copy.deepcopy(SAMPLE["pending_event"])

    def judge(*args, **kwargs):
        return [*original(*args, **kwargs), copy.deepcopy(pending)]

    monkeypatch.setattr(detector, "judge_group", judge)
    # Isolate only the synthetic downstream event's filename routing (#881).
    h.runtime.adapter_file_by_type[h.module.NAME]["gathering"] = (
        "gathering_frames.statistical.jsonl"
    )
    path = h.out / "micro_event" / "gathering_frames.statistical.jsonl"
    real_replace = os.replace
    fired = []

    def replace(src, dst, *args, **kwargs):
        if Path(dst) == path:
            # Both cameras may retry this adapter in the same runtime step.
            # Keep publication unavailable until this fault context ends.
            fired.append(True)
            raise OSError("fictional pending-event publication failure")
        return real_replace(src, dst, *args, **kwargs)

    h.append("confirm")
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", replace)
        h.step()
    assert fired
    assert_one(h.view())
    saved = json.loads(h.checkpoint.read_text())
    assert saved["pending"] == [pending]
    camera = next(c for c in saved["cameras"] if c["camera_id"] == SAMPLE["camera_id"])
    assert camera["cursor"] == [h.files[SAMPLE["camera_id"]].name, 4]
    h.start()
    h.runtime.adapter_file_by_type[h.module.NAME]["gathering"] = (
        "gathering_frames.statistical.jsonl"
    )
    h.step()
    h.step()
    assert_one(h.view())
    assert [json.loads(line) for line in path.read_text().splitlines()] == [pending]
    assert json.loads(h.checkpoint.read_text())["pending"] == []


class Window:
    """Use #874's real confirmed-group handoff and normalised frame clock.

    Geometry/confirmation is covered by the preceding runtime tests. These
    cases isolate learning already-judged groups from scoring/publication.
    """

    def __init__(self, frames):
        self.module = frames.module
        self.detector = frames.module.create()
        self.settings = copy.deepcopy(SAMPLE["settings"])
        self.index = 0
        self.last_frame = None

    def tick(self, moment, camera=None):
        self.index += 1
        camera = SAMPLE["camera_id"] if camera is None else camera
        raw = json.loads(raw_frame(SAMPLE["sequences"]["empty"][0]))
        raw["params"]["timestamp"] = moment
        raw["params"]["data"]["timestamp"] = moment
        kind, frame = normalise_frame(
            json.dumps(raw),
            frame_camera(camera_id=camera),
            f"fictional-window.jsonl:{self.index}",
        )
        assert kind == "frame"
        self.last_frame = copy.deepcopy(frame)
        self.detector.process(frame, copy.deepcopy(self.settings))

    def learn(self, group):
        self.tick(group["moment"], group["camera_id"])
        self.detector.judge_group(copy.deepcopy(group), copy.deepcopy(self.settings))

    def snapshot(self, camera=None):
        camera = SAMPLE["camera_id"] if camera is None else camera
        return copy.deepcopy(self.detector.baseline_snapshot(camera))

    def buckets(self, camera=None):
        view = self.snapshot(camera)
        if "buckets" not in view:
            raise MissingGatheringFrameBaseline(
                "#877 requires date/hour/size_counts bucket inspection projection"
            )
        return sorted(view["buckets"], key=lambda b: (b["date"], b["hour"]))

    def resize(self, days, version):
        self.settings.update(learning_window_days=days, version=version)


def assert_json_state(value):
    if isinstance(value, dict):
        assert all(isinstance(key, str) for key in value)
        for item in value.values():
            assert_json_state(item)
    elif isinstance(value, list):
        for item in value:
            assert_json_state(item)
    else:
        assert not isinstance(value, (tuple, set))


def test_47_ct4_156_buckets_separate_camera_local_date_hour_and_group_size(frames):
    w = Window(frames)
    for group in SAMPLE["window"]["groups"]:
        w.learn(group)
    for camera in (SAMPLE["camera_id"], SAMPLE["other_camera_id"]):
        buckets = w.buckets(camera)
        assert buckets == EXPECTED["buckets"][str(camera)]
        view = w.snapshot(camera)
        assert view["input"] == "frame"
        for hour in range(24):
            counts = {}
            for bucket in buckets:
                if bucket["hour"] == hour:
                    for size, count in bucket["size_counts"].items():
                        counts[size] = counts.get(size, 0) + count
            assert view["size_counts"][hour] == counts
            assert view["sample_counts"][hour] == sum(counts.values())


def test_47_ct4_157_bucket_expires_only_after_inclusive_frame_time_boundary(frames):
    w = Window(frames)
    w.learn(SAMPLE["window"]["groups"][0])
    identity = w.snapshot()["baseline_id"]
    w.tick(SAMPLE["window"]["boundary"])
    assert sum(w.snapshot()["sample_counts"]) == 1
    assert len(w.buckets()) == 1
    w.tick(SAMPLE["window"]["after_boundary"])
    assert sum(w.snapshot()["sample_counts"]) == 0
    assert w.buckets() == []
    assert w.snapshot()["baseline_id"] == identity


def test_47_ct4_158_shorter_window_drops_expired_buckets_without_reset(frames):
    w = Window(frames)
    w.learn(SAMPLE["window"]["groups"][0])
    w.tick(SAMPLE["window"]["resize_time"])
    assert len(w.buckets()) == 1
    identity = w.snapshot()["baseline_id"]
    w.resize(SAMPLE["window"]["short_days"], SAMPLE["window"]["short_version"])
    w.tick(SAMPLE["window"]["resize_next"])
    assert w.buckets() == []
    assert sum(w.snapshot()["sample_counts"]) == 0
    assert w.snapshot()["baseline_id"] == identity


def test_47_ct4_159_longer_window_keeps_remaining_buckets_without_reconstruction(
    frames,
):
    w = Window(frames)
    w.resize(SAMPLE["window"]["short_days"], SAMPLE["window"]["short_version"])
    w.learn(SAMPLE["window"]["groups"][0])
    recent = copy.deepcopy(SAMPLE["window"]["groups"][1])
    recent["moment"] = SAMPLE["window"]["resize_time"]
    w.learn(recent)
    assert sum(w.snapshot()["sample_counts"]) == 1
    before = w.buckets()
    identity = w.snapshot()["baseline_id"]
    w.resize(SAMPLE["window"]["long_days"], SAMPLE["window"]["long_version"])
    w.tick(SAMPLE["window"]["resize_next"])
    assert w.buckets() == before
    assert sum(w.snapshot()["sample_counts"]) == 1
    assert w.snapshot()["baseline_id"] == identity


def test_47_ct4_160_json_state_round_trip_retains_buckets_and_replay_position(frames):
    w = Window(frames)
    for group in SAMPLE["window"]["groups"]:
        w.learn(group)
    state = w.detector.export_state()
    assert_json_state(state)
    restored = w.module.create()
    restored.restore_state(json.loads(json.dumps(state, allow_nan=False)))
    for camera in (SAMPLE["camera_id"], SAMPLE["other_camera_id"]):
        assert restored.baseline_snapshot(camera) == w.snapshot(camera)
    restored.process(copy.deepcopy(w.last_frame), copy.deepcopy(w.settings))
    assert restored.export_state() == state


def test_47_ct4_161_saved_state_contains_only_bounded_aggregate_buckets(frames):
    w = Window(frames)
    w.settings["learning_window_days"] = SAMPLE["window"]["bound_days"]
    for hours in SAMPLE["window"]["many_group_offsets_hours"]:
        group = copy.deepcopy(SAMPLE["window"]["groups"][0])
        group["moment"] = (
            datetime.fromisoformat(group["moment"]) + timedelta(hours=hours)
        ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        w.learn(group)
    buckets = w.buckets()
    assert 0 < len(buckets) <= SAMPLE["window"]["bound_days"] * 24 + 1
    for bucket in buckets:
        assert set(bucket) == {"date", "hour", "size_counts"}
        assert all(isinstance(size, str) for size in bucket["size_counts"])
        assert all(isinstance(n, int) and n > 0 for n in bucket["size_counts"].values())
    state = w.detector.export_state()
    assert_json_state(state)
    encoded = json.dumps(state, allow_nan=False)
    for date in EXPECTED["expired_dates"]:
        assert date not in encoded
    restored = w.module.create()
    restored.restore_state(json.loads(encoded))
    assert restored.baseline_snapshot(SAMPLE["camera_id"]) == w.snapshot()


def test_47_ct4_162_runtime_checkpoint_prunes_expired_buckets_and_episodes(frames):
    h = frames.bootstrap()
    detector = h.runtime.adapters[h.module.NAME]
    before = json.loads(json.dumps(detector.export_state()))
    assert sum(h.view()["sample_counts"]) == 1
    h.append("empty", offset=SAMPLE["window"]["runtime_expiry_offset"])
    h.step()
    saved = json.loads(h.checkpoint.read_text())["state"]
    assert SAMPLE["window"]["expired_runtime_date"] not in json.dumps(saved)
    assert sum(h.view()["sample_counts"]) == 0

    def intervals(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in ("groups", "episodes"):
                    yield item
                yield from intervals(item)
        elif isinstance(value, list):
            for item in value:
                yield from intervals(item)

    assert any(intervals(before)), "fixture must contain a confirmed group/episode"
    assert not any(intervals(saved))
    h.start()
    h.step()
    assert sum(h.view()["sample_counts"]) == 0
