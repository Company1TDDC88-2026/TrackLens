"""The nightly stress ramp (#1195, NFR-004): steps, break rule and time guard.

Each dimension raises one load in steps of STEP_S seconds while the others stay
at BASE, through the all-detectors replay (tests/ci/deploy.py). A step breaks
on the first sign the system no longer keeps up. Each ramp first checks its
base level in a short step, then tests at most MAX_LOAD_STEPS levels one UNIT
apart next to the limit of earlier nights (#1304): up until a level breaks, or
down until one holds when the first breaks. Without a usable earlier night it
goes up through the fixed levels and stops at the first broken one. Nothing here
starts a service: tests/python/nightly/stress runs the steps, and Level 1
checks this logic without services.
"""

import json
import math
import statistics
import time
from urllib.parse import urlsplit

STEP_S = 90
BASE_STEP_S = 30
# (label for the report, unit, levels) per load dimension, in the issue's order
DIMENSIONS = {
    "speed": ("Replay speed", "x", (1, 2, 5, 10, 20)),
    "cameras": ("Cameras", "cameras", (1, 2, 4, 8)),
    "tracks_per_s": ("Tracks per second", "tracks/s", (0.2, 0.5, 1, 2, 5)),
    "frame_rate": ("Frames per second per camera", "fps", (1, 5, 10, 25)),
    "ui_users": ("UI users", "users", (1, 5, 10, 25)),
}
# One step of the adaptive ramp per dimension; its first level is the base check
UNIT = {"speed": 1, "cameras": 1, "tracks_per_s": 0.1, "frame_rate": 1, "ui_users": 1}
MAX_LOAD_STEPS = 3
# 10 fps is the synthetic site generator's default frame rate
BASE = {"speed": 1, "cameras": 1, "tracks_per_s": 0.2, "frame_rate": 10, "ui_users": 1}
NOTIFICATION_LIMIT_S = 1  # NFR-001
CLIP_LIMIT_S = 2  # NFR-002
SCHEDULE_LAG_LIMIT_S = 1
# A step's worst case: its length, the stack's start and pre-roll (about 25 s
# in CI) and the replay's tail waits when it breaks (up to 70 s).
STEP_OVERHEAD_S = 95
STEP_ESTIMATE_S = STEP_S + STEP_OVERHEAD_S
# The job's timeout is 60 min; no step starts that could end after 55.
BUDGET_S = 55 * 60
TIME_BUDGET = "time budget"
# The suite's name in the nightly report, whose history keeps values by suite and name
SUITE = "stress"


def level_of(value):
    """A level on the units' grid: 0.30000000000000004 is 0.3, 7.0 is 7."""
    value = round(value, 1)
    return int(value) if value == int(value) else value


def load(dimension, level):
    """The step's load: level for dimension, BASE for every other."""
    if dimension not in DIMENSIONS:
        raise ValueError(f"unknown dimension {dimension!r}")
    return {**BASE, dimension: level}


def inputs(step, run_s=STEP_S):
    """Generator options and replay environment of a load.

    The replay plays run_s seconds at the step's speed, so the generators
    cover run_s times the speed of their own time. Above speed 1, the replay
    clock shortens every duration and raises every rate by the speed.
    """
    source_s = run_s * step["speed"]
    return {
        "hallway": [
            *("--tracks-per-s", str(step["tracks_per_s"])),
            *("--cameras", str(step["cameras"])),
            *("--run-s", str(source_s)),
        ],
        # a minute more than the replay needs: frame_plan starts at its first frame
        "site": [
            *("--cameras", str(step["cameras"])),
            *("--frame-rate", str(step["frame_rate"])),
            *("--days", str((source_s + 60) / 86400)),
        ],
        "env": {
            "REPLAY_ALL_DETECTORS": "1",
            "REPLAY_RUN_S": str(run_s),
            "REPLAY_SPEED": str(step["speed"]),
            "REPLAY_CAMERAS": str(step["cameras"]),
            "REPLAY_UI_USERS": str(step["ui_users"]),
        },
    }


def completed(metrics):
    return metrics["checks"].get("deployment") == "passed"


