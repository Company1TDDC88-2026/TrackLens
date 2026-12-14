"""W-T 49-QA-35–36: how often each statistical detector raises a false alarm
on normal data, and whether a wrong rate comes from the baseline or from the
code (#1198). Report-only: every value is recorded with met None.

49-QA-35 measures the seeded synthetic site (#1196) for each seed in SEED
(default 1; CI runs 1, 2 and 3 as a matrix) and writes the values to
reports/nightly/statistical-seed-<seed>.json, not to the report. Per seed,
8 normal days: days 1–7 train, day 8 is held out.

- A, learning: the thresholds learned from days 1–7 against the ones
  calculated from distributions.json (truth.py).
- B, true baseline: day 8 scored against baselines written from the true
  laws: baseline files for the detectors on completed tracks, the adapter's
  state file for the frame detectors.
- C, end to end: day 8 scored against the baselines learned in A.
- Recall: day 8 of 8-day runs with anomalies at sizes 1.5, 2.0 and 3.0,
  scored against the learned baselines.

49-QA-36 pools every seed file into one row per detector and check. The
frame detectors run through tests/python/nightly/detection/runner.py, the
detectors on completed tracks through python -m company1.statistics.run. See
tests/python/nightly/README.md, "Statistical quality".
"""

import hashlib
import json
import math
import os
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tests.ci.stress import TIME_BUDGET, deadline
from tests.python.nightly.detection import runner, scenarios, scoring
from tests.python.nightly.detection.test_nightly_detection import (
    expected_from,
    first_day_end,
    generate,
)
from tests.python.nightly.statistical import truth

from company1.config import load_cameras
from company1.derivation.high_speed import (
    METRIC_VERSION,
    SPEED_UNIT,
    mapped_class,
    track_sample,
)
from company1.ingestion.frame_buffer import read_frames
from company1.ingestion.records import follow, read_records
from company1.rules.config import load_defaults
from company1.statistics.baseline import manifest_path
from company1.statistics.camera_obstruction import READY, ObstructionDetector
from company1.statistics.direction import (
    RECORD_SCHEMA_VERSION,
    Baseline,
    load_baseline,
    save_baseline,
    scored_heading,
)
from company1.statistics.dwell import (
    DwellBaseline,
    dwell_cutoff,
    dwell_pool,
    dwell_skip_reason,
    load_dwell_baseline,
    save_dwell_baseline,
)
from company1.statistics.gathering import group_definition, score_group_size
from company1.statistics.high_speed import (
    reuse_high_speed_baseline,
    save_high_speed_baseline,
)
from company1.statistics.overcrowding import OvercrowdingDetector, threshold
from company1.statistics.settings import (
    config_version,
    dwell_config_version,
    statistics_settings,
)

pytestmark = [pytest.mark.issue(1198), pytest.mark.nightly]

REPORTS = runner.ROOT / "reports/nightly"
DAYS, TRAIN_DAYS = 8, 7
SIZES = (1.5, 2.0, 3.0)
TOLERANCE = 0.05  # check A for a threshold on a continuous value
LEVEL = 0.99
TRUE = "true-law"
# The parts of a seed that can be missing, in the order they run.
PARTS = ("A", "C", "B", *(f"recall {size}" for size in SIZES))
NOT_RUN = "not run"  # the job stopped before the part finished
# Injected types and the statistical detector that should find them.
TRACK_LABELS = {
    "wrong_way": "wrong_direction",
    "long_dwell": "long_dwell",
    "high_speed": "high_speed",
}
GROUP_LABELS = ("gathering", "overcrowding")
INJECT = (*TRACK_LABELS, *GROUP_LABELS)
TRACK_DETECTORS = ("wrong_direction", "long_dwell", "high_speed")
FRAME_ADAPTERS = ("overcrowding", "camera_obstruction", "gathering", "sudden_scatter")
# Per detector: its name in the report, the unit B and C count in, whether
# checks A and B exist (a true law is known) and whether recall is measured
# (the generator can inject it).
DETECTORS = {
    "wrong_direction": ("Wrong way (statistical)", "scored tracks", True, True),
    "long_dwell": ("Long dwell (statistical)", "tracks", True, True),
    "high_speed": (
        "High speed (statistical)",
        "tracks with a speed sample",
        True,
        True,
    ),
    "overcrowding": ("Overcrowding", "ready intervals", True, True),
    "camera_obstruction": ("Camera obstruction", "ready windows", True, False),
    "gathering": ("Gathering", "groups", True, True),
    "sudden_scatter": ("Sudden scatter", "", False, False),
}


