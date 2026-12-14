"""Bag handover (US-040), CT3's rule on frames (ADR 0021, update of 2026-11-19).

Its thresholds are the defaults file config/defaults/bag_handover.json, the
same for every camera and not configurable per camera (FR-344). The
per-camera on/off switch (enabled, FR-344 and FR-364) follows #1110's design
in #1012; the frame adapter reads it before requesting these thresholds. A
missing or invalid file stops the rule and logs why.
"""

import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import combinations
from math import dist

from company1.derivation.geometry import centre
from company1.rules.config import RuleErrors, checked_rule, load_defaults

log = logging.getLogger(__name__)

NAME = "bag_handover"


def configuration():
    """Return the checked defaults, or None to stop the rule."""
    try:
        defaults = load_defaults(NAME)
        values = {name: entry["default"] for name, entry in defaults.items()}
        checked_rule(NAME, {"enabled": values.get("enabled")}, defaults)
        thresholds = {
            name: value for name, value in values.items() if name != "enabled"
        }
        return checked_rule(NAME, thresholds, defaults, thresholds_only=True)
    except FileNotFoundError as error:
        log.error(
            "%s: defaults file %s is missing, the rule does not run",
            NAME,
            error.filename,
        )
    except RuleErrors as error:
        for wrong in error.errors:
            if wrong["field"] not in values:
                log.error(
                    "%s: setting %s is missing from the defaults file, "
                    "the rule does not run",
                    NAME,
                    wrong["field"],
                )
            else:
                log.error(
                    "%s: invalid default %s = %r, the rule does not run: %s",
                    NAME,
                    wrong["field"],
                    values[wrong["field"]],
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


@dataclass
class _Person:
    first_seen: datetime
    last_seen: datetime
    qualified: bool = False
    end: datetime | None = None
    bags: deque = field(default_factory=deque)
    no_bags: deque = field(default_factory=deque)


class Persons:
    """One camera's observation history, queried against a meeting's frame time.

    Feed ordered normalised frames to observe before querying. Meeting detection
    belongs to the caller (#1010); export_state() and restore_state() carry the
    history over a restart (#1013).
    """

    def __init__(self):
        self._persons = {}
        self._now = None
        self._configuration = None

    def observe(self, frame, configuration):
        """Latch Human tracks and retain bag reports and camera track ends."""
        now = datetime.fromisoformat(frame["frame_time"])
        self._now = now
        self._configuration = dict(configuration)
        gap = timedelta(seconds=configuration["max_gap_seconds"])
        retention = 2 * configuration["handover_window"] + max(
            configuration["bag_window"], configuration["no_bag_time"]
        )
        cutoff = now - timedelta(seconds=retention)
        for track_id, person in list(self._persons.items()):
            if person.end is None and now - person.last_seen > gap:
                # A gap confirms departure; unseen time is not observed history.
                person.end = person.last_seen
            if person.end is not None and person.end < cutoff:
                del self._persons[track_id]
                continue
            while person.bags and person.bags[0][0] < cutoff:
                person.bags.popleft()
            while person.no_bags and person.no_bags[0] < cutoff:
                person.no_bags.popleft()

        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            person = self._persons.setdefault(track_id, _Person(now, now))
            if person.end is not None:
                continue
            person.last_seen = now
            score = detection.get("class_score")
            if (
                detection.get("class_type") == "Human"
                and score is not None
                and score >= configuration["minimum_class_score"]
            ):
                person.qualified = True
            # Keep this track's evidence before its Human latch too. Queries
            # remain gated on qualification; a later latch can use its history.
            if detection.get("carries_bag") is True:
                person.bags.append((now, frame["frame_time"], dict(detection["box"])))
            else:
                person.no_bags.append(now)

        for track_id in frame.get("ended_track_ids", []):
            person = self._persons.get(track_id)
            if person is not None and person.end is None:
                person.end = now

    def export_state(self):
        """Return the tracks as JSON, in the order they were first observed.

        A bag report keeps its frame_time and box; its parsed time is derived
        again on restore. The latest frame time and configuration are not kept,
        because observe() sets them before any query uses them.
        """
        return [
            {
                "track_id": track_id,
                "first_seen": person.first_seen.isoformat(),
                "last_seen": person.last_seen.isoformat(),
                "qualified": person.qualified,
                "end": None if person.end is None else person.end.isoformat(),
                "bags": [[time, dict(box)] for _, time, box in person.bags],
                "no_bags": [time.isoformat() for time in person.no_bags],
            }
            for track_id, person in self._persons.items()
        ]

    def restore_state(self, state):
        """Replace the tracks with exported ones."""
        self._persons = {
            saved["track_id"]: _Person(
                datetime.fromisoformat(saved["first_seen"]),
                datetime.fromisoformat(saved["last_seen"]),
                saved["qualified"],
                None if saved["end"] is None else datetime.fromisoformat(saved["end"]),
                deque(
                    (datetime.fromisoformat(time), time, dict(box))
                    for time, box in saved["bags"]
                ),
                deque(
                    datetime.fromisoformat(time) for time in saved.get("no_bags", [])
                ),
            )
            for saved in state
        }

    def is_person(self, track_id):
        person = self._persons.get(track_id)
        return person is not None and person.qualified

    @staticmethod
    def _has_bag(person, at, configuration):
        start = at - timedelta(seconds=configuration["bag_window"])
        return (
            sum(start <= report[0] <= at for report in person.bags)
            >= configuration["bag_frame_count"]
        )

    def has_bag(self, track_id):
        return self.is_person(track_id) and self._has_bag(
            self._persons[track_id], self._now, self._configuration
        )

    def ended(self, track_id):
        person = self._persons.get(track_id)
        return person is not None and person.end is not None

    def _change(self, track_id, meeting, now, configuration):
        if not self.is_person(track_id):
            return {"status": "none"}
        person = self._persons[track_id]
        oldest_meeting = self._now - timedelta(
            seconds=2 * configuration["handover_window"]
        )
        if meeting < oldest_meeting or person.first_seen > meeting or now < meeting:
            return {"status": "none"}
        deadline = meeting + timedelta(seconds=configuration["handover_window"])
        no_bag_time = timedelta(seconds=configuration["no_bag_time"])
        minimum = timedelta(seconds=configuration["minimum_time_seen"])

        if self._has_bag(person, meeting, configuration):
            # A later bag report restarts the loss interval, not the meeting.
            # Count from the first subsequent observation without a bag; keep
            # confirmed intervals valid even if a later report shows a bag again.
            observed_until = person.end if person.end is not None else person.last_seen
            until = min(now, deadline, observed_until)
            reports = iter(
                report[0] for report in person.bags if meeting < report[0] <= until
            )
            next_report = next(reports, None)
            start = meeting
            for observation in person.no_bags:
                if not meeting < observation <= until:
                    continue
                while next_report is not None and next_report <= observation:
                    start = None
                    next_report = next(reports, None)
                if start is None:
                    start = observation
                if observation - start >= no_bag_time:
                    return {"status": "lost"}
            # A departure can complete the shorter, minimum-time loss interval.
            # Never count unobserved time while waiting for gap expiry.
            if next_report is not None:
                start = None
            if start is not None and until - start >= no_bag_time:
                return {"status": "lost"}
            if person.end is not None and person.end <= now:
                return {
                    "status": "lost"
                    if start is not None and until - start >= minimum
                    else "none"
                }
        else:
            start = max(person.first_seen, meeting - no_bag_time)
            if meeting - start < minimum or any(
                start <= report[0] <= meeting for report in person.bags
            ):
                return {"status": "none"}
            reports = [
                report
                for report in person.bags
                if meeting < report[0] <= min(now, deadline)
            ]
            count = configuration["bag_frame_count"]
            window = timedelta(seconds=configuration["bag_window"])
            for index in range(count - 1, len(reports)):
                if reports[index][0] - reports[index - count + 1][0] <= window:
                    return {
                        "status": "gained",
                        "time": reports[0][1],
                        "box": dict(reports[0][2]),
                    }
            if person.end is not None and person.end <= now:
                return {"status": "none"}
        return {"status": "none" if now > deadline else "pending"}

    def bag_changes(self, person_a, person_b, meeting_time, now, configuration):
        """Return A's then B's pending/none/gained/lost result, using track IDs.

        A gained result includes time and box of the first post-meeting bag
        report. Confirmation must occur within the handover window, and a
        confirmed result remains available for two handover windows after the
        meeting, measured against the latest observed frame. Older queries
        return none because their history may have been discarded.
        """
        meeting = datetime.fromisoformat(meeting_time)
        current = datetime.fromisoformat(now)
        return tuple(
            self._change(track_id, meeting, current, configuration)
            for track_id in (person_a, person_b)
        )

    def gained(self, track_id, meeting_time):
        """Compatibility query for the original #1009 contract."""
        result = self._change(
            track_id,
            datetime.fromisoformat(meeting_time),
            self._now,
            self._configuration,
        )
        return result["status"] == "gained"

    def lost(self, track_id, meeting_time):
        """Compatibility query for the original #1009 contract."""
        result = self._change(
            track_id,
            datetime.fromisoformat(meeting_time),
            self._now,
            self._configuration,
        )
        return result["status"] == "lost"


@dataclass
class _Meeting:
    time: str
    deadline: datetime
    distance: float


def _contains_centre(box, point, margin):
    x, y = point
    dx = (box["right"] - box["left"]) * margin
    dy = (box["bottom"] - box["top"]) * margin
    return (
        box["left"] - dx <= x <= box["right"] + dx
        and box["top"] - dy <= y <= box["bottom"] + dy
    )


class Handovers:
    """Detect bag handovers in one camera's ordered normalised frames."""

    def __init__(self):
        self._persons = Persons()
        self._pending = {}
        # Continuous proximity must not start a new meeting after resolution.
        self._nearby = set()

    def export_state(self):
        """Return the persons, pending meetings and nearby pairs as JSON."""
        return {
            "persons": self._persons.export_state(),
            "pending": [
                {
                    "pair": list(pair),
                    "time": meeting.time,
                    "deadline": meeting.deadline.isoformat(),
                    "distance": meeting.distance,
                }
                for pair, meeting in self._pending.items()
            ],
            "nearby": sorted(list(pair) for pair in self._nearby),
        }

    def restore_state(self, state):
        """Replace the persons, pending meetings and nearby pairs with exported ones."""
        self._persons.restore_state(state["persons"])
        self._pending = {
            tuple(saved["pair"]): _Meeting(
                saved["time"],
                datetime.fromisoformat(saved["deadline"]),
                saved["distance"],
            )
            for saved in state["pending"]
        }
        self._nearby = {tuple(pair) for pair in state["nearby"]}

    def _observe_meetings(self, frame, configuration, deadline):
        boxes = {}
        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            if self._persons.is_person(track_id) and not self._persons.ended(track_id):
                boxes[track_id] = detection["box"]
        centres = {track_id: centre(box) for track_id, box in boxes.items()}
        margin = configuration["meeting_margin"]
        nearby = set()
        for a, b in combinations(sorted(boxes), 2):
            if not (
                _contains_centre(boxes[a], centres[b], margin)
                or _contains_centre(boxes[b], centres[a], margin)
            ):
                continue
            pair = (a, b)
            nearby.add(pair)
            if pair not in self._nearby and pair not in self._pending:
                self._pending[pair] = _Meeting(
                    frame["frame_time"], deadline, dist(centres[a], centres[b])
                )
        self._nearby = nearby

    def observe(self, frame, configuration):
        """Update meetings and return handovers confirmed on this frame."""
        self._persons.observe(frame, configuration)
        now = frame["frame_time"]
        current = datetime.fromisoformat(now)
        deadline = current + timedelta(seconds=configuration["handover_window"])
        for pair, meeting in list(self._pending.items()):
            if current > meeting.deadline:
                del self._pending[pair]
        self._observe_meetings(frame, configuration, deadline)

        winners = {}
        waiting_for_giver = {}
        for pair, meeting in list(self._pending.items()):
            changes = self._persons.bag_changes(*pair, meeting.time, now, configuration)
            statuses = tuple(change["status"] for change in changes)
            if "none" in statuses:
                del self._pending[pair]
                continue
            if "pending" not in statuses:
                del self._pending[pair]
            elif "lost" in statuses and self._persons.ended(
                pair[statuses.index("lost")]
            ):
                del self._pending[pair]
                continue
            if "gained" not in statuses:
                continue

            receiver_index = statuses.index("gained")
            receiver = pair[receiver_index]
            giver = pair[1 - receiver_index]
            gain = changes[receiver_index]
            gain_key = (receiver, gain["time"])
            giver_status = statuses[1 - receiver_index]
            if giver_status == "pending":
                waiting_for_giver[pair] = gain_key
                continue
            if giver_status != "lost":
                continue

            rank = (meeting.distance, giver)
            if gain_key not in winners or rank < winners[gain_key][0]:
                winners[gain_key] = (
                    rank,
                    {
                        "receiver_track_id": receiver,
                        "giver_track_id": giver,
                        "meeting_time": meeting.time,
                        "event_time": gain["time"],
                        "bounding_box": gain["box"],
                    },
                )

        # Once the gain has a giver, later confirmations cannot change that choice.
        for pair, gain_key in waiting_for_giver.items():
            if gain_key in winners:
                del self._pending[pair]
        return [handover for _, handover in winners.values()]
