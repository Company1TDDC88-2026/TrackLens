"""#1190 / FR-218: first confirmed frame group, without later growth.

Uses the real producer and ready baseline from the frame growth tests.
"""

import json
from pathlib import Path

import pytest
from tests.python.ct4_gathering_event_support import CASE as EVENT_FILES
from tests.python.level2.ct4.test_ct4_gathering_growth import (
    CASE as GROWTH,
)
from tests.python.level2.ct4.test_ct4_gathering_growth import (
    FLOW,
    frame_events,
    members,
    moment,
)

DATA = Path(__file__).resolve().parents[3] / "data"
CASES = json.loads((DATA / "samples_data/ct4/gathering_initial_size.json").read_text())
MATRIX = CASES["matrix"]
QUALIFYING = [case for case in MATRIX if case["size"] is not None]
pytestmark = pytest.mark.issue(1190)


@pytest.fixture(params=["frame"])
def initial_producer(request, tmp_path, monkeypatch):
    path = request.param

    def generate(case):
        root = tmp_path / case["name"]
        for variable, folder in (
            ("BASELINE_DIR", "baselines"),
            ("RULES_DIR", "rules"),
            ("DERIVED_DIR", "derived"),
            ("DETECTOR_CONFIG_DIR", "legacy"),
        ):
            monkeypatch.setenv(variable, str(root / folder))
        settings = FLOW["configuration"] | GROWTH["settings"]
        settings["n_min_group"] = case["minimum"]
        tracks = case.get("tracks")
        if tracks is None:
            tracks = [[name, *CASES["interval"]] for name in case["members"]]
        camera = settings["camera_id"]
        # Seed groups must meet this scenario's minimum too. Exact-minimum
        # observations then qualify at the existing inclusive rank cutoff.
        if path == "frame":
            events = frame_events(
                settings, camera, tracks, baseline_size=case["minimum"]
            )
        return events

    return path, generate


def assert_initial(events, case, path):
    if case["size"] is None:
        assert events == [], "below-minimum group must not publish"
        return
    assert len(events) == 1, "one initial event, without later growth"
    event = events[0]
    expected_members = members(case["members"])
    assert event["anomaly"]["value"] == case["size"]
    assert event["attributes"]["track_ids"] == expected_members
    assert len(set(event["attributes"]["track_ids"])) == case["size"]
    # Completed tracks stop at their endpoint; live frames notice a member's
    # absence on the next frame. Keep each path's existing confirmation rules.
    offset = case.get("confirmed_at", {"frame": 3, "track": 3})[path]
    expected_time = moment(offset)
    assert event["event_time"] == expected_time
    assert event["event_type"] == "gathering"


@pytest.mark.parametrize("case", MATRIX, ids=lambda case: case["name"])
def test_48_ct4_96_initial_group_size(initial_producer, case):
    path, produce = initial_producer
    assert_initial(produce(case), case, path)


@pytest.mark.parametrize("case", CASES["distinct_cases"], ids=lambda case: case["name"])
def test_48_ct4_97_distinct_confirmed_members(initial_producer, case):
    path, produce = initial_producer
    assert_initial(produce(case), case, path)


@pytest.mark.parametrize("case", QUALIFYING, ids=lambda case: case["name"])
def test_48_ct4_98_initial_group_readback(
    conn, test_url, tmp_path, initial_producer, case
):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from tests.python.ct4_gathering_delivery_support import assert_evidence

    from company1.api.app import create_app
    from company1.derivation.watch import publish
    from company1.store.load import step

    path, produce = initial_producer
    events = produce(case)
    assert_initial(events, case, path)
    (event,) = events
    derived = tmp_path / "delivery"
    folder = derived / "micro_event"
    folder.mkdir(parents=True)
    publish(folder, events, filename=EVENT_FILES["files"][path])
    step(conn, derived, log=lambda _: None)
    assert conn.execute("SELECT count(*) FROM micro_event").fetchone()[0] == 1
    with TestClient(create_app(dsn=test_url)) as client:
        url = f"/events/{event['event_id']}"
        for _ in range(2):
            response = client.get(url)
            assert response.status_code == 200, response.text
            assert_evidence(response.json(), event)
        for endpoint in ("/events", "/events/feed"):
            response = client.get(endpoint)
            assert response.status_code == 200, response.text
            (served,) = response.json()["events"]
            assert served["event_id"] == event["event_id"]
            assert_evidence(served, event)
