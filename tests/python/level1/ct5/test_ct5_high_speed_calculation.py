"""#916, FR-185/250/251: the shared, versioned High speed calculation.

Test contract (test issue #951), derived from #916, data model 02 sections 3
and 12 and ADR 0018 decision 7; the developer of #916 may revise it:

company1.derivation.high_speed provides
- METRIC_VERSION, a non-empty string; SPEED_UNIT, "box heights per second"
  (#1246); MAX_GAP_SECONDS, 5 (FR-185's G_max).
- segment_speed(first, second, image): the speed between two observations
  shaped as a track's path[] entry, {"t": ISO time, "box": box}. Box centres,
  vertical displacement times image height / width. None when either
  observation is invalid, the time does not increase or the gap exceeds 5 s.
- sustained_speed(observations, image, t_speed): the highest minimum segment
  speed in box heights per second (segment_speed divided by the mean height
  of the segment's two boxes, #1246) of any window of exactly t_speed seconds inside one contiguous valid
  portion, earliest start on ties, as {"speed", "window_start"}; None when no
  portion is long enough. An invalid observation is excluded and ends the
  portion; a non-increasing time or a gap over 5 s ends the portion and the
  later observation starts the next one.
- frame_histories(frames): frame records (data model 02, section 12.2) in
  received order grouped as {(camera_id, object_track_id, class_type):
  [observation]}, with class_type the track's first reported class mapped to
  Human or Vehicle (Car, Truck or Bus, as CT3's vehicle_classes). Detections
  before the first class are ignored; later ones count whatever their class.
  A track whose first class is neither is left out.
- track_sample(record, image, t_speed, timezone): a completed track's sample
  {"class_type", "speed", "window_start", "hour", "metric_version"}, or None.
  Its class is payload.class_type, mapped as above; the hour is the winning
  window start's hour in the given time zone.

The detector method is not part of this calculation: the rule (#918) and the
statistical detector (#929) keep their own state (FR-251).

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import hashlib
import importlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_calculation.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_calculation.json").read_text()
)
BOX_HEIGHTS = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_box_heights.json").read_text()
)
MODULE = "company1.derivation.high_speed"
BASE = datetime.fromisoformat(DATA["base_time"])
IMAGE = DATA["image"]
IDS = DATA["track_ids"]


class MissingCalculation(AssertionError):
    """The #916 production callable has not been implemented."""


def api(name):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingCalculation(f"#916 requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingCalculation(f"#916 requires {MODULE}.{name}")
    return getattr(module, name)


def segment_speed(first, second, image):
    return api("segment_speed")(first, second, image)


def sustained_speed(observations, image, t_speed):
    return api("sustained_speed")(observations, image, t_speed)


def frame_histories(frames):
    return api("frame_histories")(frames)


def track_sample(record, image, t_speed, timezone):
    return api("track_sample")(record, image, t_speed, timezone)


def at(offset):
    return (BASE + timedelta(seconds=offset)).isoformat()


def as_time(value):
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


def box(cx, cy):
    half = DATA["half_size"]
    return {
        "left": cx - half,
        "top": cy - half,
        "right": cx + half,
        "bottom": cy + half,
    }


def observations(points):
    """[t, cx, cy] per observation; [t, null, null] has a NaN box.left."""
    result = []
    for t, cx, cy in points:
        time = t if isinstance(t, str) else at(t)
        if cx is None:
            result.append({"t": time, "box": box(0.5, 0.5) | {"left": float("nan")}})
        else:
            result.append({"t": time, "box": box(cx, cy)})
    return result


def starts_at(result, offset):
    return as_time(result["window_start"]) == BASE + timedelta(seconds=offset)


def record_id(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def frame(index, offset, camera_id, detections):
    raw_ref = f"{camera_id}/20261110T090000.000000Z.jsonl:{index + 1}"
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": record_id(f"frame|1|{camera_id}|{raw_ref}"),
        "camera_id": camera_id,
        "frame_time": at(offset),
        "published_at": at(offset),
        "raw_ref": raw_ref,
        "image": IMAGE,
        "detections": [
            {
                "object_track_id": track_id,
                "class_type": class_type,
                "class_score": None if class_type is None else 0.9,
                "box": copy.deepcopy(observation_box),
            }
            for track_id, class_type, observation_box in detections
        ],
        "ended_track_ids": [],
    }


def frames(specs):
    """One frame per second; each detection is [track key, class]."""
    return [
        frame(
            index,
            index,
            spec["camera_id"],
            [(IDS[key], cls, box(0.5, 0.5)) for key, cls in spec["detections"]],
        )
        for index, spec in enumerate(specs)
    ]


def track_record(path, class_type, camera_id=1, frame_track_ids=()):
    track_id = IDS["track"]
    classes = []
    if class_type is not None:
        classes = [{"type": class_type, "score": 0.9, "attributes": {}}]
    start, end = as_time(path[0]["t"]), as_time(path[-1]["t"])
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": record_id(f"track_completed|1|{camera_id}|{track_id}"),
        "camera_id": camera_id,
        "published_at": path[-1]["t"],
        "source_topic": "com.axis.scene.object_track.v1",
        "payload": {
            "track_id": track_id,
            "start_time": path[0]["t"],
            "end_time": path[-1]["t"],
            "duration_s": (end - start).total_seconds(),
            "class_type": class_type,
            "class_score": None if class_type is None else 0.9,
            "classes": classes,
            "path": path,
            "frame_track_ids": list(frame_track_ids),
        },
    }


