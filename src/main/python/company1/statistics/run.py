"""The CT3 statistical run over the records files (ADR 0009), and the command
line of the CT3 commands run, snapshot and baseline
(company1.statistics.baseline).

    python -m company1.statistics.run run --records data/real/records \
        --out <derived dir> [--once] [--snapshot <label>]
    python -m company1.statistics.run snapshot --camera <id> --label <label>

run reads every camera from CAMERA_CONFIG through company1.config.load_cameras.
Each camera uses statistics.json in its rule folder, falling back to the old
<DETECTOR_CONFIG_DIR>/<camera_id>.json or the defaults, and
<BASELINE_DIR>/<camera_id>/direction.json and track_duration_s.hourly.json,
each with its manifest. The settings file is checked on every poll, and a
saved change applies from the next new record. After a change of k or d_min,
the direction baseline is rebuilt in a background thread on the same training
records, and the previous settings and baseline keep scoring until it is
ready. The rebuilt baseline is kept by id under
<BASELINE_DIR>/<camera_id>/direction/ and is used while the hand-built one
does not fit the settings. A rebuild interrupted by a stop resumes at the next
start with the settings in use; a save made while the run is stopped applies
at start, as before. direction_enabled and dwell_enabled switch each detector
off and on for the camera like any other setting (FR-102). A detector that is
off loads and checks no baseline, logs no baseline warning, and adds no
events; its records are consumed and never scored by it later. A change of k
or d_min while direction is off applies at once, without a rebuild. The
switches are in neither config_version. While learning_enabled is on, the
record that brings record time to the next full learning_update_minutes
rebuilds the learned baselines (company1.statistics.learning, #528); they are
kept by id under <BASELINE_DIR>/<camera_id>/direction/ and dwell/ and apply
from the next record. The baselines
are checked before each new record. Missing or insufficient baselines warn;
invalid baselines log an error. Both include the camera_id. Such records are
consumed without adding events of that detector, while its other baseline and
the other cameras keep scoring. The same check runs once at start, so a run
without records still logs them.

Each camera has its own saved cursor and record ids of its last two files in
<out>/micro_event/wrong_direction.statistical.state.json. Settings and baselines
are archived by id with their first record under <BASELINE_DIR>/<camera_id>/
(ADR 0015), including transitions to no usable baseline. The history also keeps
event order across cameras so replay into an empty output folder reproduces
identical bytes. History is synced before publishing and the output cursors
afterwards.

Statistical Tailgating (proximity) was removed with US-021 (#1292). The run
pairs no tracks and reads no proximity.json or proximity baseline, and
proximity.statistical.jsonl is left as it was published. The proximity ids of
an older history are ignored, and an older state's window_from is left out
when the state is saved again.

Every completed track is also scored by company1.statistics.high_speed (#929)
when its camera has a saved high_speed.json with statistical_enabled for the
track's class, against the last saved baseline in <BASELINE_DIR>/<camera_id>/
high_speed/ and the camera's image. A camera with statistical High speed on
and no baseline warns, and its records are consumed without events, as is
every record of a class that is off. A class is scored only while the
baseline is compatible with the saved configuration (#902): a changed speed
definition, timezone, t_speed or vehicle grouping warns until the baseline
command rebuilds it, and a percentile change saves the reused samples with
new thresholds under their own id before their first event. A camera whose
compatible classes have no hour with n_min samples warns as insufficient.
HighSpeedEpisodes (#900), seeded from
the published events at start, admits one event per track and config version.
The rule's events are never read.

Every publish preserves all earlier lines and appends new event ids in
<out>/micro_event/wrong_direction.statistical.jsonl,
long_dwell.statistical.jsonl and high_speed.statistical.jsonl. One lock allows
one run per output folder, which can hold every camera. Old single-camera
cursor state is
migrated using its camera binding; the binding file is removed after saving
the new state. --once catches up and exits; otherwise run follows new records.

snapshot saves a frozen, labelled snapshot of the baselines a camera uses now
(FR-077, #531): each is kept by id under <BASELINE_DIR>/<camera_id>/direction/
or dwell/, and <BASELINE_DIR>/<camera_id>/snapshots/<label>.json lists their
ids as {"label", "camera_id", "baseline_ids"}. A label is never saved twice,
and a kept baseline is never replaced or deleted. run --snapshot <label> is an
evaluation: each camera with that snapshot is scored only against its
baselines, with the settings saved at start; cameras without it are skipped.
It is read-only under BASELINE_DIR: it keeps no history, does not learn or
rebuild, so a live run and its learning are not
affected. Its --out folder holds only that snapshot's events.

python -m company1.derivation.statistical run still works until next sprint
(#522).
"""

import argparse
import fcntl
import hashlib
import json
import logging
import os
import re
import time
from collections import Counter
from concurrent.futures import Future
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from threading import Thread

