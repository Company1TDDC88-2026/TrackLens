"""The Overcrowding detector (FR-252, FR-260, US-034, ADR 0021).

OvercrowdingDetector.process takes the frame records of data model 02,
section 12.2, in capture order, and returns the observations they complete.
Intervals are fixed on frame_time: [k * interval_seconds, (k + 1) *
interval_seconds) counted from the Unix epoch in UTC, so a frame exactly at an
interval's end belongs to the next one. The first frame of a camera's interval
is its only observation for it, an empty frame included. Later frames of that
interval are not observations. An interval closes when the first frame of a
later interval arrives, never by the computer's clock, so a catch-up gives the
same observations as live. Cameras are handled independently.

An interval without a valid frame is missing (FR-254): it has no observation,
so nothing is learned or evaluated for it. A gap of more than 5 s does not make
an interval with a valid frame missing.

An observation holds the camera_id, the interval and the record_id and
frame_time of its frame, and its people (FR-253): count, track_ids (sorted)
and boxes ({track_id: box}). A track is counted once if it is Human in the
frame or was Human in an earlier frame of the same track on the camera. That
memory is per camera, is updated from every frame, drops the ended_track_ids
after the frame is counted, and is cleared by reset.

An observation is ready when the baseline of its camera and hour holds at
least min_samples samples before its own count is added (FR-256). A
not-ready observation has threshold None and is not high, so no event comes
from it; its count is still learned. It is not evaluated against a
threshold, so it sets the high intervals in a row to 0 and does not end an
active event (FR-259). A ready observation is high if and only if its count
is strictly greater than its threshold (FR-257): the nearest-rank percentile
of the hour's samples before its own count is added. With the n samples
sorted ascending, the threshold is the sample at rank
ceil(percentile * n / 100), counting from 1, computed from the counts per
value with integers. A count equal to the threshold is not high.

Per camera the detector counts the high intervals in a row and keeps the
first high observation of the run (FR-258). A missing interval, an
observation that is not high or one that is not ready sets the count to 0.
The observation that makes it 2 decides one event: its event holds the
camera_id, the frame_time of the first high observation as event_time, and
that observation's count, threshold, track_ids, boxes and baseline_id. Every
other observation has event None, so three or more high intervals in a row
give one event. reset and a new baseline clear the count.

An event decided makes an Overcrowding event active for the camera (FR-259):
while it is active no observation decides an event, however many high
intervals follow. A ready observation that is not high ends it; a missing
interval and a not-ready observation do not. After it ends, two new high
intervals in a row decide the next event. reset and a new baseline clear
it, since a reset clears detection state only (ADR 0021, decision 7).

Each returned observation also holds its hour: the local hour of frame_time
in the timezone setting, so the repeated hour of a daylight-saving change is
one hour. Its count, zero included, is learned once as one sample of the
baseline of its camera and hour (FR-255). A baseline holds only the number of
samples per count value for each hour (SC-011, FR-140), its baseline_id, the
learned position (the last interval learned) and the frame_time of its last
sample. The baseline_id is the first 32 hex characters of the SHA-256 of the
camera_id, interval_seconds, timezone and the interval of the observation
that starts the baseline, as JSON, so the same frames give the same
baseline_id, and so the same event ids, with or without a restart (#847).
baseline and baseline_copy of a camera without a baseline show an empty one
that would start at the camera's open interval, and store nothing. An
observation at or before the learned position, as after a reset,
is returned but not learned again (ADR 0021, decision 7). reset keeps the
baseline. A new interval_seconds or timezone starts every baseline from empty
with a new baseline_id, because the counts per hour cannot be moved; a new
interval_seconds also drops the open intervals, numbered with the old length.
A new percentile or min_samples keeps the baselines. baseline_copy gives
each hour's samples and readiness for readers. The adapter writes its own
copy, with the samples per count, under <BASELINE_DIR>/<camera_id>/overcrowding/
from committed state (#848, #1229); the detector never reads it.

export_state gives everything above as JSON values, detached from the
detector: the settings and, per camera, the open interval with the tracks
counted in its frame, the tracks seen as Human, the high intervals in a row
with the first high observation and whether an event is active, and the
baseline with its learned position (FR-286, #847). Ids and counts are values
in lists, never keys, so JSON keeps their types. restore_state on a detector
made with those settings restores it, and export_state then gives the same
state again. The frame runtime commits it with its cursor (ADR 0021,
decision 7).

overcrowding_event builds the event of FR-260 (#846) from the decision of the
first high observation (FR-258): the micro_event of data model 01, section
4.2, for overcrowding.statistical.jsonl. It names the smallest counted track,
compared as lowercase strings, lists every counted track in
attributes.track_ids and has the box around all of them (ADR 0022). Its
anomaly holds the count, the threshold and the baseline it was compared
with, and its event_id comes from the shared helper (data model 01, section
9.3). It does no I/O: the frame runtime publishes the event (#833).
"""