def defaults(name):
    return {
        key: entry["default"]
        for key, entry in load_defaults(name)["settings"].items()
        if "default" in entry
    }


def high_speed_rule():
    """High speed with statistical detection for people, at the defaults."""
    speed = load_defaults("high_speed")["settings"]
    per_class = {
        name: speed[name]["default"]
        for name in ("rule_enabled", "t_speed", "statistical_enabled", "percentile")
    }
    return {
        # The limit is required but unused: the rule is off.
        "Vehicle": per_class | {"speed_limit": 1.0},
        "Human": per_class | {"statistical_enabled": True, "speed_limit": 1.0},
        "n_min": speed["n_min"]["default"],
        "timezone": speed["timezone"]["default"],
    }


STATISTICS = statistics_settings(defaults("statistics"))
HIGH_SPEED = high_speed_rule()
OVERCROWDING = defaults("overcrowding")
OBSTRUCTION = {
    k: v for k, v in defaults("camera_obstruction").items() if k != "enabled"
}
GATHERING = defaults("gathering") | {"enabled": True}
RULES = [
    (1, "high_speed", HIGH_SPEED),
    (1, "gathering", GATHERING),
    (1, "camera_obstruction", OBSTRUCTION | {"enabled": True}),
    (1, "sudden_scatter", defaults("sudden_scatter") | {"enabled": True}),
]


def seeds():
    return [int(seed) for seed in os.environ.get("SEED", "1").split(",")]


def budget_s():
    """STATISTICAL_BUDGET_S: the seconds after which no check starts."""
    text = os.environ.get("STATISTICAL_BUDGET_S")
    return float(text) if text else math.inf


def split(folder, cut, into):
    """Move the files under folder named cut or later to the same place
    under into."""
    for path in sorted(Path(folder).rglob("*.jsonl")):
        if path.name >= cut:
            target = into / path.relative_to(folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)


def held_out_events(found, held_out):
    return [event for event in found if event["event_time"] >= held_out]


def counted(found, name):
    return sum(scoring.detector_of(e) == f"{name} (statistical)" for e in found)


def frames_of(frames, camera):
    for kind, item, _ in read_frames(frames, camera):
        if kind == "frame":
            yield item


# Check A: the learned thresholds against the calculated ones.


def compare(pairs):
    """The largest relative difference of (learned, calculated) pairs, and
    whether each is within TOLERANCE."""
    if not pairs:
        return None
    worst = max(abs(learned - true) / true for learned, true in pairs)
    return {"value": worst, "passed": worst <= TOLERANCE}


def compare_counts(found, calculate, percentile):
    """compare for count thresholds, which no relative tolerance fits: each
    (learned, n) passes when sampling n values could give it, between the
    thresholds calculate gives at both ends of the 99 % binomial interval of
    the percentile rank (a share), with the 1 % split over the 24 hours."""
    if not found:
        return None
    true = calculate(percentile)
    passed = True
    for learned, n in found:
        low, high = scoring.binomial_interval(n, percentile, 1 - (1 - LEVEL) / 24)
        passed &= calculate(low / n) <= learned <= calculate(high / n)
    worst = max(
        abs(learned - true) / true if true else float(learned != true)
        for learned, _ in found
    )
    return {"value": worst, "passed": passed}


def learned_direction(work, facts):
    built = load_baseline(work / "baselines/1/direction.json")
    learned = [count / built.n for count in built.counts]
    shares = facts["shares"]
    result = compare(
        [
            (learned[i], shares[i])
            for i in range(built.k)
            if shares[i] >= STATISTICS.alpha
        ]
    )
    flags = [share < STATISTICS.alpha for share in learned]
    result["passed"] &= flags == [share < STATISTICS.alpha for share in shares]
    return result


def learned_dwell(work, facts):
    built = load_dwell_baseline(work / "baselines/1/track_duration_s.hourly.json")
    pairs = []
    for hour in range(24):
        _, values, _ = dwell_pool(built, hour, STATISTICS)
        pairs.append(
            (dwell_cutoff(values, STATISTICS.dwell_percentile)[0], facts["duration"])
        )
    return compare(pairs)


def latest_high_speed(work):
    folder = work / "baselines/1/high_speed"
    paths = [p for p in folder.glob("*.json") if not p.name.endswith(".manifest.json")]
    return json.loads(max(paths, key=lambda p: p.stat().st_mtime_ns).read_text())