def latencies(metrics, key):
    """Every expected Human event's latency; a missing one is math.inf."""
    measured = metrics.get(key, [])
    return measured + [math.inf] * (metrics["human_events"] - len(measured))


def nearest_rank(values, share):
    """As the performance suite's: a figure that lands on a missing event is None."""
    if not values:
        return None
    value = sorted(values)[math.ceil(share * len(values)) - 1]
    return None if math.isinf(value) else round(value, 3)


def figures(metrics):
    """The step's measurements for the report; None for a step that failed."""
    names = (
        "dropped_updates",
        "notification_p95_s",
        "notification_max_s",
        "clip_p95_s",
        "clip_max_s",
        "schedule_lag_s",
    )
    if not completed(metrics):
        return dict.fromkeys(names)
    notification = latencies(metrics, "notification_latency_s")
    clip = latencies(metrics, "clip_latency_s")
    return {
        "dropped_updates": metrics["input_updates"] - metrics["processed_updates"],
        "notification_p95_s": nearest_rank(notification, 0.95),
        "notification_max_s": nearest_rank(notification, 1),
        "clip_p95_s": nearest_rank(clip, 0.95),
        "clip_max_s": nearest_rank(clip, 1),
        "schedule_lag_s": metrics["max_schedule_lag_s"],
    }


def broken(metrics):
    """The checks a step broke, in the issue's order; empty when it held.

    A replay that failed (it raised, for instance because events were not
    stored in time) breaks as "replay failed". A missing notification or clip
    counts as over its limit.
    """
    if not completed(metrics):
        return ["replay failed"]
    found = figures(metrics)
    checks = []
    if found["dropped_updates"] != 0:
        checks.append("dropped updates")
    for name, limit in (
        ("notification", NOTIFICATION_LIMIT_S),
        ("clip", CLIP_LIMIT_S),
    ):
        if max(latencies(metrics, f"{name}_latency_s"), default=0) > limit:
            checks.append(f"{name} latency")
    if found["schedule_lag_s"] > SCHEDULE_LAG_LIMIT_S:
        checks.append("schedule lag")
    return checks


def previous(history, dimension):
    """The dimension's held and broke_at of each earlier night, oldest first.

    history is the nightly report's (nightly_report.night entries). A night
    without either value, or with a value below the base level, is left out.
    """
    label, _, levels = DIMENSIONS[dimension]
    names = {
        f"{label}: highest level held": "held",
        f"{label}: first level broken": "broke_at",
    }
    nights = []
    for night in history:
        found = {
            names[row["name"]]: row["value"]
            for row in night["metrics"]
            if row["suite"] == SUITE
            and row["name"] in names
            and row["value"] is not None
            and row["value"] >= levels[0]
        }
        if found:
            nights.append(found)
    return nights


def plan(dimension, history, missing="the published history has no result for it"):
    """Where the dimension's ramp starts, and why, for the report.

    After a night that broke, one UNIT below the median (the lower of two) of
    the first level broken of the last 3 nights that had one; after a night
    that held every level it tested, one UNIT below its highest level held.
    Never below the base level plus one UNIT. Without a usable night, start is
    None and levels are the fixed levels after the base; missing says why.
    """
    _, unit_name, levels = DIMENSIONS[dimension]
    unit = UNIT[dimension]
    nights = previous(history, dimension)
    if not nights:
        return {
            "dimension": dimension,
            "start": None,
            "levels": levels[1:],
            "why": f"Fixed levels: no usable previous night ({missing}).",
        }
    if "broke_at" in nights[-1]:
        broke = [night["broke_at"] for night in nights if "broke_at" in night][-3:]
        anchor = statistics.median_low(broke)
        why = (
            f"one below the median first level broken ({anchor:g}) of the last "
            f"{len(broke)} nights that had one"
        )
    else:
        anchor = nights[-1]["held"]
        why = f"one below last night's highest level held ({anchor:g}); nothing broke"
    start = level_of(max(anchor - unit, levels[0] + unit))
    return {
        "dimension": dimension,
        "start": start,
        "levels": None,
        "why": f"Levels from {start:g} {unit_name}: {why}.",
    }


