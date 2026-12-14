"""Shared Sudden scatter frame geometry, scoring and event construction.

Baseline status reads only the frame adapter's verified copy (#1222).
Existing track-baseline files remain untouched.
"""

import copy
import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from company1.derivation.geometry import centre
from company1.derivation.high_speed import segment_speed_body_heights
from company1.statistics.dwell import percentile_rank
from company1.statistics.gathering import EPS, form_groups
from company1.store.event_id import event_id


def path_box(path, moment):
    """The last box of path ([{t, box}]) at moment, or None outside it."""
    if not path or not (
        datetime.fromisoformat(path[0]["t"])
        <= moment
        <= datetime.fromisoformat(path[-1]["t"])
    ):
        return None
    for point in reversed(path):
        if datetime.fromisoformat(point["t"]) <= moment:
            return point["box"]


def path_speeds(path, moment, t_window, image):
    """Integrate the body-height segment speeds of path ([{t, box}]) inside
    the two Scatter windows (FR-297, FR-368).

    Test the original segment before clipping: a gap over 5 s contributes
    no distance, but remains part of the after window's time in view.
    Before speed always uses the full window, even for a short track.
    """
    window = timedelta(seconds=t_window)
    before_start, after_end = moment - window, moment + window
    before_distance = after_distance = 0.0
    for first, second in zip(path, path[1:]):
        speed = segment_speed_body_heights(first, second, image)
        if speed is None:
            continue
        start = datetime.fromisoformat(first["t"])
        end = datetime.fromisoformat(second["t"])
        before_seconds = max(
            0.0, (min(end, moment) - max(start, before_start)).total_seconds()
        )
        after_seconds = max(
            0.0, (min(end, after_end) - max(start, moment)).total_seconds()
        )
        before_distance += speed * before_seconds
        after_distance += speed * after_seconds
    after_duration = 0.0
    if path:
        after_duration = max(
            0.0,
            (
                min(datetime.fromisoformat(path[-1]["t"]), after_end)
                - max(datetime.fromisoformat(path[0]["t"]), moment)
            ).total_seconds(),
        )
    return {
        "before": before_distance / t_window,
        "after": after_distance / after_duration if after_duration else 0.0,
        "after_duration": after_duration,
    }


def is_moving_away(path, speeds, moment, origin, configuration, image):
    """Whether a member with path ([{t, box}]) and its path_speeds moves away
    from origin after moment (FR-301, FR-369): its speed rises by at least
    speed_floor and it is further from origin at the observed end of the
    after window than at t0.

    Compare the held positions at t0 and the observed end of the after
    window. Both distances use High speed's aspect-corrected coordinates.
    The minimum after duration is fixed at 0.5 s; there is no t_sync cut.
    """
    origin_x, origin_y = origin

    def radius(box):
        x, y = centre(box)
        return math.hypot(
            x - origin_x, (y - origin_y) * image["height"] / image["width"]
        )

    start = path_box(path, moment)
    if (
        start is None
        or speeds["after_duration"] < 0.5
        or speeds["after"] - speeds["before"] < configuration["speed_floor"]
    ):
        return False
    after_end = moment + timedelta(seconds=configuration["t_window"])
    end = path_box(path, min(after_end, datetime.fromisoformat(path[-1]["t"])))
    return radius(end) > radius(start)


def round_to_step(value, step):
    """value rounded to the nearest multiple of step, as baseline key text
    (FR-305)."""
    return f"{round(value / step) * step:.6g}"


def kth_speed_increase(increases, k):
    """The k-th largest of the members' speed increases, or 0.0 with fewer
    than k members (FR-302)."""
    if len(increases) < k:
        return 0.0
    return sorted(increases, reverse=True)[k - 1]


@dataclass
class _Candidate:
    origin: tuple
    start: datetime
    last: datetime