def learned_high_speed(work, facts):
    human = latest_high_speed(work)["classes"]["Human"]
    return compare(
        [
            (limit, facts["speed"])
            for limit, n in zip(human["thresholds"], human["sample_counts"])
            if n >= HIGH_SPEED["n_min"]
        ]
    )


def hours_of(pairs):
    """{hour: {value: samples}} of [[hour, [[value, samples], ...]], ...]."""
    return {hour: dict(values) for hour, values in pairs}


def learned_overcrowding(work, facts):
    state = runner.adapter_state(work, "overcrowding")
    hours = hours_of(state["cameras"][0]["baseline"]["hours"])
    percentile = OVERCROWDING["percentile"]
    return compare_counts(
        [
            (threshold(values, percentile), sum(values.values()))
            for values in hours.values()
            if sum(values.values()) >= OVERCROWDING["min_samples"]
        ],
        lambda share: truth.nearest_rank(facts["people"], share * 100),
        percentile / 100,
    )


def learned_obstruction(work, facts):
    state = runner.adapter_state(work, "camera_obstruction")["1"]["state"]
    percentile = OBSTRUCTION["lower_percentile"]
    return compare_counts(
        [
            (threshold(values, percentile), sum(values.values()))
            for baseline in state["baselines"]
            for values in hours_of(baseline["hours"]).values()
            if sum(values.values()) >= OBSTRUCTION["n_min_baseline"]
        ],
        lambda share: truth.nearest_rank(facts["window"], share * 100),
        percentile / 100,
    )


def gathering_sizes(state):
    """{hour: [size, ...]} of the groups of at least n_min_group people."""
    sizes = {}
    for baseline in state["baselines"]:
        for bucket in baseline["buckets"]:
            for size, n in bucket["size_counts"].items():
                if int(size) >= GATHERING["n_min_group"]:
                    sizes.setdefault(bucket["hour"], []).extend([int(size)] * n)
    return sizes


def learned_gathering(work, facts):
    sizes = gathering_sizes(runner.adapter_state(work, "gathering"))
    smallest = GATHERING["n_min_group"]
    return compare_counts(
        [
            (
                score_group_size(
                    smallest,
                    values,
                    gathering_percentile=GATHERING["gathering_percentile"],
                    n_min_group=smallest,
                )["group_size_threshold"],
                len(values),
            )
            for values in sizes.values()
            if len(values) >= GATHERING["n_min_baseline"]
        ],
        lambda share: truth.size_threshold(facts["sizes"], share),
        GATHERING["gathering_percentile"],
    )


LEARNED = {
    "wrong_direction": learned_direction,
    "long_dwell": learned_dwell,
    "high_speed": learned_high_speed,
    "overcrowding": learned_overcrowding,
    "camera_obstruction": learned_obstruction,
    "gathering": learned_gathering,
}


def calculated(site):
    """The true thresholds and designed false-alarm rates of the site."""
    facts = {
        "shares": truth.direction_shares(site, STATISTICS.k),
        "duration": truth.duration_quantile(site, STATISTICS.dwell_percentile),
        "speed": truth.speed_quantile(site, HIGH_SPEED["Human"]["percentile"] / 100),
        "people": truth.people_law(site),
        "window": truth.people_law(site, OBSTRUCTION["window_seconds"]),
        "sizes": truth.group_sizes(site, GATHERING["n_min_group"]),
    }
    facts["people_limit"] = truth.nearest_rank(
        facts["people"], OVERCROWDING["percentile"]
    )
    facts["expected"] = truth.nearest_rank(
        facts["window"], OBSTRUCTION["lower_percentile"]
    )
    facts["size_limit"] = truth.size_threshold(
        facts["sizes"], GATHERING["gathering_percentile"]
    )
    facts["rates"] = {
        "wrong_direction": sum(s for s in facts["shares"] if s < STATISTICS.alpha),
        "long_dwell": 1 - STATISTICS.dwell_percentile,
        "high_speed": 1 - HIGH_SPEED["Human"]["percentile"] / 100,
        "overcrowding": 1 - sum(facts["people"][: facts["people_limit"] + 1]),
        "camera_obstruction": facts["window"][0]
        if facts["expected"] >= OBSTRUCTION["a_min"]
        else 0.0,
        "gathering": sum(
            p for s, p in facts["sizes"].items() if s >= facts["size_limit"]
        ),
        "sudden_scatter": None,
    }
    facts["calculated"] = {
        "wrong_direction": "true bin shares "
        + ", ".join(f"{s:.3g}" for s in facts["shares"] if s >= STATISTICS.alpha),
        "long_dwell": f"{facts['duration']:.2f} s",
        "high_speed": f"{facts['speed']:.3f} {SPEED_UNIT}",
        "overcrowding": f"{facts['people_limit']} people",
        "camera_obstruction": f"{facts['expected']} tracks a window",
        "gathering": f"{facts['size_limit']} people",
    }
    return facts


