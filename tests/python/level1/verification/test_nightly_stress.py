"""W-T 49-QA-16–19, 49–52: the nightly stress ramp's logic, without services
(#1195), and its adaptive levels (#1304).

They are nightly checks of the nightly stress suite, so they run only in the
nightly pipeline (--run-nightly), in the nightly-checks job.
"""

import json
import math

import pytest
from scripts import deploy_status, status_publication
from tests.ci import stress

pytestmark = [pytest.mark.issue(1195), pytest.mark.nightly]


def metrics(**changes):
    """A completed step that held: 3 Human events well within every limit."""
    return {
        "checks": {"deployment": "passed"},
        "input_updates": 20,
        "processed_updates": 20,
        "human_events": 3,
        "notification_latency_s": [0.4, 0.6, 1.0],
        "clip_latency_s": [1.1, 1.5, 2.0],
        "max_schedule_lag_s": 1.0,
        **changes,
    }


@pytest.mark.parametrize(
    ("changes", "checks"),
    [
        ({}, []),
        ({"processed_updates": 19}, ["dropped updates"]),
        ({"notification_latency_s": [0.4, 1.001, 0.2]}, ["notification latency"]),
        ({"notification_latency_s": [0.4, 0.6]}, ["notification latency"]),
        ({"clip_latency_s": [2.01, 1.0, 1.0]}, ["clip latency"]),
        ({"clip_latency_s": []}, ["clip latency"]),
        ({"max_schedule_lag_s": 1.2}, ["schedule lag"]),
        (
            {
                "processed_updates": 0,
                "notification_latency_s": [],
                "clip_latency_s": [9],
                "max_schedule_lag_s": 3,
            },
            ["dropped updates", "notification latency", "clip latency", "schedule lag"],
        ),
        (
            {"checks": {"deployment": "AssertionError: some events were not stored"}},
            ["replay failed"],
        ),
    ],
    ids=[
        "held",
        "dropped",
        "slow-notification",
        "missing-notification",
        "slow-clip",
        "missing-clip",
        "lag",
        "all",
        "replay-failed",
    ],
)
def test_49_qa_16_a_step_breaks_on_each_limit_and_on_missing_measurements(
    changes, checks
):
    assert stress.broken(metrics(**changes)) == checks


def test_49_qa_16_figures_count_a_missing_event_as_infinitely_slow():
    assert stress.figures(metrics()) == {
        "dropped_updates": 0,
        "notification_p95_s": 1.0,
        "notification_max_s": 1.0,
        "clip_p95_s": 2.0,
        "clip_max_s": 2.0,
        "schedule_lag_s": 1.0,
    }
    missing = stress.figures(metrics(notification_latency_s=[0.4, 0.5]))
    assert missing["notification_p95_s"] is None
    assert missing["notification_max_s"] is None
    failed = stress.figures({"checks": {"deployment": "RuntimeError: x"}})
    assert set(failed.values()) == {None}
    assert stress.latencies(metrics(clip_latency_s=[1]), "clip_latency_s") == [
        1,
        math.inf,
        math.inf,
    ]


def run_levels(breaking):
    """A run_step that breaks at the levels in breaking and logs every call."""
    calls = []

    def run_step(level, run_s):
        calls.append(level)
        return metrics(processed_updates=0) if level in breaking else metrics()

    return run_step, calls


def fixed(dimension):
    """The plan without a usable previous night: the fixed levels."""
    return stress.plan(dimension, [])


def test_49_qa_17_a_ramp_stops_at_its_first_broken_step():
    run_step, calls = run_levels({10, 20})
    results = stress.ramp(fixed("speed"), run_step, lambda: math.inf)
    assert calls == [1, 2, 5, 10]
    assert [result["broken"] for result in results] == [[], [], [], ["dropped updates"]]
    assert stress.summary(results) == {
        "held": 5,
        "broke_at": 10,
        "broke_by": ["dropped updates"],
        "not_run": [],
    }


def test_49_qa_17_a_ramp_that_holds_or_breaks_at_once():
    run_step, calls = run_levels(set())
    held = stress.summary(stress.ramp(fixed("cameras"), run_step, lambda: math.inf))
    assert held == {"held": 8, "broke_at": None, "broke_by": None, "not_run": []}
    run_step, calls = run_levels({1})
    first = stress.summary(stress.ramp(fixed("cameras"), run_step, lambda: math.inf))
    assert calls == [1]
    assert first == {
        "held": None,
        "broke_at": 1,
        "broke_by": ["dropped updates"],
        "not_run": [],
    }


