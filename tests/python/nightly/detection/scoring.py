"""Matching and counting of the nightly detection suite (#1197), reused by the
statistical checks (#1198).

An expected event is {camera_id, object_track_id, event_type, detector}, and
for a group type also {start, end}: the time window of the labelled anomaly.
A found event is an event as the detectors publish it. An event matches an
expected one when camera_id, object_track_id, event_type and detector are
equal. Group events (GROUP_TYPES) match on camera_id, event_type and detector,
with event_time inside the window widened by window_s on both sides. Each
expected and each found event is used at most once.

binomial_interval and cause decide the statistical checks (#1198): whether a
false-alarm count fits its designed rate, and which check points at the cause.
"""

import math
from datetime import datetime, timedelta

GROUP_TYPES = ("gathering", "overcrowding")
IDENTITY = ("camera_id", "object_track_id", "event_type", "detector")
WINDOW_S = 5


def detector_of(event):
    """The detector an event belongs to, e.g. "long_dwell (rule)"."""
    return f"{event['event_type']} ({event['detector']})"


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def matches(expected, found, window_s=WINDOW_S):
    if expected["event_type"] in GROUP_TYPES:
        same = all(
            expected[key] == found[key]
            for key in ("camera_id", "event_type", "detector")
        )
        widen = timedelta(seconds=window_s)
        start, end = moment(expected["start"]) - widen, moment(expected["end"]) + widen
        return same and start <= moment(found["event_time"]) <= end
    return all(expected[key] == found[key] for key in IDENTITY)


def match(expected, found, window_s=WINDOW_S):
    """(hits, misses, false_alarms): pairs (expected, found), then the
    expected events nothing matched, then the found events that matched none."""
    unused = list(found)
    hits, misses = [], []
    for wanted in expected:
        index = next(
            (i for i, event in enumerate(unused) if matches(wanted, event, window_s)),
            None,
        )
        if index is None:
            misses.append(wanted)
        else:
            hits.append((wanted, unused.pop(index)))
    return hits, misses, unused


def ratio(part, whole):
    return part / whole if whole else None


def count(expected, found, detectors=(), window_s=WINDOW_S):
    """Per detector: hits, false alarms, misses, precision and recall, for
    the detectors given and every detector of an event. Precision is None
    without found events, recall None without expected ones."""
    hits, misses, false_alarms = match(expected, found, window_s)
    detectors = sorted({*detectors, *(detector_of(e) for e in [*expected, *found])})
    counts = {}
    for name in detectors:
        hit = sum(detector_of(wanted) == name for wanted, _ in hits)
        missed = sum(detector_of(wanted) == name for wanted in misses)
        false = sum(detector_of(event) == name for event in false_alarms)
        counts[name] = {
            "hits": hit,
            "false_alarms": false,
            "misses": missed,
            "precision": ratio(hit, hit + false),
            "recall": ratio(hit, hit + missed),
        }
    return counts


def total(*counts):
    """Several count() results added up per detector."""
    summed = {}
    for result in counts:
        for name, values in result.items():
            entry = summed.setdefault(name, {"hits": 0, "false_alarms": 0, "misses": 0})
            for key in entry:
                entry[key] += values[key]
    for entry in summed.values():
        entry["precision"] = ratio(entry["hits"], entry["hits"] + entry["false_alarms"])
        entry["recall"] = ratio(entry["hits"], entry["hits"] + entry["misses"])
    return summed


def binomial_interval(n, p, level=0.99):
    """The central interval (low, high) holding a Binomial(n, p) count with
    probability at least level: low is the smallest k with P(X <= k) above
    (1 - level) / 2, high the smallest with P(X <= k) at least 1 minus that.
    Exact, from the probability of each count."""
    if p <= 0 or n == 0:
        return 0, 0
    if p >= 1:
        return n, n
    tail = (1 - level) / 2
    low, below = None, 0.0
    for k in range(n + 1):
        below += math.exp(
            math.lgamma(n + 1)
            - math.lgamma(k + 1)
            - math.lgamma(n - k + 1)
            + k * math.log(p)
            + (n - k) * math.log1p(-p)
        )
        if low is None and below > tail:
            low = k
        if below >= 1 - tail:
            return low, k
    return low, n


CAUSES = ("baseline-building code", "scoring code", "data or settings", "none")


def cause(a, b, c):
    """The likely cause of a wrong false-alarm rate from checks A (learning),
    B (true baseline) and C (end to end): True passed, False failed, None not
    available, which counts as passed."""
    for passed, name in zip((a, b, c), CAUSES):
        if passed is False:
            return name
    return CAUSES[-1]
