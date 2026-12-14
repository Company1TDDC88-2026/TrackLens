"""#1079 (FR-292, #982): Dead Zone excludes unavailable intervals from
coverage and rearming (test issue #1087). 47-CT2-147 to 47-CT2-155.

Integration tests through CT1's frame-detector runtime (#832), with the
Harness of the #1077 readiness tests: synthetic frame.v1 lines on camera 1,
two steps after each feed. Approved test contract (ADR 0021 decision 5 and
runtime contract 2):

    An interval adds coverage only if it has an occupancy sample and no
    stretch of more than 5 s without a valid frame touches it: inside it,
    from the last frame before it to its first frame, and from its last
    frame to the first frame after it. A frame the normaliser rejects counts
    as no frame. A camera's first frame has no stretch before it.
    Coverage is read from the dead_zone entry's n in
    GET /cameras/{camera_id}/baselines (#1077): one date-hour with a base of
    324 + k healthy intervals and a gap that loses k is observed (n = 1),
    one with a base of 323 + k is not (n = 0).
    Events are those the runtime's step returns for the adapter, each with
    event_time, the triggering frame's frame_time, written as frame_time is.
    Their other fields are FR-294's (CT2-FR294-01) and not checked.

47-CT2-153 and 47-CT2-154 hold trivially until rearming (FR-293, #1080)
exists; from then on they show that a gap neither ends a visit nor rearms
it. 47-CT2-152 checks the date-hour's Human-presence flag only, not a track's
FR-253 status across a gap. A test is marked for #1079 only: its code needs
#1076 to #1078, which #1079 is blocked by. A missing adapter raises
MissingDeadZoneReadiness.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_dead_zone import at, detection, record
from tests.python.level2.ct2.test_ct2_dead_zone_readiness import (
    CAMERA,
    Frozen,
    Harness,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

ROOT = Path(__file__).resolve().parents[4]
GAPS = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead_zone/gaps.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-gaps.json").read_text()
)
pytestmark = pytest.mark.issue(1079)


def lines(case):
    """The case's frame.v1 lines in frame_time order: its parts' streams and
    frames, without the frames its gaps remove."""
    planned = {}  # moment -> (detections, ended)
    gaps = []

    def stream(spec, day=0):
        moment = at(spec["from"]) + timedelta(days=day)
        until = at(spec["until"]) + timedelta(days=day)
        while moment < until:
            planned.setdefault(moment, ([], []))
            moment += timedelta(seconds=spec["every"])

    for part in GAPS["cases"][case]:
        for step in GAPS["parts"][part]:
            if "stream" in step:
                stream(step["stream"])
            elif "daily" in step:
                for day in range(step["daily"]["days"]):
                    stream(step["daily"], day)
            elif "gap" in step:
                gaps.append((at(step["gap"]["after"]), at(step["gap"]["until"])))
            else:
                found = [detection(*pair) for pair in step.get("detections", [])]
                if step.get("rejected"):
                    found = [item | {"box": GAPS["rejected_box"]} for item in found]
                planned[at(step["at"])] = (found, step.get("ended", []))
    kept = sorted(
        (moment, value)
        for moment, value in planned.items()
        if not any(after < moment < until for after, until in gaps)
    )
    return [
        raw_line(record(CAMERA, moment, found, ended, number))
        for number, (moment, (found, ended)) in enumerate(kept, 1)
    ]


class Gaps(Harness):
    """The readiness Harness, fed one combined case at a time."""

    def feed(self, case):
        found = lines(case)
        first = json.loads(found[0])["params"]["data"]["timestamp"]
        self.path = self.detectors.frames / str(CAMERA) / frame_name(at(first))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("".join(line + "\n" for line in found))
        self.restart()
        for _ in range(2):
            self.events += self.detectors.runtime.step()[self.module.NAME]

    def n(self):
        Frozen.current = datetime.fromisoformat(GAPS["now"])
        found = self.entries()
        assert len(found) == 1, found
        return found[0]["n"]


@pytest.fixture
def harness(tmp_path, monkeypatch):
    subject = Gaps(tmp_path, monkeypatch)
    yield subject
    subject.client.close()


def check_n(harness, case):
    harness.feed(case)
    assert harness.n() == EXPECTED["n"][case], case


def check_events(harness, case):
    harness.feed(case)
    found = [at(event["event_time"]) for event in harness.events]
    assert found == [at(moment) for moment in EXPECTED["events"][case]]


@pytest.mark.parametrize("case", ["no_sample_327", "no_sample_326"])
def test_47_ct2_147_an_interval_without_a_sample_adds_no_coverage(harness, case):
    check_n(harness, case)


@pytest.mark.parametrize("case", ["boundary_326", "boundary_325"])
def test_47_ct2_148_a_gap_across_a_boundary_makes_both_intervals_unavailable(
    harness, case
):
    check_n(harness, case)


@pytest.mark.parametrize("case", ["example_326", "example_325"])
def test_47_ct2_149_the_example_gap_makes_two_intervals_unavailable(harness, case):
    check_n(harness, case)


@pytest.mark.parametrize("case", ["rejected_326", "rejected_325"])
def test_47_ct2_150_a_rejected_frame_counts_as_no_frame(harness, case):
    check_n(harness, case)


@pytest.mark.parametrize("case", ["gap_5_0_324", "gap_5_1_324", "gap_5_1_325"])
def test_47_ct2_151_a_gap_of_exactly_5_s_keeps_the_interval(harness, case):
    check_n(harness, case)


def test_47_ct2_152_a_gap_keeps_the_human_presence_flag(harness):
    check_n(harness, "flag_then_gap")


def test_47_ct2_153_a_gap_does_not_end_an_active_visit(harness):
    check_events(harness, "visit_over_gap")


def test_47_ct2_154_an_unavailable_interval_does_not_rearm(harness):
    check_events(harness, "no_rearm")


def test_47_ct2_155_after_a_gap_the_first_sighting_alerts_at_once(harness):
    check_events(harness, "sighting_after_gap")