class CandidateTracker:
    """Fixed-origin, fixed-member candidates at ordered camera observations.

    observe returns eligible candidates when they end. A returning member
    set starts afresh; the frame adapter owns judgement timing.
    """

    def __init__(self, configuration):
        self.radius = configuration["r_origin"]
        self.minimum = configuration["n_min_scatter"]
        self.duration = timedelta(seconds=configuration["t_window"])
        self._cameras = {}

    def export_state(self, camera_id):
        """The camera's open candidates as JSON."""
        return [
            {
                "track_ids": list(members),
                "origin": list(candidate.origin),
                "start": candidate.start.isoformat(),
                "last": candidate.last.isoformat(),
            }
            for members, candidate in self._cameras.get(camera_id, {}).items()
        ]

    def restore_state(self, camera_id, entries):
        """Replace the camera's open candidates with exported ones."""
        self._cameras[camera_id] = {
            tuple(entry["track_ids"]): _Candidate(
                tuple(entry["origin"]),
                datetime.fromisoformat(entry["start"]),
                datetime.fromisoformat(entry["last"]),
            )
            for entry in entries
        }

    def observe(self, camera_id, moment, positions):
        active = self._cameras.setdefault(camera_id, {})
        closed = []
        for members, candidate in list(active.items()):
            inside = {
                key
                for key, point in positions.items()
                if math.dist(point, candidate.origin) <= self.radius + EPS
            }
            if inside == set(members):
                candidate.last = moment
            else:
                del active[members]
                if candidate.last - candidate.start >= self.duration:
                    closed.append(
                        {
                            "camera_id": camera_id,
                            "moment": candidate.last.astimezone(UTC).strftime(
                                "%Y-%m-%dT%H:%M:%S.%fZ"
                            ),
                            "origin": candidate.origin,
                            "track_ids": list(members),
                        }
                    )
        for group in form_groups(
            positions, r_gather=self.radius, n_min_group=self.minimum
        ):
            if group.track_ids not in active:
                active[group.track_ids] = _Candidate(group.common_point, moment, moment)
        return closed


def scatter_configuration(camera_id):
    """The saved Sudden scatter configuration, or its shared defaults."""
    from company1.rules.config import ConfigurationStore, load_defaults

    configuration = ConfigurationStore().get(camera_id, "sudden_scatter")
    if configuration is None:
        settings = load_defaults("sudden_scatter")["settings"]
        configuration = {name: value["default"] for name, value in settings.items()}
    return configuration


def _ranked(candidate, baselines, configuration, samples, value, warn):
    """The decision of ranking value among the matching baseline's samples
    (FR-306, FR-308, FR-310), qualifying when at least n_min_scatter members
    move away and the rank reaches scatter_percentile (FR-307)."""
    camera_id = candidate["camera_id"]
    hour = (
        datetime.fromisoformat(candidate["moment"])
        .astimezone(ZoneInfo(configuration["timezone"]))
        .hour
    )
    baseline = baselines.get((camera_id, hour))
    values = baseline[samples] if baseline is not None else []
    decision = {
        "baseline_id": baseline["baseline_id"] if baseline is not None else None,
        "camera_id": camera_id,
        "hour": hour,
        "value": value,
        "sample_count": len(values),
        "scatter_percentile": configuration["scatter_percentile"],
        "n_min_scatter": configuration["n_min_scatter"],
        "n_min_baseline": configuration["n_min_baseline"],
        "status": "scored",
        "percentile_rank": None,
        "qualifies": False,
    }
    if not configuration["enabled"]:
        decision["status"] = "disabled"
    elif not values or len(values) < configuration["n_min_baseline"]:
        decision["status"] = "insufficient_baseline"
        if warn:
            logging.getLogger(__name__).warning(
                "sudden_scatter baseline for camera %s hour %s is insufficient: "
                "%s candidates, n_min_baseline %s",
                camera_id,
                hour,
                len(values),
                configuration["n_min_baseline"],
            )
    else:
        rank = percentile_rank(sorted(values), value)
        decision["percentile_rank"] = rank
        decision["qualifies"] = (
            candidate["scatter_size"] >= configuration["n_min_scatter"]
            and rank >= configuration["scatter_percentile"]
        )
    return decision