def test_49_qa_17_every_ramp_runs_after_another_broke():
    """The suite runs one ramp per dimension; one ramp's break stops only it."""
    ran = {}
    for dimension, (_, _, levels) in stress.DIMENSIONS.items():
        run_step, calls = run_levels({levels[1]} if dimension == "cameras" else set())
        stress.ramp(fixed(dimension), run_step, lambda: math.inf)
        ran[dimension] = calls
    assert ran == {
        "speed": [1, 2, 5, 10, 20],
        "cameras": [1, 2],
        "tracks_per_s": [0.2, 0.5, 1, 2, 5],
        "frame_rate": [1, 5, 10, 25],
        "ui_users": [1, 5, 10, 25],
    }


def test_49_qa_18_a_step_that_cannot_end_in_time_is_not_started():
    left = [stress.STEP_ESTIMATE_S * 2, stress.STEP_ESTIMATE_S, 0]
    run_step, calls = run_levels(set())
    results = stress.ramp(fixed("ui_users"), run_step, lambda: left.pop(0))
    assert calls == [1, 5]
    assert results[2:] == [
        {"level": 10, "not_run": stress.TIME_BUDGET},
        {"level": 25, "not_run": stress.TIME_BUDGET},
    ]
    assert stress.summary(results) == {
        "held": 5,
        "broke_at": None,
        "broke_by": None,
        "not_run": [10, 25],
    }
    run_step, calls = run_levels(set())
    short = stress.BASE_STEP_S + stress.STEP_OVERHEAD_S - 1
    none = stress.ramp(fixed("cameras"), run_step, lambda: short)
    assert calls == []
    assert stress.summary(none)["not_run"] == [1, 2, 4, 8]


def test_49_qa_18_the_deadline_counts_from_the_jobs_start(monkeypatch):
    monkeypatch.setattr(stress.time, "time", lambda: 1000.0)
    assert stress.deadline(900.0)() == 900 + stress.BUDGET_S - 1000
    assert stress.BUDGET_S + stress.STEP_ESTIMATE_S <= 60 * 60


def test_49_qa_19_each_step_raises_only_its_dimension():
    assert stress.BASE == {
        "speed": 1,
        "cameras": 1,
        "tracks_per_s": 0.2,
        "frame_rate": 10,
        "ui_users": 1,
    }
    assert {key: levels for key, (_, _, levels) in stress.DIMENSIONS.items()} == {
        "speed": (1, 2, 5, 10, 20),
        "cameras": (1, 2, 4, 8),
        "tracks_per_s": (0.2, 0.5, 1, 2, 5),
        "frame_rate": (1, 5, 10, 25),
        "ui_users": (1, 5, 10, 25),
    }
    assert sum(len(levels) for _, _, levels in stress.DIMENSIONS.values()) == 22
    for dimension, (_, _, levels) in stress.DIMENSIONS.items():
        for level in levels:
            step = stress.load(dimension, level)
            assert step[dimension] == level
            assert {k: v for k, v in step.items() if k != dimension} == {
                k: v for k, v in stress.BASE.items() if k != dimension
            }
    with pytest.raises(ValueError, match="unknown dimension"):
        stress.load("people", 3)


def test_49_qa_19_a_steps_inputs_cover_its_replay():
    step = stress.inputs(stress.load("speed", 5))
    assert step["hallway"] == [
        *("--tracks-per-s", "0.2"),
        *("--cameras", "1"),
        *("--run-s", str(stress.STEP_S * 5)),
    ]
    assert step["site"] == [
        *("--cameras", "1"),
        *("--frame-rate", "10"),
        *("--days", str((stress.STEP_S * 5 + 60) / 86400)),
    ]
    assert step["env"] == {
        "REPLAY_ALL_DETECTORS": "1",
        "REPLAY_RUN_S": str(stress.STEP_S),
        "REPLAY_SPEED": "5",
        "REPLAY_CAMERAS": "1",
        "REPLAY_UI_USERS": "1",
    }
    cameras = stress.inputs(stress.load("cameras", 8))
    assert cameras["hallway"][3] == cameras["site"][1] == "8"
    assert cameras["env"]["REPLAY_CAMERAS"] == "8"
    assert stress.inputs(stress.load("frame_rate", 25))["site"][3] == "25"
    assert stress.inputs(stress.load("ui_users", 25))["env"]["REPLAY_UI_USERS"] == "25"
    assert stress.inputs(stress.load("tracks_per_s", 5))["hallway"][1] == "5"


