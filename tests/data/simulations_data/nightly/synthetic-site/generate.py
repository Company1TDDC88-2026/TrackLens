"""Generate a seeded fictional site with labelled anomalies (#1196).

    python tests/data/simulations_data/nightly/synthetic-site/generate.py --out DIR
        [--seed 1] [--cameras 1] [--people-per-min 6] [--days 1]
        [--frame-rate 10] [--inject none | TYPE:SIZE,TYPE:SIZE,...]

Simulated people walk past fictional cameras. Each camera gets frame.v1
messages in DIR/frames/<camera_id>/ (the frame buffer's layout) and one
object_track message per person in DIR/raw/<host>/<topic>/ (the raw store's
layout), with matching ids and times, plus DIR/camera-<id>.json.
DIR/distributions.json holds the parameters of normal behaviour and the true
thresholds they give, and DIR/labels.json every injected anomaly. The output
depends only on this file and the options: the same seed and options give
byte-identical files. Labels come from what was injected, never from detector
settings or thresholds.
"""

import argparse
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import NormalDist

FIRST_DAY = datetime(2026, 10, 5, tzinfo=UTC)
TRACK_TOPIC = "com.axis.scene.object_track.v1"
FRAME_TOPIC = "com.axis.scene.frame.v1"
TRACK_DELAY_S = 0.3  # a track arrives after its end
FRAME_DELAY_S = 0.1  # a frame arrives after its frame_time
FRAME_FILE_S = 10  # the frame buffer starts a file every 10 s
IMAGE = {"width": 1280, "height": 720}
ASPECT = IMAGE["height"] / IMAGE["width"]
BOX_AREA = 0.01  # every person's box, so the ratio sets its height and width
PERCENTILE = 0.98
# Normal behaviour: one draw per group (ratio: per person)
DISTRIBUTIONS = {
    "duration_s": {"law": "lognormal", "mu": math.log(10), "sigma": 0.5},
    "speed_heights_per_s": {"law": "normal", "mean": 0.7, "sd": 0.1},
    "heading_deviation_degrees": {"law": "normal", "mean": 0, "sd": 5},
    "offset": {"law": "normal", "mean": 0, "sd": 0.03},
    "ratio": {"law": "normal", "mean": 2.5, "sd": 0.2},
    "group_extra_people": {"law": "poisson", "mean": 0.3},
}
WALKWAY = {"centre_x": 0.5, "centre_y": 0.7, "half_length": 0.4, "heading": 0}
GROUP_GAP = 0.06  # group members walk one behind the other
GRID = 10  # the forbidden zone's rows and columns
INJECT_TYPES = (
    "wrong_way",
    "long_dwell",
    "high_speed",
    "forbidden_zone",
    "man_down",
    "gathering",
    "overcrowding",
)
SLOT_S = 3600 / len(INJECT_TYPES)  # each type has its own part of every hour
MAN_DOWN_UPRIGHT_S, MAN_DOWN_LYING_S = 5, 30
STANDING_S = 60  # gathering and overcrowding
GATHERING_AT, GATHERING_RADIUS = (0.5, 0.7), 0.03
CROWD_AT = [(x / 10, y) for y in (0.55, 0.7, 0.85) for x in (1, 3, 5, 7, 9)]


def stamp(moment, digits=6):
    text = moment.isoformat(timespec="microseconds").replace("+00:00", "")
    return text[: len(text) - 6 + digits] + "Z"


def track_id(n, camera, part=0):
    """The track's id (part 0) and the id its frames use (part 1)."""
    return f"00000000-0000-4000-{8000 + camera:04d}-{2 * n + 1 + part:012d}"


def poisson_cdf(k, mean):
    return sum(math.exp(-mean) * mean**i / math.factorial(i) for i in range(k + 1))


