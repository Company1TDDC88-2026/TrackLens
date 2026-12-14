"""#1218 / FR-297 to FR-304, FR-333, FR-365 to FR-369: Sudden scatter
candidates and speeds on frames.

The real frame adapter runs on synthetic normalised frames, with r_origin
0.1, t_window 3 s and speed_floor 1.4 body heights per second. judge_candidate is replaced by a
recorder returning no events, so these tests need no baseline or event
(#1219, #1220). Seams: tests/python/ct4_scatter_frame_support.py.
"""

import copy
import json

import pytest
from tests.python.ct1_support import frame_camera
from tests.python.ct4_scatter_frame_support import (
    CANDIDATES,
    Recorder,
    check_judged,
    fixture,
    frames,
)

from company1.derivation.frame_rules import FrameRulesRuntime
from company1.rules.config import ConfigurationStore, load_defaults

EXPECTED = fixture("frame_candidates", expected=True)
BASE = CANDIDATES["base"]
CAMERA = CANDIDATES["camera_id"]
SETTINGS = CANDIDATES["settings"]

pytestmark = pytest.mark.issue(1218)


@pytest.fixture
def scatter(monkeypatch, tmp_path):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    return Recorder(monkeypatch, 1218)


def scenario_frames(name, camera_id=CAMERA):
    return frames(CANDIDATES["scenarios"][name], base=BASE, camera_id=camera_id)


def judged(scatter, name, settings=SETTINGS):
    scatter.deliver(scatter.fresh(), scenario_frames(name), settings)
    return scatter.calls


def summary(candidate):
    """The judged fields, rounded so restored float state compares equal."""
    return json.loads(
        json.dumps(
            {
                key: candidate[key]
                for key in (
                    "camera_id",
                    "moment",
                    "origin",
                    "track_ids",
                    "size",
                    "value",
                    "accelerating_track_ids",
                    "speeds",
                )
            }
        ),
        parse_float=lambda text: round(float(text), 9),
    )


def test_48_ct4_120_adapter_declares_name_event_file_and_runtime_loads_it(
    scatter, tmp_path
):
    module = scatter.module
    assert module.NAME == "sudden_scatter"
    assert module.EVENT_FILES == ("sudden_scatter_frames.statistical.jsonl",)
    detector = scatter.fresh()
    for name in (
        "configuration",
        "process",
        "rejected",
        "reset",
        "export_state",
        "restore_state",
        "judge_candidate",
    ):
        assert callable(getattr(detector, name, None)), name
    detector.restore_state(json.loads(json.dumps(detector.export_state())))
    runtime = FrameRulesRuntime(
        tmp_path / "frames",
        tmp_path / "derived",
        [frame_camera(camera_id=CAMERA)],
        ConfigurationStore(tmp_path / "rules"),
    )
    assert module.NAME in runtime.adapters
    assert runtime.adapter_files[module.NAME] == set(module.EVENT_FILES)


@pytest.mark.parametrize("case", ["latched", "late_latch"])
def test_48_ct4_121_human_latch_counts_from_first_human_observation(scatter, case):
    # latched: B's later missing and Vehicle classes keep it a member, and a
    # Vehicle standing at the origin never is. late_latch: B is Human only
    # from 1.5 s, so the candidate is intact 2.5 s, not 4 s.
    check_judged(judged(scatter, case), EXPECTED[case], BASE)


def test_48_ct4_122_together_then_apart_gives_one_candidate_with_last_inside_moment(
    scatter,
):
    calls = judged(scatter, "apart")
    check_judged(calls, EXPECTED["apart"], BASE)
    (_, candidate) = calls[0]
    assert candidate["camera_id"] == CAMERA
    assert candidate["size"] == len(candidate["track_ids"]) == 2


@pytest.mark.parametrize("case", ["short", "exact"])
def test_48_ct4_123_candidate_must_be_intact_t_window_before_origin(scatter, case):
    check_judged(judged(scatter, case), EXPECTED[case], BASE)


@pytest.mark.parametrize("case", ["apart", "late_frame"])
def test_48_ct4_124_judged_once_at_first_frame_at_or_after_origin_plus_t_window(
    scatter, case
):
    detector = scatter.fresh()
    due = EXPECTED[case][0]["at"]
    for t, frame in scenario_frames(case):
        # A repeated frame is not a new moment.
        scatter.deliver(detector, [(t, frame), (t, copy.deepcopy(frame))], SETTINGS)
        assert len(scatter.calls) == (1 if t >= due else 0)
    check_judged(scatter.calls, EXPECTED[case], BASE)


@pytest.mark.parametrize("case", ["apart", "steady"])
def test_48_ct4_125_value_counts_members_accelerating_away(scatter, case):
    check_judged(judged(scatter, case), EXPECTED[case], BASE)


@pytest.mark.parametrize("case", ["held", "gap_5_0", "gap_5_1"])
def test_48_ct4_126_missing_member_held_and_gap_over_five_seconds_adds_no_distance(
    scatter, case
):
    # held: A is missing at 2.0 and 2.5 s while intact, B at 5.0 and 5.5 s in
    # the after window. gap_5_0/5_1: B's 5.0 s gap is movement, 5.1 s is not.
    check_judged(judged(scatter, case), EXPECTED[case], BASE)