def test_49_qa_19_only_the_isolated_database_is_reset():
    with pytest.raises(RuntimeError, match="only the tracklens_ci database"):
        stress.fresh_database("postgresql://u:p@localhost:5432/tracklens")


def history(*limits, dimension="cameras"):
    """Nights of the published history, oldest first, each the dimension's
    (highest level held, first level broken); None leaves a value out. Each
    night also has another suite's row with the same name, which is ignored."""
    label = stress.DIMENSIONS[dimension][0]
    nights = []
    for held, broke_at in limits:
        rows = [{"suite": "smoke", "name": f"{label}: first level broken", "value": 1}]
        for name, value in (
            ("highest level held", held),
            ("first level broken", broke_at),
        ):
            if value is not None:
                rows.append(
                    {"suite": "stress", "name": f"{label}: {name}", "value": value}
                )
        nights.append({"measuredAt": "2026-12-01T02:00:00+00:00", "metrics": rows})
    return nights


def ramp_from(nights, breaking, dimension="cameras", seconds_left=lambda: math.inf):
    run_step, calls = run_levels(breaking)
    planned = stress.plan(dimension, nights)
    results = stress.ramp(planned, run_step, seconds_left)
    return planned, calls, stress.summary(results)


@pytest.mark.issue(1304)
def test_49_qa_49_a_ramp_starts_one_below_the_median_first_level_broken():
    """Broke at 8, 7 and 9 on the last 3 nights that broke: test 7, 8, 9."""
    nights = history((10, 20), (4, 8), (9, None), (6, 7), (8, 9))
    planned, calls, outcome = ramp_from(nights, {9})
    assert planned["start"] == 7
    assert planned["why"] == (
        "Levels from 7 cameras: one below the median first level broken (8) "
        "of the last 3 nights that had one."
    )
    assert calls == [1, 7, 8, 9]
    assert outcome == {
        "held": 8,
        "broke_at": 9,
        "broke_by": ["dropped updates"],
        "not_run": [],
    }
    _, calls, outcome = ramp_from(nights, {8, 9})
    assert calls == [1, 7, 8]
    assert (outcome["held"], outcome["broke_at"]) == (7, 8)
    # Of two nights the lower middle value, a level that did break
    assert stress.plan("cameras", history((6, 7), (7, 8)))["start"] == 6
    # Another dimension's results do not move this one
    assert stress.plan("ui_users", nights)["start"] is None


@pytest.mark.issue(1304)
def test_49_qa_50_a_ramp_whose_start_breaks_steps_down_until_a_level_holds():
    nights = history((7, 8))
    _, calls, outcome = ramp_from(nights, {7, 6})
    assert calls == [1, 7, 6, 5]
    assert (outcome["held"], outcome["broke_at"]) == (5, 6)
    # At most 3 load steps: the base check is then the highest level held
    _, calls, outcome = ramp_from(nights, {7, 6, 5, 4})
    assert calls == [1, 7, 6, 5]
    assert (outcome["held"], outcome["broke_at"]) == (1, 5)
    # Never down to the base level, which the base check already ran
    _, calls, outcome = ramp_from(history((2, 3)), {2})
    assert calls == [1, 2]
    assert (outcome["held"], outcome["broke_at"]) == (1, 2)
    # A night whose base level broke starts one unit above the base
    assert stress.plan("cameras", history((None, 1)))["start"] == 2
    # The time budget leaves out the next level down
    left = [math.inf, math.inf, 0]
    _, calls, outcome = ramp_from(nights, {7}, seconds_left=lambda: left.pop(0))
    assert calls == [1, 7]
    assert outcome["not_run"] == [6]