def thresholds(people_per_min):
    """The true thresholds of normal behaviour, exactly from DISTRIBUTIONS."""
    d = DISTRIBUTIONS
    z = NormalDist().inv_cdf
    extra = d["group_extra_people"]["mean"]
    groups_per_s = people_per_min / 60 / (1 + extra)
    duration = d["duration_s"]
    # M/G/inf: the groups in view are Poisson with mean rate x mean duration,
    # and k groups hold k + Poisson(k x extra) people
    groups = groups_per_s * math.exp(duration["mu"] + duration["sigma"] ** 2 / 2)

    def people_cdf(n):
        return sum(
            math.exp(-groups)
            * groups**k
            / math.factorial(k)
            * (poisson_cdf(n - k, k * extra) if k else 1)
            for k in range(n + 1)
        )

    def smallest(cdf):
        n = 0
        while cdf(n) < PERCENTILE:
            n += 1
        return n

    return {
        "duration_s": math.exp(duration["mu"] + duration["sigma"] * z(PERCENTILE)),
        "speed_heights_per_s": d["speed_heights_per_s"]["mean"]
        + d["speed_heights_per_s"]["sd"] * z(PERCENTILE),
        # |deviation| and |offset|: P(|X| <= q) = 0.98
        "heading_deviation_degrees": d["heading_deviation_degrees"]["sd"]
        * z((1 + PERCENTILE) / 2),
        "offset": d["offset"]["sd"] * z((1 + PERCENTILE) / 2),
        # man down is the low tail
        "ratio": d["ratio"]["mean"] + d["ratio"]["sd"] * z(1 - PERCENTILE),
        "group_size": 1 + smallest(lambda n: poisson_cdf(n, extra)),
        "people_in_view": smallest(people_cdf),
    }


def forbidden_cells(limits):
    """The grid rows above every normal box centre at the 98th percentile:
    the offset band and the tilt a deviating walk adds at its far end."""
    tilt = WALKWAY["half_length"] * math.sin(
        math.radians(limits["heading_deviation_degrees"])
    )
    top = WALKWAY["centre_y"] - limits["offset"] - tilt
    rows = [row for row in range(GRID) if (row + 1) / GRID <= top]
    return [{"row": row, "column": column} for row in rows for column in range(GRID)]


def box_size(ratio):
    """Height and width of a BOX_AREA box whose pixel height/width is ratio."""
    height = math.sqrt(BOX_AREA * ratio / ASPECT)
    return height, BOX_AREA / height


def box(x, y, height, width):
    return {
        "bottom": round(y + height / 2, 4),
        "left": round(x - width / 2, 4),
        "right": round(x + width / 2, 4),
        "top": round(y - height / 2, 4),
    }


def walker(start, ticks, frame_rate, speed, deviation, offset, ratio, shift=0):
    """A person walking along the walkway, then standing until the end."""
    angle = math.radians(WALKWAY["heading"] + deviation)
    ux, uy = math.cos(angle), -math.sin(angle)  # image y grows downward
    height, width = box_size(ratio)
    cx = WALKWAY["centre_x"] + ux * shift
    cy = WALKWAY["centre_y"] - offset + uy * shift
    room = [WALKWAY["half_length"]]
    for u, c, half in ((ux, cx, width / 2), (uy, cy, height / 2)):
        if abs(u) > 1e-9:
            room.append(min(c - half, 1 - half - c) / abs(u))
    half_length = min(room)
    if half_length < 0:
        raise ValueError(f"a person at ({cx:.3f}, {cy:.3f}) is outside the image")
    pixels = math.hypot(ux * IMAGE["width"], uy * IMAGE["height"])
    step = speed * height * IMAGE["height"] / pixels / frame_rate
    return {
        "start": start,
        "ticks": ticks,
        "from": (cx - ux * half_length, cy - uy * half_length),
        "direction": (ux, uy),
        "step": step,
        "walk_ticks": 2 * half_length / step if step > 0 else 0,
        "size": (height, width),
    }


def stander(start, ticks, x, y, ratio):
    height, width = box_size(ratio)
    if not (width / 2 <= x <= 1 - width / 2 and height / 2 <= y <= 1 - height / 2):
        raise ValueError(f"a person at ({x:.3f}, {y:.3f}) is outside the image")
    return {
        "start": start,
        "ticks": ticks,
        "from": (x, y),
        "direction": (0, 0),
        "step": 0,
        "walk_ticks": 0,
        "size": (height, width),
    }


def position(person, k):
    """The person's box k ticks after their start."""
    walked = min(k, person["walk_ticks"]) * person["step"]
    (x, y), (ux, uy) = person["from"], person["direction"]
    height, width = person["size"]
    if k >= person.get("lying_from", math.inf):
        height, width = person["lying_size"]
    return box(x + ux * walked, y + uy * walked, height, width)


def poisson(rng, mean):
    """Knuth's method, from rng.random() only."""
    limit, k, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        k += 1
        product *= rng.random()
    return k


def ticks_of(seconds, frame_rate):
    return max(1, round(seconds * frame_rate))