# Check B: baselines and adapter states written from the true laws.


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_manifest(path, version, parameters):
    manifest = {
        "camera_id": 1,
        "schema_version": RECORD_SCHEMA_VERSION,
        "dataset_id": TRUE,
        "hours": [],
        "record_ids": [],
        "config_version": version,
        "parameters": parameters,
        "baseline_sha256": sha256(path),
    }
    manifest_path(path).write_text(json.dumps(manifest, indent=2) + "\n")


def write_true(work, site, facts, held_out):
    """Every true baseline under work: files for the detectors on completed
    tracks, adapter state files for the frame detectors."""
    folder = work / "baselines/1"
    folder.mkdir(parents=True)
    counts = [round(truth.COUNTS * share) for share in facts["shares"]]
    path = folder / "direction.json"
    save_baseline(
        Baseline(
            TRUE,
            1,
            TRUE,
            RECORD_SCHEMA_VERSION,
            STATISTICS.k,
            sum(counts),
            counts,
            datetime.now(UTC),
        ),
        path,
    )
    write_manifest(
        path, config_version(STATISTICS), {"k": STATISTICS.k, "d_min": STATISTICS.d_min}
    )
    durations = truth.quantiles(truth.duration_quantile, site)
    path = folder / "track_duration_s.hourly.json"
    save_dwell_baseline(
        DwellBaseline(
            TRUE,
            1,
            TRUE,
            RECORD_SCHEMA_VERSION,
            STATISTICS.timezone,
            24 * len(durations),
            [len(durations)] * 24,
            [durations] * 24,
            None,
            None,
            None,
        ),
        path,
    )
    write_manifest(
        path, dwell_config_version(STATISTICS), {"timezone": STATISTICS.timezone}
    )
    speeds = truth.quantiles(truth.speed_quantile, site)
    classes = {
        name: {
            "t_speed": HIGH_SPEED[name]["t_speed"],
            "percentile": HIGH_SPEED[name]["percentile"],
            "sample_counts": [len(speeds) if name == "Human" else 0] * 24,
            "speeds": [speeds if name == "Human" else [] for _ in range(24)],
        }
        for name in ("Vehicle", "Human")
    }
    built = reuse_high_speed_baseline(
        {
            "camera_id": 1,
            "data_period": {"from": TRUE, "to": TRUE},
            "speed_unit": SPEED_UNIT,
            "metric_version": METRIC_VERSION,
            "timezone": HIGH_SPEED["timezone"],
            "vehicle_classes": [],  # Vehicle is not scored
            "classes": classes,
        },
        HIGH_SPEED,
    )
    path = save_high_speed_baseline(built, work / "baselines")
    manifest = {
        "camera_id": 1,
        "hours": [],
        "record_ids": [],
        "parameters": {
            "metric_version": METRIC_VERSION,
            "timezone": HIGH_SPEED["timezone"],
            "t_speed": {name: HIGH_SPEED[name]["t_speed"] for name in classes},
            "percentile": {name: HIGH_SPEED[name]["percentile"] for name in classes},
        },
        "baseline_sha256": sha256(path),
    }
    manifest_path(path).write_text(json.dumps(manifest, indent=2) + "\n")

    people = OvercrowdingDetector(OVERCROWDING)
    people.baselines[1] = {
        "baseline_id": TRUE,
        "hours": {hour: truth.histogram(facts["people"]) for hour in range(24)},
        "learned": None,
        "updated_at": None,
    }
    runner.start_state(work, "overcrowding", people.export_state())
    windows = ObstructionDetector(OBSTRUCTION)
    windows.baselines[1] = {
        "baseline_id": TRUE,
        "hours": {hour: truth.histogram(facts["window"]) for hour in range(24)},
        "learned": None,
    }
    runner.start_state(
        work,
        "camera_obstruction",
        {
            "1": {
                "enabled": True,
                "baseline_reset": None,
                "version": None,
                "state": windows.export_state(),
            }
        },
    )
    # Dated the day before the held-out day, so learning_window_days keeps it.
    date = (datetime.fromisoformat(held_out) - timedelta(days=1)).date().isoformat()
    sizes = {str(s): round(truth.COUNTS * p) for s, p in facts["sizes"].items()}
    runner.start_state(
        work,
        "gathering",
        {
            "cameras": [],
            "baselines": [
                {
                    "camera_id": 1,
                    "baseline_id": TRUE,
                    "timezone": GATHERING["timezone"],
                    "group_definition": group_definition(GATHERING),
                    "buckets": [
                        {
                            "date": date,
                            "hour": hour,
                            "size_counts": {s: n for s, n in sizes.items() if n},
                        }
                        for hour in range(24)
                    ],
                }
            ],
            "episodes": [],
        },
    )


