"""#900, #1015, FR-190/191: High speed confirmation and per-method suppression.

Test contract (test issue #954), derived from #900, FR-190 (#732), FR-191
(#733), #918, #929, #902, ADR 0021 (update of 2026-11-16, the runtime
contract), the frame adapter contract (#832) and the Man down state machine
(data model 02, section 12.4, #549); the developer of #900 may revise it:

company1.derivation.high_speed provides HighSpeedEpisodes(), in-memory state
for both methods, kept per camera_id and object_track_id. It compares no
speeds itself, reads no files and builds no events (#901 does).
- rule(observation, t_speed): observation is {"camera_id",
  "object_track_id", "segment_start", "frame_time", "exceeds"}, one #916
  segment ending at frame_time. exceeds is true when the valid speed is
  strictly above the rule threshold, false when it is at or below it
  (FR-190), null when there is no valid speed. Returns True when this
  observation first confirms the track: exceeds has been true from the first
  such segment's segment_start for at least t_speed seconds (inclusive); the
  event's event_time is this frame_time (#918). False or null discards a
  pending confirmation. Rule returns False after the track first confirms.
- statistical(detection): uses camera_id, object_track_id and config_version
  of a #901 detection, ignoring other keys such as baseline_id. True the
  first time for that key, False afterwards, with no re-arming condition.
- reset(camera_id): discards that camera's pending confirmations only;
  confirmed tracks and statistical history are kept (FR-191, #902).
- export_state() returns JSON-serialisable state; restore_state(state) on a
  new instance continues exactly as if never stopped.
The two methods never suppress each other (#900, FR-191). The input is not
changed.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_episodes.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_episodes.json").read_text()
)
MODULE = "company1.derivation.high_speed"
BASE = datetime.fromisoformat(DATA["base_time"])
T_SPEED = DATA["t_speed"]
TRACKS = DATA["tracks"]
STATISTICAL = DATA["statistical"]


class MissingHighSpeedEpisodes(AssertionError):
    """The #900 production class has not been implemented."""


def episodes():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedEpisodes(f"#900 requires {MODULE}.HighSpeedEpisodes")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "HighSpeedEpisodes"):
        raise MissingHighSpeedEpisodes(f"#900 requires {MODULE}.HighSpeedEpisodes")
    return module.HighSpeedEpisodes()


def at(offset):
    return (BASE + timedelta(seconds=offset)).isoformat()


def offset_of(time):
    return (datetime.fromisoformat(time) - BASE).total_seconds()


def observation(segment, camera_id=7, track="a"):
    start, end, exceeds = segment
    return {
        "camera_id": camera_id,
        "object_track_id": TRACKS[track],
        "segment_start": at(start),
        "frame_time": at(end),
        "exceeds": exceeds,
    }


def segments(runs):
    """Each [from, to, exceeds] run as segments of DATA["step"] seconds."""
    result = []
    for start, end, exceeds in runs:
        time = start
        while time < end:
            result.append([time, time + DATA["step"], exceeds])
            time += DATA["step"]
    return result


def observations(runs, camera_id=7, track="a"):
    return [observation(s, camera_id, track) for s in segments(runs)]


def confirmed(state, batch):
    """The frame_time offsets at which rule confirms an episode."""
    return [
        offset_of(seen["frame_time"])
        for seen in batch
        if state.rule(seen, T_SPEED) is True
    ]


def restarted(state):
    """A new instance continuing from the state, through JSON as a file would."""
    saved = json.loads(json.dumps(state.export_state()))
    fresh = episodes()
    fresh.restore_state(saved)
    return fresh


def detection(**changes):
    return copy.deepcopy(STATISTICAL["detection"]) | changes


@pytest.mark.issue(900)
@pytest.mark.issue(1015)
def test_47_ct5_38_recovery_does_not_rearm_a_confirmed_track():
    found = confirmed(episodes(), observations(DATA["runs"]["brief_dip"]))
    assert found == EXPECTED["runs"]["brief_dip"]


@pytest.mark.issue(900)
def test_47_ct5_39_active_episode_suppresses_further_rule_events():
    batch = observations(DATA["runs"]["active_with_invalid"])
    assert confirmed(episodes(), batch) == EXPECTED["runs"]["active_with_invalid"]


@pytest.mark.issue(900)
@pytest.mark.parametrize("name", ["pending_reset_by_false", "pending_reset_by_null"])
def test_47_ct5_40_recovery_or_invalid_input_resets_pending_confirmation(name):
    batch = observations(DATA["runs"][name])
    assert confirmed(episodes(), batch) == EXPECTED["runs"][name]


