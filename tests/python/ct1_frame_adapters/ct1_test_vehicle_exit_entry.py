"""Synthetic CT3-style adapter for #833's tests: one adapter owning both the
vehicle exit and the vehicle entry file (FR-270, FR-272, FR-277).

A Human track that first appears near a Car (box centres at most NEAR apart)
gives vehicle_exit at that frame. When a Human track ends and its last
observation was near a Car, it gives vehicle_entry at that observation.
Events name the person, with attributes.vehicle_track_id and
attributes.distance (ADR 0022, decision 3). The adapter rearms itself: each
track gives each type once per instance. A reset forgets the tracks seen, and
the exported state does not hold what was given, so after a restart the same
frames give the same events, with the same ids, again."""

import math

from company1.derivation.frame_detectors._ct1_events import (
    Emitter,
    build,
    event_time,
    humans,
)
from company1.derivation.geometry import centre

NAME = "ct1_test_vehicle_exit_entry"
EVENT_FILES = ("vehicle_exit.rule.jsonl", "vehicle_entry.rule.jsonl")
NEAR = 0.3


def nearest_vehicle(detection, frame):
    """(vehicle track id, distance) of the nearest Car, or (None, None)."""
    x, y = centre(detection["box"])
    found = None, None
    for vehicle in frame["detections"]:
        if vehicle["class_type"] != "Car":
            continue
        vx, vy = centre(vehicle["box"])
        distance = round(math.hypot(x - vx, y - vy), 6)
        if found[1] is None or distance < found[1]:
            found = vehicle["object_track_id"], distance
    return found


class VehicleExitEntry(Emitter):
    def __init__(self, label):
        super().__init__(label)
        self.tracks = {}
        self.given = set()

    def reset(self, camera_id, cause):
        super().reset(camera_id, cause)
        self.tracks.pop(camera_id, None)

    def event(self, seen, event_type, configuration):
        key = seen["frame"]["camera_id"], seen["detection"]["object_track_id"]
        if (*key, event_type) in self.given:
            return []
        self.given.add((*key, event_type))
        return [
            build(
                seen["frame"],
                seen["detection"],
                event_type,
                "rule",
                configuration,
                time=seen["time"],
                attributes={
                    "vehicle_track_id": seen["vehicle"],
                    "distance": seen["distance"],
                },
            )
        ]

    def events(self, frame, configuration):
        tracks = self.tracks.setdefault(frame["camera_id"], {})
        found = []
        for detection in humans(frame):
            vehicle, distance = nearest_vehicle(detection, frame)
            seen = {
                "frame": frame,
                "detection": detection,
                "time": event_time(frame),
                "vehicle": vehicle,
                "distance": distance,
            }
            near = distance is not None and distance <= NEAR
            if detection["object_track_id"] not in tracks and near:
                found += self.event(seen, "vehicle_exit", configuration)
            tracks[detection["object_track_id"]] = seen
        for track_id in frame["ended_track_ids"]:
            seen = tracks.pop(track_id, None)
            if seen and seen["distance"] is not None and seen["distance"] <= NEAR:
                found += self.event(seen, "vehicle_entry", configuration)
        return found


def create():
    return VehicleExitEntry(NAME)