import copy
import hashlib
import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from company1.store.event_id import event_id

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class OvercrowdingDetector:
    def __init__(self, settings):
        self.settings = dict(settings)
        self.interval = timedelta(seconds=settings["interval_seconds"])
        self.zone = ZoneInfo(settings["timezone"])
        self.open = {}  # camera_id -> (interval, frame record, boxes counted)
        self.people = {}  # camera_id -> track ids that were Human
        self.baselines = {}  # camera_id -> hours, baseline_id, learned position
        self.highs = {}  # camera_id -> high intervals in a row, last, first high

    def process(self, record):
        """The observations this frame record completes: the camera's open
        interval, once a frame of a later interval arrives. It is evaluated
        and then learned before it is returned."""
        camera_id = record["camera_id"]
        interval = (
            datetime.fromisoformat(record["frame_time"]) - EPOCH
        ) // self.interval
        current = self.open.get(camera_id)
        counted = self.count(record)
        if current is not None and interval <= current[0]:
            return []
        self.open[camera_id] = (interval, record, counted)
        if current is None:
            return []
        found = observation(*current, self.zone)
        self.evaluate(found)
        self.decide(found)
        self.learn(found)
        return [found]

    def decide(self, found):
        """Count the camera's high intervals in a row and set the event the
        observation decides: the first high one's, at the second in a row,
        unless an event is active. A ready observation that is not high ends
        the active event."""
        camera_id = found["camera_id"]
        highs = self.highs.get(camera_id)
        active = highs is not None and highs["active"]
        if found["ready"] and not found["high"]:
            active = False
        if (
            not found["high"]
            or highs is None
            or highs["interval"] is None
            or found["interval"] != highs["interval"] + 1
        ):
            highs = {"in_a_row": 0, "interval": None, "first": None}
        highs["active"] = active
        found["event"] = None
        if found["high"]:
            highs["in_a_row"] += 1
            highs["interval"] = found["interval"]
            if highs["in_a_row"] == 1:
                highs["first"] = {
                    "camera_id": camera_id,
                    "event_time": found["frame_time"],
                    "count": found["count"],
                    "threshold": found["threshold"],
                    "track_ids": list(found["track_ids"]),
                    "boxes": dict(found["boxes"]),
                    "baseline_id": self._baseline(camera_id)["baseline_id"],
                }
            elif highs["in_a_row"] == 2 and not active:
                found["event"] = dict(highs["first"])
                highs["active"] = True
        self.highs[camera_id] = highs

    def evaluate(self, found):
        """Mark the observation ready if its camera and hour had min_samples
        samples before it, and high if it then exceeds their threshold."""
        baseline = self._baseline(found["camera_id"], found["interval"])
        found["ready"] = (
            _samples(baseline, found["hour"]) >= self.settings["min_samples"]
        )
        if found["ready"]:
            found["threshold"] = threshold(
                baseline["hours"][found["hour"]], self.settings["percentile"]
            )
            found["high"] = found["count"] > found["threshold"]
        else:
            found["threshold"] = None
            found["high"] = False

    def learn(self, found):
        """Add the observation's count as one sample of its camera and hour,
        unless its interval is at or before the learned position."""
        baseline = self._baseline(found["camera_id"])
        if baseline["learned"] is not None and found["interval"] <= baseline["learned"]:
            return
        samples = baseline["hours"].setdefault(found["hour"], {})
        samples[found["count"]] = samples.get(found["count"], 0) + 1
        baseline["learned"] = found["interval"]
        baseline["updated_at"] = found["frame_time"]

    def _baseline(self, camera_id, start=None):
        """The camera's baseline, started at interval start if it has none."""
        if camera_id not in self.baselines:
            self.baselines[camera_id] = self._empty(camera_id, start)
        return self.baselines[camera_id]

    def _empty(self, camera_id, start):
        content = json.dumps(
            [
                camera_id,
                self.settings["interval_seconds"],
                self.settings["timezone"],
                start,
            ]
        )
        return {
            "baseline_id": hashlib.sha256(content.encode()).hexdigest()[:32],
            "hours": {},
            "learned": None,
            "updated_at": None,
        }

    def _shown(self, camera_id):
        """The camera's baseline for readers, without storing a new one."""
        if camera_id in self.baselines:
            return self.baselines[camera_id]
        current = self.open.get(camera_id)
        return self._empty(camera_id, None if current is None else current[0])

    def baseline(self, camera_id):
        """The camera's baseline: its baseline_id and, per local hour, the
        number of samples per count value."""
        baseline = self._shown(camera_id)
        return {
            "baseline_id": baseline["baseline_id"],
            "hours": {hour: dict(c) for hour, c in baseline["hours"].items()},
        }

    def baseline_copy(self, camera_id):
        """The copy for readers: the number of samples in each hour 0 to 23
        and whether the hour has min_samples of them (FR-256)."""
        baseline = self._shown(camera_id)
        counts = [_samples(baseline, hour) for hour in range(24)]
        return {
            "baseline_id": baseline["baseline_id"],
            "camera_id": camera_id,
            "timezone": self.settings["timezone"],
            "updated_at": baseline["updated_at"],
            "sample_counts": counts,
            "ready": [n >= self.settings["min_samples"] for n in counts],
        }

    def configure(self, settings):
        """New settings. A new interval_seconds or timezone starts the
        baselines from empty; a new percentile or min_samples keeps them."""
        if settings["interval_seconds"] != self.settings["interval_seconds"]:
            self.open = {}
        if any(
            settings[k] != self.settings[k] for k in ("interval_seconds", "timezone")
        ):
            self.baselines = {}
            self.highs = {}
        self.settings = dict(settings)
        self.interval = timedelta(seconds=settings["interval_seconds"])
        self.zone = ZoneInfo(settings["timezone"])

    def count(self, record):
        """The boxes ({track_id: box}) of the tracks counted in this frame.
        The memory is updated first with the frame's Human tracks and the
        frame's ended tracks are dropped after counting."""
        people = self.people.setdefault(record["camera_id"], set())
        people.update(
            found["object_track_id"]
            for found in record["detections"]
            if found["class_type"] == "Human"
        )
        counted = {}
        for found in record["detections"]:
            track_id = found["object_track_id"]
            if track_id in people:
                counted.setdefault(track_id, found["box"])
        people.difference_update(record["ended_track_ids"])
        return counted

    def reset(self, camera_id):
        """A camera reset: clears the open interval, the Human memory, the
        high intervals in a row and the active event, and keeps the baseline
        and its learned position."""
        self.open.pop(camera_id, None)
        self.people.pop(camera_id, None)
        self.highs.pop(camera_id, None)

    def export_state(self):
        """The settings and every camera's state as JSON values (FR-286)."""
        cameras = []
        known = set(self.open) | set(self.people) | set(self.highs)
        for camera_id in sorted(known | set(self.baselines), key=str):
            camera = {"camera_id": camera_id}
            if camera_id in self.open:
                interval, record, counted = self.open[camera_id]
                camera["open"] = {
                    "interval": interval,
                    "record_id": record["record_id"],
                    "frame_time": record["frame_time"],
                    "counted": _pairs(counted),
                }
            if camera_id in self.people:
                camera["people"] = sorted(self.people[camera_id], key=str)
            if camera_id in self.highs:
                highs = self.highs[camera_id]
                first = highs["first"]
                if first is not None:
                    first = {**copy.deepcopy(first), "boxes": _pairs(first["boxes"])}
                camera["highs"] = {**highs, "first": first}
            if camera_id in self.baselines:
                baseline = self.baselines[camera_id]
                camera["baseline"] = {
                    **baseline,
                    "hours": [
                        [hour, sorted([count, n] for count, n in samples.items())]
                        for hour, samples in sorted(baseline["hours"].items())
                    ],
                }
            cameras.append(camera)
        return {"settings": dict(self.settings), "cameras": cameras}

    def restore_state(self, state):
        """Replace every camera's state with an exported one."""
        self.open, self.people, self.highs, self.baselines = {}, {}, {}, {}
        for camera in copy.deepcopy(state["cameras"]):
            camera_id = camera["camera_id"]
            if "open" in camera:
                found = camera["open"]
                record = {
                    "camera_id": camera_id,
                    "record_id": found["record_id"],
                    "frame_time": found["frame_time"],
                }
                counted = dict(found["counted"])
                self.open[camera_id] = (found["interval"], record, counted)
            if "people" in camera:
                self.people[camera_id] = set(camera["people"])
            if "highs" in camera:
                highs = camera["highs"]
                if highs["first"] is not None:
                    highs["first"]["boxes"] = dict(highs["first"]["boxes"])
                self.highs[camera_id] = highs
            if "baseline" in camera:
                baseline = camera["baseline"]
                baseline["hours"] = {
                    hour: dict(samples) for hour, samples in baseline["hours"]
                }
                self.baselines[camera_id] = baseline


