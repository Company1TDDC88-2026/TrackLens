"""Sudden scatter candidates and speeds on frames (#1218, ADR 0021).

The shared runtime delivers complete normalised frames and commits this
adapter's state with its cursor. Candidate geometry and the speed
measurement stay in statistics.sudden_scatter; this adapter owns the Human
latch, held positions (FR-299), each track's recent detections and the
judgement time. A candidate of two or more members is judged once at the
first frame at or after its origin moment + t_window (FR-304), and handed
to judge_candidate with its speeds in body heights per second, its members
moving away and its two values (FR-297, FR-301, FR-302): the size value is
the number of members moving away, the speed value the n_min_scatter-th
largest speed increase among them. The adapter runs for every camera, also
while its events are disabled, because Sudden scatter learns while disabled.

judge_candidate ranks both values against the frame baseline (FR-306,
FR-308, FR-309) and then learns them (FR-305, #1219). A candidate with at
least n_min_scatter members moving away qualifies when either rank reaches
scatter_percentile (FR-307). Qualifying, non-repeated candidates become
canonical events (#1220); the runtime commits their payloads before
publishing the adapter's own file. The frame baseline keeps per camera
counts per candidate size and size value (buckets) and per candidate size
and speed value rounded to SPEED_STEP (speed_buckets), in buckets of local
date and hour, in the committed state. A copy of both distributions for
readers goes under BASELINE_DIR/<camera_id>/sudden_scatter/, written from
committed state only and never read back.
"""

import copy
import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from company1.derivation.frame_detectors.gathering import _hour_end
from company1.derivation.geometry import centre
from company1.rules.config import load_defaults
from company1.statistics.sudden_scatter import (
    CandidateTracker,
    is_moving_away,
    is_repeat,
    kth_speed_increase,
    path_box,
    path_speeds,
    round_to_step,
    scatter_event,
    score_candidate,
    score_speed,
)

NAME = "sudden_scatter"
EVENT_FILES = ("sudden_scatter_frames.statistical.jsonl",)
EVENT_FILE_BY_TYPE = {"sudden_scatter": "sudden_scatter_frames.statistical.jsonl"}
# ADR 0021: more than 5 seconds without a valid frame is no data.
MAX_FRAME_GAP_SECONDS = 5
# FR-300: a candidate origin is two or more tracks; n_min_scatter applies
# only to scoring.
MIN_MEMBERS = 2
# FR-324: the settings that change what a sample means, with timezone.
SAMPLE_SETTINGS = ("r_origin", "t_window", "speed_floor")
# FR-305: speed values are learned rounded to this step, in body heights/s.
SPEED_STEP = 0.1
COPY_NAME = "frame.json"
MANIFEST_NAME = "frame.manifest.json"

log = logging.getLogger(__name__)


def _ranked_values(buckets, hour, n_min_scatter):
    """The values of candidates of at least n_min_scatter members in the
    buckets for the local hour of day, once per count."""
    return [
        float(value)
        for bucket in buckets
        if bucket["hour"] == hour
        for size, counts in bucket["counts"].items()
        if int(size) >= n_min_scatter
        for value, count in counts.items()
        for _ in range(count)
    ]


def _learn(buckets, date, hour, size, value):
    """Count one candidate at (size, value) in the date and hour bucket."""
    bucket = next(
        (b for b in buckets if (b["date"], b["hour"]) == (date, hour)),
        None,
    )
    if bucket is None:
        bucket = {"date": date, "hour": hour, "counts": {}}
        buckets.append(bucket)
    counts = bucket["counts"].setdefault(str(size), {})
    counts[value] = counts.get(value, 0) + 1


def _new_camera():
    return {"tracks": {}, "candidates": [], "closed": []}


