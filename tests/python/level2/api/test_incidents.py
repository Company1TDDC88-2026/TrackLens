"""Incidents (QAT, US-043/US-044): grouping detections and counting them.

Written before development (AGENTS.md section 10), against the test event
store (see conftest.py). Every test is marked xfail until its issue is built.

The contract follows ADR 0023 (proposed in !646, not yet accepted). Where the
ADR leaves a name open, the tests use the one proposed in the test issue, for
the developer (johla909) to confirm or change before implementing:

#1093 (test issue #1149), FR-348, FR-349: the loader sets incident_id when it
inserts an event, and GET /events, GET /events/{id} and GET /events/feed
return it. Two events of one camera and event type belong to one incident
when they have the same object_track_id, or the object_track_id of one is in
the other's attributes.frame_track_ids, also through other events (a later
detection merges incidents). An event with attributes.track_ids (a group)
is its own incident. Only equality of incident_id is tested, not its value.

#1094 (test issue #1150), FR-352, FR-361, and #1095 (test issue #1151),
FR-353 to FR-355, FR-358: GET /incidents/summary answers
{"overview": {"total_incidents", "distinct_anomalies", "cameras_involved"},
"event_types": [{"event_type", "statistical_detections",
"rule_based_detections", "incidents"}]}, named after #1097's labels, with a
row only for an event type that has a counted incident. Filters may be
repeated: camera_id, event_type, detector (rule, statistical) and topic
(tracks, frames, from the event file); start and end as in GET /events,
start included and end excluded. Values of one filter are ORed, filters
ANDed on the same detection. An incident counts once when one of its
detections passes every filter except the time and its earliest detection is
in the interval; its passing detections count under their method. Expected
answers: tests/data/expected_results/incidents/summary.json.

The detections come from tests/data/simulations_data/incidents/history.json,
published to <event_type>.<detector>.jsonl snapshot files and loaded with
company1.store.load.step, so the arrival order is the order of the steps.
"""

import json
from collections import defaultdict
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.store.load import step  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
HISTORY = json.loads(
    (ROOT / "tests/data/simulations_data/incidents/history.json").read_text()
)
BASE = json.loads((ROOT / "tests/data/mocks_data/api/event.json").read_text())
SUMMARY = json.loads(
    (ROOT / "tests/data/expected_results/incidents/summary.json").read_text()
)
TRACKS = HISTORY["tracks"]
BY_ID = {spec["event_id"]: spec for spec in HISTORY["events"]}
BY_ID |= {spec["event_id"]: spec for spec in HISTORY["unlinked"]["events"]}
BY_ID[HISTORY["repeat"]["event_id"]] = HISTORY["repeat"]


def detection(event_id):
    """The full event of the named fixture detection."""
    spec = BY_ID[event_id]
    attributes = {}
    for key, value in spec["attributes"].items():
        attributes[key] = [TRACKS[name] for name in value]
    return BASE | {
        "event_id": event_id,
        "camera_id": spec["camera_id"],
        "object_track_id": TRACKS[spec["track"]],
        "event_type": spec["event_type"],
        "detector": spec["detector"],
        "event_time": spec["time"] + ".000000Z",
        "zone_id": None,
        "attributes": attributes,
        "anomaly": None,
    }


def publish(conn, derived, *event_ids):
    """Add the detections to their snapshot files, replaced whole as the
    detectors do, and load the changed files."""
    publish_events(conn, derived, [detection(event_id) for event_id in event_ids])


def publish_events(conn, derived, events):
    folder = derived / "micro_event"
    folder.mkdir(parents=True, exist_ok=True)
    for event in events:
        path = folder / f"{event['event_type']}.{event['detector']}.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        lines.append(json.dumps(event))
        path.write_text("\n".join(lines) + "\n")
    step(conn, derived, log=lambda _: None)


@pytest.fixture
def store(conn, test_url, tmp_path):
    """A loader for an empty event store, and an API client on it."""
    derived = tmp_path / "derived"

    def load(*event_ids):
        publish(conn, derived, *event_ids)

    with TestClient(create_app(dsn=test_url, clips_dir=tmp_path)) as client:
        yield load, client, derived


def listed(client):
    response = client.get("/events?limit=500")
    assert response.status_code == 200, response.text
    return {e["event_id"]: e for e in response.json()["events"]}


def incident_of(client):
    """{event_id: incident_id} of every listed event."""
    found = {}
    for event_id, event in listed(client).items():
        assert isinstance(event["incident_id"], str) and event["incident_id"]
        found[event_id] = event["incident_id"]
    return found