def threshold(histogram, percentile):
    """The nearest-rank percentile of a histogram {count: samples}: the value
    at rank ceil(percentile * n / 100) of its n samples sorted ascending."""
    n = sum(histogram.values())
    if n == 0 or not 0 < percentile <= 100:
        raise ValueError("threshold needs samples and a percentile in (0, 100]")
    rank = -(-percentile * n // 100)
    seen = 0
    for value in sorted(histogram):
        seen += histogram[value]
        if seen >= rank:
            return value


def _pairs(boxes):
    """{track_id: box} as [track_id, box] pairs in their order, for JSON."""
    return [[track_id, copy.deepcopy(box)] for track_id, box in boxes.items()]


def _samples(baseline, hour):
    """The number of samples a baseline holds for one hour."""
    return sum(baseline["hours"].get(hour, {}).values())


def observation(interval, record, counted, zone):
    frame_time = datetime.fromisoformat(record["frame_time"])
    return {
        "camera_id": record["camera_id"],
        "interval": interval,
        "record_id": record["record_id"],
        "frame_time": record["frame_time"],
        "count": len(counted),
        "track_ids": sorted(counted),
        "boxes": counted,
        "hour": frame_time.astimezone(zone).hour,
    }


def overcrowding_event(decision, config_version, schema_version):
    """The Overcrowding event of a decision: camera_id, event_time, count,
    threshold, track_ids, boxes ({track_id: box}) and baseline_id of the
    first high observation. The decision is not changed."""
    track_ids = sorted(decision["track_ids"], key=lambda track: str(track).lower())
    boxes = [decision["boxes"][track] for track in track_ids]
    camera_id = decision["camera_id"]
    event_time = decision["event_time"]
    baseline_id = decision["baseline_id"]
    return {
        "event_id": event_id(
            camera_id=camera_id,
            object_track_id=track_ids[0],
            event_type="overcrowding",
            detector="statistical",
            event_time=event_time,
            schema_version=schema_version,
            config_version=config_version,
            baseline_id=baseline_id,
        ),
        "camera_id": camera_id,
        "object_track_id": track_ids[0],
        "event_type": "overcrowding",
        "event_time": event_time,
        "class_type": "Human",
        "bounding_box": {
            "left": min(box["left"] for box in boxes),
            "top": min(box["top"] for box in boxes),
            "right": max(box["right"] for box in boxes),
            "bottom": max(box["bottom"] for box in boxes),
        },
        "zone_id": None,
        "related_track_id": None,
        "attributes": {"track_ids": track_ids},
        "detector": "statistical",
        "anomaly": {
            "feature_name": "people_count",
            "value": decision["count"],
            "threshold": decision["threshold"],
            "baseline_id": baseline_id,
        },
        "schema_version": schema_version,
        "config_version": config_version,
    }