def _view(camera_id, baseline):
    """Hour-of-day sums of the retained buckets, for readers and the copy."""
    sample_counts = [0] * 24
    value_counts = [{} for _ in range(24)]
    for bucket in baseline["buckets"]:
        hour = bucket["hour"]
        for size, values in bucket["counts"].items():
            counts = value_counts[hour].setdefault(size, {})
            for value, count in values.items():
                counts[value] = counts.get(value, 0) + count
                sample_counts[hour] += count
    view = {
        "baseline_id": baseline["baseline_id"],
        "camera_id": camera_id,
        "timezone": baseline["timezone"],
        "input": "frame",
        "learning_window_days": baseline["learning_window_days"],
        "sample_counts": sample_counts,
        "value_counts": value_counts,
        "definition": copy.deepcopy(baseline["definition"]),
        "buckets": sorted(
            copy.deepcopy(baseline["buckets"]),
            key=lambda bucket: (bucket["date"], bucket["hour"]),
        ),
    }
    # Pre-#1231 checkpoints have sizes only. Keep that absence explicit so
    # publishing cannot block the existing sample-definition reset on input.
    if "speed_buckets" in baseline:
        view["speed_buckets"] = copy.deepcopy(baseline["speed_buckets"])
    return view


def read_frame_baseline_copy(baseline_dir, camera_id):
    """A consistent published copy; FileNotFoundError when there is none.

    The copy precedes its manifest. Reject a torn pair rather than comparing
    bytes not yet committed as a copy by the frame writer.
    """
    folder = Path(baseline_dir) / str(camera_id) / NAME
    baseline_path, manifest_path = folder / COPY_NAME, folder / MANIFEST_NAME
    data = baseline_path.read_bytes()
    baseline = json.loads(data)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        hashlib.sha256(data).hexdigest() != manifest["baseline_sha256"]
        or baseline["baseline_id"] != manifest["baseline_id"]
        or baseline["camera_id"] != camera_id
        or manifest["camera_id"] != camera_id
        or baseline["timezone"] != manifest["timezone"]
    ):
        raise ValueError(
            f"inconsistent Sudden scatter frame baseline copy: {baseline_path}"
        )
    return {
        "baseline": baseline,
        "manifest": manifest,
        "baseline_path": str(baseline_path),
        "manifest_path": str(manifest_path),
    }