# Checks B and C: false alarms on the held-out day.


def track_units(records, camera):
    """What each detector on completed tracks scores on the held-out day."""
    units = dict.fromkeys(TRACK_DETECTORS, 0)
    human = HIGH_SPEED["Human"]
    for record, _ in read_records(records, camera.camera_id, RECORD_SCHEMA_VERSION):
        units["wrong_direction"] += (
            scored_heading(record, camera.camera_id, STATISTICS) is not None
        )
        units["long_dwell"] += dwell_skip_reason(record) is None
        units["high_speed"] += (
            mapped_class(record["payload"]["class_type"]) == "Human"
            and track_sample(
                record, camera.image, human["t_speed"], HIGH_SPEED["timezone"]
            )
            is not None
        )
    return units


def high_intervals(state, frames, camera):
    """(high, ready) observations of Overcrowding from state over the frames.
    An event needs two high intervals in a row, so an interval is the unit."""
    detector = OvercrowdingDetector(state["settings"])
    detector.restore_state(state)
    detector.reset(camera.camera_id)
    high = ready = 0
    for frame in frames_of(frames, camera):
        for found in detector.process(frame):
            ready += found["ready"]
            high += found["high"]
    return high, ready


def empty_windows(state, frames, camera):
    """(empty, ready) healthy windows of Camera obstruction from state over
    the frames: a window that qualifies for an episode is the unit."""
    saved = state[str(camera.camera_id)]["state"]
    detector = ObstructionDetector(saved["settings"])
    detector.restore_state(saved)
    detector.reset(camera.camera_id)
    empty = ready = 0
    for frame in frames_of(frames, camera):
        for window in detector.process(frame):
            if window["healthy"] and window["readiness"] == READY:
                ready += 1
                empty += window["count"] == 0
    return empty, ready


def new_groups(before, after):
    """The groups of at least n_min_group people learned between two states."""

    def keyed(state):
        return {
            (bucket["date"], bucket["hour"], size): n
            for baseline in state["baselines"]
            for bucket in baseline["buckets"]
            for size, n in bucket["size_counts"].items()
            if int(size) >= GATHERING["n_min_group"]
        }

    old = keyed(before)
    return sum(n - old.get(key, 0) for key, n in keyed(after).items())


def false_alarms(count, units, rate):
    """A count with its units, designed rate and 99 % interval."""
    if rate is None:
        return {
            "count": count,
            "units": units,
            "rate": None,
            "interval": None,
            "passed": None,
        }
    low, high = scoring.binomial_interval(units, rate, LEVEL)
    return {
        "count": count,
        "units": units,
        "rate": rate,
        "interval": [low, high],
        "passed": low <= count <= high,
    }


def held_out_day(work, start, found, frames, camera, units, rates):
    """Checks B or C for every detector, from the run of work over the held
    out day (found) and the frame states it started from (start)."""
    high, ready = high_intervals(start["overcrowding"], frames, camera)
    empty, windows = empty_windows(start["camera_obstruction"], frames, camera)
    counts = {name: (counted(found, name), units[name]) for name in TRACK_DETECTORS}
    counts["overcrowding"] = (high, ready)
    counts["camera_obstruction"] = (empty, windows)
    groups = new_groups(start["gathering"], runner.adapter_state(work, "gathering"))
    counts["gathering"] = (counted(found, "gathering"), groups)
    counts["sudden_scatter"] = (counted(found, "sudden_scatter"), None)
    return {name: false_alarms(*counts[name], rates[name]) for name in DETECTORS}


def states(work):
    return {
        name: runner.adapter_state(work, name)
        for name in ("overcrowding", "camera_obstruction", "gathering")
    }


