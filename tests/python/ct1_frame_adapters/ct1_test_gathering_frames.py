"""Synthetic frame Gathering adapter for #833's tests (ADR 0021, runtime
contract point 4): it owns gathering_frames.statistical.jsonl, and its events
keep event_type gathering. One event for every frame with a Human, about the
group of Humans in it, named as ADR 0022, decision 4 says."""

from company1.derivation.frame_detectors._ct1_events import Emitter, build, humans

NAME = "ct1_test_gathering_frames"
EVENT_FILES = ("gathering_frames.statistical.jsonl",)
EVENT_FILE_BY_TYPE = {"gathering": "gathering_frames.statistical.jsonl"}


class GatheringFrames(Emitter):
    def events(self, frame, configuration):
        people = sorted(humans(frame), key=lambda d: d["object_track_id"].lower())
        if not people:
            return []
        boxes = [d["box"] for d in people]
        around = {
            "left": min(b["left"] for b in boxes),
            "top": min(b["top"] for b in boxes),
            "right": max(b["right"] for b in boxes),
            "bottom": max(b["bottom"] for b in boxes),
        }
        return [
            build(
                frame,
                people[0],
                "gathering",
                "statistical",
                configuration,
                box=around,
                anomaly={"group_size": len(people), "threshold": 1},
                attributes={"track_ids": [d["object_track_id"] for d in people]},
            )
        ]


def create():
    return GatheringFrames(NAME)
