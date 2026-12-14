"""Gathering geometry, scoring, canonical events and frame episodes.

The frame detector uses pure grouping and first-position eligibility helpers
(FR-218, FR-221), scores each confirmed group before learning it (FR-231),
and publishes at most once per episode (FR-234). Gathering learns and detects
only on frames (FR-287, #1214). No completed-track baseline or publishing
handover is consulted.
"""

import copy
import hashlib
import json
import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime

from company1.statistics.dwell import percentile_rank
from company1.store.event_id import event_id

EPS = 1e-9
# Moments have microsecond precision; half a microsecond keeps a gap of
# exactly t_gap seconds within it after floating-point rounding.
TIME_EPS = 5e-7


def group_definition(configuration):
    """The saved settings that determine a Gathering sample and its hour.

    Gathering is Human-only; there is no configurable class grouping.
    Percentile, readiness, enabled and retention do not change a sample.
    """
    return {key: configuration[key] for key in ("r_gather", "t_confirm", "timezone")}


# The settings whose change rebuilds or replaces a learned baseline: the
# group definition and the retained window. They cannot change while learning
# is disabled (#1014).
BASELINE_SETTINGS = (
    "r_gather",
    "t_confirm",
    "timezone",
    "learning_window_days",
)


def learning_enabled(configuration):
    """Whether the camera's baselines learn (#1014); files saved before the
    setting existed learn, as the default does."""
    return configuration.get("learning_enabled", True)


def gathering_event(detection):
    """Build a canonical group event from its confirmed, saved evidence.

    The producer does not look up tracks, settings or baselines. In particular,
    frame member IDs remain frame IDs until a consumer resolves them later.
    """
    members = sorted(detection["track_ids"], key=lambda member: str(member).lower())
    moment = _time(detection["moment"]).astimezone(UTC)
    event_time = moment.isoformat(timespec="microseconds").replace("+00:00", "Z")
    if "anomaly" in detection:
        anomaly = copy.deepcopy(detection["anomaly"])
    else:
        score = detection["score"]
        anomaly = {
            "feature_name": "group_size",
            "value": detection["size"],
            "percentile_rank": score["percentile_rank"],
            "threshold": score["gathering_percentile"],
            "group_size_threshold": score["group_size_threshold"],
            "baseline_id": score["baseline_id"],
            "n": score["sample_count"],
        }
    return {
        "event_id": event_id(
            camera_id=detection["camera_id"],
            object_track_id=members[0],
            event_type="gathering",
            detector="statistical",
            event_time=event_time,
            schema_version=detection["schema_version"],
            config_version=detection["config_version"],
            baseline_id=anomaly["baseline_id"],
        ),
        "camera_id": detection["camera_id"],
        "object_track_id": members[0],
        "related_track_id": None,
        "event_type": "gathering",
        "detector": "statistical",
        "class_type": "Human",
        "zone_id": None,
        "event_time": event_time,
        "schema_version": detection["schema_version"],
        "config_version": detection["config_version"],
        "bounding_box": copy.deepcopy(detection["bounding_box"]),
        "attributes": {"track_ids": members},
        "anomaly": anomaly,
    }


@dataclass(frozen=True)
class Group:
    """A maximal group: its sorted track ids and its common point (x, y)."""

    track_ids: tuple
    common_point: tuple


def form_groups(positions, *, r_gather, n_min_group):
    """Every maximal group of at least n_min_group ids within r_gather of a
    common point, sorted by track_ids. positions maps each id to (x, y) and
    is not modified."""
    points = {track_id: (float(x), float(y)) for track_id, (x, y) in positions.items()}
    candidates = set()
    for centre in _candidate_centres(list(points.values()), r_gather):
        members = frozenset(
            track_id
            for track_id, point in points.items()
            if math.dist(point, centre) <= r_gather + EPS
        )
        if len(members) >= n_min_group:
            candidates.add(members)
    groups = []
    for members in candidates:
        if any(members < other for other in candidates):
            continue
        track_ids = tuple(sorted(members, key=str))
        centre, _ = _enclosing_circle([points[track_id] for track_id in track_ids])
        groups.append(Group(track_ids, centre))
    return sorted(groups, key=lambda group: [str(i) for i in group.track_ids])