class SuddenScatter:
    def __init__(self):
        self.cameras = {}
        self.baselines = {}
        self.reported = []
        # The runtime commits each export before asking again, or restores the
        # committed state, so the previous export is committed at the next one.
        self.exported = None
        self.committed = []
        self.copied = {}

    def configuration(self, camera_id, store):
        """The camera's saved settings, or the defaults with their version.

        Never None: candidates are judged whether enabled is true or false.
        """
        saved = store.get(camera_id, NAME)
        if saved is not None:
            return saved
        defaults = load_defaults(NAME)
        values = {
            name: entry["default"] for name, entry in defaults["settings"].items()
        }
        content = json.dumps(defaults, sort_keys=True).encode()
        values["version"] = hashlib.sha256(content).hexdigest()[:16]
        return values

    def reset(self, camera_id, cause):
        """Clear the camera's candidates, held tracks and positions.

        The learned frame baseline is kept (ADR 0021): only a change of its
        sample settings replaces it (FR-324)."""
        self.cameras.pop(camera_id, None)

    def rejected(self, camera_id, rejection):
        """An invalid frame ends the open candidates without closing them.
        Closed candidates, the tracks they need and the baseline stay."""
        if camera_id in self.cameras:
            self.cameras[camera_id]["candidates"] = []

    def export_state(self):
        """JSON state, detached from subsequent processing and runtime rollback.

        Publishes the baseline copies of the previously exported, now
        committed, state first.
        """
        if self.exported is not None:
            self.committed = self.exported["baselines"]
        self._publish_copies()
        state = {
            "cameras": [
                {"camera_id": camera_id, **copy.deepcopy(camera)}
                for camera_id, camera in sorted(self.cameras.items())
            ],
            "baselines": [
                {"camera_id": camera_id, **copy.deepcopy(baseline)}
                for camera_id, baseline in sorted(self.baselines.items())
            ],
            "reported": copy.deepcopy(self.reported),
        }
        self.exported = copy.deepcopy(state)
        return state

    def restore_state(self, state):
        """Restore committed cameras and baselines; an empty state, or one
        from before #1219 without baselines, starts new baselines."""
        self.cameras = {
            entry["camera_id"]: copy.deepcopy(
                {key: value for key, value in entry.items() if key != "camera_id"}
            )
            for entry in state.get("cameras", [])
        }
        self.baselines = {
            entry["camera_id"]: copy.deepcopy(
                {key: value for key, value in entry.items() if key != "camera_id"}
            )
            for entry in state.get("baselines", [])
        }
        self.exported = None
        self.committed = copy.deepcopy(state.get("baselines", []))
        self.reported = copy.deepcopy(state.get("reported", []))

    def baseline_snapshot(self, camera_id):
        """The camera's frame baseline as hour-of-day counts and its buckets."""
        return _view(camera_id, self.baselines[camera_id])

    def _baseline(self, camera_id, configuration, now):
        """The camera's baseline, replaced on a sample change, pruned at now.

        A change of r_origin, t_window, speed_floor or timezone starts an
        empty baseline with a new baseline_id (FR-324); other changes keep it
        (FR-380). A state saved with a_min, before speed_floor replaced it,
        therefore starts again. A bucket stays while its local hour ended at
        most learning_window_days before now, equality kept, as Gathering's
        (FR-379). Sudden scatter learns while disabled, so the baseline is
        never frozen.
        """
        timezone = configuration["timezone"]
        definition = {key: configuration[key] for key in SAMPLE_SETTINGS}
        baseline = self.baselines.get(camera_id)
        if (
            baseline is None
            or baseline["timezone"] != timezone
            or baseline["definition"] != definition
        ):
            baseline = self.baselines[camera_id] = {
                "baseline_id": uuid.uuid4().hex,
                "timezone": timezone,
                "definition": definition,
                "buckets": [],
                "speed_buckets": [],
            }
        baseline["learning_window_days"] = configuration["learning_window_days"]
        oldest = now - timedelta(days=configuration["learning_window_days"])
        for key in ("buckets", "speed_buckets"):
            baseline[key] = [
                bucket
                for bucket in baseline[key]
                if _hour_end(bucket, timezone) >= oldest
            ]
        return baseline

    def _publish_copies(self):
        """Write changed committed baselines; a failure retries next time.

        Only frame.json and frame.manifest.json are written, so the
        completed-track baseline files in the same folder stay as they are.
        """
        from company1.derivation.watch import replace_snapshot

        root = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
        for entry in self.committed:
            camera_id = entry["camera_id"]
            view = _view(camera_id, entry)
            if self.copied.get(camera_id) == view:
                continue
            folder = root / str(camera_id) / NAME
            data = (json.dumps(view, indent=2, sort_keys=True) + "\n").encode()
            manifest = {
                "schema_version": 1,
                "baseline_id": view["baseline_id"],
                "camera_id": camera_id,
                "input": "frame",
                "timezone": view["timezone"],
                "learning_window_days": view["learning_window_days"],
                "baseline_sha256": hashlib.sha256(data).hexdigest(),
            }
            try:
                folder.mkdir(parents=True, exist_ok=True)
                replace_snapshot(folder / COPY_NAME, data)
                replace_snapshot(
                    folder / MANIFEST_NAME,
                    (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(),
                )
            except OSError:
                log.exception(
                    "sudden_scatter: camera %s frame baseline copy failed, will retry",
                    camera_id,
                )
                continue
            self.copied[camera_id] = view

    def process(self, frame, configuration):
        camera_id = frame["camera_id"]
        now = datetime.fromisoformat(frame["frame_time"])
        self._baseline(camera_id, configuration, now)
        camera = self.cameras.get(camera_id)
        if camera is not None:
            latest = datetime.fromisoformat(camera["latest"])
            if now < latest:
                self.reset(camera_id, "backwards_time")
            elif (now - latest).total_seconds() > MAX_FRAME_GAP_SECONDS:
                self.reset(camera_id, "missing_frames")
            elif camera["record_id"] == frame["record_id"]:
                return []
        camera = self.cameras.setdefault(camera_id, _new_camera())
        camera.update(latest=frame["frame_time"], record_id=frame["record_id"])

        # Human latch: a track counts from its first Human observation on,
        # whatever its later class.
        tracks = camera["tracks"]
        detected = set()
        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            if track_id not in tracks:
                if detection.get("class_type") != "Human":
                    continue
                tracks[track_id] = {"path": [], "ended": False}
            if track_id not in detected:
                detected.add(track_id)
                tracks[track_id]["path"].append(
                    {"t": frame["frame_time"], "box": copy.deepcopy(detection["box"])}
                )
        ended = set(frame["ended_track_ids"]) & set(tracks)
        for track_id in ended:
            tracks[track_id]["ended"] = True

        # FR-299: a track is present at its last position until it ends.
        positions = {
            track_id: centre(track["path"][-1]["box"])
            for track_id, track in tracks.items()
            if track_id in detected or not track["ended"]
        }
        tracker = CandidateTracker(configuration | {"n_min_scatter": MIN_MEMBERS})
        tracker.restore_state(camera_id, camera["candidates"])
        closed = tracker.observe(camera_id, now, positions)
        if ended & detected:
            closed += tracker.observe(
                camera_id,
                now,
                {key: point for key, point in positions.items() if key not in ended},
            )
        camera["candidates"] = tracker.export_state(camera_id)
        camera["closed"] += [
            {
                "moment": candidate["moment"],
                "origin": list(candidate["origin"]),
                "track_ids": sorted(candidate["track_ids"]),
            }
            for candidate in closed
        ]

        events = []
        window = timedelta(seconds=configuration["t_window"])
        waiting = []
        for candidate in camera["closed"]:
            if datetime.fromisoformat(candidate["moment"]) + window > now:
                waiting.append(candidate)
            else:
                events.extend(
                    self.judge_candidate(
                        self._judged(
                            camera_id, candidate, tracks, frame, configuration
                        ),
                        configuration,
                    )
                )
        camera["closed"] = waiting
        self._prune(camera, now, window)
        return events

    def _judged(self, camera_id, candidate, tracks, frame, configuration):
        """The judged candidate: speeds in body heights per second, members
        moving away, their number as value and the n_min_scatter-th largest
        speed increase among them as speed_value (FR-297, FR-301, FR-302,
        FR-367 to FR-369), from each member's actual detections."""
        moment = datetime.fromisoformat(candidate["moment"])
        speeds, away = {}, []
        for track_id in candidate["track_ids"]:
            path = tracks[track_id]["path"]
            speeds[track_id] = path_speeds(
                path, moment, configuration["t_window"], frame["image"]
            )
            if is_moving_away(
                path,
                speeds[track_id],
                moment,
                candidate["origin"],
                configuration,
                frame["image"],
            ):
                away.append(track_id)
        return {
            "camera_id": camera_id,
            "moment": candidate["moment"],
            "origin": list(candidate["origin"]),
            "track_ids": list(candidate["track_ids"]),
            "size": len(candidate["track_ids"]),
            "accelerating_track_ids": away,
            "value": len(away),
            "speed_value": kth_speed_increase(
                [
                    speeds[track_id]["after"] - speeds[track_id]["before"]
                    for track_id in away
                ],
                configuration["n_min_scatter"],
            ),
            "speeds": speeds,
            "track_boxes": {
                track_id: path_box(tracks[track_id]["path"], moment)
                for track_id in away
            },
            "schema_version": frame["schema_version"],
            "config_version": configuration["version"],
        }

    def _prune(self, camera, now, window):
        """Keep t_window before the oldest open candidate, and no older
        detections than the last one before that, which a movement crossing
        the window's start needs (FR-367)."""
        moments = [
            datetime.fromisoformat(candidate["last"])
            for candidate in camera["candidates"]
        ] + [
            datetime.fromisoformat(candidate["moment"])
            for candidate in camera["closed"]
        ]
        cutoff = min(moments, default=now) - window
        needed = {
            track_id
            for candidate in camera["candidates"] + camera["closed"]
            for track_id in candidate["track_ids"]
        }
        tracks = camera["tracks"]
        for track_id in list(tracks):
            track = tracks[track_id]
            if track["ended"] and track_id not in needed:
                del tracks[track_id]
                continue
            path = track["path"]
            keep = 0
            while keep + 1 < len(path) and (
                datetime.fromisoformat(path[keep + 1]["t"]) <= cutoff
            ):
                keep += 1
            del path[:keep]

    def judge_candidate(self, candidate, configuration):
        """Judged-candidate handoff: score its values, then learn them (#1219).

        The size value is ranked among the size values, and the speed value,
        rounded to SPEED_STEP, among the speed values, of candidates of at
        least n_min_scatter members in the baseline's buckets for the
        moment's local hour of day, before this candidate counts (FR-306,
        FR-308, FR-309). The decisions are kept in candidate["score"] and
        candidate["speed_score"]. A candidate qualifies when at least
        n_min_scatter members move away and either rank reaches
        scatter_percentile (FR-307). The candidate then counts once at
        (size, value) and (size, speed value) in the buckets of the moment's
        local date and hour (FR-305).
        """
        moment = datetime.fromisoformat(candidate["moment"])
        baseline = self._baseline(candidate["camera_id"], configuration, moment)
        local = moment.astimezone(ZoneInfo(baseline["timezone"]))
        date, hour = local.date().isoformat(), local.hour
        n_min_scatter = configuration["n_min_scatter"]
        speed_key = round_to_step(candidate["speed_value"], SPEED_STEP)
        baselines = {
            (candidate["camera_id"], hour): {
                "baseline_id": baseline["baseline_id"],
                "sizes": _ranked_values(baseline["buckets"], hour, n_min_scatter),
                "speeds": _ranked_values(
                    baseline["speed_buckets"], hour, n_min_scatter
                ),
            }
        }
        values = candidate | {
            "scatter_size": candidate["value"],
            "scatter_speed": float(speed_key),
        }
        size = candidate["score"] = score_candidate(values, baselines, configuration)
        speed = candidate["speed_score"] = score_speed(values, baselines, configuration)
        _learn(
            baseline["buckets"], date, hour, candidate["size"], str(candidate["value"])
        )
        _learn(baseline["speed_buckets"], date, hour, candidate["size"], speed_key)
        if not (speed["qualifies"] or size["qualifies"]) or is_repeat(
            candidate, self.reported, configuration
        ):
            return []
        # FR-313: the speed rank names the event when both ranks qualify.
        ranked = speed if speed["qualifies"] else size
        event = scatter_event(
            candidate
            | {
                "baseline_id": baseline["baseline_id"],
                "anomaly": {
                    "feature_name": "scatter_speed"
                    if speed["qualifies"]
                    else "scatter_size",
                    "value": ranked["scatter_speed"]
                    if speed["qualifies"]
                    else ranked["scatter_size"],
                    "unit": "body heights per second"
                    if speed["qualifies"]
                    else "people",
                    "triggered_by": "speed_and_size"
                    if speed["qualifies"] and size["qualifies"]
                    else "speed"
                    if speed["qualifies"]
                    else "size",
                    "percentile_rank": ranked["percentile_rank"],
                    "threshold": ranked["scatter_percentile"],
                    "baseline_id": baseline["baseline_id"],
                    "n": ranked["sample_count"],
                },
            }
        )
        self.reported.append(
            {
                "camera_id": candidate["camera_id"],
                "moment": candidate["moment"],
                "origin": list(candidate["origin"]),
            }
        )
        return [event]


def create():
    return SuddenScatter()
