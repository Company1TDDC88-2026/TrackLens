"""#1219 / FR-305, FR-306, FR-308, FR-309, FR-324, FR-379, FR-380: the Sudden
scatter frame baseline.

The real adapter learns judged candidates, through the real frame rules
runtime or by direct judge_candidate calls with fictional judged candidates.
Proposed inspection seams (tests/python/ct4_scatter_frame_support.py):
 adapter.baseline_snapshot(camera_id) -> baseline_id, camera_id, timezone,
 input='frame', learning_window_days, sample_counts[24] (per local hour of
 day), value_counts[24] ({size: {value: count}}) and buckets (date, hour,
 counts as {size: {value: count}}); JSON keys are strings.
 module.read_frame_baseline_copy(baseline_dir, camera_id) -> baseline (that
 view), manifest, baseline_path and manifest_path, as Gathering's.
 candidate["score"] after judge_candidate, with score_candidate's fields.
"""

import copy
import json
import os
from pathlib import Path

import pytest
from tests.python.ct4_scatter_frame_support import (
    CANDIDATES,
    Runtime,
    fixture,
    frames,
    load_module,
    require,
    seed,
    seed_candidate,
    stamp,
)

SAMPLE = fixture("frame_baseline")
EXPECTED = fixture("frame_baseline", expected=True)
BASE = CANDIDATES["base"]
CAMERA = CANDIDATES["camera_id"]
SCENARIO = CANDIDATES["scenarios"][SAMPLE["scenario"]]
HOUR = EXPECTED["hour"]

pytestmark = pytest.mark.issue(1219)

VIEW_KEYS = (
    "baseline_id",
    "camera_id",
    "timezone",
    "input",
    "learning_window_days",
    "sample_counts",
    "value_counts",
)


def view_of(value):
    """The tested part of a snapshot or copy, with string count keys."""
    result = {key: copy.deepcopy(value[key]) for key in VIEW_KEYS}
    result["value_counts"] = json.loads(json.dumps(result["value_counts"]))
    result["buckets"] = sorted(
        (
            {
                "date": bucket["date"],
                "hour": bucket["hour"],
                "counts": json.loads(json.dumps(bucket["counts"])),
            }
            for bucket in value["buckets"]
        ),
        key=lambda bucket: (bucket["date"], bucket["hour"]),
    )
    return result


@pytest.fixture
def module(monkeypatch, tmp_path):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    module = load_module(1219)
    require(module.create(), "baseline_snapshot", 1219)
    return module


@pytest.fixture
def runtime(module, monkeypatch, tmp_path):
    return Runtime(tmp_path, monkeypatch, module, CAMERA, SAMPLE["settings"])


def snapshot(detector):
    return view_of(require(detector, "baseline_snapshot", 1219)(CAMERA))


def learned(h):
    """Run the scenario's judged candidate (size 2, value 1) through h."""
    h.append(SCENARIO, BASE)
    h.start()
    h.step()
    return view_of(h.view())


def judge(detector, configuration, size, value, offset):
    candidate = seed_candidate(
        CAMERA, stamp(SAMPLE["seed_base"], offset), size, value, f"judged-{offset}"
    )
    require(detector, "judge_candidate", 1219)(candidate, copy.deepcopy(configuration))
    return candidate


def test_48_ct4_134_judged_candidate_learned_once_per_size_and_value(module, runtime):
    before = learned(runtime)
    assert before["input"] == EXPECTED["input"]
    assert sum(before["sample_counts"]) == before["sample_counts"][HOUR] == 1
    assert before["value_counts"][HOUR] == EXPECTED["learned"]
    assert before["buckets"] == [
        {"date": EXPECTED["date"], "hour": HOUR, "counts": EXPECTED["learned"]}
    ]
    runtime.start()
    runtime.step()
    assert view_of(runtime.view()) == before
    runtime.append(SAMPLE["later"], BASE)
    runtime.step()
    assert view_of(runtime.view()) == before
    # A size 3 candidate with value 0 counts at (3, 0), zero included.
    detector = module.create()
    judge(detector, SAMPLE["settings"], *SAMPLE["size_3_value_0"], 0)
    assert snapshot(detector)["value_counts"][HOUR] == EXPECTED["size_3_value_0"]


@pytest.mark.parametrize("when", ["before", "after"])
def test_48_ct4_135_interrupted_commit_learns_once_with_same_score(
    module, monkeypatch, tmp_path, when
):
    settings = SAMPLE["settings"] | SAMPLE["score"]["settings"]
    h = Runtime(tmp_path, monkeypatch, module, CAMERA, settings)
    seeded = module.create()
    seed(
        seeded,
        h.configuration,
        CAMERA,
        SAMPLE["seed_base"],
        SAMPLE["score"]["seeds"],
        1219,
    )
    h.append({**SCENARIO, "end": 8.5}, BASE)
    h.start(seeded)
    h.step()
    scores = []

    def spy(detector):
        original = require(detector, "judge_candidate", 1219)

        def record(candidate, configuration):
            events = original(candidate, configuration)
            scores.append(copy.deepcopy(candidate["score"]))
            return events

        monkeypatch.setattr(detector, "judge_candidate", record)

    spy(h.adapter)
    h.append({**SCENARIO, "start": 9}, BASE)
    original, fired = os.replace, []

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
    assert fired and len(scores) == 1
    first = scores[0]
    assert {key: first[key] for key in EXPECTED["score"]} == EXPECTED["score"]
    h.start()
    spy(h.adapter)
    h.step()
    assert len(scores) == (2 if when == "before" else 1)
    assert scores[-1] == first
    assert h.count(HOUR) == SAMPLE["score"]["seeds"][0][2] + 1