def history_offsets(history):
    return [(as_time(point["t"]) - BASE).total_seconds() for point in history]


def invalidated(points, index, case):
    result = observations(points)
    target = result[index]
    name, _, side = case["field"].partition(".")
    value = case["value"]
    owner, key = (target["box"], side) if side else (target, name)
    if value == "missing":
        del owner[key]
    else:
        owner[key] = None if value is None else float(value)
    return result


@pytest.mark.issue(916)
def test_47_ct5_12_speed_metric_is_versioned():
    version = api("METRIC_VERSION")
    assert isinstance(version, str) and version
    assert api("SPEED_UNIT") == EXPECTED["speed_unit"]
    assert api("MAX_GAP_SECONDS") == 5


@pytest.mark.issue(916)
@pytest.mark.parametrize("case", DATA["segments"], ids=lambda case: case["id"])
def test_47_ct5_13_segment_speed_corrects_aspect_ratio(case):
    first = {"t": at(0), "box": box(*case["from"])}
    second = {"t": at(case["seconds"]), "box": box(*case["to"])}
    speed = segment_speed(first, second, case["image"])
    assert speed == pytest.approx(EXPECTED["segments"][case["id"]])


@pytest.mark.issue(916)
@pytest.mark.parametrize("case", DATA["centres"], ids=lambda case: case["id"])
def test_47_ct5_14_segment_speed_uses_box_centres(case):
    first = {"t": at(0), "box": case["boxes"][0]}
    second = {"t": at(case["seconds"]), "box": case["boxes"][1]}
    speed = segment_speed(first, second, IMAGE)
    assert speed == pytest.approx(EXPECTED["centres"][case["id"]], abs=1e-12)


@pytest.mark.issue(916)
def test_47_ct5_15_uneven_intervals_use_each_observation_interval():
    case, expected = DATA["uneven"], EXPECTED["uneven"]
    path = observations(case["points"])
    speeds = [segment_speed(a, b, IMAGE) for a, b in zip(path, path[1:])]
    assert speeds == pytest.approx(expected["segment_speeds"])
    result = sustained_speed(path, IMAGE, case["t_speed"])
    assert result["speed"] == pytest.approx(expected["speed"])
    assert starts_at(result, expected["window_start_offset"])


@pytest.mark.issue(916)
def test_47_ct5_16_window_of_exactly_t_speed_counts():
    case, expected = DATA["exact"], EXPECTED["exact"]
    path = observations(case["points"])
    result = sustained_speed(path, IMAGE, case["t_speed"])
    assert result["speed"] == pytest.approx(expected["speed"])
    assert starts_at(result, expected["window_start_offset"])
    assert sustained_speed(path, IMAGE, case["longer_t_speed"]) is None


@pytest.mark.issue(916)
@pytest.mark.parametrize("name", ["highest", "ties"])
def test_47_ct5_17_highest_sustained_window_wins_earliest_on_ties(name):
    case, expected = DATA[name], EXPECTED[name]
    result = sustained_speed(observations(case["points"]), IMAGE, case["t_speed"])
    assert result["speed"] == expected["speed"]
    assert starts_at(result, expected["window_start_offset"])


@pytest.mark.issue(916)
@pytest.mark.parametrize("case", DATA["invalid_values"], ids=lambda case: case["id"])
def test_47_ct5_18_missing_or_non_finite_values_are_excluded(case):
    track, expected = DATA["valid_track"], EXPECTED["valid_track"]
    valid = sustained_speed(observations(track["points"]), IMAGE, track["t_speed"])
    assert valid["speed"] == pytest.approx(expected["speed"])
    assert starts_at(valid, expected["window_start_offset"])
    index = track["invalid_index"]
    path = invalidated(track["points"], index, case)
    assert segment_speed(path[index - 1], path[index], IMAGE) is None
    assert segment_speed(path[index], path[index + 1], IMAGE) is None
    assert sustained_speed(path, IMAGE, track["t_speed"]) is None