from company1.config import load_cameras, load_settings
from company1.derivation.high_speed import HighSpeedEpisodes
from company1.ingestion.records import read_records
from company1.rules.config import ConfigurationStore, load_defaults
from company1.statistics.baseline import (
    baseline,
    checked_baseline,
    checked_dwell_baseline,
    hour,
    iter_training_items,
    manifest_path,
    saved_settings,
)
from company1.statistics.direction import (
    RECORD_SCHEMA_VERSION,
    build_baseline,
    statistical_events,
)
from company1.statistics.dwell import dwell_skip_reason, log_dwell_skips, score_dwell
from company1.statistics.high_speed import (
    high_speed_compatibility,
    high_speed_readiness,
    reuse_high_speed_baseline,
    save_high_speed_baseline,
    score_high_speed,
)
from company1.statistics.learning import LearningRebuild, boundary, record_time
from company1.statistics.settings import (
    config_version,
    fingerprint,
    statistics_settings,
)

SNAPSHOT = "wrong_direction.statistical.jsonl"
DWELL_SNAPSHOT = "long_dwell.statistical.jsonl"
DWELL_BASELINE = "track_duration_s.hourly.json"
HIGH_SPEED_SNAPSHOT = "high_speed.statistical.jsonl"
POLL_S = 0.1


def claim(folder):
    """Hold the output folder's sole writer lock, or exit."""
    lock = open(folder / f"{SNAPSHOT}.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise SystemExit(f"another run writes {folder / SNAPSHOT}") from None
    return lock


def sync_directory(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as error:
        raise SystemExit(f"{folder}: durability is uncertain: {error}") from None
    finally:
        os.close(fd)


def make_directory(path):
    """Persist new directory entries before files inside them are published."""
    missing = []
    folder = path
    while not folder.exists():
        missing.append(folder)
        folder = folder.parent
    for folder in reversed(missing):
        folder.mkdir(exist_ok=True)
        sync_directory(folder.parent)


def replace_file(final, data):
    """Sync, replace and sync the directory before advancing dependent state."""
    tmp = final.with_name(f"{final.name}.tmp")
    try:
        with open(tmp, "wb") as f:
            if isinstance(data, bytes):
                f.write(data)
            else:
                for chunk in data:
                    f.write(chunk)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final)
    except OSError as error:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"{final} not replaced, previous file kept: {error}") from None
    sync_directory(final.parent)


def save_json(path, value):
    replace_file(path, (json.dumps(value, indent=2) + "\n").encode("utf-8"))


def published_events(path, digest=None):
    """Read published payloads one at a time; retain their original bytes on disk."""
    if not path.exists():
        return
    with open(path, "rb") as source:
        for line in source:
            if not line.endswith(b"\n"):
                raise SystemExit(f"incomplete published event in {path}")
            if digest is not None:
                digest.update(line)
            yield json.loads(line)


class EventFile:
    """One published event file and each event's place in it, kept in the
    camera histories under order_key so a replay gives the same bytes."""

    def __init__(self, path, order_key, histories):
        self.path = path
        self.order_key = order_key
        self.histories = histories
        self.event_ids = set()
        self.found = []
        self.published_order = {}
        self.count = 0
        digest = hashlib.sha256()
        for index, event in enumerate(published_events(path, digest)):
            identity = event["event_id"]
            if identity in self.event_ids:
                raise SystemExit(f"repeated event id in {path}")
            self.event_ids.add(identity)
            self.published_order[identity] = index
            self.count += 1
            history = histories.get(str(event["camera_id"]))
            if history is not None:
                order = history.data.setdefault(order_key, {})
                if order.get(identity) != index:
                    order[identity] = index
                    history.dirty = True
        self.digest = digest.digest()
        self.next_order = (
            max(
                [self.count - 1]
                + [
                    order
                    for history in histories.values()
                    for order in history.data.get(order_key, {}).values()
                ]
            )
            + 1
        )

    def add(self, history, event):
        identity = event["event_id"]
        order = history.data.setdefault(self.order_key, {})
        if identity not in order:
            order[identity] = self.published_order.get(identity, self.next_order)
            self.next_order = max(self.next_order, order[identity] + 1)
            history.dirty = True
        self.found.append((order[identity], event))

    def new_lines(self):
        """The found events not yet published, in their recorded order."""
        added = []
        for _, event in sorted(self.found, key=lambda item: item[0]):
            if event["event_id"] not in self.event_ids:
                # Earlier failed publishes may have reserved a position
                # before another camera published. Record the actual append
                # position so restoring that camera cannot reorder replay.
                history = self.histories[str(event["camera_id"])]
                order = history.data[self.order_key]
                position = self.count + len(added)
                if order[event["event_id"]] != position:
                    order[event["event_id"]] = position
                    history.dirty = True
                self.event_ids.add(event["event_id"])
                added.append((json.dumps(event) + "\n").encode("utf-8"))
        self.found = []
        return added

    def publish(self, added):
        """Keep published bytes and add new lines through an atomic replacement."""
        digest = hashlib.sha256()

        def contents():
            if self.count or self.path.exists():
                with open(self.path, "rb") as source:
                    while chunk := source.read(1 << 20):
                        digest.update(chunk)
                        yield chunk
            if digest.digest() != self.digest:
                raise OSError(f"published prefix changed: {self.path}")
            for line in added:
                digest.update(line)
                yield line

        replace_file(self.path, contents())
        self.digest = digest.digest()
        self.count += len(added)
        print(f"{self.count} statistical events in {self.path}")


class CurrentBaseline:
    """A detector's hand-built baseline of one camera, as last checked."""

    def __init__(self, name, path, check):
        self.name = name
        self.path = path
        self.check = check
        self.built = None
        self.training = set()
        self.problem = None