def test_48_ct4_136_rank_uses_only_candidates_at_or_above_n_min_scatter(module):
    detector = module.create()
    settings = SAMPLE["settings"]
    seed(
        detector,
        settings | {"enabled": False},
        CAMERA,
        SAMPLE["seed_base"],
        SAMPLE["rank"]["seeds"],
        1219,
    )
    candidate = judge(detector, settings, *SAMPLE["rank"]["candidate"], 10)
    score = candidate["score"]
    assert {key: score[key] for key in EXPECTED["rank"]} == EXPECTED["rank"]


def test_48_ct4_137_readiness_counts_only_candidates_at_or_above_minimum(module):
    detector = module.create()
    settings = SAMPLE["settings"]
    seed(
        detector,
        settings | {"enabled": False},
        CAMERA,
        SAMPLE["seed_base"],
        SAMPLE["readiness"]["seeds"],
        1219,
    )
    for offset, expected in enumerate(EXPECTED["readiness"], start=10):
        score = judge(detector, settings, *SAMPLE["readiness"]["candidate"], offset)[
            "score"
        ]
        assert {key: score[key] for key in expected} == expected


@pytest.mark.parametrize("change", sorted(SAMPLE["sample_changes"]))
def test_48_ct4_138_sample_setting_change_starts_empty_baseline(runtime, change):
    before = learned(runtime)
    runtime.save(**SAMPLE["sample_changes"][change])
    runtime.append(SAMPLE["later"], BASE)
    runtime.step()
    after = view_of(runtime.view())
    assert after["baseline_id"] != before["baseline_id"]
    assert after["buckets"] == []
    assert sum(after["sample_counts"]) == 0
    assert after["timezone"] == runtime.configuration["timezone"]


@pytest.mark.parametrize("change", sorted(SAMPLE["kept_changes"]))
def test_48_ct4_139_other_setting_changes_keep_baseline(runtime, change):
    before = learned(runtime)
    runtime.save(**SAMPLE["kept_changes"][change])
    runtime.append(SAMPLE["later"], BASE)
    runtime.step()
    after = view_of(runtime.view())
    assert after["baseline_id"] == before["baseline_id"]
    assert after["buckets"] == before["buckets"]


def test_48_ct4_140_shorter_learning_window_removes_only_outside_buckets(
    module, runtime
):
    seeded = module.create()
    for index, moment in enumerate(SAMPLE["window"]["seeds"]):
        require(seeded, "judge_candidate", 1219)(
            seed_candidate(CAMERA, moment, 2, 0, index), runtime.configuration
        )
    runtime.append(SCENARIO, BASE)
    runtime.start(seeded)
    runtime.step()
    before = view_of(runtime.view())
    assert [b["date"] for b in before["buckets"]] == EXPECTED["window"]["before"]
    runtime.save(**SAMPLE["window"]["shorter"])
    runtime.append(SAMPLE["later"], BASE)
    runtime.step()
    after = view_of(runtime.view())
    assert after["baseline_id"] == before["baseline_id"]
    assert after["buckets"] == [
        bucket
        for bucket in before["buckets"]
        if bucket["date"] in EXPECTED["window"]["after"]
    ]


def test_48_ct4_141_bucket_expiry_keeps_equality_boundary(module):
    settings = SAMPLE["settings"] | SAMPLE["expiry"]["settings"]
    detector = module.create()
    for index, moment in enumerate(SAMPLE["expiry"]["seeds"]):
        require(detector, "judge_candidate", 1219)(
            seed_candidate(CAMERA, moment, 2, 0, index), copy.deepcopy(settings)
        )
    for _, frame in frames(
        SAMPLE["expiry"]["frame"], base=SAMPLE["expiry"]["frame_base"], camera_id=CAMERA
    ):
        detector.process(frame, copy.deepcopy(settings))
    kept = [
        {"date": bucket["date"], "hour": bucket["hour"]}
        for bucket in snapshot(detector)["buckets"]
    ]
    assert kept == EXPECTED["expiry"]


def test_48_ct4_142_copy_and_manifest_written_and_never_read_back(module, runtime):
    learned(runtime)
    runtime.step()
    runtime.step()
    view = view_of(runtime.view())
    info = require(module, "read_frame_baseline_copy", 1219)(runtime.baselines, CAMERA)
    folder = runtime.baselines / str(CAMERA) / EXPECTED["copy"]["folder"]
    assert Path(info["baseline_path"]) == folder / EXPECTED["copy"]["baseline"]
    assert Path(info["manifest_path"]) == folder / EXPECTED["copy"]["manifest"]
    assert view_of(info["baseline"]) == view
    manifest = info["manifest"]
    assert manifest["baseline_id"] == view["baseline_id"]
    assert manifest["camera_id"] == CAMERA
    assert manifest["timezone"] == view["timezone"]
    assert manifest["input"] == EXPECTED["input"]
    # The copy is for readers only: a damaged copy changes nothing.
    Path(info["baseline_path"]).write_text('{"fictional_poison": true}\n')
    runtime.start()
    runtime.step()
    assert view_of(runtime.view()) == view
    runtime.step()
    runtime.step()
    repaired = module.read_frame_baseline_copy(runtime.baselines, CAMERA)
    assert view_of(repaired["baseline"]) == view


def test_48_ct4_143_completed_track_baseline_files_are_not_overwritten(module, runtime):
    folder = runtime.baselines / str(CAMERA)
    for name, content in SAMPLE["completed_track_files"].items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(content)
    learned(runtime)
    runtime.step()
    runtime.step()
    require(module, "read_frame_baseline_copy", 1219)(runtime.baselines, CAMERA)
    for name, content in SAMPLE["completed_track_files"].items():
        assert (folder / name).read_text() == content, name