def is_group_eligible(first_positions, *, common_point, r_gather):
    """False when every member's first eligible position, in first_positions,
    was within r_gather of the candidate's common point (FR-221)."""
    return any(
        math.dist(position, common_point) > r_gather + EPS
        for position in first_positions.values()
    )


def score_group_size(group_size, baseline_sizes, *, gathering_percentile, n_min_group):
    """The midrank of group_size among baseline_sizes, the smallest integer
    size from n_min_group whose rank reaches gathering_percentile, and whether
    group_size qualifies (rank at or above it). baseline_sizes is not modified
    and must not be empty."""
    sizes = sorted(baseline_sizes)
    threshold = n_min_group
    # One above the largest size ranks 1.0, so the search ends there.
    while percentile_rank(sizes, threshold) < gathering_percentile:
        threshold += 1
    rank = percentile_rank(sizes, group_size)
    return {
        "percentile_rank": rank,
        "group_size_threshold": int(threshold),
        "qualifies": rank >= gathering_percentile,
    }


def score_group(group, *, input, baseline_id, hour, sizes, configuration):
    """The scoring decision for a judged group against the sizes of its
    camera, hour and source, selected before its own size is learned."""
    sizes = [size for size in sizes if size >= configuration["n_min_group"]]
    decision = {
        "input": input,
        "baseline_id": baseline_id,
        "camera_id": group["camera_id"],
        "hour": hour,
        "group_size": group["size"],
        "sample_count": len(sizes),
        "gathering_percentile": configuration["gathering_percentile"],
        "n_min_baseline": configuration["n_min_baseline"],
        "status": "scored",
        "percentile_rank": None,
        "group_size_threshold": None,
        "qualifies": False,
    }
    if not configuration["enabled"]:
        decision["status"] = "disabled"
    elif group["size"] < configuration["n_min_group"]:
        decision["status"] = "below_minimum"
    elif not sizes or len(sizes) < configuration["n_min_baseline"]:
        decision["status"] = "insufficient_baseline"
        logging.getLogger(__name__).warning(
            "gathering %s baseline for camera %s hour %s is insufficient: "
            "%s groups, n_min_baseline %s",
            input,
            group["camera_id"],
            hour,
            len(sizes),
            configuration["n_min_baseline"],
        )
    else:
        decision.update(
            score_group_size(
                group["size"],
                sizes,
                gathering_percentile=configuration["gathering_percentile"],
                n_min_group=configuration["n_min_group"],
            )
        )
    return decision


def frame_hour_sizes(frame, hour):
    """The group sizes of a frame baseline in one local hour of day, from
    its counts per size."""
    return [
        int(size)
        for size, count in frame["size_counts"][hour].items()
        for _ in range(count)
    ]


def is_episode_continuation(episode, group, *, r_gather, t_gap):
    """True when the group continues the episode (FR-234): the same camera,
    its common point within r_gather of the episode's fixed common point and
    its moment at most t_gap seconds after the episode's last group moment,
    both limits included. Moments are in seconds."""
    return (
        group["camera_id"] == episode["camera_id"]
        and math.dist(group["common_point"], episode["common_point"]) <= r_gather + EPS
        and group["moment"] - episode["last_group_moment"] <= t_gap + TIME_EPS
    )