def groups(client):
    """The incidents as a set of frozensets of event_ids."""
    members = defaultdict(set)
    for event_id, incident_id in incident_of(client).items():
        members[incident_id].add(event_id)
    return {frozenset(ids) for ids in members.values()}


def earliest(client):
    """{incident's event_ids: its earliest detection time}."""
    events = listed(client)
    members = defaultdict(list)
    for event_id, event in events.items():
        members[event["incident_id"]].append(event_id)
    return {
        frozenset(ids): min(events[i]["event_time"] for i in ids)
        for ids in members.values()
    }


@pytest.mark.issue(1093)
@pytest.mark.xfail(reason="#1093 not implemented yet")
def test_48_ct1_58_rule_and_statistical_detection_of_one_track_share_an_incident(
    store,
):
    load, client, _ = store
    # ld-s1's frame_track_ids hold ld-r1's frame track; ld-r3 is camera 2 on
    # the same track id, fz-r1 another event type on the same track
    load("ld-r1", "ld-r3", "fz-r1")
    load("ld-s1")

    incident = incident_of(client)

    assert incident["ld-s1"] == incident["ld-r1"]
    assert incident["ld-r3"] != incident["ld-r1"]
    assert incident["fz-r1"] != incident["ld-r1"]
    assert incident["fz-r1"] != incident["ld-r3"]
    # every route returns the same incident_id
    for event_id, incident_id in incident.items():
        one = client.get(f"/events/{event_id}")
        assert one.status_code == 200, one.text
        assert one.json()["incident_id"] == incident_id
    feed = client.get("/events/feed?after=0").json()["events"]
    assert {e["event_id"]: e["incident_id"] for e in feed} == incident


@pytest.mark.issue(1093)
@pytest.mark.xfail(reason="#1093 not implemented yet")
@pytest.mark.parametrize("order", ["rules_first", "statistical_first"])
def test_48_ct1_59_a_completed_track_joins_two_frame_tracks_in_any_order(store, order):
    load, client, _ = store
    linked = HISTORY["counting_example"]  # ld-r1 (F1), ld-r2 (F2), ld-s1
    if order == "rules_first":
        # ld-r1 and ld-r2 are two incidents until ld-s1 links them
        load("ld-r1")
        load("ld-r2")
        assert len(groups(client)) == 2
        load("ld-s1")
    else:
        load("ld-s1")
        load("ld-r2")
        load("ld-r1")

    assert groups(client) == {frozenset(linked)}
    first = min(detection(event_id)["event_time"] for event_id in linked)
    assert earliest(client) == {frozenset(linked): first}


@pytest.mark.issue(1093)
@pytest.mark.xfail(reason="#1093 not implemented yet")
def test_48_ct1_60_every_detection_and_method_is_kept_and_a_replay_adds_none(
    store, conn
):
    load, client, derived = store
    load("ld-r1", HISTORY["repeat"]["event_id"])
    load("ld-s1")
    kept = {"ld-r1", HISTORY["repeat"]["event_id"], "ld-s1"}

    events = listed(client)
    assert set(events) == kept
    assert len({events[i]["incident_id"] for i in kept}) == 1
    assert sorted(events[i]["detector"] for i in kept) == [
        "rule",
        "rule",
        "statistical",
    ]
    before = incident_of(client)

    # the loader reads every file again from the start
    conn.execute("TRUNCATE load_progress")
    for path in (derived / "micro_event").glob("*.jsonl"):
        path.touch()
    step(conn, derived, log=lambda _: None)

    assert incident_of(client) == before
    count = conn.execute("SELECT count(*) FROM micro_event").fetchone()[0]
    assert count == len(kept)


@pytest.mark.issue(1093)
@pytest.mark.xfail(reason="#1093 not implemented yet")
def test_48_ct1_61_group_events_and_unlinked_history_stay_apart(store):
    load, client, _ = store
    # ga-1 and ga-2 are groups of one camera and type with the same smallest
    # member; oc-1 is a group on camera 2; old-s1 was published without
    # frame_track_ids, so nothing links it to old-r1 of the same person
    load("ga-1", "ga-2", "oc-1")
    load("old-r1", "old-s1")

    alone = ("ga-1", "ga-2", "oc-1", "old-r1", "old-s1")
    assert groups(client) == {frozenset({event_id}) for event_id in alone}
    for event_id in ("old-r1", "old-s1"):
        assert client.get(f"/events/{event_id}").status_code == 200


