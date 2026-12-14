"""The Dead Zone detector's date-hour aggregates (FR-289, US-036, ADR 0021).

DeadZoneDetector.process takes the frame records of data model 02, section
12.2, in capture order, and keeps per camera and local date-hour of
frame_time, in the timezone setting, the Human-presence flag, the coverage
and whether the completed date-hour counts as observed. Cameras are handled
independently.

A frame sets the flag of its date-hour if any track in it is Human under
FR-253: Human in the frame or in an earlier frame of the same track on the
camera. That is Overcrowding's count, used as is from a private
OvercrowdingDetector whose only state used is that Human memory.

Intervals are fixed 10 s on frame_time, counted from the Unix epoch in UTC,
as in Overcrowding (FR-252). The first frame of an interval is its occupancy
sample. An interval closes when the first frame of a later interval arrives
and then adds one interval of coverage to the date-hour of its sample, unless
it is unavailable (FR-292, #1079): a stretch of more than 5 s between two
consecutive frames of the camera touches it, inside it or across one of its
boundaries. Both the interval of the frame before the stretch and that of
the frame after it are unavailable; an interval without a sample has none to
credit. A rejected frame never reaches process, so it counts as no frame. A
camera's first frame has no stretch before it. A gap neither ends a visit
nor clears a Human-presence flag.

A date-hour completes when the first frame of a later local date-hour
arrives, never by the computer's clock. It is observed if its flag is set,
or else if its coverage is at least min_coverage times its expected
intervals: the 10 s intervals of the local hour, 360, or 720 for the
repeated hour of a daylight-saving change, whose two occurrences are one
date-hour. The skipped hour has no frames, so no date-hour. observed is None
while a date-hour is open. All date-hours are kept, as aggregates only, never
frames or sample times (SC-011, FR-140).

A camera's date-hours are its baseline, named by a baseline_id given at its
first frame: the first 32 hex characters of the SHA-256 of the camera_id,
the interval length, the timezone and that frame's interval, so the same
frames give the same id in every run. A new timezone starts every camera's
baseline again from empty with a new baseline_id (ADR 0021, decision 6 and
runtime contract 5); the other settings keep it.

export_state and restore_state carry the whole detector (FR-293, #1082):
the settings, the baselines (FR-290, #1077) and, per camera, the interval in
progress, the last frame_time, the open date-hour, whether a visit is active
and the tracks already seen (the Human memory of FR-253), so a restored
detector decides as one that never stopped. reset(camera_id), a camera
reset, clears only that camera's active visit and tracks already seen; its
date-hours, baseline_id and position, and the other cameras, are kept.

A camera and local hour are ready when they have at least min_observed_dates
observed dates before the local date (FR-290), as observed_prior_dates counts
them. hour_readiness gives an hour's counts, share, readiness and whether it
qualifies, for the detector and the Admin chart alike (#1284).

process returns the events of FR-291 (#1078) the frame triggers. While no
visit is active for the camera, a frame in which a track is Human under
FR-253 for the first time on the camera generates one event, however many
such tracks it has, if the frame's camera and local hour are ready and the
Human-presence share, presence_share of the same prior dates, is at most
max_presence_share. Its decision holds the camera_id, the frame's frame_time
as event_time, the track_ids and boxes ({track_id: box}) of every track in
the frame that is Human under FR-253, the presence share as value (a
fraction), max_presence_share as threshold, the observed prior dates as
baseline_sample_count, the camera's baseline_id and the local_hour. It marks
the visit active. A track seen as
Human in an earlier hour, or earlier in the visit, is not new, so it never
triggers. Today's date-hour and the health of the frame's interval never
count.

The visit stays active until an available interval with an empty occupancy
sample closes (FR-293, #1080): no track in its sample qualifies as Human
under FR-253, so a sample with no detections or only a Vehicle is empty. The
interval closes on the first frame of a later interval, before that frame is
evaluated, so that frame can trigger the next event. An interval without a
sample, or an unavailable one, never rearms. A track seen during the visit is
not new, so it never triggers after the rearm.

dead_zone_event builds the event of FR-294 (#1081) from a decision: the
micro_event of data model 01, section 4.2, for dead_zone.statistical.jsonl.
Like Overcrowding's (ADR 0022), it names the smallest Human track, compared
as lowercase strings, lists every one in attributes.track_ids and has the box
around all of them. Its anomaly holds feature_name human_presence_share, the
value, threshold, baseline_sample_count, baseline_id and local_hour, and its
event_id comes from the shared helper (data model 01, section 9.3). It does
no I/O: the frame runtime publishes the event (#833).
"""

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from zoneinfo import ZoneInfo

from company1.statistics.overcrowding import EPOCH, OvercrowdingDetector
from company1.store.event_id import event_id

INTERVAL = timedelta(seconds=10)
MAX_GAP = timedelta(seconds=5)