@pytest.mark.issue(916)
@pytest.mark.parametrize("case", DATA["non_increasing"], ids=lambda case: case["id"])
def test_47_ct5_19_non_increasing_timestamps_interrupt(case):
    path = observations(case["points"])
    times = [as_time(point["t"]) for point in path]
    for index in range(len(path) - 1):
        if times[index + 1] <= times[index]:
            assert segment_speed(path[index], path[index + 1], IMAGE) is None
    expected = EXPECTED["non_increasing"][case["id"]]
    result = sustained_speed(path, IMAGE, case["t_speed"])
    if expected is None:
        assert result is None
    else:
        assert result["speed"] == pytest.approx(expected["speed"])
        assert starts_at(result, expected["window_start_offset"])


@pytest.mark.issue(916)
def test_47_ct5_20_gap_over_five_seconds_interrupts():
    case, expected = DATA["gap"], EXPECTED["gap"]
    allowed = observations(case["allowed"])
    over_gap = segment_speed(allowed[1], allowed[2], IMAGE)
    assert over_gap == pytest.approx(expected["allowed"]["segment_speed"])
    result = sustained_speed(allowed, IMAGE, case["t_speed"])
    assert result["speed"] == expected["allowed"]["speed"]
    assert starts_at(result, expected["allowed"]["window_start_offset"])
    too_long = observations(case["too_long"])
    assert segment_speed(too_long[1], too_long[2], IMAGE) is None
    assert sustained_speed(too_long, IMAGE, case["t_speed"]) is expected["too_long"]


@pytest.mark.issue(916)
def test_47_ct5_21_invalid_portions_are_never_bridged():
    case, expected = DATA["bridging"], EXPECTED["bridging"]
    halves = observations(case["fast_halves"])
    assert sustained_speed(halves, IMAGE, case["t_speed"]) is expected["fast_halves"]
    whole = halves + observations(case["slow_tail"])
    result = sustained_speed(whole, IMAGE, case["t_speed"])
    assert result["speed"] == expected["slow_tail"]["speed"]
    assert starts_at(result, expected["slow_tail"]["window_start_offset"])


@pytest.mark.issue(916)
def test_47_ct5_22_first_reported_class_is_retained():
    expected = EXPECTED["classes"]
    histories = frame_histories(frames(DATA["classes"]["frames"]))
    first = (1, IDS["a"], expected["a"])
    second = (1, IDS["b"], expected["b"])
    assert set(histories) == {first, second}
    assert history_offsets(histories[first]) == expected["a_offsets"]
    assert history_offsets(histories[second]) == expected["b_offsets"]
    exact = DATA["exact"]
    for camera_class, retained in (("Human", "Human"), ("Car", "Vehicle")):
        record = track_record(observations(exact["points"]), camera_class)
        sample = track_sample(record, IMAGE, exact["t_speed"], "UTC")
        assert sample["class_type"] == retained


@pytest.mark.issue(916)
def test_47_ct5_23_only_vehicle_and_human_are_supported():
    classes = DATA["classes"]
    assert frame_histories(frames(classes["unsupported_frames"])) == {}
    exact = DATA["exact"]
    path = observations(exact["points"])
    for camera_class in classes["vehicle_types"]:
        spec = [{"camera_id": 1, "detections": [["a", camera_class]]}]
        assert set(frame_histories(frames(spec))) == {(1, IDS["a"], "Vehicle")}
        record = track_record(path, camera_class)
        sample = track_sample(record, IMAGE, exact["t_speed"], "UTC")
        assert sample["class_type"] == "Vehicle"
    for camera_class in classes["unsupported_types"]:
        record = track_record(path, camera_class)
        assert track_sample(record, IMAGE, exact["t_speed"], "UTC") is None


@pytest.mark.issue(916)
def test_47_ct5_24_state_is_isolated_by_camera_track_and_class():
    histories = frame_histories(frames(DATA["isolation"]["frames"]))
    expected = {
        (entry["camera_id"], IDS[entry["track"]], entry["class_type"]): entry["offsets"]
        for entry in EXPECTED["isolation"]
    }
    assert set(histories) == set(expected)
    for key, offsets in expected.items():
        assert history_offsets(histories[key]) == offsets