def recall(seed, size, root, trained, camera, config, cut, held_out):
    """Hits and expected anomalies per detector on day 8 of a run with every
    injectable type at size, scored against the learned baselines."""
    site = generate(
        root / f"site-{size}",
        "--inject",
        ",".join(f"{kind}:{size}" for kind in INJECT),
        seed=seed,
        days=DAYS,
    )
    day = root / f"day8-{size}"
    split(site / "frames", cut, day / "frames")
    split(site / "raw", held_out[:13], day / "raw")
    labels = json.loads((site / "labels.json").read_text())
    shutil.rmtree(site)
    follow(day / "raw", day / "records", [camera], once=True)
    work = day / "work"
    shutil.copytree(trained, work)
    found = held_out_events(
        runner.run_frames(work, [camera], day / "frames", adapters=GROUP_LABELS),
        held_out,
    ) + runner.run_statistics(work, config, day / "records", work / "statistical")
    labels = [label for label in labels if label["start"] >= held_out]
    expected = [
        scenarios.expected_event(
            label["camera_id"], track, TRACK_LABELS[label["type"]], "statistical"
        )
        for label in labels
        if label["type"] in TRACK_LABELS
        for track in label["track_ids"]
    ] + expected_from(
        [label for label in labels if label["type"] in GROUP_LABELS], held_out, {}
    )
    names = [*TRACK_LABELS.values(), *GROUP_LABELS]
    counts = scoring.count(expected, found, [f"{name} (statistical)" for name in names])
    shutil.rmtree(day)
    return {
        name: {
            "hits": counts[f"{name} (statistical)"]["hits"],
            "expected": counts[f"{name} (statistical)"]["hits"]
            + counts[f"{name} (statistical)"]["misses"],
        }
        for name in names
    }


def unfinished(seed):
    """One seed's values before any check has run: every part missing."""
    return {
        "seed": seed,
        "held_out": None,
        "detectors": {
            name: {
                "A": None,
                "B": None,
                "C": None,
                "recall": {} if injectable else None,
                "cause": None,
            }
            for name, (_, _, _, injectable) in DETECTORS.items()
        },
        "missing": dict.fromkeys(PARTS, NOT_RUN),
        "seconds": {},
    }


def save(path, result):
    """Write the seed file with each detector's cause from its finished checks."""
    for checks in result["detectors"].values():
        checks["cause"] = scoring.cause(
            *(None if checks[k] is None else checks[k]["passed"] for k in "ABC")
        )
    path.write_text(json.dumps(result, indent=2) + "\n")


def measure(seed, root, path, seconds_left=lambda: math.inf):
    """Every check of one seed, written to path as JSON after every phase, so
    a job that runs out of time keeps what it finished. A check does not start
    when seconds_left is less than the longest check so far took; it is then
    missing for the time budget."""
    result = unfinished(seed)
    save(path, result)
    started = time.monotonic()

    def done(phase):
        nonlocal started
        took = round(time.monotonic() - started, 1)
        result["seconds"][phase] = took
        result["missing"].pop(phase, None)
        print(f"statistical seed {seed}: {phase} {took} s", flush=True)
        save(path, result)
        started = time.monotonic()

    def runs(part):
        longest = max((result["seconds"].get(p, 0) for p in PARTS), default=0)
        if seconds_left() < longest:
            result["missing"][part] = TIME_BUDGET
            save(path, result)
            return False
        return True

    normal = generate(root / "normal", "--inject", "none", seed=seed, days=DAYS)
    config = root / "camera-1.json"
    shutil.copy(normal / "camera-1.json", config)
    camera = load_cameras(str(config))[0]
    site = json.loads((normal / "distributions.json").read_text())
    facts = calculated(site)
    cut, held_out = first_day_end(normal / "frames/1", days=TRAIN_DAYS)
    frames = root / "day8/frames"
    split(normal / "frames", cut, frames)
    split(normal / "raw", held_out[:13], root / "day8/raw")
    first = min(path.stem for path in (normal / "raw").rglob("*.jsonl"))
    result["held_out"] = held_out
    done("generate")
    detectors = result["detectors"]

    trained = root / "trained"
    runner.run_frames(
        trained, [camera], normal / "frames", RULES, adapters=FRAME_ADAPTERS
    )
    done("train frame detectors")
    follow(normal / "raw", root / "records", [camera], once=True)
    shutil.rmtree(normal)
    runner.build_statistics(trained, config, root / "records", first, held_out[:13])
    shutil.rmtree(root / "records")
    records = root / "day8/records"
    follow(root / "day8/raw", records, [camera], once=True)
    units = track_units(records, camera)
    done("train detectors on tracks")

    if runs("A"):
        for name, (_, _, known, _) in DETECTORS.items():
            a = LEARNED[name](trained, facts) if known else None
            if a is not None:
                a["calculated"] = facts["calculated"][name]
            detectors[name]["A"] = a
        done("A")

    if runs("C"):
        c = root / "c"
        shutil.copytree(trained, c)
        found = held_out_events(
            runner.run_frames(
                c, [camera], frames, adapters=("gathering", "sudden_scatter")
            ),
            held_out,
        ) + runner.run_statistics(c, config, records, c / "statistical")
        checks_c = held_out_day(
            c, states(trained), found, frames, camera, units, facts["rates"]
        )
        shutil.rmtree(c)
        for name in DETECTORS:
            detectors[name]["C"] = checks_c[name]
        done("C")

    if runs("B"):
        b = root / "b"
        write_true(b, site, facts, held_out)
        start = states(b)
        found = held_out_events(
            runner.run_frames(b, [camera], frames, RULES, adapters=("gathering",)),
            held_out,
        ) + runner.run_statistics(b, config, records, b / "statistical")
        checks_b = held_out_day(b, start, found, frames, camera, units, facts["rates"])
        shutil.rmtree(b)
        for name, (_, _, known, _) in DETECTORS.items():
            detectors[name]["B"] = checks_b[name] if known else None
        done("B")

    for size in SIZES:
        if runs(f"recall {size}"):
            recalled = recall(seed, size, root, trained, camera, config, cut, held_out)
            for name, (_, _, _, injectable) in DETECTORS.items():
                if injectable:
                    detectors[name]["recall"][str(size)] = recalled[name]
            done(f"recall {size}")
    shutil.rmtree(root)