def ramp(planned, run_step, seconds_left):
    """The base check, then the planned levels, within the time budget.

    run_step(level, run_s) answers the replay's metrics. The base check runs
    BASE_STEP_S at the first fixed level; the ramp stops if it broke. Then,
    with a start, at most MAX_LOAD_STEPS levels one UNIT apart: up while they
    hold, or down while they break when the start broke, never down to the base
    level. Without a start, the fixed levels up to the first that breaks. A
    step that could not end within seconds_left() is not started; it and the
    levels planned after it are "not run" because of the time budget. Answers
    one result per level.
    """
    dimension = planned["dimension"]
    base, unit = DIMENSIONS[dimension][2][0], UNIT[dimension]
    results = []

    def held(level, run_s):
        metrics = run_step(level, run_s)
        results.append({"level": level, "metrics": metrics, "broken": broken(metrics)})
        return not results[-1]["broken"]

    def not_run(levels):
        results.extend({"level": level, "not_run": TIME_BUDGET} for level in levels)
        return results

    if seconds_left() < BASE_STEP_S + STEP_OVERHEAD_S:
        return not_run([base, *(planned["levels"] or [planned["start"]])])
    if not held(base, BASE_STEP_S):
        return results
    if planned["start"] is None:
        levels = planned["levels"]
        for index, level in enumerate(levels):
            if seconds_left() < STEP_ESTIMATE_S:
                return not_run(levels[index:])
            if not held(level, STEP_S):
                break
        return results
    level, down = planned["start"], None
    for left in range(MAX_LOAD_STEPS, 0, -1):
        if seconds_left() < STEP_ESTIMATE_S:
            up = [level_of(level + unit * step) for step in range(left)]
            return not_run([level] if down else up)
        if down is None:
            down = not held(level, STEP_S)
        elif held(level, STEP_S) == down:
            break
        if down and level_of(level - unit) <= base:
            break
        level = level_of(level - unit if down else level + unit)
    return results


def summary(results):
    """The highest level that held and the lowest that broke, with its checks.

    held is None when the base level broke; broke_at and broke_by are None
    when no level broke; not_run lists the levels the time budget skipped.
    """
    ran = [result for result in results if not result.get("not_run")]
    held = [result["level"] for result in ran if not result["broken"]]
    broke = min(
        (result for result in ran if result["broken"]),
        key=lambda result: result["level"],
        default=None,
    )
    return {
        "held": max(held, default=None),
        "broke_at": broke and broke["level"],
        "broke_by": broke and broke["broken"],
        "not_run": [result["level"] for result in results if result.get("not_run")],
    }


def published_history(env):
    """The nightly report's history as the status page last published it.

    Read as the status publication restores it: the deployment ledger's last
    deploy-status-pages job and its restore-summary.json, with the same token.
    Answers (nights, None), or ([], why) when it could not be read.
    """
    from scripts.deploy_status import API_ERRORS, GitLab
    from scripts.nightly_report import sanitize_nightly
    from scripts.status_publication import PublicationError, latest_pages_job

    api = GitLab(env)
    try:
        job = latest_pages_job(api, env.get("CI_DEFAULT_BRANCH", "main"))
        if job is None:
            return [], "no status page published yet"
        raw = json.loads(
            api.artifact_bytes(job["id"], "status-public/restore-summary.json")
        )
        if raw.get("nightly") is None:
            return [], "no nightly report published yet"
        return sanitize_nightly(raw["nightly"])["history"], None
    except PublicationError as error:
        return [], f"status page not read: {error.stage}, {error.category}"
    except API_ERRORS as error:
        return [], f"status page not read: {type(error).__name__}"


def deadline(started, budget_s=BUDGET_S):
    """seconds_left for ramp: the time until budget_s after started (epoch)."""
    return lambda: started + budget_s - time.time()


def fresh_database(dsn):
    """Drop and create the replay's tracklens_ci database, as the job's setup
    creates it, so a step never sees an earlier step's events."""
    import psycopg

    parts = urlsplit(dsn)
    name = parts.path.lstrip("/")
    if name != "tracklens_ci":
        raise RuntimeError("the stress ramp resets only the tracklens_ci database")
    admin = parts._replace(path="/tracklens").geturl()
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