@pytest.mark.issue(1304)
def test_49_qa_51_a_ramp_after_a_night_that_broke_nothing_climbs():
    """Last night held every level it tested: start one below its highest held."""
    nights = history((4, 5), (9, None))
    planned, calls, outcome = ramp_from(nights, set())
    assert planned["start"] == 8
    assert planned["why"] == (
        "Levels from 8 cameras: one below last night's highest level held (9); "
        "nothing broke."
    )
    assert calls == [1, 8, 9, 10]
    assert outcome == {"held": 10, "broke_at": None, "broke_by": None, "not_run": []}
    # Tracks per second step 0.1 without float drift
    tracks = history((0.3, 0.4), dimension="tracks_per_s")
    _, calls, outcome = ramp_from(tracks, {0.5}, dimension="tracks_per_s")
    assert calls == [0.2, 0.3, 0.4, 0.5]
    assert (outcome["held"], outcome["broke_at"]) == (0.4, 0.5)
    # The time budget leaves out the rest of the levels going up
    left = [math.inf, math.inf, stress.STEP_ESTIMATE_S - 1]
    _, calls, outcome = ramp_from(nights, set(), seconds_left=lambda: left.pop(0))
    assert calls == [1, 8]
    assert outcome["not_run"] == [9, 10]


@pytest.mark.issue(1304)
def test_49_qa_52_without_a_usable_night_a_ramp_uses_the_fixed_levels():
    reason = "the published history has no result for it"
    for dimension, nights in (
        ("cameras", []),  # first run
        ("cameras", history((8, 9), dimension="speed")),  # dimension not in it
        ("cameras", history((None, None))),  # neither value recorded
        ("tracks_per_s", history((0.1, None), dimension="tracks_per_s")),  # < base
    ):
        planned = stress.plan(dimension, nights)
        assert planned["start"] is None
        assert planned["levels"] == stress.DIMENSIONS[dimension][2][1:]
        assert planned["why"] == f"Fixed levels: no usable previous night ({reason})."
    assert stress.plan("cameras", [], "no status page published yet")["why"] == (
        "Fixed levels: no usable previous night (no status page published yet)."
    )
    # The base check is a short step, not counted in the load steps
    lengths = []
    stress.ramp(
        stress.plan("cameras", history((7, 8))),
        lambda level, run_s: lengths.append(run_s) or metrics(),
        lambda: math.inf,
    )
    assert lengths == [stress.BASE_STEP_S] + [stress.STEP_S] * stress.MAX_LOAD_STEPS
    base = stress.inputs(stress.load("cameras", 1), stress.BASE_STEP_S)
    assert base["env"]["REPLAY_RUN_S"] == str(stress.BASE_STEP_S)
    assert base["hallway"][-1] == str(stress.BASE_STEP_S)


@pytest.mark.issue(1304)
def test_49_qa_52_the_published_history_or_why_it_is_missing(monkeypatch):
    # Without the GitLab API (a local run): the ledger lookup fails
    assert stress.published_history({}) == (
        [],
        "status page not read: deployment_ledger, validation",
    )
    jobs = []
    monkeypatch.setattr(
        status_publication, "latest_pages_job", lambda api, branch: jobs.pop(0)
    )
    jobs.append(None)
    assert stress.published_history({}) == ([], "no status page published yet")
    published = {}
    monkeypatch.setattr(
        deploy_status.GitLab,
        "artifact_bytes",
        lambda self, job, path: json.dumps(published).encode(),
    )
    jobs.append({"id": 7})
    assert stress.published_history({}) == ([], "no nightly report published yet")
    published["nightly"] = {"schemaVersion": 2}
    jobs.append({"id": 7})
    assert stress.published_history({}) == (
        [],
        "status page not read: ValueError",
    )
    nights = [
        {
            "measuredAt": "2026-12-01T02:00:00+00:00",
            "pipeline": "41",
            "commit": "a" * 40,
            "metrics": [
                {
                    "suite": "stress",
                    "name": "Cameras: first level broken",
                    "value": 8,
                    "met": None,
                }
            ],
        }
    ]
    published["nightly"] = {
        "schemaVersion": 1,
        "measuredAt": "2026-12-01T02:00:00+00:00",
        "pipeline": {"id": "41", "url": None, "commit": "a" * 40},
        "suites": [],
        "metrics": [],
        "history": nights,
    }
    jobs.append({"id": 7})
    assert stress.published_history({}) == (nights, None)
    assert stress.plan("cameras", nights)["start"] == 7
