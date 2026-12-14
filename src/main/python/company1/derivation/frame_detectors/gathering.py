"""Live Gathering confirmation (FR-219 to FR-221, #874).

The shared runtime delivers complete normalised frames and commits this
adapter's state with its cursor. Group geometry stays in statistics.gathering;
this adapter owns Human eligibility, first observations and confirmation.
A Human track missing from a frame is held at its last observed position and
box until it ends or the camera resets (FR-377, #1217).
judge_group receives a group once at its confirming frame, scores its size
against the frame baseline (#878), decides it against the adapter's episodes (#880) and then learns it (#877).
Only groups at or above n_min_group refresh the episode they continue.
The episodes are committed with the state and kept through resets: they expire by t_gap only.
The adapter builds canonical events for publication by the shared runtime.
Publication needs enabled and learning needs learning_enabled; the adapter
runs while either is set (#1014).

The frame baseline keeps per camera only counts per group size in buckets of
local date and hour, in the committed state. A copy for readers goes under
BASELINE_DIR/<camera_id>/gathering/, written from committed state only and
never read back.
"""

import copy
import hashlib
import json
import logging
import math
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from company1.derivation.geometry import centre
from company1.statistics.gathering import (
    EPS,
    GatheringEpisodes,
    form_groups,
    gathering_event,
    group_definition,
    is_group_eligible,
    learning_enabled,
    score_group,
)

NAME = "gathering"
EVENT_FILES = ("gathering_frames.statistical.jsonl",)
EVENT_FILE_BY_TYPE = {"gathering": "gathering_frames.statistical.jsonl"}
# ADR 0021: more than 5 seconds without a valid frame is no data.
MAX_FRAME_GAP_SECONDS = 5
COPY_NAME = "frame.json"
MANIFEST_NAME = "frame.manifest.json"

log = logging.getLogger(__name__)


def _settings(configuration):
    """The settings a confirmation depends on: all but the saved version and
    learning_enabled, whose change alone keeps confirmations (#1014)."""
    return {
        key: value
        for key, value in configuration.items()
        if key not in ("version", "learning_enabled")
    }


def _hour_end(bucket, timezone):
    """UTC end of a local date/hour; both folds of a repeated hour end late."""
    start = datetime.fromisoformat(bucket["date"]).replace(
        hour=bucket["hour"], fold=1, tzinfo=ZoneInfo(timezone)
    )
    return start.astimezone(UTC) + timedelta(hours=1)


def _view(camera_id, baseline):
    """Hour-of-day sums of the retained buckets, for readers and the copy."""
    sample_counts = [0] * 24
    size_counts = [{} for _ in range(24)]
    for bucket in baseline["buckets"]:
        counts = size_counts[bucket["hour"]]
        for size, count in bucket["size_counts"].items():
            counts[size] = counts.get(size, 0) + count
            sample_counts[bucket["hour"]] += count
    return {
        "baseline_id": baseline["baseline_id"],
        "camera_id": camera_id,
        "timezone": baseline["timezone"],
        "input": "frame",
        **(
            {"group_definition": copy.deepcopy(baseline["group_definition"])}
            if "group_definition" in baseline
            else {}
        ),
        "sample_counts": sample_counts,
        "size_counts": size_counts,
        "buckets": sorted(
            copy.deepcopy(baseline["buckets"]),
            key=lambda bucket: (bucket["date"], bucket["hour"]),
        ),
    }


def baseline_period(baseline):
    """The UTC start of the oldest and end of the newest local hour retained
    in a frame baseline copy; (None, None) when it holds no bucket."""
    buckets = baseline["buckets"]
    if not buckets:
        return None, None
    timezone = baseline["timezone"]
    start = _hour_end(buckets[0], timezone) - timedelta(hours=1)
    return start, _hour_end(buckets[-1], timezone)


def read_frame_baseline_copy(baseline_dir, camera_id):
    """A consistent published copy; FileNotFoundError when there is none.

    The copy precedes its manifest. Reject a torn pair rather than comparing
    bytes not yet committed as a copy by the frame writer.
    """
    folder = Path(baseline_dir) / str(camera_id) / "gathering"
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
        raise ValueError(f"inconsistent Gathering frame baseline copy: {baseline_path}")
    return {
        "baseline": baseline,
        "manifest": manifest,
        "baseline_path": str(baseline_path),
        "manifest_path": str(manifest_path),
    }


