"""Shared fictional producer examples for #881/#888/#889.

The internal producer seam follows man_down_event(detection):
statistics.gathering.gathering_event(detection) -> canonical event mapping.
The detection combines the confirmed group with its saved scoring evidence.
Publication/recovery use the existing publishers, never a test implementation.
"""

import copy
import json
from pathlib import Path

from company1.statistics import gathering

DATA = Path(__file__).resolve().parents[1] / "data"
CASE = json.loads((DATA / "samples_data/ct4/gathering_events.json").read_text())
EXPECTED = json.loads((DATA / "expected_results/ct4/gathering_events.json").read_text())


class MissingGatheringProducer(AssertionError):
    """#881's canonical event producer is not delivered yet."""


def produce(path="frame", **changes):
    detection = copy.deepcopy(CASE["detections"][path]) | copy.deepcopy(changes)
    if "baseline_id" in changes:
        detection["anomaly"]["baseline_id"] = changes["baseline_id"]
    before = copy.deepcopy(detection)
    factory = getattr(gathering, "gathering_event", None)
    if not callable(factory):
        raise MissingGatheringProducer("#881 requires gathering_event(detection)")
    result = factory(detection)
    assert detection == before, "producer mutated confirmed/scored evidence"
    return result