@pytest.mark.parametrize("case", ["ended_0_3", "ended_0_5"])
def test_48_ct4_127_member_ending_under_half_second_is_not_counted(scatter, case):
    check_judged(judged(scatter, case), EXPECTED[case], BASE)


@pytest.mark.parametrize("case", ["split_0_3", "split_1_0"])
def test_48_ct4_128_split_track_new_id_is_never_a_member(scatter, case):
    calls = judged(scatter, case)
    check_judged(calls, EXPECTED[case], BASE)
    (_, candidate) = calls[0]
    assert "B2" not in candidate["track_ids"]
    assert "B2" not in candidate["speeds"]


def test_48_ct4_129_crossing_movement_counts_by_time_share(scatter):
    # B moves 0.1 between 3.6 s and 4.6 s, t0 = 4 s: 0.04 before, 0.06 after.
    check_judged(judged(scatter, "crossing"), EXPECTED["crossing"], BASE)


def test_48_ct4_130_time_in_view_ends_at_last_detection(scatter):
    # B's last detection is at 5.5 s; its held position after it adds neither
    # distance nor time in view.
    check_judged(judged(scatter, "view_ends"), EXPECTED["view_ends"], BASE)


def test_48_ct4_131_retained_history_stays_bounded(scatter):
    detector = scatter.fresh()
    items = scenario_frames("long_idle")
    half = len(items) // 2
    scatter.deliver(detector, items[:half], SETTINGS)
    early = len(json.dumps(detector.export_state()))
    scatter.deliver(detector, items[half:], SETTINGS)
    late = len(json.dumps(detector.export_state()))
    assert late < early * 1.25, (early, late)
    assert scatter.calls == []
    # A group standing for two minutes still has its before window.
    scatter.calls.clear()
    check_judged(judged(scatter, "long_group"), EXPECTED["long_group"], BASE)


@pytest.mark.parametrize("at", [2.5, 5.5])
def test_48_ct4_132_restart_keeps_open_candidates_and_reset_clears_them(scatter, at):
    items = scenario_frames("apart")
    control = [summary(candidate) for _, candidate in judged(scatter, "apart")]
    split = next(index for index, (t, _) in enumerate(items) if t > at)
    for restart in (True, False):
        scatter.calls.clear()
        detector = scatter.fresh()
        scatter.deliver(detector, items[:split], SETTINGS)
        if restart:
            saved = json.loads(json.dumps(detector.export_state()))
            detector = scatter.fresh()
            detector.restore_state(saved)
        else:
            detector.reset(CAMERA, "missing_buffer")
        scatter.deliver(detector, items[split:], SETTINGS)
        result = [summary(candidate) for _, candidate in scatter.calls]
        assert result == (control if restart else [])


def test_48_ct4_133_runs_for_every_camera_with_saved_or_default_settings(
    scatter, tmp_path
):
    detector = scatter.fresh()
    store = ConfigurationStore(tmp_path / "rules")
    defaults = {
        name: spec["default"]
        for name, spec in load_defaults("sudden_scatter")["settings"].items()
    }
    for camera_id in (CAMERA, CANDIDATES["other_camera_id"]):
        configuration = detector.configuration(camera_id, store)
        assert configuration is not None
        assert {key: configuration[key] for key in defaults} == defaults
    values = {key: value for key, value in SETTINGS.items() if key != "version"}
    store.save(CAMERA, "sudden_scatter", values | {"enabled": False})
    saved = store.get(CAMERA, "sudden_scatter")
    assert detector.configuration(CAMERA, store) == saved
    other = detector.configuration(CANDIDATES["other_camera_id"], store)
    assert {key: other[key] for key in defaults} == defaults
    # Disabled events still judge: Sudden scatter learns while disabled.
    calls = judged(scatter, "apart", SETTINGS | {"enabled": False})
    check_judged(calls, EXPECTED["apart"], BASE)


def test_48_ct4_152_frame_gap_over_five_seconds_restarts_candidates(scatter):
    # The frames between 2 s and 7.5 s are missing: no data (ADR 0021). The
    # candidate restarts at 7.5 s and is intact 0.5 s, not 8 s.
    check_judged(judged(scatter, "frame_gap"), EXPECTED["frame_gap"], BASE)
    scatter.calls.clear()
    without_gap = CANDIDATES["scenarios"]["frame_gap"] | {"skip": []}
    items = frames(without_gap, base=BASE, camera_id=CAMERA)
    scatter.deliver(scatter.fresh(), items, SETTINGS)
    assert len(scatter.calls) == 1


def test_48_ct4_153_rejected_frame_ends_open_candidates(scatter):
    # A rejected frame after 2 s: the candidate restarts at 2.5 s and is
    # intact 1.5 s before its origin moment, less than t_window.
    scenario = CANDIDATES["scenarios"]["rejected"]
    detector = scatter.fresh()
    for t, frame in scenario_frames("rejected"):
        scatter.deliver(detector, [(t, frame)], SETTINGS)
        if t == scenario["rejected_after"]:
            detector.rejected(CAMERA, {"camera_id": CAMERA})
    check_judged(scatter.calls, EXPECTED["rejected"], BASE)