class Gathering:
    def __init__(self):
        self.cameras = {}
        self.baselines = {}
        self.episodes = GatheringEpisodes()
        # The runtime commits each export before asking again, or restores the
        # committed state, so the previous export is committed at the next one.
        self.exported = None
        self.committed = []
        self.copied = {}
        # Cameras whose new version only changes learning_enabled (#1014)
        self.learning_only = set()

    def configuration(self, camera_id, store):
        """Use the camera's versioned Gathering settings (#882) while it
        publishes or learns (#1014).

        Notes a new version that only changes learning_enabled, so the
        runtime's config_version reset keeps the camera's confirmations.
        """
        saved = store.get(camera_id, NAME)
        if saved is None or not (saved["enabled"] or learning_enabled(saved)):
            return None
        camera = self.cameras.get(camera_id)
        if (
            camera is not None
            and camera["version"] != saved["version"]
            and camera.get("settings") == _settings(saved)
        ):
            self.learning_only.add(camera_id)
        else:
            self.learning_only.discard(camera_id)
        return saved

    def reset(self, camera_id, cause):
        """Clear only this camera's eligibility, evidence and intervals.

        The learned frame baseline is kept (ADR 0021), and so are the
        episodes, which expire by t_gap only (#880). A version that only
        changes learning_enabled clears nothing (#1014).
        """
        if cause == "config_version" and camera_id in self.learning_only:
            self.learning_only.discard(camera_id)
            return
        self.cameras.pop(camera_id, None)

    def rejected(self, camera_id, rejection):
        """An invalid frame cannot bridge a confirmation interval, and clears
        the held positions; first positions stay (#1217)."""
        if camera_id in self.cameras:
            self.cameras[camera_id]["groups"] = []
            self.cameras[camera_id]["held"] = {}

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
            "episodes": self.episodes.export_state(),
        }
        self.exported = copy.deepcopy(state)
        return state

    def restore_state(self, state):
        """Restore committed eligibility, progress, baselines and episodes.

        An empty state, or one without baselines, starts new baselines.
        """
        self.cameras = {
            entry["camera_id"]: copy.deepcopy(
                {key: value for key, value in entry.items() if key != "camera_id"}
            )
            for entry in state.get("cameras", [])
        }
        self.baselines = {
            entry["camera_id"]: copy.deepcopy(
                {
                    key: value
                    for key, value in entry.items()
                    if key not in ("camera_id", "comparison_required", "started_at")
                }
            )
            for entry in state.get("baselines", [])
        }
        self.episodes.restore_state(state.get("episodes", []))
        self.exported = None
        self.committed = copy.deepcopy(state.get("baselines", []))

    def baseline_snapshot(self, camera_id):
        """The camera's frame baseline as hour-of-day counts and its buckets."""
        return _view(camera_id, self.baselines[camera_id])

    def _baseline(self, camera_id, configuration, now):
        """The camera's baseline, replaced on a sample change, pruned at now.

        A bucket stays while its local hour ended at most learning_window_days
        before now, the latest frame time; equality is kept. While learning is
        disabled the baseline is frozen: neither replaced nor pruned. Without
        a compatible one, groups are scored against an empty baseline that is
        not kept, so they are insufficient (#1014).
        """
        timezone = configuration["timezone"]
        definition = group_definition(configuration)
        baseline = self.baselines.get(camera_id)
        compatible = (
            baseline is not None
            and baseline["timezone"] == timezone
            and {
                key: value
                for key, value in baseline.get("group_definition", definition).items()
                if key != "n_min_group"
            }
            == definition
        )
        if not learning_enabled(configuration):
            if compatible:
                return baseline
            return {"baseline_id": None, "timezone": timezone, "buckets": []}
        if not compatible:
            baseline = self.baselines[camera_id] = {
                "baseline_id": uuid.uuid4().hex,
                "timezone": timezone,
                "buckets": [],
            }
        baseline["group_definition"] = definition
        oldest = now - timedelta(days=configuration["learning_window_days"])
        baseline["buckets"] = [
            bucket
            for bucket in baseline["buckets"]
            if _hour_end(bucket, timezone) >= oldest
        ]
        return baseline

    def _publish_copies(self):
        """Write changed committed baselines; a failure retries next time."""
        from company1.derivation.watch import replace_snapshot

        root = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
        for entry in self.committed:
            camera_id = entry["camera_id"]
            view = _view(camera_id, entry)
            if self.copied.get(camera_id) == view:
                continue
            folder = root / str(camera_id) / "gathering"
            data = (json.dumps(view, indent=2, sort_keys=True) + "\n").encode()
            manifest = {
                "schema_version": 1,
                "baseline_id": view["baseline_id"],
                "camera_id": camera_id,
                "input": "frame",
                "timezone": view["timezone"],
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
                    "gathering: camera %s frame baseline copy failed, will retry",
                    camera_id,
                )
                continue
            self.copied[camera_id] = view

    def process(self, frame, configuration):
        camera_id = frame["camera_id"]
        if not configuration["enabled"] and not learning_enabled(configuration):
            self.reset(camera_id, "disabled")
            return []
        now = datetime.fromisoformat(frame["frame_time"])
        self._baseline(camera_id, configuration, now)
        camera = self.cameras.get(camera_id)
        if camera is not None:
            latest = datetime.fromisoformat(camera["latest"])
            if camera.get("settings") != _settings(configuration) or now < latest:
                self.reset(
                    camera_id, "config_version" if now >= latest else "backwards_time"
                )
            elif (now - latest).total_seconds() > MAX_FRAME_GAP_SECONDS:
                self.reset(camera_id, "missing_frames")
            elif camera["record_id"] == frame["record_id"]:
                return []
        camera = self.cameras.setdefault(
            camera_id, {"first_positions": {}, "groups": []}
        )
        camera.update(
            version=configuration["version"],
            settings=_settings(configuration),
            latest=frame["frame_time"],
            record_id=frame["record_id"],
        )
        self.episodes.expire(camera_id, now.timestamp(), t_gap=configuration["t_gap"])
        first = camera["first_positions"]
        # A Human track is present at its last observed position and box until
        # it ends, which removes it from this frame on (FR-377, #1217). A
        # checkpoint from before #1217 has no held positions.
        held = camera.setdefault("held", {})
        ended = set(frame["ended_track_ids"])
        observed = set()
        for detection in frame["detections"]:
            track_id = detection["object_track_id"]
            if track_id in ended:
                continue
            point = centre(detection["box"])
            if detection.get("class_type") == "Human":
                first.setdefault(track_id, list(point))
            if track_id in first and track_id not in observed:
                observed.add(track_id)
                held[track_id] = {"point": list(point), "box": dict(detection["box"])}
        for track_id in ended:
            first.pop(track_id, None)
            held.pop(track_id, None)
        positions = {track_id: tuple(h["point"]) for track_id, h in held.items()}
        boxes = {track_id: h["box"] for track_id, h in held.items()}

        radius = configuration["r_gather"]
        previous = {tuple(group["track_ids"]): group for group in camera["groups"]}
        active, events = [], []
        for candidate in form_groups(positions, r_gather=radius, n_min_group=2):
            if len(candidate.track_ids) >= configuration["n_min_group"]:
                self.episodes.refresh(
                    camera_id,
                    candidate.common_point,
                    now.timestamp(),
                    r_gather=radius,
                    t_gap=configuration["t_gap"],
                )
            members = candidate.track_ids
            group = previous.get(members)
            if group is not None and any(
                math.dist(positions[track_id], group["common_point"]) > radius + EPS
                for track_id in members
            ):
                group = None
            if group is None:
                group = {
                    "track_ids": list(members),
                    "common_point": list(candidate.common_point),
                    "since": frame["frame_time"],
                    "judged": False,
                }
            if not is_group_eligible(
                {track_id: first[track_id] for track_id in members},
                common_point=group["common_point"],
                r_gather=radius,
            ):
                continue
            duration = (now - datetime.fromisoformat(group["since"])).total_seconds()
            if not group["judged"] and duration >= configuration["t_confirm"]:
                confirmed = {
                    "camera_id": camera_id,
                    "moment": now.astimezone(UTC)
                    .isoformat(timespec="microseconds")
                    .replace("+00:00", "Z"),
                    "track_ids": list(members),
                    "size": len(members),
                    "common_point": list(group["common_point"]),
                    "bounding_box": {
                        "left": min(boxes[track_id]["left"] for track_id in members),
                        "top": min(boxes[track_id]["top"] for track_id in members),
                        "right": max(boxes[track_id]["right"] for track_id in members),
                        "bottom": max(
                            boxes[track_id]["bottom"] for track_id in members
                        ),
                    },
                }
                events.extend(self.judge_group(confirmed, configuration))
                if confirmed.get("publish") and confirmed["score"]["qualifies"]:
                    events.append(
                        gathering_event(
                            confirmed
                            | {
                                "schema_version": frame["schema_version"],
                                "config_version": configuration["version"],
                            }
                        )
                    )
                group["judged"] = True
            active.append(group)
        camera["groups"] = active
        return events

    def judge_group(self, group, configuration):
        """Confirmed-group handoff: score its size (#878), then learn it (#877).

        The score uses the frame baseline's sizes for the moment's local hour
        of day, before this group counts, and is kept in group["score"]. The
        size then counts once in the bucket of the moment's local date and
        hour. The episodes decide group["publish"] (#880). process then builds
        qualifying events with the frame and configuration versions (#881).
        """
        moment = datetime.fromisoformat(group["moment"])
        baseline = self._baseline(group["camera_id"], configuration, moment)
        local = moment.astimezone(ZoneInfo(baseline["timezone"]))
        date, hour = local.date().isoformat(), local.hour
        group["score"] = score_group(
            group,
            input="frame",
            baseline_id=baseline["baseline_id"],
            hour=hour,
            sizes=[
                int(size)
                for b in baseline["buckets"]
                if b["hour"] == hour
                for size, count in b["size_counts"].items()
                for _ in range(count)
            ],
            configuration=configuration,
        )
        group["publish_allowed"] = group["score"]["qualifies"]
        group["publish"] = False
        if group["size"] >= configuration["n_min_group"]:
            self.episodes.judge(group, configuration)
        if not learning_enabled(configuration):
            return []  # a frozen baseline keeps its counts (#1014)
        bucket = next(
            (b for b in baseline["buckets"] if (b["date"], b["hour"]) == (date, hour)),
            None,
        )
        if bucket is None:
            bucket = {"date": date, "hour": hour, "size_counts": {}}
            baseline["buckets"].append(bucket)
        size = str(group["size"])
        bucket["size_counts"][size] = bucket["size_counts"].get(size, 0) + 1
        return []


def create():
    return Gathering()