def normal_people(rng, last_tick, frame_rate, people_per_min):
    """Groups arriving as a Poisson process, each with one draw of every
    distribution but the ratio; groups that end after the run are left out."""
    d = DISTRIBUTIONS
    extra = d["group_extra_people"]["mean"]
    groups_per_s = people_per_min / 60 / (1 + extra)
    people, t = [], rng.expovariate(groups_per_s)
    while t * frame_rate < last_tick:
        size = 1 + poisson(rng, extra)
        duration = rng.lognormvariate(d["duration_s"]["mu"], d["duration_s"]["sigma"])
        speed = rng.normalvariate(**params(d["speed_heights_per_s"]))
        deviation = rng.normalvariate(**params(d["heading_deviation_degrees"]))
        offset = rng.normalvariate(**params(d["offset"]))
        ratios = [rng.normalvariate(**params(d["ratio"])) for _ in range(size)]
        start = math.ceil(t * frame_rate)
        ticks = ticks_of(duration, frame_rate)
        if start + ticks <= last_tick:
            for member, ratio in enumerate(ratios):
                shift = GROUP_GAP * ((size - 1) / 2 - member)
                people.append(
                    walker(
                        start, ticks, frame_rate, speed, deviation, offset, ratio, shift
                    )
                )
        t += rng.expovariate(groups_per_s)
    return people


def params(distribution):
    return {"mu": distribution["mean"], "sigma": distribution["sd"]}


def injected(kind, size, start, rng, frame_rate, limits):
    """(people, value) for one anomaly of kind and size. Everything not
    injected is a normal draw; injected walkers keep to the walkway's centre
    line and heading unless their anomaly moves them off it."""
    d = DISTRIBUTIONS
    duration = rng.lognormvariate(d["duration_s"]["mu"], d["duration_s"]["sigma"])
    speed = rng.normalvariate(**params(d["speed_heights_per_s"]))
    ratio = rng.normalvariate(**params(d["ratio"]))
    deviation = offset = 0
    if kind in ("gathering", "overcrowding"):
        key = "group_size" if kind == "gathering" else "people_in_view"
        value = math.ceil(size * limits[key])
        ticks = ticks_of(STANDING_S, frame_rate)
        if kind == "gathering":
            places = [
                (
                    GATHERING_AT[0]
                    + GATHERING_RADIUS * math.cos(2 * math.pi * i / value),
                    GATHERING_AT[1]
                    + GATHERING_RADIUS * math.sin(2 * math.pi * i / value),
                )
                for i in range(value)
            ]
        elif value > len(CROWD_AT):
            raise ValueError(
                f"overcrowding:{size:g} needs {value} people, more than {len(CROWD_AT)}"
            )
        else:
            places = CROWD_AT[:value]
        ratios = [rng.normalvariate(**params(d["ratio"])) for _ in places]
        return [
            stander(start, ticks, x, y, r) for (x, y), r in zip(places, ratios)
        ], value
    if kind == "wrong_way":
        value = min(size * limits["heading_deviation_degrees"], 180)
        deviation = value * rng.choice((-1, 1))
    elif kind == "long_dwell":
        value = duration = size * limits["duration_s"]
    elif kind == "high_speed":
        value = speed = size * limits["speed_heights_per_s"]
    elif kind == "forbidden_zone":
        value = offset = size * limits["offset"]
    else:  # man_down
        value = limits["ratio"] / size
        duration = MAN_DOWN_UPRIGHT_S + MAN_DOWN_LYING_S
    person = walker(
        start,
        ticks_of(duration, frame_rate),
        frame_rate,
        speed,
        deviation,
        offset,
        ratio,
    )
    if kind == "man_down":
        upright = ticks_of(MAN_DOWN_UPRIGHT_S, frame_rate)
        person["walk_ticks"] = min(person["walk_ticks"], upright)
        person["lying_from"] = upright
        person["lying_size"] = box_size(value)
        at = position(person, upright)
        height, width = person["lying_size"]
        x, y = (at["left"] + at["right"]) / 2, (at["top"] + at["bottom"]) / 2
        if not (width / 2 <= x <= 1 - width / 2 and height / 2 <= y <= 1 - height / 2):
            raise ValueError(f"man_down:{size:g} lies outside the image")
    return [person], value


