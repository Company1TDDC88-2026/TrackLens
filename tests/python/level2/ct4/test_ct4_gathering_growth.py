"""#1006 group growth at producer, storage and Query API boundaries."""

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct4_gathering_event_support import CASE as EVENT_FILES
from tests.python.ct4_gathering_event_support import produce
from tests.python.level2.ct4.test_ct4_gathering_events import FLOW

from company1.derivation.frame_detectors.gathering import Gathering

DATA = Path(__file__).resolve().parents[3] / "data"
CASE = json.loads((DATA / "samples_data/ct4/gathering_growth.json").read_text())
pytestmark = pytest.mark.issue(1006)


class MissingGrowthUpdate(AssertionError):
    """A confirmed larger observation did not reach the existing event."""


missing = pytest.mark.xfail(
    reason="#1006 not implemented yet", raises=MissingGrowthUpdate
)


def moment(seconds):
    return (
        datetime.fromisoformat(FLOW["origin"]) + timedelta(seconds=seconds)
    ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def members(names):
    return sorted(CASE["members"][name]["id"] for name in names)


def detection(name, *, approaching=False):
    member = CASE["members"][name]
    example = FLOW["frames"][0]["detections"][0]
    left = CASE["approach_left"] if approaching else member["left"]
    return {
        **example,
        "object_track_id": member["id"],
        "box": {
            **example["box"],
            "left": left,
            "right": left + 0.04,
        },
    }


def approaching(name, start, tick):
    return name == "a" and start in CASE["approach_starts"] and tick == start


def frame_events(settings, camera, tracks, *, baseline_size=2):
    adapter = Gathering()
    baseline = copy.deepcopy(FLOW["frame_baseline"])
    baseline["camera_id"] = camera
    baseline["buckets"][0]["size_counts"] = {str(baseline_size): 2}
    adapter.restore_state({"baselines": [baseline]})
    events = []
    for tick in range(max(end for _, _, end in tracks) + 1):
        frame = {
            **FLOW["frames"][0],
            "camera_id": camera,
            "frame_time": moment(tick),
            "record_id": f"growth-frame-{tick}",
            "detections": [
                detection(name, approaching=approaching(name, start, tick))
                for name, start, end in tracks
                if start <= tick <= end
            ],
            "ended_track_ids": members(
                name for name, _, end in tracks if end + 1 == tick
            ),
        }
        events.extend(adapter.process(frame, settings))
    return events


@pytest.fixture(params=["frame"])
def producer(request, tmp_path, monkeypatch):
    path = request.param

    def generate(scenario, camera=FLOW["camera"]["camera_id"]):
        root = tmp_path / f"{scenario}-{camera}"
        for name, folder in (
            ("BASELINE_DIR", "baselines"),
            ("RULES_DIR", "rules"),
            ("DERIVED_DIR", "derived"),
            ("DETECTOR_CONFIG_DIR", "legacy"),
        ):
            monkeypatch.setenv(name, str(root / folder))
        settings = FLOW["configuration"] | CASE["settings"] | {"camera_id": camera}
        tracks = copy.deepcopy(CASE[scenario])
        if path == "frame":
            return frame_events(settings, camera, tracks)

    return generate


# Wire names are provisional. The issue specifies the observation's contents
# and their association with the event but does not supply a JSON example.
def largest(event):
    return event["attributes"].get("largest_confirmed_group")


def assert_largest(event, *, size, at, names):
    observation = largest(event)
    if observation is None:
        raise MissingGrowthUpdate("same event lacks its largest confirmed observation")
    assert observation["size"] == size
    assert datetime.fromisoformat(observation["moment"]) == datetime.fromisoformat(at)
    assert sorted(observation["track_ids"]) == members(names)


def test_48_ct4_7_minimum_two_keeps_the_initial_trio_size(producer):
    (event,) = producer("initial_trio")
    assert event["anomaly"]["value"] == 3
    assert event["attributes"]["track_ids"] == members("abc")


@pytest.mark.parametrize(
    "scenario,size,tick,names",
    [("trio", 3, 6, "abc"), ("growth", 4, 10, "abcd")],
)
@missing
def test_48_ct4_8_growth_enriches_the_original_event(
    producer, scenario, size, tick, names
):
    (first,) = producer("pair")
    events = producer(scenario)
    assert events, "fixture must publish the initial pair"
    assert {event["event_id"] for event in events} == {first["event_id"]}
    for event in events:
        for key in ("event_time", "camera_id", "bounding_box", "anomaly"):
            assert event[key] == first[key], key
        assert event["attributes"]["track_ids"] == first["attributes"]["track_ids"]
    assert_largest(events[-1], size=size, at=moment(tick), names=names)


def test_48_ct4_9_transient_and_duplicate_members_do_not_enlarge_event(producer):
    events = producer("transient")
    assert events
    assert len({event["event_id"] for event in events}) == 1
    for event in events:
        assert event["anomaly"]["value"] == 2
        assert event["attributes"]["track_ids"] == members("ab")
        observation = largest(event)
        if observation is not None:
            assert observation["size"] == 2


def test_48_ct4_10_expired_episode_and_other_camera_have_their_own_event(producer):
    first, later = producer("new_episode")
    (other,) = producer("initial_trio", camera=2)
    assert len({first["event_id"], later["event_id"], other["event_id"]}) == 3
    assert first["camera_id"] == later["camera_id"] != other["camera_id"]
    assert first["anomaly"]["value"] == 2
    assert later["anomaly"]["value"] == other["anomaly"]["value"] == 3


@pytest.mark.parametrize("path", ["frame", "track"])
@missing
def test_48_ct4_11_replayed_and_delayed_growth_preserves_one_event(
    conn, test_url, tmp_path, path
):
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.store.load import step

    evidence = EVENT_FILES["detections"][path]["anomaly"] | {"value": 2}
    first = produce(path, anomaly=evidence, moment=moment(3), track_ids=members("ab"))
    folder = tmp_path / "micro_event"
    folder.mkdir()
    output = folder / EVENT_FILES["files"][path]
    output.write_text(json.dumps(first) + "\n")
    step(conn, tmp_path, log=lambda _: None)
    url = f"/events/{first['event_id']}"
    with TestClient(create_app(dsn=test_url)) as client:
        original = client.get(url)
        assert original.status_code == 200, original.text
        assert original.json()["anomaly"]["value"] == 2
        larger = copy.deepcopy(first)
        larger["attributes"]["largest_confirmed_group"] = {
            "size": 4,
            "moment": moment(10),
            "track_ids": members("abcd"),
        }
        delayed = copy.deepcopy(first)
        delayed["attributes"]["largest_confirmed_group"] = {
            "size": 3,
            "moment": moment(6),
            "track_ids": members("abc"),
        }
        with output.open("a") as producer_file:
            for event in (larger, larger, delayed):
                producer_file.write(json.dumps(event) + "\n")
        step(conn, tmp_path, log=lambda _: None)
        conn.execute("TRUNCATE load_progress")
        step(conn, tmp_path, log=lambda _: None)
        result = client.get(url)
        assert result.status_code == 200, result.text
        updated = result.json()
        for key in ("event_id", "event_time", "bounding_box", "anomaly"):
            assert updated[key] == original.json()[key], key
        assert (
            updated["attributes"]["track_ids"]
            == original.json()["attributes"]["track_ids"]
        )
        assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == 1
        assert_largest(updated, size=4, at=moment(10), names="abcd")
