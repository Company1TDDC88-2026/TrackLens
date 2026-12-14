"""#1081 (FR-294, #984): Dead Zone events reach dead_zone.statistical.jsonl in
the shared event format. 47-CT2-162 to 47-CT2-165.

Integration tests through CT1's frame-detector runtime (#832), with the
Harness of the #1077 readiness tests: synthetic frame.v1 lines on camera 1,
two steps after each feed. Approved test contract (ADR 0021 runtime contract
3, ADR 0022 decision 4, data model 01 section 4.2):

    company1.derivation.frame_detectors.dead_zone
        registers itself (NAME, EVENT_FILES, create()) and owns
        dead_zone.statistical.jsonl. Each event the runtime's step returns
        for it is one line there, with the keys of the shared format (those of
        an Overcrowding event) and its event_id from company1.store.event_id.
    attributes.track_ids
        the tracks of the triggering frame that qualify as Human under FR-253,
        compared sorted; object_track_id is the smallest, as a lowercase
        string, and bounding_box encloses their boxes in that frame.
    anomaly
        feature_name (not pinned; data model 01 documents it), value (the
        share of observed prior dates with Human presence), threshold
        (max_presence_share), baseline_sample_count (observed prior dates),
        baseline_id (the dead_zone entry's of GET /cameras/1/baselines) and
        local_hour. value and threshold are fractions.

config_version is not pinned: the id is checked with the event's own. A
track that was Human only in an earlier hour is not tested. That no shared
list of detectors is edited, and the data model and changelog lines, are
verified by inspection. A test is marked for #1081 only: its code needs
#1076 to #1078, which #1081 is blocked by. A missing adapter raises
MissingDeadZoneReadiness. 47-CT2-162 is not xfail: #1077's adapter registers
and owns the file, so it passes before #1081.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_dead_zone import TRACKS, at, detection, record
from tests.python.level1.ct2.test_ct2_overcrowding import EVENT_KEYS
from tests.python.level2.ct2.test_ct2_dead_zone_readiness import (
    CAMERA,
    Frozen,
    Harness,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
PUBLISH = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead_zone/publish.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-publish.json").read_text()
)
DATA_MODEL = ROOT / "docs/design/01-data-model.md"
pytestmark = pytest.mark.issue(1081)


def lines(case):
    """The case's frame.v1 lines in frame_time order."""
    planned = {}  # moment -> (detections, ended)

    def stream(spec, day=0):
        moment = at(spec["from"]) + timedelta(days=day)
        until = at(spec["until"]) + timedelta(days=day)
        while moment < until:
            planned.setdefault(moment, ([], []))
            moment += timedelta(seconds=spec["every"])

    for part in PUBLISH["cases"][case]:
        for step in PUBLISH["parts"][part]:
            if "stream" in step:
                stream(step["stream"])
            elif "daily" in step:
                for day in range(step["daily"]["days"]):
                    stream(step["daily"], day)
            else:
                found = [detection(*pair) for pair in step.get("detections", [])]
                planned[at(step["at"])] = (found, step.get("ended", []))
    return [
        raw_line(record(CAMERA, moment, found, ended, number))
        for number, (moment, (found, ended)) in enumerate(sorted(planned.items()), 1)
    ]


class Publish(Harness):
    """The readiness Harness, fed one case and read from its event file."""

    def feed(self, case):
        found = lines(case)
        first = json.loads(found[0])["params"]["data"]["timestamp"]
        self.path = self.detectors.frames / str(CAMERA) / frame_name(at(first))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("".join(line + "\n" for line in found))
        self.restart()
        for _ in range(2):
            self.events += self.detectors.runtime.step()[self.module.NAME]

    def event(self):
        """The one event in dead_zone.statistical.jsonl, also returned by step."""
        path = self.detectors.out / "micro_event" / EXPECTED["event_file"]
        assert path.exists(), f"#1081 requires {path.name}"
        found = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(found) == 1, found
        assert found == self.events
        return found[0]

    def baseline_id(self):
        Frozen.current = datetime.fromisoformat(PUBLISH["now"])
        (entry,) = self.entries()
        return entry["baseline_id"]


@pytest.fixture
def harness(tmp_path, monkeypatch):
    subject = Publish(tmp_path, monkeypatch)
    yield subject
    subject.client.close()


def test_47_ct2_162_dead_zone_registers_and_owns_its_event_file(harness):
    harness.feed("share_7_0")

    assert harness.module.NAME in harness.detectors.runtime.adapters
    assert harness.module.EVENT_FILES == (EXPECTED["event_file"],)


def test_47_ct2_163_one_event_line_in_the_shared_format(harness):
    harness.feed("share_7_0")
    event = harness.event()
    wanted = EXPECTED["cases"]["share_7_0"]

    assert set(event) == EVENT_KEYS
    fields = {**EXPECTED["event"], "event_time": wanted["event_time"]}
    assert {key: event[key] for key in fields} == fields
    assert event["event_id"] == event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type="dead_zone",
        detector="statistical",
        zone_id=None,
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=event["anomaly"]["baseline_id"],
    )


def test_47_ct2_164_the_event_names_every_human_track_in_the_frame(harness):
    harness.feed("several_tracks")
    event = harness.event()
    wanted = EXPECTED["cases"]["several_tracks"]

    track_ids = event["attributes"]["track_ids"]
    assert len(track_ids) == len(set(track_ids)), track_ids
    assert sorted(track_ids) == sorted(TRACKS[name] for name in wanted["track_ids"])
    assert event["object_track_id"] == TRACKS[wanted["object_track_id"]]
    assert event["bounding_box"] == pytest.approx(wanted["bounding_box"])


@pytest.mark.parametrize("case", ["share_7_0", "share_20_1"])
def test_47_ct2_165_the_anomaly_gives_the_share_as_a_fraction(harness, case):
    harness.feed(case)
    event = harness.event()
    wanted = EXPECTED["cases"][case]
    anomaly = event["anomaly"]

    assert event["object_track_id"] == TRACKS[wanted["object_track_id"]]
    assert event["bounding_box"] == pytest.approx(wanted["bounding_box"])
    assert {key: anomaly.get(key) for key in wanted["anomaly"]} == pytest.approx(
        wanted["anomaly"]
    )
    assert anomaly.get("baseline_id") == harness.baseline_id()
    name = anomaly.get("feature_name")
    assert isinstance(name, str) and name, anomaly
    assert name in DATA_MODEL.read_text(), f"data model 01 does not name {name}"
