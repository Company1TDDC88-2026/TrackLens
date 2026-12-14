"""Sudden scatter on frames (#1218 to #1220): synthetic frames and proposed seams.

A scenario in tests/data lists each track's path as [t, x, y] points, in
seconds after a base time and normalised image coordinates. A track is
detected in every frame from its first to its last point, at the linear
position between them, except strictly inside one of its gaps. Its class is
Human unless its classes list ([from_t, type or null]) says otherwise, and
"ended" names the frame carrying its TrackEnded event. Frames come every
step (0.5 s) from start to end, with extra times added and skip times left out.

Proposed internal seams, for review (not storage formats):
 module company1.derivation.frame_detectors.sudden_scatter with NAME,
 EVENT_FILES and create(), the frame adapter contract, and
 adapter.judge_candidate(candidate, configuration) -> events. A judged
 candidate holds camera_id, moment (origin moment, six-decimal UTC Z),
 origin, sorted track_ids, size, sorted accelerating_track_ids, value and
 speeds ({track_id: {before, after, after_duration}}, as path_speeds).
 #1219 adds candidate["score"] (the fields of score_candidate),
 adapter.baseline_snapshot(camera_id) and
 module.read_frame_baseline_copy(baseline_dir, camera_id).
A missing seam raises MissingScatterFrames, so its test xfails; a seam that
exists and answers wrongly fails normally.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from tests.python.ct1_support import frame_camera, frame_name

from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "tests/data"
MODULE = "company1.derivation.frame_detectors.sudden_scatter"
EVENT_FILE = "sudden_scatter_frames.statistical.jsonl"


def fixture(name, *, expected=False):
    folder = "expected_results" if expected else "samples_data"
    return json.loads((DATA / folder / "ct4/scatter" / f"{name}.json").read_text())


CANDIDATES = fixture("frame_candidates")


class MissingScatterFrames(AssertionError):
    """A proposed Sudden scatter frame adapter seam is not on main yet."""


def load_module(issue):
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingScatterFrames(f"#{issue} requires {MODULE}") from error
    if not callable(getattr(module, "create", None)):
        raise MissingScatterFrames(f"#{issue} requires {MODULE}.create")
    return module


def require(owner, name, issue):
    seam = getattr(owner, name, None)
    if not callable(seam):
        raise MissingScatterFrames(f"#{issue} requires {name}")
    return seam


def stamp(base, seconds):
    moment = datetime.fromisoformat(base) + timedelta(seconds=seconds)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def frame_times(scenario):
    start, step = scenario.get("start", 0), scenario.get("step", 0.5)
    count = round((scenario["end"] - start) / step)
    times = {round(start + index * step, 6) for index in range(count + 1)}
    times |= {round(t, 6) for t in scenario.get("extra", [])}
    times -= {round(t, 6) for t in scenario.get("skip", [])}
    return sorted(times)


def _position(path, t):
    for (t1, x1, y1), (t2, x2, y2) in zip(path, path[1:]):
        if t1 <= t <= t2:
            share = 0 if t2 == t1 else (t - t1) / (t2 - t1)
            return x1 + (x2 - x1) * share, y1 + (y2 - y1) * share
    return path[0][1], path[0][2]


def _detected(track, t):
    path = track["path"]
    return path[0][0] <= t <= path[-1][0] and not any(
        start < t < end for start, end in track.get("gaps", [])
    )


def _class(track, t):
    found = "Human"
    for start, value in track.get("classes", []):
        if start <= t:
            found = value
    return found


def raw_frame(scenario, t, base):
    half_width, half_height = (
        CANDIDATES["box_half_width"],
        CANDIDATES["box_half_height"],
    )
    detections, ended = [], []
    for track_id, track in sorted(scenario["tracks"].items()):
        if "ended" in track and round(track["ended"], 6) == t:
            ended.append({"type": "TrackEnded", "object_track_id": track_id})
        if not _detected(track, t):
            continue
        x, y = _position(track["path"], t)
        detection = {
            "object_track_id": track_id,
            "bounding_box": {
                "left": round(x - half_width, 9),
                "right": round(x + half_width, 9),
                "top": round(y - half_height, 9),
                "bottom": round(y + half_height, 9),
            },
        }
        classification = _class(track, t)
        if classification is not None:
            detection["class"] = {"type": classification, "score": 0.9}
        detections.append(detection)
    data = {"timestamp": stamp(base, t), "detections": detections}
    if ended:
        data["track_events"] = ended
    return json.dumps({"params": {"timestamp": stamp(base, t), "data": data}})


def frames(scenario, *, base, camera_id):
    """(t, normalised frame) for each frame of scenario."""
    camera = frame_camera(camera_id=camera_id)
    result = []
    for index, t in enumerate(frame_times(scenario)):
        kind, item = normalise_frame(
            raw_frame(scenario, t, base), camera, f"scenario.jsonl:{index + 1}"
        )
        assert kind == "frame", item
        result.append((t, item))
    return result


class Recorder:
    """Fresh adapters whose judge_candidate records (frame t, candidate)."""

    def __init__(self, monkeypatch, issue):
        self.module = load_module(issue)
        self.monkeypatch, self.issue = monkeypatch, issue
        self.calls, self.now = [], None

    def fresh(self):
        detector = self.module.create()
        require(detector, "judge_candidate", self.issue)

        def record(candidate, configuration):
            self.calls.append((self.now, copy.deepcopy(candidate)))
            return []

        self.monkeypatch.setattr(detector, "judge_candidate", record)
        return detector

    def deliver(self, detector, items, settings):
        for t, frame in items:
            self.now = t
            before = copy.deepcopy(frame)
            assert detector.process(frame, copy.deepcopy(settings)) == []
            assert frame == before


def check_judged(calls, expected, base):
    """Compare recorded (t, candidate) calls with an expected_results list."""
    assert [(t, candidate["moment"]) for t, candidate in calls] == [
        (want["at"], stamp(base, want["moment"])) for want in expected
    ]
    for (_, candidate), want in zip(calls, expected):
        for key in ("track_ids", "size", "value", "accelerating_track_ids"):
            if key in want:
                assert candidate[key] == want[key], key
        if "origin" in want:
            assert list(candidate["origin"]) == _approx(want["origin"])
        for track_id, speeds in want.get("speeds", {}).items():
            for key, value in speeds.items():
                assert candidate["speeds"][track_id][key] == _approx(value), (
                    track_id,
                    key,
                )


def _approx(value):
    import pytest

    return pytest.approx(value, abs=1e-9)


def seed_candidate(
    camera_id, moment, size, value, index, origin=(0.5, 0.5), speed_value=0.0
):
    """A judged candidate as the frame adapter hands it to judge_candidate,
    with speed_value in body heights per second."""
    track_ids = [f"seed-{index}-{member}" for member in range(size)]
    accelerating = track_ids[:value]
    return {
        "camera_id": camera_id,
        "moment": moment,
        "origin": list(origin),
        "track_ids": track_ids,
        "size": size,
        "value": value,
        "speed_value": speed_value,
        "accelerating_track_ids": accelerating,
        "speeds": {
            track_id: {
                "before": 0.0,
                "after": 0.2 if track_id in accelerating else 0.0,
                "after_duration": 3.0,
            }
            for track_id in track_ids
        },
    }


def seed(detector, configuration, camera_id, base, counts, issue):
    """Learn counts ([size, value, n] or [size, value, n, speed value]) with
    distinct candidates, one second apart from base backwards, through the
    real judge_candidate. The speed value defaults to 0."""
    judge = require(detector, "judge_candidate", issue)
    index = 0
    for size, value, number, *speed in counts:
        for _ in range(number):
            moment = stamp(base, -index)
            judge(
                seed_candidate(
                    camera_id,
                    moment,
                    size,
                    value,
                    index,
                    speed_value=next(iter(speed), 0.0),
                ),
                copy.deepcopy(configuration),
            )
            index += 1


def saved_values(settings):
    return {key: value for key, value in settings.items() if key != "version"}


class Runtime:
    """The real frame rules runtime over appended synthetic frame files."""

    def __init__(self, tmp_path, monkeypatch, module, camera_id, settings):
        self.module, self.monkeypatch = module, monkeypatch
        self.frames = tmp_path / "frames"
        self.out = tmp_path / "derived"
        self.baselines = tmp_path / "baselines"
        self.store = ConfigurationStore(tmp_path / "rules")
        self.camera = frame_camera(camera_id=camera_id)
        self.camera_id = camera_id
        self.store.save(camera_id, "sudden_scatter", saved_values(settings))
        self.path = None
        self.runtime = None

    @property
    def configuration(self):
        return self.store.get(self.camera_id, "sudden_scatter")

    def save(self, **changes):
        values = saved_values(self.configuration)
        values.pop("camera_id", None)
        self.store.save(self.camera_id, "sudden_scatter", values | changes)

    def append(self, scenario, base):
        times = frame_times(scenario)
        if self.path is None:
            first = datetime.fromisoformat(stamp(base, times[0]))
            self.path = self.frames / str(self.camera_id) / frame_name(first)
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as output:
            for t in times:
                output.write(raw_frame(scenario, t, base) + "\n")

    def start(self, detector=None):
        """A new runtime, as after a restart; detector replaces create()."""
        with self.monkeypatch.context() as patch:
            if detector is not None:
                patch.setattr(self.module, "create", lambda: detector)
            self.runtime = FrameRulesRuntime(
                self.frames, self.out, [self.camera], self.store
            )
        assert self.module.NAME in self.runtime.adapters
        return self.runtime

    def step(self):
        return self.runtime.step()

    @property
    def adapter(self):
        return self.runtime.adapters[self.module.NAME]

    @property
    def checkpoint(self):
        return self.out / "frame_detectors" / f"{self.module.NAME}.json"

    def view(self, issue=1219):
        snapshot = require(self.adapter, "baseline_snapshot", issue)
        return copy.deepcopy(snapshot(self.camera_id))

    def count(self, hour=None):
        counts = self.view()["sample_counts"]
        return sum(counts) if hour is None else counts[hour]

    def events(self):
        path = self.out / "micro_event" / EVENT_FILE
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line]
