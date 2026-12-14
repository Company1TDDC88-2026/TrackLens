"""Learning for the statistical run (US-014, #528; ADR 0015).

While learning_enabled is on for a camera, the run rebuilds its direction and
dwell baselines each time record time, the end_time of the tracks received,
reaches the next full learning_update_minutes. A rebuild uses every scored
track whose end_time lies in the learning_window_days before that boundary,
with or without an event (FR-070). It reads the camera's track_completed
records again and recomputes each track's values with the current settings
(FR-079), so no store of feature rows is kept.

Each feature says how a track counts and how its baseline is built, so the
loop, the window, the ids and the manifests are the same for every feature.
Builds use record time only, so a replay of the same records gives the same
bytes. A nonempty rebuild below n_min is used until the feature has a
baseline with at least n_min tracks; after that, an insufficient rebuild
keeps the previous baseline and is logged (#1120, #530, FR-074).
While learning is off, the run rebuilds nothing, so the camera's baselines
stay as they are (FR-075). A feature whose build fails keeps its previous
baseline too, and the error is logged (#529, NFR-012).

A rebuild runs in a background thread (LearningRebuild), so no record waits
for it (#529, NFR-011). The record that starts it, and every record read
while it runs, is scored with the baselines in use; the learned baselines
apply from the first record read after it has finished, and the run's
history stores that record (ADR 0015, decision 2).
"""

import logging
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Thread

from company1.ingestion.normaliser import utc_micro
from company1.ingestion.records import read_records
from company1.statistics.direction import (
    RECORD_SCHEMA_VERSION,
    build_baseline,
    scored_heading,
)
from company1.statistics.dwell import build_dwell_baseline, dwell_skip_reason
from company1.statistics.settings import config_version, dwell_config_version

logger = logging.getLogger(__name__)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Feature:
    """A learned baseline: its name (the folder under BASELINE_DIR/<camera>),
    its detector switch, whether a record counts in it, how it is built, and
    the parameters and config_version its manifest records."""

    name: str
    enabled: str
    counts: Callable
    build: Callable
    parameters: Callable
    version: Callable


# The builders are looked up when called, so a replaced builder is used.
FEATURES = (
    Feature(
        name="direction",
        enabled="direction_enabled",
        counts=lambda record, camera_id, config: (
            scored_heading(record, camera_id, config) is not None
        ),
        build=lambda *args: build_baseline(*args),
        parameters=lambda config: {"k": config.k, "d_min": config.d_min},
        version=config_version,
    ),
    Feature(
        name="dwell",
        enabled="dwell_enabled",
        counts=lambda record, camera_id, config: (
            record["camera_id"] == camera_id and dwell_skip_reason(record) is None
        ),
        build=lambda *args: build_dwell_baseline(*args),
        parameters=lambda config: {"timezone": config.timezone},
        version=dwell_config_version,
    ),
)


@dataclass(frozen=True)
class Learned:
    """A rebuilt baseline with its manifest."""

    feature: Feature
    baseline: object
    manifest: dict


def record_time(record):
    return datetime.fromisoformat(record["payload"]["end_time"])


def boundary(moment, minutes):
    """The start of the full interval that moment lies in."""
    step = timedelta(minutes=minutes)
    return EPOCH + ((moment - EPOCH) // step) * step


def window_records(records_dir, camera_id, start, end, before):
    """The records read before position `before` whose end_time lies in
    [start, end). A record is published after it ends, so files of earlier
    hours than start are skipped."""
    first_file = start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H") + ".jsonl"
    for record, position in read_records(records_dir, camera_id, RECORD_SCHEMA_VERSION):
        if tuple(position) >= tuple(before):
            break
        if position[0] < first_file:
            continue
        if start <= record_time(record) < end:
            yield record, position


def rebuild(records_dir, camera_id, config, at, before):
    """The learned baselines for the window ending at `at`, one per enabled
    feature that holds at least one track. The run decides whether a thin
    rebuild replaces the baseline in use (#1120, FR-074)."""
    start = at - timedelta(days=config.learning_window_days)
    dataset_id = f"learned-{camera_id}-{at.astimezone(timezone.utc):%Y%m%dT%H%MZ}"
    learned = []
    for feature in FEATURES:
        if not getattr(config, feature.enabled):
            continue
        hours, record_ids = set(), {}

        def records():
            # Each feature makes a streaming pass. Retain its manifest IDs,
            # not the tracks and their potentially long paths.
            for record, position in window_records(
                records_dir, camera_id, start, at, before
            ):
                if feature.counts(record, camera_id, config):
                    hours.add(Path(position[0]).stem)
                    record_ids.setdefault(record["record_id"], None)
                    yield record

        try:
            built = feature.build(records(), camera_id, dataset_id, config)
        except Exception as error:
            # A failed build never stops scoring (NFR-012)
            logger.error(
                "camera_id %s: %s baseline not rebuilt, keeping the previous one: %s",
                camera_id,
                feature.name,
                error,
            )
            continue
        if built.n == 0:
            # An empty window never replaces the baseline in use.
            logger.warning(
                "camera_id %s: learned %s baseline insufficient: n %s < n_min"
                " %s, keeping the previous one",
                camera_id,
                feature.name,
                built.n,
                config.n_min,
            )
            continue
        # built_at is record time, so a replay gives the same bytes
        built_at = at if feature.name == "direction" else utc_micro(at)
        built = replace(built, built_at=built_at)
        learned.append(
            Learned(
                feature,
                built,
                {
                    "camera_id": camera_id,
                    "schema_version": RECORD_SCHEMA_VERSION,
                    "dataset_id": dataset_id,
                    "source": "learned",
                    "data_from": utc_micro(start),
                    "data_to": utc_micro(at),
                    "hours": sorted(hours),
                    "record_ids": list(record_ids),
                    "config_version": feature.version(config),
                    "parameters": feature.parameters(config),
                },
            )
        )
        logger.info(
            "camera_id %s: learned %s baseline %s from %s tracks",
            camera_id,
            feature.name,
            built.id,
            built.n,
        )
    return learned


class LearningRebuild:
    """A learning rebuild in a background thread, so no record waits for it
    (#529, NFR-011). Only the run thread writes its result."""

    def __init__(self, records_dir, camera_id, config, at, before):
        self.at = at
        self.result = Future()

        def work():
            try:
                self.result.set_result(
                    rebuild(records_dir, camera_id, config, at, before)
                )
            except (Exception, SystemExit) as error:
                self.result.set_exception(error)

        # Daemon, so a stopped run never waits for an unfinished rebuild; the
        # run stores the pending rebuild and starts it again at the next start.
        Thread(target=work, daemon=True).start()