def build_parameters(config):
    """The settings a direction baseline depends on (ADR 0014, decision 5)."""
    return {"k": config.k, "d_min": config.d_min}


def rebuild_direction(records_dir, camera_id, config, manifest):
    """The direction baseline for config over the records of a manifest, and
    its manifest. The dataset id names the parameters, so a d_min change gives
    a new baseline id even when the counts stay the same."""
    wanted = set(manifest["record_ids"])
    found = {}
    for record, position in iter_training_items(
        records_dir, camera_id, manifest["hours"]
    ):
        if record["record_id"] in wanted:
            # Keep positions, not complete tracks. The second pass selects
            # the last occurrence, as the original record dictionary did.
            found[record["record_id"]] = position
    missing = [r for r in manifest["record_ids"] if r not in found]
    if missing:
        raise ValueError(f"{len(missing)} training records are missing")

    def records():
        for record, position in iter_training_items(
            records_dir, camera_id, manifest["hours"]
        ):
            if found.get(record["record_id"]) == position:
                yield record

    parameters = build_parameters(config)
    dataset_id = "rebuild-" + fingerprint(
        {"dataset_id": manifest["dataset_id"], "parameters": parameters}
    )
    built = build_baseline(records(), camera_id, dataset_id, config)
    return built, {
        "camera_id": camera_id,
        "schema_version": RECORD_SCHEMA_VERSION,
        "dataset_id": dataset_id,
        "hours": manifest["hours"],
        "record_ids": manifest["record_ids"],
        "config_version": config_version(config),
        "parameters": parameters,
    }


class DirectionRebuild:
    """A direction rebuild in a background thread, so no record waits for it.
    Only the run thread writes its result."""

    def __init__(self, records_dir, camera_id, config, manifest):
        self.config = config
        self.result = Future()

        def work():
            try:
                self.result.set_result(
                    rebuild_direction(records_dir, camera_id, config, manifest)
                )
            except (Exception, SystemExit) as error:
                self.result.set_exception(error)

        # Daemon, so a stopped run never waits for an unfinished rebuild.
        Thread(target=work, daemon=True).start()


def built_time(value):
    return datetime.fromisoformat(value) if isinstance(value, str) else value


