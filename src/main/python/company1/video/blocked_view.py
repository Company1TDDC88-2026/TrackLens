"""Sample live buffers and publish Blocked camera view episodes (ADR 0024)."""

import argparse
import hashlib
import json
import logging
import os
import signal
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import Event

from company1.rules.blocked_view_calibration import (
    read_json,
    request_path,
    status_path,
    write_json,
)
from company1.store.event_id import event_id

from . import segments

EVENT_TYPE = "blocked_view"
EVENT_FILE = "blocked_view.rule.jsonl"
EVENT_SCHEMA_VERSION = 1
RECOVERY_SAMPLES = 3
SAMPLE_INTERVAL_SECONDS = 2
MAX_SEGMENT_AGE_SECONDS = 4
MAX_SAMPLE_GAP_SECONDS = 4

WIDTH, HEIGHT = 64, 36
COLUMNS, ROWS = 4, 3
REGION_WIDTH, REGION_HEIGHT = WIDTH // COLUMNS, HEIGHT // ROWS
REFERENCE_SAMPLES = 15
MIN_EDGE_DIFFERENCE = 24
MIN_EDGE_SAMPLES = 12
MIN_REGION_EDGES = 12
MIN_USABLE_REGIONS = 6

type Edge = tuple[int, int]
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Reference:
    regions: tuple[frozenset[Edge], ...]

    @property
    def usable_regions(self) -> int:
        return sum(bool(edges) for edges in self.regions)

    @property
    def ready(self) -> bool:
        return self.usable_regions >= MIN_USABLE_REGIONS


@dataclass(frozen=True)
class Classification:
    blocked: bool
    usable_regions: int
    changed_regions: int
    losses: dict[int, float]


@dataclass(frozen=True)
class Observation:
    valid: bool
    interrupted: bool
    reason: str | None = None
    classification: Classification | None = None
    segment_start: float | None = None


def decode(path: Path) -> bytes | None:
    """Decode the first video frame of a live MPEG-TS segment into memory."""
    try:
        with path.open("rb") as source:
            result = subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-nostdin",
                    "-err_detect",
                    "explode",
                    "-threads",
                    "1",
                    "-f",
                    "mpegts",
                    "-i",
                    "pipe:0",
                    "-map",
                    "0:v:0",
                    "-filter_threads",
                    "1",
                    "-vf",
                    f"scale={WIDTH}:{HEIGHT}:flags=area,format=gray",
                    "-frames:v",
                    "1",
                    "-threads:v",
                    "1",
                    "-f",
                    "rawvideo",
                    "pipe:1",
                ],
                stdin=source,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=SAMPLE_INTERVAL_SECONDS,
                check=False,
            )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode == 0 and len(result.stdout) == WIDTH * HEIGHT:
        return result.stdout
    return None


def edge_pairs(pixels: bytes) -> set[Edge]:
    """Return each edge as its first pixel's offset and the neighbour's stride."""
    edges = set()
    for y in range(HEIGHT):
        has_vertical_neighbour = (y + 1) % REGION_HEIGHT != 0
        for x in range(WIDTH):
            offset = y * WIDTH + x
            value = pixels[offset]
            has_horizontal_neighbour = (x + 1) % REGION_WIDTH != 0
            if (
                has_horizontal_neighbour
                and abs(value - pixels[offset + 1]) >= MIN_EDGE_DIFFERENCE
            ):
                edges.add((offset, 1))
            if (
                has_vertical_neighbour
                and abs(value - pixels[offset + WIDTH]) >= MIN_EDGE_DIFFERENCE
            ):
                edges.add((offset, WIDTH))
    return edges