class GatheringEpisodes:
    """The frame detector's episodes, in its committed state (#880).

    An episode starts at a judged group that continues none, with that
    group's common point as its fixed anchor. Any frame group, judged or not,
    refreshes the nearest matching episode's last group
    moment (ties: earliest start, then episode_id); a group's moment more
    than t_gap after an episode's last first expires it. Episodes never merge.

    judge() publishes a qualifying group once per episode. Only a published
    decision reports the episode, so an ordinary group that grows into an
    anomaly can still publish once.
    """

    def __init__(self):
        self.episodes = []

    def export_state(self):
        return copy.deepcopy(self.episodes)

    def restore_state(self, state):
        self.episodes = copy.deepcopy(list(state))

    def expire(self, camera_id, moment, *, t_gap):
        """Drop the camera's episodes whose last group moment is more than
        t_gap seconds before moment."""
        self.episodes = [
            episode
            for episode in self.episodes
            if episode["camera_id"] != camera_id
            or moment - episode["last_group_moment"] <= t_gap + TIME_EPS
        ]

    def refresh(self, camera_id, common_point, moment, *, r_gather, t_gap):
        """Refresh the episode a frame group at moment (seconds) continues."""
        group = {"camera_id": camera_id, "common_point": common_point}
        self.expire(camera_id, moment, t_gap=t_gap)
        matching = [
            episode
            for episode in self.episodes
            if is_episode_continuation(
                episode, {**group, "moment": moment}, r_gather=r_gather, t_gap=t_gap
            )
        ]
        if not matching:
            return None
        episode = min(
            matching,
            key=lambda e: (
                math.dist(e["common_point"], common_point),
                e["start"],
                e["episode_id"],
            ),
        )
        episode["last_group_moment"] = max(episode["last_group_moment"], moment)
        return episode

    def judge(self, group, configuration):
        """Set the judged group's episode_id, continuation and publish, after
        its score, and return its episode."""
        moment = _time(group["moment"]).timestamp()
        episode = self.refresh(
            group["camera_id"],
            group["common_point"],
            moment,
            r_gather=configuration["r_gather"],
            t_gap=configuration["t_gap"],
        )
        group["continuation"] = episode is not None
        if episode is None:
            episode = {
                "episode_id": _identity(
                    [
                        group["camera_id"],
                        group["moment"],
                        sorted(group["track_ids"], key=str),
                    ]
                ),
                "camera_id": group["camera_id"],
                "common_point": list(group["common_point"]),
                "start": moment,
                "last_group_moment": moment,
                "reported": False,
            }
            self.episodes.append(episode)
        group["episode_id"] = episode["episode_id"]
        group["publish"] = group["publish_allowed"] and not episode["reported"]
        if group["publish"]:
            episode["reported"] = True
        return episode


def _candidate_centres(points, radius):
    """Centres of the circles of the given radius that are centred on a point
    or have two points on their boundary."""
    centres = list(points)
    for i, first in enumerate(points):
        for second in points[i + 1 :]:
            distance = math.dist(first, second)
            if distance == 0 or distance > 2 * radius + EPS:
                continue
            mid_x = (first[0] + second[0]) / 2
            mid_y = (first[1] + second[1]) / 2
            height = math.sqrt(max(radius**2 - (distance / 2) ** 2, 0.0))
            dx = (second[0] - first[0]) / distance * height
            dy = (second[1] - first[1]) / distance * height
            centres.append((mid_x - dy, mid_y + dx))
            centres.append((mid_x + dy, mid_y - dx))
    return centres


def _enclosing_circle(points):
    """The smallest circle (centre, radius) enclosing the points, built in
    their given order so the result is deterministic."""
    circle = (points[0], 0.0)
    for i, p in enumerate(points):
        if _inside(circle, p):
            continue
        circle = (p, 0.0)
        for j, q in enumerate(points[:i]):
            if _inside(circle, q):
                continue
            circle = _diameter(p, q)
            for s in points[:j]:
                if not _inside(circle, s):
                    circle = _circumcircle(p, q, s)
    return circle


def _inside(circle, point):
    centre, radius = circle
    return math.dist(centre, point) <= radius + EPS


def _diameter(p, q):
    centre = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    return centre, math.dist(p, q) / 2


def _circumcircle(p, q, s):
    d = 2 * (p[0] * (q[1] - s[1]) + q[0] * (s[1] - p[1]) + s[0] * (p[1] - q[1]))
    if abs(d) < EPS:
        # Collinear after rounding: the two points furthest apart span it.
        pairs = [(p, q), (p, s), (q, s)]
        return _diameter(*max(pairs, key=lambda pair: math.dist(*pair)))
    p2, q2, s2 = p[0] ** 2 + p[1] ** 2, q[0] ** 2 + q[1] ** 2, s[0] ** 2 + s[1] ** 2
    x = (p2 * (q[1] - s[1]) + q2 * (s[1] - p[1]) + s2 * (p[1] - q[1])) / d
    y = (p2 * (s[0] - q[0]) + q2 * (p[0] - s[0]) + s2 * (q[0] - p[0])) / d
    return (x, y), math.dist((x, y), p)


def _time(text):
    return datetime.fromisoformat(text)


def _identity(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:16]


def gathering_configuration(camera_id):
    """The saved Gathering configuration, or its shared defaults."""
    from company1.rules.config import ConfigurationStore, load_defaults

    configuration = ConfigurationStore().get(camera_id, "gathering")
    if configuration is None:
        settings = load_defaults("gathering")["settings"]
        configuration = {name: value["default"] for name, value in settings.items()}
    return configuration