@pytest.mark.issue(916)
def test_47_ct5_25_sample_hour_uses_winning_window_start_local_time():
    case, expected = DATA["hour"], EXPECTED["hour"]
    record = track_record(observations(case["points_utc"]), case["class_type"])
    start = datetime.fromisoformat(expected["window_start"])
    for timezone in case["timezones"]:
        sample = track_sample(record, IMAGE, case["t_speed"], timezone)
        assert sample["hour"] == expected["hours"][timezone]
        assert as_time(sample["window_start"]) == start
        assert sample["speed"] == pytest.approx(expected["speed"])
        assert sample["class_type"] == case["class_type"]
        assert sample["metric_version"] == api("METRIC_VERSION")


@pytest.mark.issue(916)
@pytest.mark.parametrize("name", ["short", "split"])
def test_47_ct5_26_track_without_full_valid_window_gives_no_sample(name):
    case = DATA["no_window"]
    record = track_record(observations(case[name]), "Human")
    assert track_sample(record, IMAGE, case["t_speed"], "UTC") is None


@pytest.mark.issue(916)
def test_47_ct5_27_frame_and_track_histories_are_equivalent():
    case, expected = DATA["equivalent"], EXPECTED["equivalent"]
    path = observations(case["points"])
    frame_track = IDS["x"]
    seen = [
        frame(
            index,
            (as_time(point["t"]) - BASE).total_seconds(),
            case["camera_id"],
            [(frame_track, case["class_type"], point["box"])],
        )
        for index, point in enumerate(path)
    ]
    key = (case["camera_id"], frame_track, case["class_type"])
    history = frame_histories(seen)[key]
    live = sustained_speed(history, IMAGE, case["t_speed"])
    record = track_record(path, case["class_type"], case["camera_id"], [frame_track])
    sample = track_sample(record, IMAGE, case["t_speed"], case["timezone"])
    assert sample["speed"] == pytest.approx(live["speed"])
    assert as_time(sample["window_start"]) == as_time(live["window_start"])
    assert sample["class_type"] == case["class_type"]
    assert live["speed"] == pytest.approx(expected["speed"])
    assert starts_at(live, expected["window_start_offset"])


def walk(height):
    """#1246's walk with a box height (a fraction of the image height) high:
    each second it moves the fixture's speed times its own box height."""
    case = BOX_HEIGHTS["walk"]
    body = height * IMAGE["height"] / IMAGE["width"]
    half = case["box_width"] / 2
    path = []
    for index in range(case["observations"]):
        seconds = index * case["step"]
        x = case["x_start"] + case["speed"] * body * seconds
        path.append(
            {
                "t": at(seconds),
                "box": {
                    "left": x - half,
                    "top": case["y"] - height / 2,
                    "right": x + half,
                    "bottom": case["y"] + height / 2,
                },
            }
        )
    return path


@pytest.mark.issue(1246)
def test_49_ct5_1_same_walk_near_and_far_gives_the_same_speed():
    case = BOX_HEIGHTS["walk"]
    near = sustained_speed(walk(case["near_height"]), IMAGE, case["t_speed"])
    far = sustained_speed(walk(case["far_height"]), IMAGE, case["t_speed"])
    assert near["speed"] == pytest.approx(case["speed"])
    assert far["speed"] == pytest.approx(case["speed"])


@pytest.mark.issue(1246)
def test_49_ct5_2_box_without_height_gives_no_speed():
    case = BOX_HEIGHTS["walk"]
    path = walk(case["near_height"])
    index = BOX_HEIGHTS["no_height"]["index"]
    flat = path[index]["box"]
    flat["top"] = flat["bottom"]
    speed = api("segment_speed_body_heights")
    assert speed(path[index - 1], path[index], IMAGE) is None
    assert speed(path[index], path[index + 1], IMAGE) is None
    # neither portion around the flat box lasts t_speed
    assert sustained_speed(path, IMAGE, case["t_speed"]) is None


@pytest.mark.issue(1246)
def test_49_ct5_3_rule_and_statistics_share_the_box_height_speed():
    rule = importlib.import_module("company1.derivation.frame_detectors.high_speed")
    assert rule.segment_speed_body_heights is api("segment_speed_body_heights")
    case = BOX_HEIGHTS["walk"]
    path = walk(case["far_height"])
    sample = track_sample(track_record(path, "Human"), IMAGE, case["t_speed"], "UTC")
    live = sustained_speed(path, IMAGE, case["t_speed"])
    assert sample["speed"] == live["speed"]
    assert sample["metric_version"] == api("METRIC_VERSION")
    assert api("METRIC_VERSION") != BOX_HEIGHTS["old_metric_version"]