def _reference_from_counts(counts: Counter[Edge]) -> Reference:
    regions = [set() for _ in range(ROWS * COLUMNS)]
    for edge, hits in counts.items():
        if hits >= MIN_EDGE_SAMPLES:
            y, x = divmod(edge[0], WIDTH)
            region = (y // REGION_HEIGHT) * COLUMNS + x // REGION_WIDTH
            regions[region].add(edge)
    return Reference(
        tuple(
            frozenset(edges) if len(edges) >= MIN_REGION_EDGES else frozenset()
            for edges in regions
        )
    )


def build_reference(samples: list[bytes]) -> Reference:
    if len(samples) != REFERENCE_SAMPLES:
        raise ValueError(f"A reference requires {REFERENCE_SAMPLES} samples")
    counts = Counter()
    for pixels in samples:
        counts.update(edge_pairs(pixels))
    return _reference_from_counts(counts)


def classify(pixels: bytes, reference: Reference) -> Classification:
    if not reference.ready:
        raise ValueError("Classification requires a ready reference")
    observed = edge_pairs(pixels)
    losses = {}
    changed = 0
    for region, stable in enumerate(reference.regions):
        if stable:
            lost = len(stable - observed)
            losses[region] = lost / len(stable)
            changed += 2 * lost > len(stable)
    usable = len(losses)
    return Classification(3 * changed >= 2 * usable, usable, changed, losses)


class Check:
    """Hold one camera's reference and sample its index once per call."""

    def __init__(self, buffer_dir: Path, decode=decode):
        self.buffer_dir = Path(buffer_dir)
        self.decode = decode
        self._last_segment_end: float | None = None
        self._last_segment_name: str | None = None
        self._last_valid_sample: float | None = None
        self._sample_count = 0
        self._edge_counts: Counter[Edge] = Counter()
        self._reference: Reference | None = None

    @property
    def status(self) -> str:
        if self._reference is None:
            return "Calibrating"
        return "Ready" if self._reference.ready else "Insufficient reference"

    def set_reference(self, reference: Reference | None) -> None:
        self._reference = reference
        self._edge_counts.clear()
        self._sample_count = 0 if reference is None else REFERENCE_SAMPLES

    def sample(
        self,
        now: float,
        enabled: bool,
        *,
        candidate: Counter[Edge] | None = None,
        confirmed_at: float | None = None,
    ) -> Observation:
        """Sample the newest completed segment. Times are UTC epoch seconds."""
        if not enabled:
            self._last_valid_sample = None
            return Observation(valid=False, interrupted=True)

        try:
            latest = max(
                segments.read(self.buffer_dir, include_missing=True),
                key=lambda segment: segment.end,
                default=None,
            )
        except (OSError, ValueError):
            return Observation(valid=False, interrupted=True, reason="unreadable")
        if latest is None:
            return Observation(valid=False, interrupted=True, reason="missing")
        if self._last_segment_end is not None and latest.end <= self._last_segment_end:
            return Observation(valid=False, interrupted=True, reason="repeated")
        # Consume the segment before decoding, including when decoding fails.
        self._last_segment_end = latest.end
        self._last_segment_name = latest.path.name
        if now - latest.end > MAX_SEGMENT_AGE_SECONDS:
            return Observation(valid=False, interrupted=True, reason="stale")
        if confirmed_at is not None and latest.start <= confirmed_at:
            return Observation(valid=False, interrupted=True, reason="before_request")

        try:
            if not latest.path.exists():
                return Observation(valid=False, interrupted=True, reason="missing")
            pixels = self.decode(latest.path)
            if pixels is None and not latest.path.exists():
                return Observation(valid=False, interrupted=True, reason="missing")
        except FileNotFoundError:
            return Observation(valid=False, interrupted=True, reason="missing")
        except OSError:
            return Observation(valid=False, interrupted=True, reason="unreadable")
        if pixels is None or len(pixels) != WIDTH * HEIGHT:
            return Observation(valid=False, interrupted=True, reason="unreadable")

        interrupted = (
            self._last_valid_sample is not None
            and now - self._last_valid_sample > MAX_SAMPLE_GAP_SECONDS
        )
        self._last_valid_sample = now
        classification = None
        if candidate is not None:
            candidate.update(edge_pairs(pixels))
        elif self._reference is None:
            self._edge_counts.update(edge_pairs(pixels))
            self._sample_count += 1
            if self._sample_count == REFERENCE_SAMPLES:
                self._reference = _reference_from_counts(self._edge_counts)
                self._edge_counts.clear()
        elif self._reference.ready:
            classification = classify(pixels, self._reference)
        return Observation(
            valid=True,
            interrupted=interrupted,
            classification=classification,
            segment_start=latest.start,
        )

    def export_state(self) -> dict:
        """Return JSON-compatible reference and sampling state."""
        reference = None
        if self._reference is not None:
            reference = [
                [list(edge) for edge in sorted(region)]
                for region in self._reference.regions
            ]
        return {
            "last_segment_end": self._last_segment_end,
            "last_segment_name": self._last_segment_name,
            "last_valid_sample": self._last_valid_sample,
            "sample_count": self._sample_count,
            "edge_counts": [
                [offset, stride, count]
                for (offset, stride), count in sorted(self._edge_counts.items())
            ],
            "reference": reference,
        }

    def restore_state(self, state: dict) -> None:
        """Restore the reference, calibration progress and buffer position."""
        self._last_segment_end = state["last_segment_end"]
        self._last_segment_name = state["last_segment_name"]
        self._last_valid_sample = state["last_valid_sample"]
        self._sample_count = state["sample_count"]
        self._edge_counts = Counter(
            {(offset, stride): count for offset, stride, count in state["edge_counts"]}
        )
        reference = state["reference"]
        self._reference = (
            Reference(tuple(frozenset(map(tuple, region)) for region in reference))
            if reference is not None
            else None
        )


@dataclass
class Episode:
    config_version: str | None = None
    blocked_since: float | None = None
    open_event_id: str | None = None
    clear_samples: int = 0

    def reset_streaks(self):
        self.blocked_since = None
        self.clear_samples = 0

    def advance(self, observation: Observation, version: str | None, seconds: int):
        """Advance the streaks and return the indexed start on confirmation."""
        if self.config_version != version or observation.interrupted:
            self.reset_streaks()
        self.config_version = version

        classification = observation.classification
        if classification is None:
            return None
        if self.open_event_id is not None:
            self.clear_samples = 0 if classification.blocked else self.clear_samples + 1
            if self.clear_samples == RECOVERY_SAMPLES:
                self.open_event_id = None
                self.clear_samples = 0
            return None
        if not classification.blocked:
            self.blocked_since = None
            return None

        start = observation.segment_start
        if self.blocked_since is None:
            self.blocked_since = start
        if start - self.blocked_since >= seconds:
            first = self.blocked_since
            self.blocked_since = None
            return first
        return None


def _stamp(seconds):
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _event(camera_id, first, observation, version, duration, reference):
    event_time = _stamp(first)
    classification = observation.classification
    return {
        "event_id": event_id(
            camera_id=camera_id,
            event_type=EVENT_TYPE,
            detector="rule",
            event_time=event_time,
            schema_version=EVENT_SCHEMA_VERSION,
            config_version=version,
        ),
        "event_type": EVENT_TYPE,
        "detector": "rule",
        "camera_id": camera_id,
        "event_time": event_time,
        "schema_version": EVENT_SCHEMA_VERSION,
        "config_version": version,
        "object_track_id": None,
        "class_type": None,
        "zone_id": None,
        "related_track_id": None,
        "anomaly": None,
        "bounding_box": {"left": 0, "top": 0, "right": 1, "bottom": 1},
        "attributes": {
            "confirmation_time": _stamp(observation.segment_start),
            "confirmation_seconds": duration,
            "usable_regions": classification.usable_regions,
            "changed_regions": classification.changed_regions,
            "region_losses": {
                str(region): loss for region, loss in classification.losses.items()
            },
            "reference_version": hashlib.sha256(
                json.dumps(reference).encode()
            ).hexdigest()[:16],
        },
    }


@dataclass
class ManualCapture:
    request_id: str
    edges: Counter[Edge] = field(default_factory=Counter)
    samples: int = 0


class Runtime:
    """Checkpoint all cameras and publish committed events for one buffer host."""

    def __init__(
        self,
        camera_ids,
        buffer_dir,
        out,
        state_path,
        store,
        decode=decode,
        *,
        status_dir=None,
    ):
        self.camera_ids = tuple(camera_ids)
        self.buffer_dir = Path(buffer_dir)
        self.events_dir = Path(out) / "micro_event"
        self.state_path = Path(state_path)
        self.store = store
        self.decode = decode
        self.status_dir = status_dir
        self.captures: dict[str, ManualCapture] = {}
        try:
            self._state = json.loads(self.state_path.read_bytes())
        except FileNotFoundError:
            self._state = {"cameras": {}, "pending": [], "published": []}

    def _save(self, state):
        from company1.derivation.watch import replace_snapshot

        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        replace_snapshot(self.state_path, json.dumps(state).encode())
        self._state = state

    def _publish_pending(self):
        pending = self._state["pending"]
        if not pending:
            return
        from company1.derivation.watch import publish

        # A restart can see a checkpoint installed just before its directory sync.
        _sync_directory(self.state_path.parent)
        self.events_dir.mkdir(parents=True, exist_ok=True)
        publish(self.events_dir, pending, filename=EVENT_FILE)
        # A retry may find an ID installed just before the previous process exited.
        _sync_directory(self.events_dir)
        _sync_directory(self.events_dir.parent)
        published = set(self._state["published"])
        published.update(event["event_id"] for event in pending)
        self._save(self._state | {"pending": [], "published": sorted(published)})

    def _request(self, camera_id):
        rules_dir = getattr(self.store, "dir", None)
        if rules_dir is None:
            return None
        try:
            return read_json(request_path(rules_dir, camera_id))
        except (OSError, ValueError) as error:
            log.warning(
                "camera %s: calibration request unavailable: %s", camera_id, error
            )
            return None

    def _manual_sample(self, key, check, episode, request, now):
        previous = self.captures.get(key)
        if previous is not None and previous.request_id == request["id"]:
            capture = ManualCapture(
                previous.request_id, previous.edges.copy(), previous.samples
            )
        else:
            capture = ManualCapture(request["id"])
        episode.reset_streaks()
        sample = check.sample(
            now, True, candidate=capture.edges, confirmed_at=request.get("confirmed_at")
        )
        capture.samples += sample.valid
        if capture.samples < REFERENCE_SAMPLES:
            return capture, None
        # A request can be replaced while ffmpeg reads the final candidate frame.
        latest = self._request(key)
        if latest and latest["id"] != capture.request_id:
            return ManualCapture(latest["id"]), None
        reference = _reference_from_counts(capture.edges)
        if reference.ready:
            check.set_reference(reference)
            episode.open_event_id = None
        elif check.status != "Ready":
            # With no usable reference, wait for an explicit retry or a settings change.
            check.set_reference(reference)
        return None, reference.ready

    def _step_camera(self, camera_id, now):
        key = str(camera_id)
        saved = self._state["cameras"].get(key, {})
        check = Check(self.buffer_dir / key, decode=self.decode)
        if saved:
            check.restore_state(saved["check"])
        episode = Episode(**saved.get("episode", {}))
        try:
            configuration, version = self.store.get_versioned(camera_id, EVENT_TYPE)
            enabled = bool(configuration and configuration["enabled"])
            duration = configuration["confirmation_seconds"] if configuration else 0
        except (OSError, ValueError, KeyError) as error:
            log.warning(
                "camera %s: blocked view settings unavailable: %s", camera_id, error
            )
            enabled, duration, version = False, 0, episode.config_version
        recalibration_pending = saved.get("recalibration_pending", False)
        if saved and version is not None and version != episode.config_version:
            recalibration_pending = True
        handled = saved.get("handled_request")
        manual_failed = saved.get("manual_failed", False)
        request = self._request(camera_id)
        capture = None
        event = None
        if request and request["id"] != handled:
            episode.config_version = version
            capture, ready = self._manual_sample(key, check, episode, request, now)
            if ready is not None:
                handled = request["id"]
                manual_failed = not ready
                if ready:
                    recalibration_pending = False
        else:
            if recalibration_pending and enabled and episode.open_event_id is None:
                check.set_reference(None)
                recalibration_pending = False
                manual_failed = False
            observation = check.sample(now, enabled)
            first = episode.advance(observation, version, duration)
            if first is not None:
                event = _event(
                    camera_id,
                    first,
                    observation,
                    version,
                    duration,
                    check.export_state()["reference"],
                )
                episode.open_event_id = event["event_id"]

        status = check.status.lower().replace(" ", "_")
        if capture is not None:
            status = "calibrating"
        elif manual_failed:
            status = "insufficient_reference"
        elif status == "calibrating" and not enabled:
            status = "no_reference"
        state = {
            "check": check.export_state(),
            "episode": asdict(episode),
            "recalibration_pending": recalibration_pending,
            "handled_request": handled,
            "manual_failed": manual_failed,
        }
        return key, state, event, capture, status

    def step(self, now):
        """Sample all cameras at one tick and publish any confirmed episodes."""
        self._publish_pending()
        cameras = self._state["cameras"].copy()
        pending = []
        captures = {}
        statuses = {}
        # One slow ffmpeg decode must not consume another camera's sampling slot.
        with ThreadPoolExecutor(max_workers=max(1, len(self.camera_ids))) as pool:
            samples = [pool.submit(self._step_camera, c, now) for c in self.camera_ids]
            for sample in samples:
                key, state, event, capture, status = sample.result()
                cameras[key] = state
                statuses[key] = status
                if capture is not None:
                    captures[key] = capture
                if event is not None:
                    pending.append(event)
        self._save(self._state | {"cameras": cameras, "pending": pending})
        self.captures = (
            captures  # Unfinished manual samples intentionally stay in memory.
        )
        self._publish_pending()
        if self.status_dir is not None:
            for key, status in statuses.items():
                write_json(
                    status_path(self.status_dir, key),
                    {"camera_id": int(key), "state": status, "updated_at": _stamp(now)},
                )


def main():
    from company1.config import load_cameras, load_settings
    from company1.rules.config import ConfigurationStore

    settings = load_settings(os.environ)
    parser = argparse.ArgumentParser(description="Live Blocked camera view detector")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    out = Path(os.environ.get("DERIVED_DIR", "data/real/derived"))
    runtime = Runtime(
        [camera.camera_id for camera in load_cameras(settings.camera_config)],
        settings.video_buffer_dir,
        out,
        args.state or out / "blocked_view_state.json",
        ConfigurationStore(),
        status_dir=settings.status_dir,
    )
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    deadline = time.monotonic()
    while not stop.is_set():
        runtime.step(time.time())
        if args.once:
            break
        deadline += SAMPLE_INTERVAL_SECONDS
        now = time.monotonic()
        while deadline < now:
            deadline += SAMPLE_INTERVAL_SECONDS
        stop.wait(deadline - now)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        main()
    except KeyboardInterrupt:
        pass
