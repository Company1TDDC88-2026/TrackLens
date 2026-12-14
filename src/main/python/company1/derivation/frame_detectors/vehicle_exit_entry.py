"""Vehicle exit and entry (US-035, FR-274, FR-280), CT3's frame adapter.

One adapter owns both event files. Its thresholds are the defaults file
config/defaults/vehicle_exit_entry.json, the same for every camera. It runs
only on a camera whose saved vehicle_exit_entry.json has enabled true, set
in Admin (FR-363, #1110); without one the camera is off. A missing or
invalid defaults file stops the rule and logs why. #862 adds track classification and person endings; #863 adds
proximity and stopped-vehicle memory; #864 adds the exit and entry events
(FR-261, FR-262, FR-271). #866 adds edge and persistent per-camera history
guards (FR-269, FR-270, FR-281). #867 adds a second entry path for cars
first detected after the person track ends (FR-288).
"""

import copy
import hashlib
import json
import logging
import math
from collections import deque
from datetime import datetime, timedelta

from company1.derivation.geometry import centre
from company1.rules.config import (
    RuleErrors,
    checked_vehicle_thresholds,
    load_defaults,
)
from company1.store.event_id import event_id

log = logging.getLogger(__name__)

NAME = "vehicle_exit_entry"
EVENT_FILES = ("vehicle_exit.rule.jsonl", "vehicle_entry.rule.jsonl")


def _movement(first, current, aspect):
    """Distance between positions in units of image width."""
    x, y = current
    px, py = first
    return math.hypot(x - px, (y - py) * aspect)