class DeadZoneDetector:
    def __init__(self, settings):
        self.settings = dict(settings)
        self.configure(settings)
        self.humans = OvercrowdingDetector(
            {"interval_seconds": INTERVAL.seconds, "timezone": settings["timezone"]}
        )
        # camera_id -> [interval, date-hour of its sample, available, empty]
        self.open = {}
        self.last = {}  # camera_id -> frame_time of its last frame
        self.current = {}  # camera_id -> the open date-hour
        self.hours = {}  # camera_id -> {(date, hour): aggregate}
        self.ids = {}  # camera_id -> baseline_id
        self.visits = set()  # camera_ids with an active visit

    def configure(self, settings):
        """New settings. A new timezone starts every baseline from empty."""
        if settings["timezone"] != self.settings["timezone"]:
            self.open, self.current, self.hours, self.ids = {}, {}, {}, {}
            self.last = {}
            self.visits = set()
        self.settings = dict(settings)
        self.zone = ZoneInfo(settings["timezone"])
        self.min_coverage = Fraction(str(settings["min_coverage"]))
        self.max_share = Fraction(str(settings["max_presence_share"]))

    def process(self, record):
        """Update the camera's date-hours with this frame record and return
        the FR-291 events it triggers."""
        camera_id = record["camera_id"]
        frame_time = datetime.fromisoformat(record["frame_time"])
        interval = (frame_time - EPOCH) // INTERVAL
        seen = set(self.humans.people.get(camera_id, ()))
        counted = self.humans.count(record)
        human = bool(counted)
        local = frame_time.astimezone(self.zone)
        key = (local.date().isoformat(), local.hour)
        if camera_id not in self.ids:
            self.ids[camera_id] = _baseline_id(
                camera_id, self.settings["timezone"], interval
            )
        hours = self.hours.setdefault(camera_id, {})
        sample = self.open.get(camera_id)
        if sample is not None and interval < sample[0]:
            return []
        last = self.last.get(camera_id)
        gap = last is not None and frame_time - last > MAX_GAP
        self.last[camera_id] = frame_time
        if gap:
            sample[2] = False
        if sample is None or interval > sample[0]:
            if sample is not None and sample[2]:
                hours[sample[1]]["coverage"] += 1
                if sample[3]:
                    self.visits.discard(camera_id)
            self.open[camera_id] = [interval, key, not gap, not human]
        current = self.current.get(camera_id)
        if current != key:
            if current is not None:
                self.complete(hours[current], current)
            self.current[camera_id] = key
            hours[key] = {"human": False, "coverage": 0, "observed": None}
        if human:
            hours[key]["human"] = True
        if camera_id in self.visits or not set(counted) - seen:
            return []
        if not self.dead_zone(camera_id, *key):
            return []
        self.visits.add(camera_id)
        rows = self.date_hours(camera_id)
        return [
            {
                "camera_id": camera_id,
                "event_time": record["frame_time"],
                "track_ids": list(counted),
                "boxes": dict(counted),
                "value": float(presence_share(rows, *key)),
                "threshold": self.settings["max_presence_share"],
                "baseline_sample_count": observed_prior_dates(rows, *key),
                "baseline_id": self.ids[camera_id],
                "local_hour": key[1],
            }
        ]

    def dead_zone(self, camera_id, day, hour):
        """Whether the camera's local hour is a ready dead zone on date day:
        enough observed prior dates and a presence share within the maximum."""
        return hour_readiness(
            self.date_hours(camera_id),
            day,
            hour,
            self.settings["min_observed_dates"],
            self.max_share,
        )["qualifies"]

    def complete(self, row, key):
        """Decide whether a completed date-hour counts as observed."""
        row["observed"] = row["human"] or (
            row["coverage"] >= self.min_coverage * self.expected(*key)
        )

    def expected(self, day, hour):
        """The fixed intervals of a local date-hour: 360, or 720 for the
        repeated hour of a daylight-saving change."""
        start = datetime.combine(date.fromisoformat(day), datetime.min.time())
        start = start.replace(hour=hour, tzinfo=self.zone)
        first = start.replace(fold=0).astimezone(UTC)
        last = start.replace(fold=1).astimezone(UTC)
        return (last - first + timedelta(hours=1)) // INTERVAL

    def date_hours(self, camera_id):
        """The camera's date-hour aggregates, sorted by date and hour."""
        return [
            {"date": day, "hour": hour, **row}
            for (day, hour), row in sorted(self.hours.get(camera_id, {}).items())
        ]

    def reset(self, camera_id):
        """A camera reset: clears the camera's active visit and tracks
        already seen, and keeps its date-hours and position."""
        self.visits.discard(camera_id)
        self.humans.people.pop(camera_id, None)

    def export_state(self):
        """The settings, every camera's baseline and every camera's
        detection state as JSON values (FR-293)."""
        people = self.humans.people
        known = set(self.open) | set(self.last) | set(self.current) | set(people)
        cameras = []
        for camera_id in sorted(known | self.visits, key=str):
            camera = {"camera_id": camera_id, "visit": camera_id in self.visits}
            if camera_id in self.open:
                interval, key, available, empty = self.open[camera_id]
                camera["open"] = [interval, list(key), available, empty]
            if camera_id in self.last:
                camera["last"] = self.last[camera_id].isoformat()
            if camera_id in self.current:
                camera["current"] = list(self.current[camera_id])
            if camera_id in people:
                camera["people"] = sorted(people[camera_id], key=str)
            cameras.append(camera)
        return {
            "settings": dict(self.settings),
            "baselines": [
                {
                    "camera_id": camera_id,
                    "baseline_id": baseline_id,
                    "date_hours": self.date_hours(camera_id),
                }
                for camera_id, baseline_id in sorted(self.ids.items())
            ],
            "cameras": cameras,
        }

    def restore_state(self, state):
        """Replace the whole detector's state with an exported one."""
        self.open, self.current, self.hours, self.ids = {}, {}, {}, {}
        self.last = {}
        self.visits = set()
        self.humans.people = {}
        for baseline in state["baselines"]:
            camera_id = baseline["camera_id"]
            self.ids[camera_id] = baseline["baseline_id"]
            self.hours[camera_id] = {
                (row["date"], row["hour"]): {
                    key: row[key] for key in ("human", "coverage", "observed")
                }
                for row in baseline["date_hours"]
            }
        for camera in state.get("cameras", []):
            camera_id = camera["camera_id"]
            if camera["visit"]:
                self.visits.add(camera_id)
            if "open" in camera:
                interval, key, available, empty = camera["open"]
                self.open[camera_id] = [interval, tuple(key), available, empty]
            if "last" in camera:
                self.last[camera_id] = datetime.fromisoformat(camera["last"])
            if "current" in camera:
                self.current[camera_id] = tuple(camera["current"])
            if "people" in camera:
                self.humans.people[camera_id] = set(camera["people"])