def test_49_qa_35_statistical_checks_per_seed(tmp_path):
    REPORTS.mkdir(parents=True, exist_ok=True)
    seconds_left = deadline(time.time(), budget_s())
    for seed in seeds():
        path = REPORTS / f"statistical-seed-{seed}.json"
        measure(seed, tmp_path / f"seed-{seed}", path, seconds_left)


# 49-QA-36: one row per detector and check, over every seed measured.

REQUIREMENT = "None: statistical detection quality (#1198)"
GOAL = "Statistical quality"
WHY = (
    "No requirement sets a detection rate; FR-098 tells operators to expect "
    "about 1 in 50 tracks. On data from known laws, the checks show whether a "
    "detector flags as often as designed and, when it does not, whether the "
    "baseline building, the scoring or the data and settings are the cause."
)
WHAT = {
    "A": (
        "Check A, learning: the worst relative difference, over hours and "
        "seeds, of the thresholds learned from 7 normal days against the true "
        "ones. Over 5 %, or a count threshold sampling can't explain, points "
        "at the baseline-building code."
    ),
    "B": (
        "Check B, true baseline: false alarms on a held-out normal day, summed "
        "over the seeds, against a baseline written from the true laws. "
        "Outside the 99 % binomial interval around the designed rate points at "
        "the scoring code."
    ),
    "C": (
        "Check C, end to end: false alarms on the same day, summed over the "
        "seeds, against the baselines learned in check A, with the rule of B. "
        "If only C is outside, the cause is the data or settings, not code."
    ),
    "recall": (
        "The share of anomalies injected at {size} times their true threshold "
        "on the held-out day that the detector found, summed over the seeds."
    ),
    "cause": (
        "Likely cause of a wrong rate over the seeds: baseline-building code "
        "when A fails, scoring code when B fails, data or settings when only C "
        "fails, otherwise none. A check that is not available counts as passed."
    ),
}


def pool_check(parts, key):
    """One seed-summed B or C check, or None without one."""
    found = [part[key] for part in parts if part[key] is not None]
    if not found:
        return None
    count = sum(check["count"] for check in found)
    rate = found[0]["rate"]
    if rate is None:
        return false_alarms(count, None, None)
    return false_alarms(count, sum(check["units"] for check in found), rate)


def missing_text(results, expected):
    """What has no values: each expected seed without a seed file, then each
    seed's missing parts by reason. Empty when nothing is missing."""
    found = {result["seed"] for result in results}
    texts = [f"seed {seed} (no seed file)" for seed in expected if seed not in found]
    for result in results:
        reasons = {}
        for part, reason in result.get("missing", {}).items():
            reasons.setdefault(reason, []).append(part)
        texts += [
            f"seed {result['seed']}: {', '.join(parts)} ({reason})"
            for reason, parts in reasons.items()
        ]
    return "; ".join(texts)