class VehicleExitEntry:
    def __init__(self):
        self.cameras = {}
        self.emitted = {}

    def configuration(self, camera_id, store):
        """Return the checked defaults with their version, or None to disable.
        None also while the camera has no saved enabled true (FR-363); the
        version stays the defaults file's, so the switch keeps event ids."""
        saved = store.get(camera_id, NAME)
        if saved is None or not saved["enabled"]:
            return None
        try:
            defaults = load_defaults(NAME)
            values = {
                name: entry["default"]
                for name, entry in defaults.items()
                if name != "enabled"
            }
            configuration = checked_vehicle_thresholds(values, defaults)
            content = json.dumps(defaults, sort_keys=True).encode()
            configuration["version"] = hashlib.sha256(content).hexdigest()[:16]
            return configuration
        except FileNotFoundError as error:
            log.error(
                "%s: defaults file %s is missing, the rule does not run",
                NAME,
                error.filename,
            )
        except RuleErrors as error:
            for wrong in error.errors:
                log.error(
                    "%s: invalid default %s = %r, the rule does not run: %s",
                    NAME,
                    wrong["field"],
                    values.get(wrong["field"]),
                    wrong["message"],
                )
        except ValueError as error:
            log.error(
                "%s: defaults file %s.json is not valid JSON, the rule does not run: %s",
                NAME,
                NAME,
                error,
            )
        return None

    def next_to(self, person_box, vehicle_box, configuration):
        """Include the boundary of the vehicle's expanded rectangle (FR-266)."""
        x, y = centre(person_box)
        margin = configuration["next_to_margin"]
        dx = (vehicle_box["right"] - vehicle_box["left"]) * margin
        dy = (vehicle_box["bottom"] - vehicle_box["top"]) * margin
        return (
            vehicle_box["left"] - dx <= x <= vehicle_box["right"] + dx
            and vehicle_box["top"] - dy <= y <= vehicle_box["bottom"] + dy
        )

    def _observe_vehicle(self, track, now, image, configuration):
        """Judge motion only on observations; absence never changes stopped."""
        history = track.setdefault("history", deque())
        position = centre(track["box"])
        history.append((now, position))
        start = now - timedelta(seconds=configuration["stopped_window"])
        # Keep one observation at or before the start to establish coverage.
        while len(history) > 1 and history[1][0] <= start:
            history.popleft()
        aspect = image["height"] / image["width"]
        track["stopped"] = history[0][0] <= start and all(
            _movement(previous, position, aspect)
            < configuration["stopped_movement_limit"]
            for time, previous in history
            if time >= start
        )

    def _nearest(self, person_box, vehicles, configuration):
        """(distance, vehicle id) of the nearest stopped vehicle the person is
        next to, or None (FR-271). Distance is between box centres, in image
        units."""
        point = centre(person_box)
        return min(
            (
                (math.dist(point, centre(vehicle["box"])), track_id)
                for track_id, vehicle in vehicles.items()
                if vehicle["stopped"]
                and self.next_to(person_box, vehicle["box"], configuration)
            ),
            default=None,
        )

    def near_edge(self, person_box, configuration):
        """Check the person's anchor centre for either entry path (FR-269)."""
        x, y = centre(person_box)
        margin = configuration["edge_margin"]
        return min(x, y, 1 - x, 1 - y) <= margin

    def _event(self, event_type, frame, track_id, box, vehicles, configuration):
        """The event at this person observation, or None if no vehicle qualifies."""
        if self.near_edge(box, configuration):
            return None
        nearest = self._nearest(box, vehicles, configuration)
        if nearest is None:
            return None
        # The vehicle's latest remembered box, from up to memory ago (#1188).
        vehicle_box = vehicles[nearest[1]]["box"]
        return self._build_event(
            event_type, frame, track_id, box, nearest, vehicle_box, configuration
        )

    def _build_event(
        self, event_type, frame, track_id, box, nearest, vehicle_box, configuration
    ):
        distance, vehicle_id = nearest
        identity = {
            "camera_id": frame["camera_id"],
            "event_type": event_type,
            "event_time": frame["frame_time"],
            "object_track_id": track_id,
            "related_track_id": None,
            "detector": "rule",
            "zone_id": None,
            "schema_version": frame["schema_version"],
            "config_version": configuration["version"],
        }
        return {
            **identity,
            "event_id": event_id(**identity),
            "class_type": "Human",
            "anomaly": None,
            "bounding_box": box.copy(),
            "attributes": {
                "vehicle_track_id": vehicle_id,
                "distance": distance,
                "vehicle_bounding_box": vehicle_box.copy(),
            },
        }

    def _end_person(
        self, track_id, track, end_time, ended, events, configuration, frame
    ):
        if track["entry"]:
            events.append(track["entry"])
        elif not self.near_edge(track["box"], configuration):
            # Older checkpoints have only the parsed observation time.
            anchor = track.get("anchor") or {
                "frame_time": track["last_seen"].isoformat(),
                "schema_version": frame["schema_version"],
            }
            ended[track_id] = {
                "end_time": end_time.isoformat(),
                "box": track["box"],
                **anchor,
            }

    def _second_entries(self, frame, configuration, ended, observed, vehicles):
        """Latch matches at vehicle start and require a slow start and travel."""
        aspect = frame["image"]["height"] / frame["image"]["width"]
        nearest = {}
        for vehicle_id, started in observed.items():
            vehicle = vehicles[vehicle_id]
            first_box = vehicle["first_box"]
            first = centre(first_box)
            if started:
                vehicle["entry_candidates"] = [
                    self._build_event(
                        "vehicle_entry",
                        {"camera_id": frame["camera_id"], **person},
                        person_id,
                        person["box"],
                        (math.dist(centre(person["box"]), first), vehicle_id),
                        first_box,
                        configuration,
                    )
                    for person_id, person in ended.items()
                    if self.next_to(person["box"], first_box, configuration)
                ]
            if not vehicle.get("entry_candidates"):
                continue
            movement = _movement(first, centre(vehicle["box"]), aspect)
            if vehicle["last_seen"] <= vehicle["first_seen"] + timedelta(seconds=1):
                if movement > configuration["second_entry_max_start_speed"]:
                    vehicle.pop("entry_candidates")
                continue
            if (
                movement <= configuration["stopped_movement_limit"]
                or movement < configuration["second_entry_min_travel"]
            ):
                continue
            for event in vehicle.pop("entry_candidates"):
                person_id = event["object_track_id"]
                match = event["attributes"]
                key = (match["distance"], match["vehicle_track_id"])
                if person_id not in nearest or key < nearest[person_id][0]:
                    nearest[person_id] = (key, event)
        return [event for _, event in nearest.values()]

    def process(self, frame, configuration):
        """Update tracks, observed motion and vehicle memory for this camera,
        and return the exits and entries this frame completes.

        Person absence is measured in frame time, including frames with no
        detections. An exit is judged at the person's first observation and
        emitted once the observed track reaches minimum_exit_length (FR-261).
        An entry is judged at the person's last observation and emitted when
        the track ends (FR-262). Both keep the vehicle, stopped state and
        distance of that observation (FR-271).
        """
        if configuration is None:
            return []
        camera = self.cameras.setdefault(
            frame["camera_id"], {"vehicles": {}, "persons": {}}
        )
        now = datetime.fromisoformat(frame["frame_time"])
        vehicles = camera["vehicles"]
        for track_id, track in list(vehicles.items()):
            if (now - track["last_seen"]).total_seconds() >= configuration["memory"]:
                del vehicles[track_id]
        persons = camera["persons"]
        ended = camera.setdefault("ended_persons", {})
        gap = timedelta(seconds=configuration["max_gap_seconds"])
        events = []
        for track_id, track in list(persons.items()):
            timeout = track["last_seen"] + gap
            if now > timeout:
                del persons[track_id]
                self._end_person(
                    track_id, track, timeout, ended, events, configuration, frame
                )

        # Person ids in detection order, True if the track starts here.
        observed = {}
        observed_vehicles = {}
        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            score = detection["class_score"]
            qualified = (
                score is not None and score >= configuration["minimum_class_score"]
            )
            for role, classes in (
                ("vehicles", configuration["vehicle_classes"]),
                ("persons", ("Human",)),
            ):
                tracks = camera[role]
                started = track_id not in tracks
                if started:
                    if not qualified or detection["class_type"] not in classes:
                        continue
                    tracks[track_id] = {
                        "first_seen": now,
                        "first_box": detection["box"].copy(),
                    }
                tracks[track_id].update(last_seen=now, box=detection["box"].copy())
                if role == "vehicles":
                    observed_vehicles.setdefault(track_id, started)
                    self._observe_vehicle(
                        tracks[track_id], now, frame["image"], configuration
                    )
                else:
                    observed.setdefault(track_id, tracks[track_id]["first_seen"] == now)

        # After every vehicle in the frame is updated, so order does not matter.
        for track_id, started in observed.items():
            track = persons[track_id]
            track["anchor"] = {
                "frame_time": frame["frame_time"],
                "schema_version": frame["schema_version"],
            }
            if started:
                track["exit"] = self._event(
                    "vehicle_exit",
                    frame,
                    track_id,
                    track["box"],
                    vehicles,
                    configuration,
                )
            track["entry"] = self._event(
                "vehicle_entry", frame, track_id, track["box"], vehicles, configuration
            )
            length = (track["last_seen"] - track["first_seen"]).total_seconds()
            if track["exit"] and length >= configuration["minimum_exit_length"]:
                events.append(track["exit"])
                track["exit"] = None

        for track_id in frame["ended_track_ids"]:
            track = persons.pop(track_id, None)
            if track:
                self._end_person(
                    track_id, track, now, ended, events, configuration, frame
                )
        # All entry paths share this history; an exit never suppresses an entry.
        history = self.emitted.setdefault(
            frame["camera_id"], {"vehicle_exit": set(), "vehicle_entry": set()}
        )
        cutoff = now - timedelta(seconds=configuration["second_entry_wait"])
        for track_id, track in list(ended.items()):
            if (
                track_id in history["vehicle_entry"]
                or datetime.fromisoformat(track["end_time"]) < cutoff
            ):
                del ended[track_id]
        events.extend(
            self._second_entries(
                frame, configuration, ended, observed_vehicles, vehicles
            )
        )
        fresh = []
        for event in events:
            seen = history[event["event_type"]]
            track_id = event["object_track_id"]
            if track_id not in seen:
                seen.add(track_id)
                fresh.append(event)
        return fresh

    def reset(self, camera_id, cause):
        """Clear active tracking for this camera, keeping emitted-event history."""
        self.cameras.pop(camera_id, None)

    def export_state(self):
        """Return detached JSON state, including active tracks and both histories.

        Camera and track ids are values in lists, so JSON cannot turn numeric
        dictionary keys into strings. Observation times and deques are explicit.
        """
        cameras = []
        for camera_id, camera in self.cameras.items():
            saved = {"camera_id": camera_id}
            if camera.get("ended_persons"):
                saved["ended_persons"] = [
                    {"track_id": track_id, **copy.deepcopy(track)}
                    for track_id, track in camera["ended_persons"].items()
                ]
            for role in ("vehicles", "persons"):
                saved[role] = []
                for track_id, track in camera[role].items():
                    item = copy.deepcopy(track)
                    for field in ("first_seen", "last_seen"):
                        item[field] = item[field].isoformat()
                    if role == "vehicles":
                        item["history"] = [
                            [time.isoformat(), list(position)]
                            for time, position in item["history"]
                        ]
                    saved[role].append({"track_id": track_id, **item})
            cameras.append(saved)
        return {
            "cameras": cameras,
            "emitted": [
                {
                    "camera_id": camera_id,
                    "vehicle_exit": sorted(history["vehicle_exit"]),
                    "vehicle_entry": sorted(history["vehicle_entry"]),
                }
                for camera_id, history in self.emitted.items()
            ],
        }

    def restore_state(self, state):
        """Replace active tracking and histories with the committed checkpoint."""
        cameras = {}
        for saved in state["cameras"]:
            camera = {
                "ended_persons": {
                    track["track_id"]: {
                        key: copy.deepcopy(value)
                        for key, value in track.items()
                        if key != "track_id"
                    }
                    for track in saved.get("ended_persons", ())
                }
            }
            for role in ("vehicles", "persons"):
                camera[role] = {}
                for track in saved[role]:
                    item = copy.deepcopy(track)
                    track_id = item.pop("track_id")
                    for field in ("first_seen", "last_seen"):
                        item[field] = datetime.fromisoformat(item[field])
                    if role == "vehicles":
                        item["history"] = deque(
                            (datetime.fromisoformat(time), tuple(position))
                            for time, position in item["history"]
                        )
                    camera[role][track_id] = item
            cameras[saved["camera_id"]] = camera
        emitted = {
            saved["camera_id"]: {
                "vehicle_exit": set(saved["vehicle_exit"]),
                "vehicle_entry": set(saved["vehicle_entry"]),
            }
            for saved in state["emitted"]
        }
        self.cameras = cameras
        self.emitted = emitted


def create():
    return VehicleExitEntry()