def _baseline_id(camera_id, timezone, interval):
    """The baseline_id of a camera's baseline started at a 10 s interval."""
    content = json.dumps([camera_id, INTERVAL.seconds, timezone, interval])
    return hashlib.sha256(content.encode()).hexdigest()[:32]


def observed_prior_dates(date_hours, day, hour):
    """The observed dates of a local hour before the local date day
    (YYYY-MM-DD), from date_hours rows (FR-290)."""
    return sum(
        1
        for row in date_hours
        if row["hour"] == hour and row["date"] < day and row["observed"]
    )


def presence_share(date_hours, day, hour):
    """The Human-presence share of a local hour before the local date day: its
    observed prior dates with the flag set divided by its observed prior dates
    (FR-291). Needs at least one observed prior date."""
    flagged = sum(
        1
        for row in date_hours
        if row["hour"] == hour
        and row["date"] < day
        and row["observed"]
        and row["human"]
    )
    return Fraction(flagged, observed_prior_dates(date_hours, day, hour))


def hour_readiness(date_hours, day, hour, min_observed_dates, max_share):
    """A local hour's baseline before the local date day (#1284): its observed
    prior dates, those with Human presence, the presence share (None without
    observed dates), readiness ("missing" without observed dates,
    "insufficient" below min_observed_dates, else "ready") and whether it
    qualifies: ready with a share of at most max_share, the detector's rule."""
    observed = observed_prior_dates(date_hours, day, hour)
    share = presence_share(date_hours, day, hour) if observed else None
    readiness = (
        "missing"
        if not observed
        else "insufficient"
        if observed < min_observed_dates
        else "ready"
    )
    return {
        "observed_dates": observed,
        "presence_dates": int(share * observed) if observed else 0,
        "presence_share": share,
        "readiness": readiness,
        "qualifies": readiness == "ready" and share <= max_share,
    }


def dead_zone_event(decision, config_version, schema_version):
    """The Dead Zone event of a decision (FR-294). The decision is not
    changed."""
    track_ids = sorted(decision["track_ids"], key=lambda track: str(track).lower())
    boxes = [decision["boxes"][track] for track in track_ids]
    camera_id = decision["camera_id"]
    event_time = decision["event_time"]
    baseline_id = decision["baseline_id"]
    return {
        "event_id": event_id(
            camera_id=camera_id,
            object_track_id=track_ids[0],
            event_type="dead_zone",
            detector="statistical",
            event_time=event_time,
            schema_version=schema_version,
            config_version=config_version,
            baseline_id=baseline_id,
        ),
        "camera_id": camera_id,
        "object_track_id": track_ids[0],
        "event_type": "dead_zone",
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
            "feature_name": "human_presence_share",
            "value": decision["value"],
            "threshold": decision["threshold"],
            "baseline_sample_count": decision["baseline_sample_count"],
            "baseline_id": baseline_id,
            "local_hour": decision["local_hour"],
        },
        "schema_version": schema_version,
        "config_version": config_version,
    }
