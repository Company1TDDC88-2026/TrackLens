"""Geometry shared by the detectors, and the hash CT3 uses for baseline ids.

Angles: 0 = right, 90 = up the image, 180 = left, 270 = down.

The zone detector that lived here was removed in #158: it read raw
object_track.v1 messages, and nothing has called it since the watcher switched
to the configured grid rule (#172). Event ids come from company1.store.event_id.
"""

import hashlib
import math


def centre(box):
    return (box["left"] + box["right"]) / 2, (box["top"] + box["bottom"]) / 2


def heading(a, b):
    # image y grows downward, so flip it to get 90 = up
    return math.degrees(math.atan2(a[1] - b[1], b[0] - a[0])) % 360


def event_id(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16]