def score_candidate(candidate, baselines, configuration):
    """The size decision for a judged candidate: its number of members moving
    away (scatter_size) ranked among the sizes (FR-306 to FR-308, FR-310).

    baselines maps (camera_id, local hour) to {baseline_id, sizes}. The
    caller selects them before the candidate's own values are learned; they
    are not modified. The hour is the origin moment's in the configured time
    zone. The rank is Long dwell's midrank, as for Gathering. A candidate
    qualifies when its size reaches n_min_scatter and its rank reaches
    scatter_percentile. A disabled camera, or fewer than n_min_baseline
    sizes, never qualifies.
    """
    decision = _ranked(
        candidate, baselines, configuration, "sizes", candidate["scatter_size"], True
    )
    decision["scatter_size"] = decision.pop("value")
    return decision


def score_speed(candidate, baselines, configuration):
    """The speed decision for a judged candidate: its rounded speed value
    (scatter_speed, body heights per second) ranked among the speeds of the
    same baselines, {baseline_id, speeds}, under score_candidate's rules.
    The size decision already warns about an insufficient baseline."""
    decision = _ranked(
        candidate, baselines, configuration, "speeds", candidate["scatter_speed"], False
    )
    decision["scatter_speed"] = decision.pop("value")
    return decision


def is_repeat(candidate, reported, configuration):
    """Whether a scatter in reported, at the candidate's camera, has its
    origin within r_origin and its moment within t_window of the candidate's,
    both limits included (FR-311). Only reported scatters suppress."""
    moment = datetime.fromisoformat(candidate["moment"])
    window = timedelta(seconds=configuration["t_window"])
    return any(
        earlier["camera_id"] == candidate["camera_id"]
        and math.dist(earlier["origin"], candidate["origin"])
        <= configuration["r_origin"] + EPS
        and abs(moment - datetime.fromisoformat(earlier["moment"])) <= window
        for earlier in reported
    )


def scatter_event(detection):
    """Build the canonical Sudden scatter event from its judged evidence
    (FR-312 to FR-314).

    The event is about the group of members moving away: their sorted
    IDs and the fixed origin are its attributes, the smallest ID is
    object_track_id and the box surrounds their boxes at the origin moment.
    Other candidate members are not evidence. The producer does not look up
    tracks, settings or baselines.
    """
    members = sorted(detection["accelerating_track_ids"])
    moment = datetime.fromisoformat(detection["moment"]).astimezone(UTC)
    event_time = moment.isoformat(timespec="microseconds").replace("+00:00", "Z")
    boxes = [detection["track_boxes"][member] for member in members]
    return {
        "event_id": event_id(
            camera_id=detection["camera_id"],
            object_track_id=members[0],
            event_type="sudden_scatter",
            detector="statistical",
            event_time=event_time,
            schema_version=detection["schema_version"],
            config_version=detection["config_version"],
            baseline_id=detection["baseline_id"],
        ),
        "camera_id": detection["camera_id"],
        "object_track_id": members[0],
        "related_track_id": None,
        "event_type": "sudden_scatter",
        "detector": "statistical",
        "class_type": "Human",
        "zone_id": None,
        "event_time": event_time,
        "schema_version": detection["schema_version"],
        "config_version": detection["config_version"],
        "bounding_box": {
            "left": min(box["left"] for box in boxes),
            "top": min(box["top"] for box in boxes),
            "right": max(box["right"] for box in boxes),
            "bottom": max(box["bottom"] for box in boxes),
        },
        "attributes": {"track_ids": members, "origin": list(detection["origin"])},
        "anomaly": copy.deepcopy(detection["anomaly"]),
    }