def summary(client, query=""):
    response = client.get(f"/incidents/summary?{query}")
    assert response.status_code == 200, (query, response.text)
    return response.json()


def rows(answer):
    """The answer's event-type rows keyed by event type."""
    keyed = {}
    for row in answer["event_types"]:
        event_type = row["event_type"]
        assert event_type not in keyed, event_type
        keyed[event_type] = {
            key: row[key]
            for key in (
                "statistical_detections",
                "rule_based_detections",
                "incidents",
            )
        }
    return keyed


def assert_summary(answer, expected, name):
    assert answer["overview"] == expected["overview"], name
    assert rows(answer) == expected["event_types"], name


def load_history(load):
    load(*(spec["event_id"] for spec in HISTORY["events"]))


@pytest.mark.issue(1094)
@pytest.mark.xfail(reason="#1094 not implemented yet")
def test_48_ct1_62_overview_counts_incidents_event_types_and_cameras(store):
    load, client, _ = store
    load_history(load)
    expected = SUMMARY["loaded_all"]["unfiltered"]

    answer = summary(client)

    assert_summary(answer, expected, "unfiltered")
    # the overview counts the incidents of the rows
    incidents = sum(row["incidents"] for row in expected["event_types"].values())
    assert answer["overview"]["total_incidents"] == incidents
    assert answer["overview"]["distinct_anomalies"] == len(expected["event_types"])
    assert answer["overview"]["total_incidents"] == len(HISTORY["incidents"])


@pytest.mark.issue(1094)
@pytest.mark.xfail(reason="#1094 not implemented yet")
def test_48_ct1_63_one_long_dwell_incident_counts_two_rule_and_one_statistical(
    store,
):
    load, client, _ = store
    # the rule detections first, then the statistical one that links them
    load("ld-r1", "ld-r2")
    load("ld-s1")

    assert_summary(summary(client), SUMMARY["counting_example"], "counting_example")

    # a replayed detection changes no count
    load("ld-r1")
    assert_summary(summary(client), SUMMARY["counting_example"], "replayed")


@pytest.mark.issue(1094)
@pytest.mark.xfail(reason="#1094 not implemented yet")
def test_48_ct1_64_an_empty_history_answers_zero_totals_and_no_rows(store):
    _, client, _ = store

    answer = summary(client)

    assert answer["event_types"] == []
    assert_summary(answer, SUMMARY["empty"], "empty")


@pytest.mark.issue(1095)
@pytest.mark.xfail(reason="#1095 not implemented yet")
@pytest.mark.parametrize(
    "name",
    [
        "every_camera",
        "both_methods",
        "or_within_a_field",
        "and_across_fields",
        "one_detection_matches_every_field",
        "frames_topic",
    ],
)
def test_48_ct1_65_categorical_filters_or_within_and_across_fields(store, name):
    load, client, _ = store
    load_history(load)
    expected = SUMMARY["loaded_all"][name]

    assert_summary(summary(client, expected["query"]), expected, name)


@pytest.mark.issue(1095)
@pytest.mark.xfail(reason="#1095 not implemented yet")
def test_48_ct1_66_statistical_only_counts_one_statistical_and_no_rule(store):
    load, client, _ = store
    load_history(load)
    expected = SUMMARY["loaded_all"]["statistical_only"]

    answer = summary(client, expected["query"])

    assert_summary(answer, expected, "statistical_only")
    assert rows(answer)["long_dwell"] == {
        "statistical_detections": 1,
        "rule_based_detections": 0,
        "incidents": 1,
    }


@pytest.mark.issue(1095)
@pytest.mark.xfail(reason="#1095 not implemented yet")
@pytest.mark.parametrize(
    "name",
    [
        "earliest_detection_before_start",
        "end_is_excluded",
        "start_is_included",
        "whole_incident_counts_in_its_window",
    ],
)
def test_48_ct1_67_the_interval_uses_the_incidents_earliest_detection(store, name):
    load, client, _ = store
    load_history(load)
    expected = SUMMARY["loaded_all"][name]

    assert_summary(summary(client, expected["query"]), expected, name)


@pytest.mark.issue(1095)
@pytest.mark.xfail(reason="#1095 not implemented yet")
def test_48_ct1_68_no_filters_gives_the_unfiltered_counts(store):
    load, client, _ = store
    load_history(load)
    filtered = SUMMARY["loaded_all"]["statistical_only"]
    assert summary(client, filtered["query"]) != summary(client)

    assert summary(client) == summary(client, "")
    assert_summary(summary(client), SUMMARY["loaded_all"]["unfiltered"], "none")
