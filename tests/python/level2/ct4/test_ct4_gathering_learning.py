"""#1014 learning and publication across the real Gathering frame path."""

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python import ct4_frames_only_support as bundle
from tests.python.level2.ct4.test_ct4_gathering_events import FLOW

from company1.derivation.frame_detectors.gathering import Gathering
from company1.rules.config import ConfigurationStore

DATA = Path(__file__).resolve().parents[3] / "data"
CASE = json.loads((DATA / "samples_data/ct4/gathering_learning.json").read_text())


@pytest.mark.issue(1215)
def test_48_ct4_103_learns_confirmed_pair_once_without_event(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    assert bundle.feed(detector, bundle.CASE["sequences"]["pair"], configuration) == []
    view = detector.baseline_snapshot(bundle.CASE["camera_id"])
    bucket = next(
        (b for b in view["buckets"] if b["date"] == bundle.stamp(5)[:10]), None
    )
    assert bucket is not None, "a confirmed pair must create its local-date bucket"
    assert bucket["hour"] == bundle.EXPECTED["hour"]
    assert bucket["size_counts"] == {"2": bundle.EXPECTED["pair_count"]}
    assert detector.export_state()["episodes"] == []


@pytest.mark.issue(1215)
def test_48_ct4_104_scores_before_learning_excluding_pairs(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(
        tmp_path, monkeypatch, counts=bundle.CASE["rank_counts"]
    )
    configuration["n_min_baseline"] = bundle.EXPECTED["rank_sample_count"]
    confirmed = bundle.group(3)
    detector.judge_group(confirmed, configuration)
    score = confirmed["score"]
    assert score["sample_count"] == bundle.EXPECTED["rank_sample_count"]
    assert score["percentile_rank"] == pytest.approx(bundle.EXPECTED["rank"])
    assert score["qualifies"] is bundle.EXPECTED["rank_qualifies"]
    view = detector.baseline_snapshot(bundle.CASE["camera_id"])
    assert (
        view["size_counts"][bundle.EXPECTED["hour"]]
        == bundle.EXPECTED["learned_rank_counts"]
    )


@pytest.mark.issue(1215)
def test_48_ct4_105_readiness_counts_only_groups_at_minimum(tmp_path, monkeypatch):
    results = []
    for counts in bundle.CASE["readiness_counts"]:
        detector, configuration = bundle.adapter(tmp_path, monkeypatch, counts=counts)
        configuration["n_min_baseline"] = bundle.CASE["readiness_minimum"]
        confirmed = bundle.group(3)
        detector.judge_group(confirmed, configuration)
        assert confirmed["score"]["sample_count"] == counts["3"]
        # Use a fresh adapter so this inspection does not learn twice.
        detector, _ = bundle.adapter(tmp_path, monkeypatch, counts=counts)
        results.append(
            len(
                bundle.feed(detector, bundle.CASE["sequences"]["triple"], configuration)
            )
        )
    assert results == bundle.EXPECTED["readiness_events"]


@pytest.mark.issue(1215)
def test_48_ct4_106_pair_neither_starts_nor_continues_episode(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    # Pairs alone never create an episode.
    pair = bundle.group(2)
    detector.judge_group(pair, configuration)
    assert detector.export_state()["episodes"] == []
    # A previously reported triple expires despite pairs at its anchor.
    first = bundle.group(3, seconds=bundle.CASE["first_episode_seconds"])
    detector.judge_group(first, configuration)
    old_episode = first["episode_id"]
    for seconds in bundle.CASE["episode_pair_times"]:
        detector.judge_group(bundle.group(2, seconds), configuration)
    later = bundle.group(3, bundle.CASE["episode_triple_time"])
    detector.judge_group(later, configuration)
    assert later["episode_id"] != old_episode
    assert later["publish"] is True


@pytest.mark.issue(1215)
def test_48_ct4_107_minimum_change_preserves_legacy_baseline(tmp_path, monkeypatch):
    detector, configuration = bundle.adapter(tmp_path, monkeypatch, legacy=True)
    before = detector.baseline_snapshot(bundle.CASE["camera_id"])
    store = ConfigurationStore(tmp_path / "rules")
    configuration["n_min_group"] = bundle.CASE["changed_minimum"]
    bundle.save_settings(store, configuration)
    saved = detector.configuration(bundle.CASE["camera_id"], store)
    bundle.feed(detector, [bundle.CASE["empty_frame"]], saved)
    after = detector.baseline_snapshot(bundle.CASE["camera_id"])
    assert after["baseline_id"] == before["baseline_id"]
    assert after["buckets"] == before["buckets"]
    # Retained pairs become usable immediately when lowering the minimum.
    detector, _ = bundle.adapter(
        tmp_path, monkeypatch, counts=bundle.CASE["rank_counts"]
    )
    confirmed = bundle.group(2)
    detector.judge_group(confirmed, saved)
    assert confirmed["score"]["sample_count"] == sum(
        bundle.CASE["rank_counts"].values()
    )


@pytest.mark.issue(1215)
def test_48_ct4_108_sample_changes_reset_and_window_shrink_prunes(
    tmp_path, monkeypatch
):
    for field, value in bundle.CASE["sample_changes"].items():
        detector, configuration = bundle.adapter(tmp_path, monkeypatch, legacy=True)
        before = detector.baseline_snapshot(bundle.CASE["camera_id"])
        configuration.update({field: value, "version": f"fictional-change-{field}"})
        bundle.feed(detector, [bundle.CASE["before_reset_frame"]], configuration)
        empty = detector.baseline_snapshot(bundle.CASE["camera_id"])
        assert empty["baseline_id"] != before["baseline_id"]
        assert empty["buckets"] == []
        # The replacement baseline must also learn pairs under n_min_group=3.
        sequence = copy.deepcopy(bundle.CASE["sequences"]["pair"])
        for step in sequence:
            if step["t"] >= 5:
                step["t"] += configuration["t_confirm"] - 5
        bundle.feed(detector, sequence, configuration)
        buckets = detector.baseline_snapshot(bundle.CASE["camera_id"])["buckets"]
        assert len(buckets) == 1, "replacement baseline must learn its first pair"
        assert buckets[0]["size_counts"] == bundle.EXPECTED["pair_bucket_counts"]
    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    state = detector.export_state()
    state["baselines"][0]["buckets"].append(copy.deepcopy(bundle.CASE["old_bucket"]))
    detector.restore_state(state)
    configuration["learning_window_days"] = bundle.CASE["short_window"]
    bundle.feed(detector, [bundle.CASE["empty_frame"]], configuration)
    after = detector.baseline_snapshot(bundle.CASE["camera_id"])
    assert after["baseline_id"] == bundle.CASE["baseline"]["baseline_id"]
    assert after["buckets"] == bundle.CASE["baseline"]["buckets"]


@pytest.mark.issue(1215)
def test_48_ct4_109_frozen_baseline_allows_minimum_change_only(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    detector, configuration = bundle.adapter(tmp_path, monkeypatch, legacy=True)
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    camera = json.loads(
        (bundle.DATA / "samples_data/ct1/config/camera.json").read_text()
    )
    camera["camera_id"] = bundle.CASE["camera_id"]
    camera_path = tmp_path / "camera.json"
    camera_path.write_text(json.dumps(camera))
    monkeypatch.setenv("CAMERA_CONFIG", str(camera_path))
    configuration["learning_enabled"] = False
    store = ConfigurationStore()
    bundle.save_settings(store, configuration)
    before = detector.baseline_snapshot(bundle.CASE["camera_id"])
    url = f"/cameras/{bundle.CASE['camera_id']}/rules/gathering"
    with_client = TestClient(create_app())  # no DB lifespan, like the API tests
    try:
        request = store.get(bundle.CASE["camera_id"], "gathering") | {
            "sensitivity_level": "custom"
        }
        request.pop("camera_id")
        response = with_client.put(
            url, json=request | {"n_min_group": bundle.CASE["changed_minimum"]}
        )
        assert response.status_code == 200, response.text
        saved = store.get(bundle.CASE["camera_id"], "gathering")
        assert saved["n_min_group"] == bundle.CASE["changed_minimum"]
        bundle.feed(detector, [bundle.CASE["empty_frame"]], saved)
        after = detector.baseline_snapshot(bundle.CASE["camera_id"])
        assert after["baseline_id"] == before["baseline_id"]
        assert after["buckets"] == before["buckets"]
        changes = bundle.CASE["sample_changes"] | {
            "learning_window_days": bundle.CASE["short_window"]
        }
        for field, value in changes.items():
            request = {key: value for key, value in saved.items() if key != "camera_id"}
            rejected = with_client.put(
                url, json=request | {"sensitivity_level": "custom", field: value}
            )
            assert rejected.status_code == 422, rejected.text
            assert "enable learning" in rejected.text.lower()
            assert store.get(bundle.CASE["camera_id"], "gathering") == saved
    finally:
        with_client.close()


@pytest.mark.issue(1215)
def test_48_ct4_110_committed_baseline_copy_keeps_pairs(tmp_path, monkeypatch):
    from company1.derivation.frame_detectors.gathering import read_frame_baseline_copy

    detector, configuration = bundle.adapter(tmp_path, monkeypatch)
    runtime = bundle.runtime(tmp_path, configuration, detector)
    bundle.append_frames(tmp_path, bundle.CASE["sequences"]["pair"])
    runtime.step()
    runtime.step()  # copies are published from committed state on a later export
    runtime.step()
    baseline = read_frame_baseline_copy(
        tmp_path / "baselines", bundle.CASE["camera_id"]
    )["baseline"]
    bucket = next(
        (b for b in baseline["buckets"] if b["date"] == bundle.stamp(5)[:10]), None
    )
    assert bucket is not None, "the committed copy must include the confirmed pair"
    assert bucket["size_counts"] == {"2": bundle.EXPECTED["pair_count"]}


class LearningTransitionMissing(AssertionError):
    """A runtime outcome explicitly required by #1014 is missing."""


def require_transition(condition, message):
    if not condition:
        raise LearningTransitionMissing(message)


def shifted(value, offset):
    return (datetime.fromisoformat(value) + offset).isoformat()


class LearningRuntime:
    def __init__(self, root, monkeypatch, path):
        self.root = root
        self.path = path
        self.camera = FLOW["camera"]["camera_id"]
        for name, folder in (
            ("RULES_DIR", "rules"),
            ("BASELINE_DIR", "baselines"),
            ("DERIVED_DIR", "derived"),
        ):
            monkeypatch.setenv(name, str(root / folder))
        self.store = ConfigurationStore()
        self.rules = self.store.path(self.camera, "gathering")
        self.rules.parent.mkdir(parents=True, exist_ok=True)
        self.rules.write_text(
            json.dumps(FLOW["configuration"] | {"camera_id": self.camera})
        )
        self.settings(enabled=True, learning=True)
        self.position = 0
        self.frame = Gathering()
        self.frame.restore_state({"baselines": [FLOW["frame_baseline"]]})

    def settings(self, *, enabled, learning):
        saved = self.store.get(self.camera, "gathering")
        saved |= {
            "enabled": enabled,
            "learning_enabled": learning,
            "version": f"fixture-{enabled}-{learning}",
        }
        # A versioned on-disk rule isolates runtime checks from the PUT tests.
        self.rules.write_text(json.dumps(saved))

    def restart(self):
        state = self.frame.export_state()
        self.frame = Gathering()
        self.frame.restore_state(json.loads(json.dumps(state)))

    def observation(self, offset=timedelta(), *, frames=None):
        if self.path == "frame":
            result = []
            for original in FLOW["frames"] if frames is None else frames:
                frame = copy.deepcopy(original)
                frame["frame_time"] = shifted(frame["frame_time"], offset)
                frame["record_id"] += f"-{offset.total_seconds()}"
                configuration = self.frame.configuration(self.camera, self.store)
                if configuration is not None:
                    result.extend(self.frame.process(frame, configuration))
            return result

    def baseline(self):
        value = self.frame.baseline_snapshot(self.camera)
        return value["baseline_id"], value["buckets"], value["sample_counts"]

    def empty_baseline(self):
        self.frame.restore_state({})


@pytest.fixture(params=["frame"])
def runtime(tmp_path, monkeypatch, request):
    return LearningRuntime(tmp_path, monkeypatch, request.param)


@pytest.mark.issue(1014)
@pytest.mark.parametrize(
    "enabled,learning",
    CASE["switches"],
    ids=[
        "detect-and-learn",
        "detect-frozen",
        "learn-without-publishing",
        "neither",
    ],
)
def test_48_ct4_16_learning_and_detection_are_independent(runtime, enabled, learning):
    runtime.settings(enabled=enabled, learning=learning)
    before = runtime.baseline()
    assert sum(before[2]) > 0
    events = runtime.observation()
    after = runtime.baseline()
    require_transition(
        bool(events) is enabled, "Gathering publication must follow Enable"
    )
    require_transition(
        (after != before) is learning,
        "learning must follow learning_enabled independently",
    )


@pytest.mark.issue(1014)
def test_48_ct4_17_baseline_stays_frozen_across_expiry_and_restart(runtime):
    before = runtime.baseline()
    assert sum(before[2]) > 0
    runtime.settings(enabled=True, learning=False)
    runtime.observation(timedelta(days=CASE["expired_days"]))
    require_transition(
        runtime.baseline() == before, "window expiry modified a frozen baseline"
    )
    runtime.restart()
    runtime.observation(timedelta(days=CASE["expired_days"]))
    require_transition(
        runtime.baseline() == before, "restart or replay modified a frozen baseline"
    )


@pytest.mark.issue(1014)
def test_48_ct4_18_insufficient_frozen_baseline_blocks_publication(runtime):
    runtime.empty_baseline()
    runtime.settings(enabled=True, learning=False)
    assert runtime.observation() == [], "detection needs a sufficient matching baseline"


@pytest.mark.issue(1014)
def test_48_ct4_19_reenabling_learning_resumes_only_after_activation(runtime):
    frozen = runtime.baseline()
    runtime.settings(enabled=True, learning=False)
    assert len(runtime.observation()) == 1, (
        "a sufficient frozen baseline must still detect"
    )
    require_transition(
        runtime.baseline() == frozen, "a frozen baseline learned its observed group"
    )
    runtime.restart()
    assert runtime.observation() == [], "replay duplicated a published group"
    runtime.settings(enabled=True, learning=True)
    offset = timedelta(minutes=CASE["second_group_minutes"])
    assert runtime.observation(offset), "the next eligible episode should still publish"
    require_transition(
        runtime.baseline() != frozen, "learning did not resume for new observations"
    )


@pytest.mark.issue(1014)
def test_48_ct4_19_learning_toggle_keeps_frame_confirmation(tmp_path, monkeypatch):
    runtime = LearningRuntime(tmp_path, monkeypatch, "frame")
    before = runtime.baseline()
    confirming = CASE["confirming_frame_index"]
    assert runtime.observation(frames=FLOW["frames"][:confirming]) == []
    runtime.settings(enabled=True, learning=False)
    events = runtime.observation(frames=FLOW["frames"][confirming:])
    require_transition(
        len(events) == 1,
        "learning-only change reset an in-progress confirmation interval",
    )
    require_transition(
        runtime.baseline() == before, "confirmed group changed the frozen baseline"
    )