@pytest.mark.issue(900)
@pytest.mark.parametrize("name", list(DATA["segments"]))
def test_47_ct5_41_confirmation_needs_at_least_t_speed(name):
    batch = [observation(segment) for segment in DATA["segments"][name]]
    assert confirmed(episodes(), batch) == EXPECTED["segments"][name]


@pytest.mark.issue(900)
def test_47_ct5_42_statistical_event_at_most_once_per_track_and_version():
    state = episodes()
    assert state.statistical(detection()) is True
    assert state.statistical(detection()) is False
    rebuilt = detection(baseline_id=STATISTICAL["other_baseline"])
    assert state.statistical(rebuilt) is False
    state.reset(STATISTICAL["detection"]["camera_id"])
    assert state.statistical(detection()) is False
    confirmed(state, observations(DATA["runs"]["brief_dip"]))
    assert state.statistical(detection()) is False
    newer = detection(config_version=STATISTICAL["other_config_version"])
    assert state.statistical(newer) is True
    assert state.statistical(newer) is False
    other = detection(object_track_id=STATISTICAL["other_track"])
    assert state.statistical(other) is True
    assert state.statistical(other) is False


@pytest.mark.issue(900)
def test_47_ct5_43_rule_and_statistical_never_suppress_each_other():
    batch = [observation(segment) for segment in DATA["segments"]["exactly_t_speed"]]
    expected = EXPECTED["segments"]["exactly_t_speed"]
    statistical_first = episodes()
    assert statistical_first.statistical(detection()) is True
    assert confirmed(statistical_first, batch) == expected
    rule_first = episodes()
    assert confirmed(rule_first, batch) == expected
    assert rule_first.statistical(detection()) is True


@pytest.mark.issue(900)
def test_47_ct5_44_state_is_separate_per_camera_and_track():
    streams = DATA["streams"]
    batch = []
    for index, stream in enumerate(streams):
        for seen in observations(stream["runs"], stream["camera_id"], stream["track"]):
            batch.append((offset_of(seen["frame_time"]), index, seen))
    batch.sort(key=lambda entry: entry[:2])
    state = episodes()
    found = [[] for _ in streams]
    for time, index, seen in batch:
        if state.rule(seen, T_SPEED) is True:
            found[index].append(time)
    assert found == EXPECTED["streams"]


@pytest.mark.issue(900)
def test_47_ct5_45_retry_from_saved_state_repeats_the_same_decisions():
    batch = observations(DATA["runs"]["brief_dip"])
    given = copy.deepcopy(batch)
    middle = next(i for i, seen in enumerate(batch) if seen["exceeds"] is False)
    state = episodes()
    assert confirmed(state, batch[:middle]) == EXPECTED["runs"]["brief_dip"]
    saved = json.loads(json.dumps(state.export_state()))
    first = confirmed(state, batch[middle:])
    retry = episodes()
    retry.restore_state(copy.deepcopy(saved))
    assert confirmed(retry, batch[middle:]) == first == []
    assert batch == given
    assert state.export_state() == retry.export_state()


@pytest.mark.issue(900)
@pytest.mark.parametrize("name", ["brief_dip", "pending_reset_by_false", "reset_point"])
def test_47_ct5_46_state_survives_restart(name):
    batch = observations(DATA["runs"][name])
    for split in range(len(batch) + 1):
        state = episodes()
        assert state.statistical(detection()) is True
        before = confirmed(state, batch[:split])
        state = restarted(state)
        after = confirmed(state, batch[split:])
        assert before + after == EXPECTED["runs"][name], split
        assert state.statistical(detection()) is False


@pytest.mark.issue(900)
@pytest.mark.parametrize("name", ["while_pending", "while_active"])
def test_47_ct5_47_reset_clears_pending_but_keeps_episode_and_history(name):
    camera = 7
    other = STATISTICAL["other_camera"]
    batch = observations(DATA["runs"]["reset_point"], camera)
    elsewhere = observations(DATA["segments"]["exactly_t_speed"], other)
    reset_at = DATA["resets"][name]
    state = episodes()
    assert state.statistical(detection()) is True
    found, found_elsewhere = [], []
    for seen in batch:
        time = offset_of(seen["frame_time"])
        if state.rule(seen, T_SPEED) is True:
            found.append(time)
        for other_seen in elsewhere:
            if offset_of(other_seen["frame_time"]) == time:
                if state.rule(other_seen, T_SPEED) is True:
                    found_elsewhere.append(time)
        if time == reset_at:
            state.reset(camera)
    assert found == EXPECTED["resets"][name]
    assert found_elsewhere == EXPECTED["segments"]["exactly_t_speed"]
    assert state.statistical(detection()) is False