class RunHistory:
    """Immutable inputs and record-boundary changes, independent of the output.

    History is synced before publishing; the output cursor is synced after it.
    Thus a crash can repeat records, but cannot publish them with other inputs.
    """

    def __init__(self, camera_id, config, snapshot=None, image=None):
        self.camera_id = camera_id
        self.image = image
        self.folder = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
        self.folder = self.folder / str(camera_id)
        self.path = self.folder / "history.json"
        # An evaluation ({feature: baseline id} of a snapshot, FR-077) keeps
        # no history, so it never reads or changes the live run's.
        self.snapshot = snapshot
        self.data = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if snapshot is None and self.path.exists()
            else {"changes": [], "cursor": None}
        )
        self.config = config
        self.baselines = (
            CurrentBaseline(
                "direction", self.folder / "direction.json", checked_baseline
            ),
            CurrentBaseline(
                "dwell", self.folder / DWELL_BASELINE, checked_dwell_baseline
            ),
        )
        self.settings_id = fingerprint(asdict(config))
        # high_speed.json and the High speed baseline, as last read (#929)
        self.high_speed = None
        self.high_speed_baseline = None
        self.high_speed_problem = None
        pending = self.data.get("direction_pending")
        if pending:
            # A rebuild stopped with the run resumes, with the settings in use.
            self.apply(statistics_settings(pending))
        self.contexts = {}
        self.dirty = False
        self.rebuild = None
        self.failed_rebuild = None
        self.learning = None
        self.settings_problem = None

    def learned_path(self, name):
        """The last learned baseline of a feature, if there is one (#528)."""
        learned = self.data.get("learned", {}).get(name)
        return self.folder / name / f"{learned}.json" if learned else None

    def fitting_direction(self, config):
        """The last learned direction baseline, else the hand-built one, else
        the last rebuilt one, when it fits config."""
        paths = [self.baselines[0].path]
        learned = self.learned_path("direction")
        if learned:
            paths.insert(0, learned)
        rebuilt = self.data.get("direction_rebuilt")
        if rebuilt:
            paths.append(self.folder / "direction" / f"{rebuilt}.json")
        for path in paths:
            try:
                checked_baseline(path, self.camera_id, config, self.folder / "settings")
            except (SystemExit, OSError, ValueError, KeyError, TypeError):
                continue
            return path
        return None

    def apply(self, config):
        self.config = config
        self.settings_id = fingerprint(asdict(config))

    def drop_rebuild(self):
        self.rebuild = None
        if self.data.pop("direction_pending", None) is not None:
            self.dirty = True

    def finish_rebuild(self):
        """Keep a finished rebuild by id, so the settings it was built for fit."""
        if self.rebuild is None or not self.rebuild.result.done():
            return
        rebuild, self.rebuild = self.rebuild, None
        try:
            built, manifest = rebuild.result.result()
        except (Exception, SystemExit) as error:
            self.failed_rebuild = build_parameters(rebuild.config)
            logging.getLogger(__name__).error(
                "camera_id %s: direction baseline not rebuilt, keeping the"
                " previous settings: %s",
                self.camera_id,
                error,
            )
            return
        folder = self.folder / "direction"
        make_directory(folder)
        path = folder / f"{built.id}.json"
        if not path.exists():
            save_json(path, asdict(built) | {"built_at": built.built_at.isoformat()})
        if not manifest_path(path).exists():
            manifest["baseline_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            save_json(manifest_path(path), manifest)
        self.data["direction_rebuilt"] = built.id
        self.dirty = True

    def learn(self, records_dir, record, position):
        """Start a learning rebuild when this record brings record time to the
        next full update interval (#528, ADR 0015). The record itself, and
        every record read while the rebuild runs, is scored with the baselines
        in use. The first record only starts the interval count. While a
        rebuild still runs, the next one starts at the first record after it."""
        config = self.config
        if (
            self.snapshot is not None
            or not config.learning_enabled
            or self.learning is not None
        ):
            return
        at = boundary(record_time(record), config.learning_update_minutes)
        last = self.data.get("learning_boundary")
        if last is not None and at <= datetime.fromisoformat(last):
            return
        self.data["learning_boundary"] = at.isoformat()
        self.dirty = True
        if last is None:
            return
        self.data["learning_pending"] = {
            "at": at.isoformat(),
            "before": list(position),
            "settings": asdict(config),
        }
        self.learning = LearningRebuild(
            records_dir, self.camera_id, config, at, position
        )

    def finish_learning(self, records_dir, wait):
        """Keep a finished learning rebuild, so its baselines apply from the
        next record (#529). A rebuild stopped with the run starts again. With
        wait, as in a --once catch-up, the run waits for it, so a replay of
        the same records switches at the same record."""
        pending = self.data.get("learning_pending")
        if self.learning is None and pending:
            self.learning = LearningRebuild(
                records_dir,
                self.camera_id,
                statistics_settings(pending["settings"]),
                datetime.fromisoformat(pending["at"]),
                tuple(pending["before"]),
            )
        if self.learning is None:
            return
        if not wait and not self.learning.result.done():
            return
        rebuild, self.learning = self.learning, None
        self.data.pop("learning_pending", None)
        self.dirty = True
        try:
            results = rebuild.result.result()
        except (Exception, SystemExit) as error:
            logging.getLogger(__name__).error(
                "camera_id %s: learned baselines not rebuilt, keeping the"
                " previous ones: %s",
                self.camera_id,
                error,
            )
            return
        if not self.config.learning_enabled:
            # switched off while it ran: the baselines stay as they are (FR-075)
            return
        for learned in results:
            if not getattr(self.config, learned.feature.enabled):
                # Switched off while the rebuild ran: keep its baseline without
                # loading or checking it (FR-102).
                continue
            name, built = learned.feature.name, learned.baseline
            current = next(item for item in self.baselines if item.name == name)
            self.refresh_baseline(current)
            if (
                built.n < self.config.n_min
                and current.built is not None
                and current.built.n >= self.config.n_min
            ):
                logging.getLogger(__name__).warning(
                    "camera_id %s: learned %s baseline insufficient: n %s < n_min"
                    " %s, keeping the previous one",
                    self.camera_id,
                    name,
                    built.n,
                    self.config.n_min,
                )
                continue
            folder = self.folder / name
            make_directory(folder)
            path = folder / f"{built.id}.json"
            if not path.exists():
                data = asdict(built)
                if isinstance(built.built_at, datetime):
                    data["built_at"] = built.built_at.isoformat()
                save_json(path, data)
            if not manifest_path(path).exists():
                manifest = learned.manifest | {
                    "baseline_sha256": hashlib.sha256(path.read_bytes()).hexdigest()
                }
                save_json(manifest_path(path), manifest)
            self.data.setdefault("learned", {})[name] = built.id

    def poll_settings(self, records_dir):
        """Check the saved settings on each poll (ADR 0014, decisions 5 and 6).
        A change applies from the next new record. After a change of k or
        d_min it applies once a direction baseline fits: until the rebuild is
        ready, the previous settings and baseline keep scoring. While direction
        is switched off, a change applies at once, without a rebuild. An
        evaluation keeps the settings it started with and rebuilds nothing."""
        if self.snapshot is not None:
            return
        self.finish_rebuild()
        try:
            desired = saved_settings(self.camera_id)
        except SystemExit as error:
            if str(error) != self.settings_problem:
                logging.getLogger(__name__).error(
                    "camera_id %s: saved settings not applied: %s",
                    self.camera_id,
                    error,
                )
            self.settings_problem = str(error)
            return
        self.settings_problem = None
        if desired == self.config:
            self.drop_rebuild()
            return
        if (
            not desired.direction_enabled
            or build_parameters(desired) == build_parameters(self.config)
            or self.fitting_direction(desired)
        ):
            self.drop_rebuild()
            self.apply(desired)
            return
        if self.rebuild is not None and build_parameters(
            self.rebuild.config
        ) == build_parameters(desired):
            return
        if self.failed_rebuild == build_parameters(desired):
            return
        source = self.fitting_direction(self.config)
        if source is None:
            # Nothing to rebuild from: apply at once, and the baseline check
            # reports the missing baseline as before.
            self.drop_rebuild()
            self.apply(desired)
            return
        manifest = json.loads(manifest_path(source).read_text(encoding="utf-8"))
        self.rebuild = DirectionRebuild(records_dir, self.camera_id, desired, manifest)
        self.data["direction_pending"] = asdict(self.config)
        self.dirty = True

    def refresh_baseline(self, current):
        """Check the current baseline before each new record, per camera. A
        detector switched off loads and checks none and logs nothing (FR-102).
        An evaluation uses only the snapshot's baseline (FR-077)."""
        level, problem = logging.WARNING, None
        current.built = None
        if not getattr(self.config, f"{current.name}_enabled"):
            current.problem = None
            return
        path = current.path
        if self.snapshot is not None:
            frozen = self.snapshot.get(current.name)
            path = self.folder / current.name / f"{frozen}.json"
        elif current.name == "direction" and (
            self.data.get("direction_rebuilt") or self.data.get("learned")
        ):
            path = self.fitting_direction(self.config) or path
        learned = self.learned_path("dwell")
        if current.name == "dwell" and learned and self.snapshot is None:
            try:
                checked_dwell_baseline(learned, self.camera_id, self.config)
                path = learned
            except (SystemExit, OSError, ValueError, KeyError, TypeError):
                pass
        if self.snapshot is not None and current.name not in self.snapshot:
            problem = f"no {current.name} baseline in the snapshot"
        elif not path.is_file():
            problem = f"no baseline: {path}"
        else:
            try:
                built, current.training = current.check(
                    path,
                    self.camera_id,
                    self.config,
                    self.folder / "settings",
                )
                data = path.read_bytes()
                manifest = json.loads(manifest_path(path).read_text(encoding="utf-8"))
                stored = json.loads(data)
                loaded = asdict(built) | {"built_at": stored["built_at"]}
                if (
                    hashlib.sha256(data).hexdigest() != manifest["baseline_sha256"]
                    or stored != loaded
                    or built_time(stored["built_at"]) != built_time(built.built_at)
                ):
                    raise ValueError(f"baseline changed while loading: {path}")
                current.built = built
                current.data, current.manifest = data, manifest
                if built.n < self.config.n_min:
                    problem = (
                        f"insufficient baseline: n {built.n} < {self.config.n_min}"
                        f" in {path.name}"
                    )
            except (SystemExit, OSError, ValueError, KeyError, TypeError) as error:
                current.built = None
                level, problem = logging.ERROR, str(error)
        if problem and (level, problem) != current.problem:
            logging.getLogger(__name__).log(
                level, "camera_id %s: %s", self.camera_id, problem
            )
        current.problem = (level, problem) if problem else None

    def refresh_high_speed(self):
        """Read high_speed.json and the High speed baseline before each new
        record (#929). Without a saved high_speed.json, or with statistical
        High speed off for both classes, nothing is loaded or logged. A
        missing baseline or image size warns; an unreadable configuration or
        invalid baseline logs an error. Of several saved baselines, the last
        saved one is used, for the classes it is compatible with (#902). An
        evaluation scores no High speed."""
        level, problem = logging.WARNING, None
        self.high_speed, self.high_speed_baseline = None, None
        if self.snapshot is not None:
            return
        folder = self.folder / "high_speed"
        try:
            configuration = ConfigurationStore().get(self.camera_id, "high_speed")
            classes = load_defaults("high_speed")["classes"]
            if configuration is None or not any(
                configuration[c]["statistical_enabled"] for c in classes
            ):
                configuration = None
            elif self.image is None:
                problem = "no image size configured for High speed"
            else:
                paths = sorted(
                    (
                        path
                        for path in folder.glob("*.json")
                        if not path.name.endswith(".manifest.json")
                    ),
                    key=lambda path: (path.stat().st_mtime_ns, path.name),
                )
                if not paths:
                    problem = f"no High speed baseline: {folder}"
                else:
                    path = paths[-1]
                    data = path.read_bytes()
                    manifest = json.loads(
                        manifest_path(path).read_text(encoding="utf-8")
                    )
                    built = json.loads(data)
                    if hashlib.sha256(data).hexdigest() != manifest["baseline_sha256"]:
                        raise ValueError(f"High speed baseline changed: {path}")
                    if built["camera_id"] != self.camera_id or built["id"] != path.stem:
                        raise ValueError(
                            f"not this camera's High speed baseline: {path}"
                        )
                    enabled = [
                        c for c in classes if configuration[c]["statistical_enabled"]
                    ]
                    compatible = high_speed_compatibility(built, configuration)
                    if not any(compatible[c] for c in enabled):
                        problem = (
                            "High speed baseline does not match the saved "
                            f"configuration, rebuild needed: {path}"
                        )
                    else:
                        reused = reuse_high_speed_baseline(built, configuration)
                        if reused["id"] != built["id"]:
                            self.keep_high_speed(reused, manifest, configuration)
                        readiness = high_speed_readiness(reused, configuration)
                        if not any(
                            any(readiness[c]["active"])
                            for c in enabled
                            if compatible[c]
                        ):
                            problem = "insufficient High speed baseline"
                        self.high_speed_baseline = reused
                    for c in classes:
                        if not compatible[c]:
                            off = {**configuration[c], "statistical_enabled": False}
                            configuration = {**configuration, c: off}
            self.high_speed = configuration
        except (OSError, ValueError, KeyError, TypeError) as error:
            level, problem = logging.ERROR, f"High speed not evaluated: {error}"
        if problem and (level, problem) != self.high_speed_problem:
            logging.getLogger(__name__).log(
                level, "camera_id %s: %s", self.camera_id, problem
            )
        self.high_speed_problem = (level, problem) if problem else None

    def keep_high_speed(self, baseline, manifest, configuration):
        """Save a reused High speed baseline by id with its source's manifest
        and the new percentiles; saved files are never replaced."""
        path = save_high_speed_baseline(baseline, self.folder.parent)
        manifest_file = manifest_path(path)
        if not manifest_file.exists():
            percentile = {
                c: configuration[c]["percentile"] for c in baseline["classes"]
            }
            manifest = {
                **manifest,
                "parameters": {**manifest["parameters"], "percentile": percentile},
                "baseline_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            save_json(manifest_file, manifest)

    def keep(self, current):
        """Keep a checked baseline by id under its feature's folder, with its
        manifest and the checksum of the kept bytes, and return the manifest
        file. A kept baseline is never replaced or deleted, so the snapshots
        that name it stay usable (FR-077)."""
        folder = self.folder / current.name
        make_directory(folder)
        path = folder / f"{current.built.id}.json"
        if not path.exists():
            replace_file(path, current.data)
        manifest_file = manifest_path(path)
        if not manifest_file.exists():
            manifest = dict(current.manifest)
            manifest["baseline_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            save_json(manifest_file, manifest)
        return manifest_file

    def archive(self, position):
        """Keep each input by id once, including its first record position."""
        settings_dir = self.folder / "settings"
        make_directory(settings_dir)
        settings_path = settings_dir / f"{self.settings_id}.json"
        if not settings_path.exists():
            save_json(
                settings_path,
                {
                    "id": self.settings_id,
                    "config_version": config_version(self.config),
                    "settings": asdict(self.config),
                    "first_record": position,
                },
            )
        for current in self.baselines:
            make_directory(self.folder / current.name)
            if current.built is None:
                continue
            # A rebuilt or snapshot baseline is kept before its first record
            # is known.
            manifest_file = self.keep(current)
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if "first_record" not in manifest:
                manifest["first_record"] = position
                save_json(manifest_file, manifest)
        direction, dwell = self.baselines
        return {
            "first_record": list(position),
            "settings_id": self.settings_id,
            "baseline_id": direction.built.id if direction.built is not None else None,
            "dwell_baseline_id": dwell.built.id if dwell.built is not None else None,
        }

    def context(self, position):
        """Use recorded inputs through the history's cursor, current ones after.
        An evaluation uses its snapshot's baselines, checked at start, for
        every record and archives nothing."""
        if self.snapshot is not None:
            direction, dwell = self.baselines
            return (
                direction.built,
                self.config,
                direction.training,
                dwell.built,
                dwell.training,
            )
        changes = self.data["changes"]
        recorded = self.data["cursor"]
        if recorded is None or position > tuple(recorded):
            for current in self.baselines:
                self.refresh_baseline(current)
            self.refresh_high_speed()
            direction, dwell = self.baselines
            if (
                not changes
                or changes[-1]["settings_id"] != self.settings_id
                or changes[-1]["baseline_id"]
                != (direction.built.id if direction.built is not None else None)
                # histories from before #297 have no dwell baseline id
                or changes[-1].get("dwell_baseline_id")
                != (dwell.built.id if dwell.built is not None else None)
            ):
                changes.append(self.archive(position))
            self.data["cursor"] = list(position)
            self.dirty = True
        change = next(
            (
                item
                for item in reversed(changes)
                if tuple(item["first_record"]) <= position
            ),
            None,
        )
        if change is None:
            raise SystemExit(f"no statistical history for record {position}")
        key = (
            change["settings_id"],
            change["baseline_id"],
            change.get("dwell_baseline_id"),
        )
        if key not in self.contexts:
            settings_path = self.folder / "settings" / f"{key[0]}.json"
            stored = json.loads(settings_path.read_text(encoding="utf-8"))
            config = statistics_settings(stored["settings"])
            built, training = None, set()
            if key[1] is not None:
                built, training = checked_baseline(
                    self.folder / "direction" / f"{key[1]}.json",
                    self.camera_id,
                    config,
                    self.folder / "settings",
                )
            dwell, dwell_training = None, set()
            if key[2] is not None:
                dwell, dwell_training = checked_dwell_baseline(
                    self.folder / "dwell" / f"{key[2]}.json",
                    self.camera_id,
                    config,
                )
            # Records advance through history in order. Old contexts remain
            # archived and can be loaded again, without retaining every old
            # baseline and its training sets after a learning transition.
            self.contexts.clear()
            self.contexts[key] = (
                built,
                config,
                training,
                dwell,
                dwell_training,
            )
        return self.contexts[key]

    def save(self):
        if self.dirty and self.snapshot is None:
            save_json(self.path, self.data)
            self.dirty = False


def label(text):
    """A snapshot label, which names a file, so it stays in its folder."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text):
        raise argparse.ArgumentTypeError(
            f"invalid label {text!r}: use letters, digits, '.', '_' and '-'"
        )
    return text


def snapshot_path(camera_id, name):
    folder = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
    return folder / str(camera_id) / "snapshots" / f"{name}.json"


def snapshot(args):
    """Save a frozen, labelled snapshot of the baselines a camera uses now:
    each is kept by id, and the snapshot lists their ids (FR-077). A label is
    never saved twice, so a snapshot never changes."""
    path = snapshot_path(args.camera, args.label)
    if path.exists():
        raise SystemExit(f"snapshot {args.label} already exists: {path}")
    history = RunHistory(args.camera, saved_settings(args.camera))
    for current in history.baselines:
        history.refresh_baseline(current)
    kept = [current for current in history.baselines if current.built is not None]
    if not kept:
        raise SystemExit(f"camera_id {args.camera}: no baseline in use to snapshot")
    for current in kept:
        history.keep(current)
    ids = [current.built.id for current in kept]
    make_directory(path.parent)
    save_json(
        path, {"label": args.label, "camera_id": args.camera, "baseline_ids": ids}
    )
    print(f"snapshot {args.label}: {', '.join(ids)} in {path}")


def snapshot_baselines(camera_id, name):
    """{feature: baseline id} of a camera's snapshot, or None without one."""
    path = snapshot_path(camera_id, name)
    if not path.is_file():
        return None
    ids = json.loads(path.read_text(encoding="utf-8"))["baseline_ids"]
    return {
        feature: baseline_id
        for baseline_id in ids
        for feature in ("direction", "dwell")
        if (path.parent.parent / feature / f"{baseline_id}.json").is_file()
    }


def remember_record(seen, filename, identity):
    """Keep the follower's two-file recovery window; return whether an ID is new."""
    fresh = not any(identity in identities for identities in seen.values())
    seen.setdefault(filename, set()).add(identity)
    for old in sorted(seen)[:-2]:
        del seen[old]
    return fresh


def recent_record_ids(records_dir, camera_id, entry):
    """Restore per-file IDs, or migrate the old lifetime list from records.

    Every valid record through the saved cursor has been seen. Reconstruct
    only the last two buckets, without creating another lifetime ID set.
    Published event IDs still protect a replay from a cursor older than the
    event file. Old output state is rewritten only after publication succeeds.
    """
    if isinstance(entry["seen"], dict):
        return {name: set(ids) for name, ids in sorted(entry["seen"].items())[-2:]}
    seen = {}
    if entry["cursor"] is not None:
        for record, position in read_records(
            records_dir, int(camera_id), RECORD_SCHEMA_VERSION
        ):
            if position > tuple(entry["cursor"]):
                break
            remember_record(seen, position[0], record["record_id"])
    return seen


def run(args):
    cameras = load_cameras(load_settings(os.environ).camera_config)
    histories = {}
    for camera in cameras:
        frozen = None
        if args.snapshot is not None:
            frozen = snapshot_baselines(camera.camera_id, args.snapshot)
            if frozen is None:
                logging.getLogger(__name__).warning(
                    "camera_id %s: no snapshot %s, not evaluated",
                    camera.camera_id,
                    args.snapshot,
                )
                continue
        histories[str(camera.camera_id)] = RunHistory(
            camera.camera_id, saved_settings(camera.camera_id), frozen, camera.image
        )
    if args.snapshot is not None and not histories:
        raise SystemExit(f"no camera has snapshot {args.snapshot}")
    folder = Path(args.out) / "micro_event"
    make_directory(folder)
    lock = claim(folder)
    try:
        # Log baseline problems at start too, not only at a camera's first new
        # record, so a run without records is not silent (#201).
        for history in histories.values():
            for current in history.baselines:
                history.refresh_baseline(current)
            history.refresh_high_speed()
        state_path = folder / "wrong_direction.statistical.state.json"
        state = (
            json.loads(state_path.read_text(encoding="utf-8"))
            if state_path.exists()
            else {"cameras": {}}
            | ({"snapshot": args.snapshot} if args.snapshot is not None else {})
        )
        if state.get("snapshot") != args.snapshot:
            # Evaluation and live events never share an output folder (FR-077)
            raise SystemExit(
                f"{args.out} holds the events of snapshot {state.get('snapshot')},"
                f" not {args.snapshot}: use another --out"
            )
        camera_file = folder / "wrong_direction.statistical.camera.json"
        if "cameras" not in state:
            # Old output state has a single cursor. Its binding identifies
            # the owner even when a second camera has since been listed.
            if camera_file.is_file():
                owner = str(
                    json.loads(camera_file.read_text(encoding="utf-8"))["camera_id"]
                )
            elif len(histories) == 1:
                owner = next(iter(histories))
            else:
                raise SystemExit(
                    f"cannot identify the camera of the old cursor: {state_path}"
                )
            state = {"cameras": {owner: state}}
        # Retired track paths never recover pending events or suppression state.
        state.pop("scatter_pending", None)
        state.pop("gathering_pending", None)
        for entry in state["cameras"].values():
            entry.pop("scatter_reported", None)
            entry.pop("gathering_episodes", None)
            # the pairing window of the removed proximity (#1292)
            entry.pop("window_from", None)
        for camera in histories:
            state["cameras"].setdefault(camera, {"cursor": None, "seen": {}})
        state_changed = any(
            isinstance(state["cameras"][camera]["seen"], list) for camera in histories
        )
        seen = {
            camera: recent_record_ids(args.records, camera, state["cameras"][camera])
            for camera in histories
        }
        direction_file = EventFile(folder / SNAPSHOT, "event_order", histories)
        dwell_file = EventFile(folder / DWELL_SNAPSHOT, "dwell_event_order", histories)
        high_speed_file = EventFile(
            folder / HIGH_SPEED_SNAPSHOT, "high_speed_event_order", histories
        )
        # The published events seed #900's once per track and config version,
        # so a restart publishes none twice.
        episodes = HighSpeedEpisodes()
        for event in published_events(high_speed_file.path):
            episodes.statistical(event)
        first = True
        while True:
            advanced = False
            for camera, history in histories.items():
                history.poll_settings(args.records)
                current = state["cameras"][camera]
                camera_advanced = False
                skips = Counter()
                for record, cursor in read_records(
                    args.records, int(camera), RECORD_SCHEMA_VERSION, current["cursor"]
                ):
                    # A rebuild that finishes during a long batch applies from
                    # the next record, not from the next poll.
                    if history.rebuild is not None and history.rebuild.result.done():
                        history.poll_settings(args.records)
                    history.finish_learning(args.records, wait=args.once)
                    (
                        built,
                        config,
                        training,
                        dwell,
                        dwell_training,
                    ) = history.context(cursor)
                    history.learn(args.records, record, cursor)
                    current["cursor"] = cursor
                    advanced = True
                    camera_advanced = True
                    if not remember_record(
                        seen[camera], cursor[0], record["record_id"]
                    ):
                        continue
                    if history.high_speed_baseline is not None:
                        event = score_high_speed(
                            record,
                            history.high_speed_baseline,
                            history.high_speed,
                            history.image,
                        )
                        if event is not None and episodes.statistical(event):
                            high_speed_file.add(history, event)
                    if built is not None and record["record_id"] not in training:
                        for event in statistical_events([record], built, config):
                            direction_file.add(history, event)
                    if dwell is not None and record["record_id"] not in dwell_training:
                        reason = dwell_skip_reason(record)
                        if reason:
                            skips[reason] += 1
                            continue
                        event = score_dwell(record, dwell, config)
                        if event is not None:
                            dwell_file.add(history, event)
                log_dwell_skips(camera, skips)
                # Keep a rebuild that finished after the last record, so its
                # baselines are stored now and apply from the next record.
                history.finish_learning(args.records, wait=args.once)
                if camera_advanced or isinstance(current["seen"], list):
                    current["seen"] = {
                        name: sorted(ids) for name, ids in sorted(seen[camera].items())
                    }
            added = direction_file.new_lines()
            added_dwell = dwell_file.new_lines()
            added_high_speed = high_speed_file.new_lines()
            for history in histories.values():
                history.save()
            if added or first:
                direction_file.publish(added)
            if added_dwell or first:
                dwell_file.publish(added_dwell)
            if added_high_speed or first:
                high_speed_file.publish(added_high_speed)
            first = False
            if (
                advanced
                or state_changed
                or not state_path.exists()
                or camera_file.exists()
            ):
                save_json(state_path, state)
                state_changed = False
            if camera_file.exists():
                camera_file.unlink()
                sync_directory(folder)
            if args.once:
                return
            time.sleep(POLL_S)
    finally:
        lock.close()


def main():
    parser = argparse.ArgumentParser(description="CT3 statistical detector")
    commands = parser.add_subparsers(dest="name", required=True)
    build = commands.add_parser("baseline", help="build a baseline from records files")
    build.add_argument("--records", required=True)
    build.add_argument("--camera", required=True, type=int)
    build.add_argument("--from", dest="start", required=True, type=hour)
    build.add_argument("--to", dest="end", required=True, type=hour)
    # not with --event-type high_speed, which keeps its baseline under
    # BASELINE_DIR (#928)
    build.add_argument("--dataset")
    build.add_argument("--out")
    build.add_argument(
        "--event-type",
        choices=(
            "wrong_direction",
            "long_dwell",
            "high_speed",
        ),
        default="wrong_direction",
    )
    build.set_defaults(handler=baseline)
    follow = commands.add_parser("run", help="publish statistical events")
    follow.add_argument("--records", required=True)
    follow.add_argument("--out", required=True)
    follow.add_argument("--once", action="store_true", help="exit after catching up")
    follow.add_argument(
        "--snapshot",
        type=label,
        help="evaluate: score only against this snapshot's baselines, read-only",
    )
    follow.set_defaults(handler=run)
    freeze = commands.add_parser(
        "snapshot", help="save a frozen, labelled snapshot of a camera's baselines"
    )
    freeze.add_argument("--camera", required=True, type=int)
    freeze.add_argument("--label", required=True, type=label)
    freeze.set_defaults(handler=snapshot)
    args = parser.parse_args()
    if args.name == "baseline":
        given = [
            f"--{name}"
            for name in ("dataset", "out")
            if getattr(args, name) is not None
        ]
        if args.event_type == "high_speed":
            if given:
                build.error(
                    f"{', '.join(given)}: not used with --event-type {args.event_type}"
                )
        else:
            missing = [
                option for option in ("--dataset", "--out") if option not in given
            ]
            if missing:
                build.error(
                    f"the following arguments are required: {', '.join(missing)}"
                )
    logging.basicConfig(level=logging.INFO)
    try:
        args.handler(args)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