def injections(rng, inject, last_tick, frame_rate, limits):
    """Each injected type once per whole hour of the run, at a seeded time in
    its own part of the hour. Gives (people, labels without ids)."""
    people, labels = [], []
    for hour in range(int(last_tick / frame_rate // 3600)):
        for kind, size in inject:
            slot = hour * 3600 + INJECT_TYPES.index(kind) * SLOT_S
            start = math.ceil((slot + rng.uniform(0, SLOT_S / 2)) * frame_rate)
            added, value = injected(kind, size, start, rng, frame_rate, limits)
            end = max(person["start"] + person["ticks"] for person in added)
            if end > last_tick:
                raise ValueError(f"{kind}:{size:g} does not end before the run")
            people += added
            labels.append((kind, size, value, added))
    return people, labels


def moment(tick, frame_rate):
    return FIRST_DAY + timedelta(microseconds=round(tick * 1_000_000 / frame_rate))


def track(person, frame_rate):
    start = moment(person["start"], frame_rate)
    end = moment(person["start"] + person["ticks"], frame_rate)
    path = [
        {
            "bounding_box": position(person, k),
            "timestamp": stamp(moment(person["start"] + k, frame_rate)),
        }
        for k in range(person["ticks"] + 1)
    ]
    return {
        "jsonrpc": "2.0",
        "method": "data-hub_v1:topicSample",
        "params": {
            "topic": TRACK_TOPIC,
            "timestamp": stamp(end + timedelta(seconds=TRACK_DELAY_S), 3),
            "data": {
                "channel_id": 1,
                "classes": [{"type": "Human", "score": 0.9}],
                "duration": round((end - start).total_seconds(), 6),
                "end_time": stamp(end),
                "id": person["id"],
                "parts": [{"object_track_id": person["part"]}],
                "path": path,
                "start_time": stamp(start),
            },
        },
    }


def frame(tick, frame_rate, detections, ended):
    at = moment(tick, frame_rate)
    data = {"channel_id": 1}
    if detections:
        data["detections"] = detections
    data["timestamp"] = stamp(at)
    if ended:
        data["track_events"] = [
            {"type": "TrackEnded", "object_track_id": part} for part in ended
        ]
    return {
        "jsonrpc": "2.0",
        "method": "data-hub_v1:topicSample",
        "params": {
            "data": data,
            "instance": {"channel_id": 1},
            "isHistorical": False,
            "subscriptionId": "subscription0",
            "timestamp": stamp(at + timedelta(seconds=FRAME_DELAY_S), 3),
            "topic": FRAME_TOPIC,
        },
    }


def line(message):
    return json.dumps(message, separators=(",", ":")) + "\n"


def write_frames(folder, people, ticks, frame_rate):
    """One frame per tick, in 10 s files named by the first frame's arrival,
    as company1.ingestion.frame_buffer.append names them."""
    folder.mkdir(parents=True)
    by_start = sorted(people, key=lambda person: (person["start"], person["id"]))
    active, ending, next_person = [], {}, 0
    name, started, lines = None, None, []
    for tick in range(ticks):
        while next_person < len(by_start) and by_start[next_person]["start"] == tick:
            active.append(by_start[next_person])
            next_person += 1
        detections = [
            {
                "bounding_box": position(person, tick - person["start"]),
                "class": {"type": "Human", "score": 0.9},
                "object_track_id": person["part"],
            }
            for person in active
        ]
        message = frame(tick, frame_rate, detections, ending.pop(tick, []))
        for person in [p for p in active if p["start"] + p["ticks"] == tick]:
            active.remove(person)
            ending[tick + 1] = ending.get(tick + 1, []) + [person["part"]]
        arrival = moment(tick, frame_rate) + timedelta(seconds=FRAME_DELAY_S)
        if started is None or (arrival - started).total_seconds() >= FRAME_FILE_S:
            if lines:
                (folder / name).write_text("".join(lines))
            started, lines = arrival, []
            name = arrival.strftime("%Y%m%dT%H%M%S.%fZ.jsonl")
        lines.append(line(message))
    if lines:
        (folder / name).write_text("".join(lines))


def write_tracks(folder, people, frame_rate):
    """One object_track per person, in hour files by arrival time. A track
    arrives TRACK_DELAY_S after its end, so end order is arrival order; one
    message at a time keeps long runs out of memory."""
    folder.mkdir(parents=True)
    by_end = sorted(
        people, key=lambda person: (person["start"] + person["ticks"], person["id"])
    )
    name, lines = None, []
    for person in by_end:
        message = track(person, frame_rate)
        hour = f"{message['params']['timestamp'][:13]}.jsonl"
        if hour != name:
            if lines:
                (folder / name).write_text("".join(lines))
            name, lines = hour, []
        lines.append(line(message))
    if lines:
        (folder / name).write_text("".join(lines))


def camera_config(camera_id):
    return {
        "version": "synthetic-site-v1",
        "camera_id": camera_id,
        "host": f"synthetic-site-{camera_id}.invalid",
        "channel_id": 1,
        "capture_topics": [FRAME_TOPIC, TRACK_TOPIC],
        "image": IMAGE,
        "zones": [
            {
                "zone_id": "whole_frame",
                "polygon": [[0, 0], [1, 0], [1, 1], [0, 1]],
                "intended_direction_degrees": WALKWAY["heading"],
                "direction_tolerance_degrees": 45,
            }
        ],
        "thresholds": {"min_track_duration_s": 1.0, "wrong_way_min_distance": 0.1},
    }


def generate(
    out,
    seed=1,
    cameras=1,
    people_per_min=6,
    days=1,
    frame_rate=10,
    inject=(),
):
    ticks = int(days * 86400 * frame_rate)
    limits = thresholds(people_per_min)
    labels = []
    sites = []
    for camera in range(cameras):  # build everything before writing anything
        normal = normal_people(
            random.Random(f"{seed}-{camera}-normal"),
            ticks - 1,
            frame_rate,
            people_per_min,
        )
        added, found = injections(
            random.Random(f"{seed}-{camera}-inject"),
            inject,
            ticks - 1,
            frame_rate,
            limits,
        )
        sites.append((camera, normal + added, found))
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"--out {out} is not empty")
    for camera, people, found in sites:
        camera_id = camera + 1
        config = camera_config(camera_id)
        people.sort(key=lambda person: person["start"])  # stable: normal first
        for n, person in enumerate(people):
            person["id"] = track_id(n, camera)
            person["part"] = track_id(n, camera, part=1)
        for kind, size, value, added in found:
            labels.append(
                {
                    "camera_id": camera_id,
                    "type": kind,
                    "size": size,
                    "value": value,
                    "track_ids": [person["id"] for person in added],
                    "start": stamp(moment(added[0]["start"], frame_rate)),
                    "end": stamp(
                        moment(
                            max(person["start"] + person["ticks"] for person in added),
                            frame_rate,
                        )
                    ),
                }
            )
        write_frames(out / "frames" / str(camera_id), people, ticks, frame_rate)
        write_tracks(out / "raw" / config["host"] / TRACK_TOPIC, people, frame_rate)
        (out / f"camera-{camera_id}.json").write_text(
            json.dumps(config, indent=2) + "\n"
        )
    distributions = {
        "percentile": PERCENTILE,
        "people_per_min": people_per_min,
        "frame_rate": frame_rate,
        "image": IMAGE,
        "box_area": BOX_AREA,
        "walkway": {**WALKWAY, "group_gap": GROUP_GAP},
        "distributions": DISTRIBUTIONS,
        "thresholds": limits,
        "forbidden_zone": {
            "grid_resolution": {"rows": GRID, "columns": GRID},
            "cells": forbidden_cells(limits),
        },
        "anomalies": {
            "man_down_upright_s": MAN_DOWN_UPRIGHT_S,
            "man_down_lying_s": MAN_DOWN_LYING_S,
            "standing_s": STANDING_S,
        },
    }
    (out / "distributions.json").write_text(json.dumps(distributions, indent=2) + "\n")
    (out / "labels.json").write_text(json.dumps(labels, indent=2) + "\n")


def positive(kind):
    """An argparse type: a finite number above zero, or exit code 2."""

    def parse(text):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
        if not (math.isfinite(value) and value > 0):
            raise argparse.ArgumentTypeError(
                f"must be a finite number above zero: {text!r}"
            )
        return value

    return parse


def anomalies(text):
    """An argparse type: none, or TYPE:SIZE,... with each type at most once."""
    if text == "none":
        return ()
    parsed = []
    for item in text.split(","):
        kind, _, size = item.partition(":")
        if kind not in INJECT_TYPES:
            raise argparse.ArgumentTypeError(
                f"unknown anomaly {kind!r}, not one of {', '.join(INJECT_TYPES)}"
            )
        if kind in dict(parsed):
            raise argparse.ArgumentTypeError(f"{kind} is listed twice")
        parsed.append((kind, positive(float)(size)))
    return tuple(parsed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cameras", type=positive(int), default=1)
    parser.add_argument("--people-per-min", type=positive(float), default=6)
    parser.add_argument("--days", type=positive(float), default=1)
    parser.add_argument("--frame-rate", type=positive(float), default=10)
    parser.add_argument("--inject", type=anomalies, default=())
    args = parser.parse_args()
    try:
        generate(
            args.out,
            args.seed,
            args.cameras,
            args.people_per_min,
            args.days,
            args.frame_rate,
            args.inject,
        )
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