def pool(results):
    """Per detector: A as the worst seed, B and C summed, recall summed per
    size over the seeds that measured it. A check no seed measured is None."""
    pooled = {}
    for name, (_, _, _, injectable) in DETECTORS.items():
        parts = [result["detectors"][name] for result in results]
        measured = [part["A"] for part in parts if part["A"] is not None]
        a = None
        if measured:
            a = {
                "value": max(check["value"] for check in measured),
                "passed": all(check["passed"] for check in measured),
                "calculated": measured[0]["calculated"],
            }
        recall = None
        if injectable:
            recall = {}
            for size in map(str, SIZES):
                measured = [
                    part["recall"][size] for part in parts if size in part["recall"]
                ]
                recall[size] = (
                    {
                        key: sum(counts[key] for counts in measured)
                        for key in ("hits", "expected")
                    }
                    if measured
                    else None
                )
        pooled[name] = {
            "A": a,
            "B": pool_check(parts, "B"),
            "C": pool_check(parts, "C"),
            "recall": recall,
        }
        pooled[name]["cause"] = scoring.cause(
            *(
                None if pooled[name][k] is None else pooled[name][k]["passed"]
                for k in "ABC"
            )
        )
        pooled[name]["causes"] = [
            (result["seed"], part["cause"]) for result, part in zip(results, parts)
        ]
    return pooled


def check_target(check, unit):
    if check is None:
        return "not measured"
    if check["rate"] is None:
        return "no designed rate: the site has no true law for it"
    low, high = check["interval"]
    designed = check["rate"] * check["units"]
    return f"designed {designed:.1f} of {check['units']} {unit}, 99 % interval {low}–{high}"


def test_49_qa_36_statistical_quality_over_seeds(nightly_metric):
    paths = sorted(REPORTS.glob("statistical-seed-*.json"))
    results = sorted(
        (json.loads(path.read_text()) for path in paths),
        key=lambda result: result["seed"],
    )
    seed_list = ", ".join(str(result["seed"]) for result in results) or "none"
    missing = missing_text(results, seeds())
    ran_a = any("A" not in result.get("missing", {}) for result in results)
    for name, pooled in pool(results).items():
        label, unit, known, _ = DETECTORS[name]

        def record(check, value, unit_text, target, what):
            nightly_metric(
                f"{label}, {check}",
                value,
                unit=unit_text,
                target=target,
                met=None,
                requirement=REQUIREMENT,
                goal=GOAL,
                group=f"Statistical quality · {label}",
                what=f"{what} Seeds: {seed_list}."
                + (f" Missing: {missing}." if missing else ""),
                why=WHY,
            )

        a = pooled["A"]
        if known:
            exact = name in ("overcrowding", "camera_obstruction", "gathering")
            target = f"{a['calculated']}; " if a else ""
            why_not = "no hour had enough samples" if ran_a else "no seed measured it"
            record(
                "A: learned vs calculated",
                None if a is None else round(a["value"] * 100, 2),
                "%",
                target + ("as sampling allows" if exact else "at most 5 % off"),
                WHAT["A"] + ("" if a else f" Not available: {why_not}."),
            )
        for key, check_name in (
            ("B", "B: false alarms, true baseline"),
            ("C", "C: false alarms, learned baseline"),
        ):
            if key == "B" and not known:
                continue
            check = pooled[key]
            record(
                check_name,
                None if check is None else check["count"],
                "false alarms" if unit else "events",
                check_target(check, unit),
                WHAT[key] + (f" Unit: {unit}." if unit else ""),
            )
        for size, counts in (pooled["recall"] or {}).items():
            record(
                f"recall at size {size}",
                round(counts["hits"] / counts["expected"], 4)
                if counts and counts["expected"]
                else None,
                "",
                f"{counts['hits']} of {counts['expected']} anomalies found"
                if counts
                else "not measured",
                WHAT["recall"].format(size=size),
            )
        per_seed = "; ".join(
            f"seed {seed}: {cause}" for seed, cause in pooled["causes"]
        )
        record(
            "likely cause",
            None,
            "",
            pooled["cause"] if results else "not measured",
            f"{WHAT['cause']} Per seed: {per_seed or 'none'}.",
        )
