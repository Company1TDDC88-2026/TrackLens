"""Query API: serves micro_events from the event store to the operator UI.

    python -m company1.api.app

Events come back flattened in the shape of docs/design/01-data-model.md section 8, so
the UI never joins anything. Every stored row is returned; callers filter.
/events and /events/feed take camera_id, event_type, class_type and
detector (rule or statistical), and /events also start and end; they combine.

    GET /events            timeline and search, newest event_time first
    GET /events/feed       notifications, in the order events were stored
    GET /events/feed/cursor  where the feed ends now, to start from now
    GET /events/{id}       one event
    PUT /events/{id}/reviewed  mark an event as reviewed, keeping its first mark
    DELETE /events/{id}    delete an event with its clip and image (SC-013)
    DELETE /events         delete every event with its clip and image (SC-013)
    POST /events/delete    delete the listed events with their clips and
                           images (SC-013); body {"event_ids": [...]}
    GET /clips/<file>      clip files and event images, so clip.path and
                           image_path work relative to the API
    GET /health            database reachable
    GET /health/video      the video buffer has fresh video from every camera
    GET /health/storage    how full the clips' volume is and the database's
                           size; 503 from 80% (#1262)
    GET /health/cameras    per camera: are metadata, frames and video
                           delivering (FR-049, FR-141)
    PUT|GET|DELETE /cameras/{id}/rules/{type}  save, read or delete one type of
                           the camera's rules: wrong_direction, forbidden_zone
                           or long_dwell, or its man_down or
                           gathering configuration, whose GET answers the
                           defaults before a save (ADR 0016; data model 01,
                           section 5); gathering's GET also answers its
                           sensitivity level, parameters and levels, and its
                           PUT needs version and sensitivity_level (#883);
                           sudden_scatter answers the same way, its
                           PUT needs version (#1142)
    GET /cameras/{id}/statistics  the camera's statistics settings, versions,
                                  level table and parameter ranges
    PUT /cameras/{id}/statistics  save the camera's statistics settings
    GET /cameras/{id}/baselines  the baselines currently used by the camera,
                           with Gathering's frame baseline,
                           and Sudden scatter's frame readiness this hour (#1222)
                           and Overcrowding's this hour (#1229)
    GET /cameras/{id}/baselines/{feature}/distribution  a dwell or direction
                           baseline as chart data, with what the detector flags
                           under the saved or a previewed setting (FR-097)
    GET /cameras/{id}/baselines/gathering/distribution  a Gathering baseline's
                           group sizes for an hour and input, with what is
                           flagged under the saved or a previewed
                           gathering_percentile (#887)
    GET /cameras/{id}/baselines/overcrowding/distribution  an Overcrowding
                           baseline hour's people counts, with what is
                           flagged at the defaults file's percentile (#1229)
    GET /cameras/{id}/baselines/dead_zone/distribution  a Dead Zone baseline's
                           Human-presence share per local hour before today,
                           with readiness and what qualifies at the defaults
                           file's settings (#1284)
    GET /cameras/{id}/snapshot   the camera's stored still image
    POST /cameras/{id}/snapshot  take a new still from the newest buffered video
    GET /docs              interactive documentation
    GET /                  the built operator UI, when UI_DIR is set

The feed pages on seq rather than event_time because tracks arrive out of time
order: poll with after=<cursor from the previous response>.
Every event carries reviewed_at, null until marked, then the API's UTC time,
and loaded_at, when the store loaded it: the processing time, not event_time.
Only reviewed_at is changed; marking does not advance the feed cursor.
A deleted event keeps its row with deleted_at set, so reloading the event
files does not bring it back, but no route answers it again.

Rules are saved through company1.rules.config, the store the detector reads, one
file per camera and type (ADR 0016); the contract is in
docs/design/01-data-model.md. The rule routes per type answer errors like the
statistics routes below.

Statistics settings are saved through
company1.rules.config.ConfigurationStore,
statistics.json beside the camera's rules, with DETECTOR_CONFIG_DIR as
a read-only legacy fallback (ADR 0014, ADR 0016). A camera is known when
CAMERA_CONFIG lists it; before its first save GET answers the defaults with
saved false and file_version null, and the first PUT sends file_version null.
The bodies are CT3's interface to CT4 for sprint 2 (data model 02, section
2.9). Errors are CT1's (data model 01, section 8): a 422 is {"errors": [...]}
with an entry per invalid field, and a 404 or 409 is {"error": "<code>", ...}.

The video buffer keeps each camera's video in <VIDEO_BUFFER_DIR>/<camera_id>/
(#320). /health/video is ok only when every camera in CAMERA_CONFIG has fresh
video, and its 503 names each camera without. The still is one JPEG per
listed camera, <SNAPSHOT_DIR>/<camera_id>.jpg, taken from that camera's
folder and replaced on every POST; a camera that is not listed has none.

/health/cameras reads capture's <STATUS_DIR>/<camera_id>.json, its separate
<camera_id>.frames.json when the frame topic is configured, and the video
buffer, so the API runs next to capture; on staging every camera reports
no_status. The shape is in docs/design/01-data-model.md section 8.

Settings come from environment variables: DATABASE_URL (see
company1.store.db), CLIPS_DIR, VIDEO_BUFFER_DIR, STATUS_DIR, SNAPSHOT_DIR,
CAMERA_CONFIG, RULES_DIR, DETECTOR_CONFIG_DIR, CORS_ORIGINS (comma separated),
API_HOST, API_PORT, UI_DIR (the built UI, src/frontend/dist), TESTING_PAGE_ENABLED.
"""

import json
import logging
import math
import os
import shutil
import subprocess
import time
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from statistics import median
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, ValidationError

from company1.api import iso, testing
from company1.config import load_cameras, load_settings
from company1.derivation.configured_tailgating import configured
from company1.derivation.frame_detectors.camera_obstruction import (
    read_baseline_copy as read_obstruction_copy,
)
from company1.derivation.frame_detectors.dead_zone import (
    read_baseline_copy as read_dead_zone_copy,
)
from company1.derivation.frame_detectors.gathering import (
    baseline_period,
    read_frame_baseline_copy,
)
from company1.derivation.frame_detectors.overcrowding import (
    read_baseline_copy as read_overcrowding_copy,
)
from company1.derivation.frame_detectors.sudden_scatter import (
    SPEED_STEP,
)
from company1.derivation.frame_detectors.sudden_scatter import (
    _ranked_values as scatter_hour_values,
)
from company1.derivation.frame_detectors.sudden_scatter import (
    read_frame_baseline_copy as read_scatter_copy,
)
from company1.rules.config import (
    CAMERA_OBSTRUCTION_FIELDS,
    GATHERING_FIELDS,
    GATHERING_INTEGERS,
    GATHERING_OPTIONAL,
    SUDDEN_SCATTER_FIELDS,
    SUDDEN_SCATTER_INTEGERS,
    ConfigurationStore,
    RuleErrors,
    VersionConflict,
    checked_overcrowding_switch,
    checked_rule,
    load_defaults,
    man_down_configuration,
)
from company1.statistics.baseline import high_speed_configuration, manifest_path
from company1.statistics.camera_obstruction import ObstructionDetector
from company1.statistics.dead_zone import hour_readiness, observed_prior_dates
from company1.statistics.direction import flagged_bin, load_baseline
from company1.statistics.dwell import dwell_cutoff, dwell_pool, load_dwell_baseline
from company1.statistics.gathering import (
    BASELINE_SETTINGS,
    frame_hour_sizes,
    gathering_configuration,
    learning_enabled,
    score_group_size,
)
from company1.statistics.high_speed import (
    high_speed_compatibility,
    high_speed_readiness,
    reuse_high_speed_baseline,
)
from company1.statistics.overcrowding import threshold as overcrowding_threshold
from company1.statistics.settings import (
    BOOLEAN_SETTINGS,
    FLOAT_SETTINGS,
    REMOVED_STATISTICS,
    STATISTICS_FIELDS,
    StatisticsSettings,
    checked_setting,
    checked_settings,
    config_version,
    dwell_config_version,
    load_detector_defaults,
    outside,
    statistics_settings,
)
from company1.statistics.sudden_scatter import (
    round_to_step,
    scatter_configuration,
    score_candidate,
    score_speed,
)
from company1.store import db
from company1.video import segments

# the UI dev server; widen CORS_ORIGINS deliberately, never to *
UI_ORIGIN = "http://localhost:5173"

# segments are about a second long, so older than this means the buffer or
# the camera stopped
VIDEO_STALE_S = 5
# capture rewrites its status at least every 5 s; not doing so for longer
# than this means capture is not running
STATUS_STALE_S = 15
# /health/storage warns from here, well before writes fail on a full volume
STORAGE_WARN_PERCENT = 80

COLUMNS = """
    seq, event_id, camera_id, object_track_id, event_type, event_time, class_type,
    bounding_box, zone_id, related_track_id, attributes, clip_status, clip_path,
    clip_start_time, config_version, detector, anomaly, schema_version, reviewed_at,
    image_path, loaded_at
"""

# a filter left out (None) matches everything; a deleted event never does
FILTERS = """
    deleted_at IS NULL
    AND (%(camera_id)s::int IS NULL OR camera_id = %(camera_id)s)
    AND (%(event_type)s::text IS NULL OR event_type = %(event_type)s)
    AND (%(class_type)s::text IS NULL OR class_type = %(class_type)s)
    AND (%(detector)s::text IS NULL OR detector = %(detector)s)
"""

TIMELINE = f"""
SELECT {COLUMNS} FROM micro_event
WHERE {FILTERS}
    AND (%(start)s::timestamptz IS NULL OR event_time >= %(start)s)
    AND (%(end)s::timestamptz IS NULL OR event_time < %(end)s)
ORDER BY event_time DESC, event_id
LIMIT %(limit)s
"""

FEED = f"""
SELECT {COLUMNS} FROM micro_event
WHERE {FILTERS} AND seq > %(after)s
ORDER BY seq
LIMIT %(limit)s
"""

ONE = f"SELECT {COLUMNS} FROM micro_event WHERE event_id = %s AND deleted_at IS NULL"

REVIEW = f"""
UPDATE micro_event SET reviewed_at = coalesce(reviewed_at, %s)
WHERE event_id = %s AND deleted_at IS NULL
RETURNING {COLUMNS}
"""

DELETE_EVENT = """
UPDATE micro_event SET deleted_at = %s, clip_path = NULL, image_path = NULL
WHERE event_id = %s AND deleted_at IS NULL
RETURNING event_id
"""

DELETE_ALL = """
UPDATE micro_event SET deleted_at = %s, clip_path = NULL, image_path = NULL
WHERE deleted_at IS NULL
RETURNING event_id
"""

# unknown, repeated or already deleted ids return no row, so are not counted
DELETE_SELECTED = """
UPDATE micro_event SET deleted_at = %s, clip_path = NULL, image_path = NULL
WHERE event_id = ANY(%s) AND deleted_at IS NULL
RETURNING event_id
"""

# each sensitivity level sets one detector's threshold (ADR 0014)
LEVEL_THRESHOLDS = {
    "direction_sensitivity_level": "alpha",
    "dwell_sensitivity_level": "dwell_percentile",
}
CUSTOM = "custom"

# the parameters the settings screen shows, and whether the operator may edit
# them; the learning keys are deferred to the next sprint
PARAMETERS = {
    "alpha": True,
    "dwell_percentile": True,
    "d_min": True,
    "n_min": True,
    "dwell_neighbour_hours": True,
    "direction_enabled": True,
    "dwell_enabled": True,
    "learning_enabled": True,
    "learning_window_days": True,
    "learning_update_minutes": True,
    "k": False,
    "timezone": False,
}
STATISTICS_INTEGERS = tuple(
    name for name in PARAMETERS if name not in (*FLOAT_SETTINGS, *BOOLEAN_SETTINGS)
)
# Gathering's parameters on its settings screen; its time zone is shown, not
# edited there, like the statistics one (#883)
GATHERING_PARAMETERS = {
    name: name != "timezone" for name in GATHERING_FIELDS + GATHERING_OPTIONAL
}
# Sudden scatter's parameters, shown as Gathering's are (#1142)
SUDDEN_SCATTER_PARAMETERS = {name: name != "timezone" for name in SUDDEN_SCATTER_FIELDS}
# Camera obstruction's parameters, shown as Sudden scatter's are (#1166)
CAMERA_OBSTRUCTION_PARAMETERS = {
    name: name != "timezone" for name in CAMERA_OBSTRUCTION_FIELDS
}
FROZEN_MESSAGE = (
    "Enable learning to change these settings. Changes may rebuild the baseline."
)


class Clip(BaseModel):
    status: str  # pending, ready, partial or unavailable
    path: str | None  # set when ready or partial
    start_time: str | None  # when the clip begins; the event is event_time - this in


class Event(BaseModel):
    event_id: str
    camera_id: int
    object_track_id: str | None
    event_type: str
    event_time: str
    reviewed_at: str | None
    class_type: str | None
    bounding_box: dict
    zone_id: str | None
    related_track_id: str | None
    attributes: dict
    detector: str | None  # rule or statistical; null on rows loaded before #158
    anomaly: dict | None  # why a statistical event was flagged; null for rules
    schema_version: int | None  # null on rows loaded before #158
    clip: Clip
    image_path: str | None  # clips/<event_id>.jpg, null until the image exists
    config_version: str
    loaded_at: str  # when the store loaded the event, after event_time


class Timeline(BaseModel):
    events: list[Event]


class Feed(BaseModel):
    events: list[Event]
    cursor: int  # pass back as ?after= on the next poll


class Selection(BaseModel):
    event_ids: list[str] = Field(min_length=1)


class Cell(BaseModel):
    row: int
    column: int


class GridResolution(BaseModel):
    rows: int
    columns: int


class WrongWay(BaseModel):
    """A and B both empty (disabled) or both set, never the same cell."""

    grid_resolution: GridResolution
    source_cells: list[Cell]
    destination_cells: list[Cell]


class ForbiddenZone(BaseModel):
    grid_resolution: GridResolution
    forbidden_cells: list[Cell]  # empty saves a disabled rule


class LongDwell(BaseModel):
    max_seconds: int  # the whole camera view


class Tailgating(BaseModel):
    """A passage from A to B, then another within min_delta to max_delta s."""

    grid_resolution: GridResolution
    source_cells: list[Cell]
    destination_cells: list[Cell]
    min_delta: int | float
    max_delta: int | float
    enabled: bool


# the body of PUT /cameras/{id}/rules/{type} per type (ADR 0016, section 4);
# Every type is checked by checked_rule; models only parse the shape.
RULE_TYPES = {
    "wrong_direction": WrongWay,
    "forbidden_zone": ForbiddenZone,
    "long_dwell": LongDwell,
    "tailgating": Tailgating,
    "man_down": None,
    "gathering": None,
    "high_speed": None,
    "vehicle_exit_entry": None,
    "bag_handover": None,
    "sudden_scatter": None,
    "overcrowding": None,
    "camera_obstruction": None,
    "dead_zone": None,
    "blocked_view": None,
}
# types whose missing file means the defaults: GET answers them with
# "saved": false instead of 404 (ADR 0016, update of 2026-11-10); gathering
# answers its defaults with gathering_state (#883), camera_obstruction with
# obstruction_state (#1166)
DEFAULTS_WHEN_MISSING = ("man_down", "bag_handover")


def rule_errors(errors):
    """CT1's 422 for the rule routes: a field and a message per invalid input."""
    return {
        "errors": [
            {
                "field": ".".join(str(part) for part in error["loc"]) or "body",
                "message": error["msg"],
            }
            for error in errors
        ]
    }


def utc(moment):
    # a query time without an offset is taken as UTC, like everything stored
    if moment is not None and moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def event(row):
    clip = Clip(
        status=row["clip_status"],
        path=row["clip_path"],
        start_time=iso(row["clip_start_time"]),
    )
    return Event(
        event_id=row["event_id"],
        camera_id=row["camera_id"],
        object_track_id=(
            str(row["object_track_id"]) if row["object_track_id"] else None
        ),
        event_type=row["event_type"],
        event_time=iso(row["event_time"]),
        reviewed_at=iso(row["reviewed_at"]),
        class_type=row["class_type"],
        bounding_box=row["bounding_box"],
        zone_id=row["zone_id"],
        related_track_id=(
            str(row["related_track_id"]) if row["related_track_id"] else None
        ),
        attributes=row["attributes"],
        detector=row["detector"],
        anomaly=row["anomaly"],
        schema_version=row["schema_version"],
        clip=clip,
        image_path=row["image_path"],
        config_version=row["config_version"],
        loaded_at=iso(row["loaded_at"]),
    )


class StatisticsError(Exception):
    """An error answer of the statistics and rule routes in CT1's shape (data
    model 01, section 8): the body itself, not FastAPI's {"detail": ...}."""

    def __init__(self, status, body):
        self.status, self.body = status, body


def sensitivity_level(levels, threshold, value):
    """The level whose threshold is value, or custom; each detector on its own."""
    return next(
        (name for name, level in levels.items() if level[threshold] == value), CUSTOM
    )


def level_table(levels):
    """The level table as the settings screen shows it, labels and rates
    worked out from the defaults file's numbers."""
    return [
        {
            "level": name,
            "label": name.replace("_", " ").capitalize(),
            "rate": f"about 1 in {round(1 / level['alpha']):,} tracks",
            "alpha": level["alpha"],
            "dwell_percentile": level["dwell_percentile"],
        }
        for name, level in levels.items()
    ]


def percentile_levels(levels, threshold):
    """A level table of one percentile threshold as the settings screen shows
    it: Gathering's (#883) and Sudden scatter's (#1142)."""
    return [
        {
            "level": name,
            "label": name.replace("_", " ").capitalize(),
            threshold: level[threshold],
        }
        for name, level in levels.items()
    ]


def parameter_table(settings, parameters, integers):
    """Display texts, default and ranges of each parameter on the screen;
    integers names the editable ones that take whole numbers."""
    table = {}
    for name, editable in parameters.items():
        entry = settings[name]
        parameter = {
            "default": entry["default"],
            "label": entry["label"],
            "help": entry["help"],
        }
        if editable:
            parameter |= entry.get("allowed", {})
            for bound, value in entry.get("recommended", {}).items():
                parameter[f"recommended_{bound}"] = value
            if name in integers:
                parameter["integer"] = True
        table[name] = parameter | {"editable": editable}
    return table


def settings_state(statistics, version, levels):
    """What GET and a successful PUT both answer about the saved settings;
    version is None before the first save."""
    settings = StatisticsSettings(**statistics)
    state = {
        "saved": version is not None,
        "file_version": version,
        "config_versions": {
            "direction": config_version(settings),
            "dwell": dwell_config_version(settings),
        },
    }
    for key, threshold in LEVEL_THRESHOLDS.items():
        state[key] = sensitivity_level(levels, threshold, statistics[threshold])
    return state | {"statistics": statistics}


def gathering_state(configuration, defaults):
    """What GET and a successful PUT answer for Gathering (#883): the flat
    settings with camera_id and version, saved, the level the percentile
    belongs to, and the screen's parameter and level tables."""
    levels = defaults["levels"]
    return configuration | {
        "learning_enabled": learning_enabled(configuration),
        "saved": configuration["version"] is not None,
        "sensitivity_level": sensitivity_level(
            levels, "gathering_percentile", configuration["gathering_percentile"]
        ),
        "parameters": parameter_table(
            defaults["settings"], GATHERING_PARAMETERS, GATHERING_INTEGERS
        ),
        "levels": percentile_levels(levels, "gathering_percentile"),
    }


def scatter_state(configuration, defaults):
    """What GET and a successful PUT answer for Sudden scatter (#1142): the
    flat settings with camera_id and version, saved, and the screen's
    parameter table with units and level table. sensitivity_level is saved."""
    settings = defaults["settings"]
    parameters = parameter_table(
        settings, SUDDEN_SCATTER_PARAMETERS, SUDDEN_SCATTER_INTEGERS
    )
    return configuration | {
        "saved": configuration["version"] is not None,
        "parameters": {
            name: parameter | {"unit": settings[name]["unit"]}
            for name, parameter in parameters.items()
        },
        "levels": percentile_levels(defaults["levels"], "scatter_percentile"),
    }


def obstruction_state(configuration, defaults):
    """What GET and a successful PUT answer for Camera obstruction (#1166):
    the flat settings with camera_id and version, saved, and the screen's
    parameter table with units."""
    settings = defaults["settings"]
    parameters = parameter_table(
        settings, CAMERA_OBSTRUCTION_PARAMETERS, defaults["integer_settings"]
    )
    return configuration | {
        "saved": configuration["version"] is not None,
        "parameters": {
            name: parameter | {"unit": settings[name]["unit"]}
            if "unit" in settings[name]
            else parameter
            for name, parameter in parameters.items()
        },
    }


def blocked_view_state(configuration, defaults):
    settings = defaults["settings"]
    return configuration | {
        "saved": configuration["version"] is not None,
        "parameters": parameter_table(
            settings, dict.fromkeys(settings, True), defaults["integer_settings"]
        ),
    }


def version_errors(body):
    """The error of a PUT's version, which the route requires so a save never
    overwrites a saved file unchecked: Gathering (#883), Sudden scatter."""
    if "version" not in body:
        return [{"field": "version", "message": "version is missing"}]
    if body["version"] is not None and not isinstance(body["version"], str):
        return [{"field": "version", "message": "version must be a text or null"}]
    return []


def gathering_request(body, levels):
    """The settings of a Gathering PUT and the errors of its version and
    sensitivity_level. Both are required; a named level sets
    gathering_percentile from the table, whatever number was sent (FR-242)."""
    if not isinstance(body, dict):
        return body, []
    errors = version_errors(body)
    choices = [*levels, CUSTOM]
    level = body.get("sensitivity_level")
    if "sensitivity_level" not in body:
        errors.append(
            {"field": "sensitivity_level", "message": "sensitivity_level is missing"}
        )
    elif not isinstance(level, str) or level not in choices:
        errors.append(
            {
                "field": "sensitivity_level",
                "message": f"sensitivity_level must be "
                f"{', '.join(choices[:-1])} or {choices[-1]}",
            }
        )
    values = {
        key: value
        for key, value in body.items()
        if key not in ("version", "sensitivity_level")
    }
    if isinstance(level, str) and level in levels:
        values["gathering_percentile"] = levels[level]["gathering_percentile"]
    return values, errors


def gathering_learning(values, saved):
    """The errors of a Gathering PUT against a frozen baseline (#1014).

    A request without learning_enabled keeps the saved value. While the saved
    and the requested settings both disable learning, the settings that would
    rebuild or replace the frozen baseline must keep their saved values; one
    save may enable learning and change them.
    """
    if not isinstance(values, dict) or saved is None:
        return []
    if "learning_enabled" not in values and "learning_enabled" in saved:
        values["learning_enabled"] = saved["learning_enabled"]
    if learning_enabled(saved) or values.get("learning_enabled", True) is not False:
        return []
    return [
        {"field": name, "message": FROZEN_MESSAGE}
        for name in BASELINE_SETTINGS
        if name in values and values[name] != saved[name]
    ]


def setting_error(name, value, entry):
    """CT1's 422 entry for an invalid value of one setting, with its allowed
    bounds, otherwise None."""
    try:
        checked_setting(name, value, entry)
    except ValueError as invalid:
        message = str(invalid).removeprefix(f"{name} ")
        message = message[0].upper() + message[1:]
        return {"field": name, "value": value, "message": message} | entry.get(
            "allowed", {}
        )
    return None


def validation_errors(body, levels, settings):
    """Every invalid field of a PUT, in CT1's error shape (data model 01,
    section 8): the field's own name, the value sent (null when missing), a
    message and, for a setting, its allowed bounds."""
    errors = []

    def error(field, message, value=None, bounds=None):
        entry = {"field": field, "value": value, "message": message}
        errors.append(entry | (bounds or {}))

    if not isinstance(body, dict):
        error("body", "Must be an object", body)
        return errors
    choices = [CUSTOM, *levels]
    for key in body:
        if key not in ("file_version", "statistics", *LEVEL_THRESHOLDS):
            error(key, "Is not a field of the request", body[key])
    if "file_version" not in body:
        error("file_version", "Is missing")
    elif body["file_version"] is not None and not isinstance(body["file_version"], str):
        error("file_version", "Must be a text or null", body["file_version"])
    for key in LEVEL_THRESHOLDS:
        if key not in body:
            error(key, "Is missing")
        elif body[key] not in choices:
            error(key, f"Must be {', '.join(choices[:-1])} or {choices[-1]}", body[key])
    statistics = body.get("statistics")
    if "statistics" not in body:
        error("statistics", "Is missing")
    elif not isinstance(statistics, dict):
        error("statistics", "Must be an object of settings", statistics)
    else:
        for key in statistics:
            if key not in (*STATISTICS_FIELDS, *REMOVED_STATISTICS):
                error(key, "Is not a setting", statistics[key])
        for name in STATISTICS_FIELDS:
            bounds = settings[name].get("allowed")
            if name not in statistics:
                error(name, "Is missing", bounds=bounds)
                continue
            invalid = setting_error(name, statistics[name], settings[name])
            if invalid:
                errors.append(invalid)
    return errors


def range_warnings(statistics, settings):
    """A warning for each threshold outside its recommended range (FR-092)."""
    warnings = []
    for threshold in LEVEL_THRESHOLDS.values():
        value = statistics[threshold]
        limits = outside(value, settings[threshold].get("recommended", {}))
        if limits:
            warnings.append(
                f"{threshold} {value} is outside the recommended range ({limits}): "
                "a large share of tracks will be flagged and, with learning on, "
                "left out of the baseline."
            )
    return warnings


# each feature's folder, its current file and its history.json key
BASELINE_FILES = (
    ("direction", "direction.json", "baseline_id"),
    ("dwell", "track_duration_s.hourly.json", "dwell_baseline_id"),
)
DURATION_BINS = 20


def current_baseline_paths(folder):
    """The file of each feature's baseline in use under a camera's baseline
    folder, in BASELINE_FILES order, or None when its history.json is
    unreadable (data model 02, section 2.10). The latest history entry with a
    feature's key names its file; before there is one, the current file is
    used; a null id leaves the feature out."""
    path = folder / "history.json"
    try:
        changes = json.loads(path.read_text(encoding="utf-8"))["changes"]
        if not isinstance(changes, list):
            raise ValueError("history changes must be a list")
        if any(not isinstance(change, dict) for change in changes):
            raise ValueError("history change must be an object")
    except FileNotFoundError:
        changes = []
    except (OSError, ValueError, KeyError, TypeError) as error:
        logging.getLogger(__name__).warning("%s: %s", path, error)
        return None
    paths = {}
    for feature, current, key in BASELINE_FILES:
        change = next((item for item in reversed(changes) if key in item), None)
        if change is None:
            paths[feature] = folder / current
        elif change[key] is not None:
            paths[feature] = folder / feature / f"{change[key]}.json"
    return paths


def gathering_baseline(root, camera_id):
    """Read the frame runtime's published baseline copy without writing files.

    Return its identity, hourly sizes/counts and retained period, or None.
    Obsolete track baseline and check-history files are never consulted.
    """
    try:
        baseline = read_frame_baseline_copy(root, camera_id)["baseline"]
    except FileNotFoundError:
        return None
    start, end = baseline_period(baseline)
    return {
        "baseline_id": baseline["baseline_id"],
        "sizes": [frame_hour_sizes(baseline, hour) for hour in range(24)],
        "counts": baseline["sample_counts"],
        "source": "learned",
        "built_at": None,  # the copy has no build time
        "data_from": start and start.isoformat(),
        "data_to": end and end.isoformat(),
    }


def overcrowding_hours(baseline):
    """An Overcrowding baseline copy's {hour: {people: samples}} (#1229)."""
    return {
        int(hour): {int(people): n for people, n in samples}
        for hour, samples in baseline["hours"]
    }


def distribution_hour(raw_hour):
    """The required local hour, using the baseline routes' validation errors."""
    try:
        hour = int(raw_hour) if raw_hour is not None else None
    except ValueError:
        hour = None
    if hour is None or not 0 <= hour <= 23:
        raise StatisticsError(
            422,
            {
                "errors": [
                    {
                        "field": "hour",
                        "value": raw_hour,
                        "message": "Is missing"
                        if raw_hour is None
                        else "Must be from 0 to 23",
                    }
                ]
            },
        )
    return hour


def distribution_read_error(camera_id, feature, error, *, baseline_path=None):
    """Absent data is 404; a broken copy or a retrieval failure is 503."""
    missing = (
        isinstance(error, FileNotFoundError)
        and error.filename is not None
        and baseline_path is not None
        and Path(error.filename) == baseline_path
    )
    if not missing:
        logging.getLogger(__name__).warning(
            "camera %s %s baseline distribution: %s", camera_id, feature, error
        )
    raise StatisticsError(
        404 if missing else 503,
        {
            "error": "baseline_not_found" if missing else "baseline_unavailable",
            "camera_id": camera_id,
            "feature": feature,
        },
    ) from error


def distribution_settings(camera_id, feature):
    """The applicable per-camera settings, with the detector's defaults."""
    settings = {
        name: entry["default"]
        for name, entry in load_defaults(feature)["settings"].items()
    }
    return settings | (ConfigurationStore().get(camera_id, feature) or {})


def count_samples(pairs):
    """Validate a count histogram before presenting it as observations."""
    samples = {}
    for value, count in pairs:
        if type(value) is not int and not (
            isinstance(value, str) and value.isdecimal()
        ):
            raise ValueError("invalid baseline observation count")
        value = int(value)
        if value < 0 or type(count) is not int or count < 0 or value in samples:
            raise ValueError("invalid baseline count frequencies")
        samples[value] = count
    return samples


def scatter_distribution(values, score, candidate, baselines, settings, active, speed):
    """Exact-value bins and the first eligible value on the detector's grid.

    Both bin flags and the cutoff are obtained by asking the detector, so
    midrank ties, inclusive comparisons and the moving-away minimum agree.
    Speed flags assume that the separate moving-away minimum is satisfied.
    """
    step = SPEED_STEP if speed else 1
    field = "scatter_speed" if speed else "scatter_size"

    def decision(value):
        return score(candidate | {field: value}, baselines, settings)

    counts = Counter(values)
    bins = []
    for value, count in sorted(counts.items()):
        scored = decision(value) if active else None
        bins.append(
            {
                "value": value,
                "count": count,
                "percentile_rank": scored["percentile_rank"] if scored else None,
                "flagged": scored["qualifies"] if scored else None,
            }
        )
    cutoff = None
    if active:
        # A rank changes only at an observed value or just after it. Include
        # the moving-away minimum for the size condition as well.
        boundaries = set(values) | {
            float(round_to_step(value + step, step)) for value in values
        }
        if not speed:
            boundaries.add(settings["n_min_scatter"])
        cutoff = next(
            (value for value in sorted(boundaries) if decision(value)["qualifies"]),
            None,
        )
    return {
        "unit": "body heights per second" if speed else "tracks moving away",
        "sample_count": len(values),
        "step": step,
        "cutoff": cutoff,
        "cutoff_inclusive": True if cutoff is not None else None,
        "bins": bins,
    }


def duration_bins(values):
    """DURATION_BINS equal-width bins from the smallest to the largest of the
    sorted values, the largest counted in the last bin; one bin when they are
    all equal, none when there are no values."""
    if not values:
        return []
    low, high = values[0], values[-1]
    if low == high:
        return [{"from_s": low, "to_s": high, "count": len(values)}]
    width = (high - low) / DURATION_BINS
    counts = [0] * DURATION_BINS
    for value in values:
        counts[min(int((value - low) / width), DURATION_BINS - 1)] += 1
    return [
        {"from_s": low + i * width, "to_s": low + (i + 1) * width, "count": count}
        for i, count in enumerate(counts)
    ]


def create_app(
    dsn=None, clips_dir=None, cors_origins=None, video_dir=None, ui_dir=None
):
    rule_defaults = {name: load_defaults(name) for name in RULE_TYPES}
    load_defaults("statistics")  # missing defaults must also stop startup
    env = os.environ.get

    @asynccontextmanager
    async def lifespan(app):
        pool = ConnectionPool(
            dsn or db.url(),
            min_size=1,
            kwargs={"autocommit": True, "row_factory": dict_row},
            open=False,
        )
        pool.open()
        app.state.pool = pool
        try:
            yield
        finally:
            pool.close()

    app = FastAPI(title="TrackLens Query API", lifespan=lifespan)
    origins = cors_origins or env("CORS_ORIGINS", UI_ORIGIN).split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "PUT", "POST", "DELETE"],
    )
    clips_dir = Path(clips_dir or env("CLIPS_DIR", "clips"))
    app.mount("/clips", StaticFiles(directory=clips_dir, check_dir=False), name="clips")
    snapshot_dir = Path(env("SNAPSHOT_DIR", "data/snapshots"))

    def fetch(sql, params):
        with app.state.pool.connection() as conn:
            return conn.execute(sql, params).fetchall()

    testing_enabled = env("TESTING_PAGE_ENABLED") == "1"
    if testing_enabled:
        app.include_router(testing.router)

    @app.get("/features/testing")
    def testing_feature():
        return {"enabled": testing_enabled}

    @app.get("/health")
    def health():
        try:
            fetch("SELECT 1", None)
        except Exception as error:
            raise HTTPException(503, f"database unreachable: {error}") from error
        return {"status": "ok"}

    def cameras():
        return load_cameras(load_settings(os.environ).camera_config)

    # ponytail: reads the buffer's files, so the API must run on the buffer's
    # machine; have the buffer report a heartbeat if they are ever split
    def newest_video(camera_id):
        """The camera's newest buffered segment and its age, or None."""
        root = Path(video_dir or env("VIDEO_BUFFER_DIR", "data/live/video"))
        found = segments.read(root / str(camera_id))
        return (found[-1], time.time() - found[-1].end) if found else None

    def fresh_video(camera_id):
        """The camera's newest buffered segment and its age, or 503 naming the
        camera when it has none."""
        newest = newest_video(camera_id)
        if newest is None:
            raise HTTPException(503, f"no buffered video from camera {camera_id}")
        age = newest[1]
        if age > VIDEO_STALE_S:
            raise HTTPException(
                503, f"no new video from camera {camera_id} for {age:.0f} s"
            )
        return newest

    @app.get("/health/video")
    def video_health():
        ages, missing = [], []
        for camera in cameras():
            try:
                ages.append(fresh_video(camera.camera_id)[1])
            except HTTPException as error:
                missing.append(error.detail)
        if missing:
            raise HTTPException(503, "; ".join(missing))
        return {"status": "ok", "age_s": round(max(ages), 1)}

    @app.get("/health/storage")
    def storage_health():
        # the clip folder appears with the first clip; its volume exists before
        folder = clips_dir
        while not folder.exists() and folder != folder.parent:
            folder = folder.parent
        usage = shutil.disk_usage(folder)
        try:
            database = fetch(
                "SELECT pg_database_size(current_database()) AS bytes", None
            )[0]["bytes"]
        except Exception as error:
            raise HTTPException(503, f"database unreachable: {error}") from error
        percent = round(100 * usage.used / usage.total, 1)
        warn = percent >= STORAGE_WARN_PERCENT
        body = {
            "status": "full" if warn else "ok",
            "data": {
                "used_bytes": usage.used,
                "total_bytes": usage.total,
                "percent": percent,
            },
            "database_bytes": database,
        }
        return JSONResponse(body, status_code=503 if warn else 200)

    def metadata_status(camera_id, suffix=""):
        path = Path(load_settings(os.environ).status_dir) / f"{camera_id}{suffix}.json"
        try:
            written = json.loads(path.read_text())
        except FileNotFoundError:  # capture never ran
            return {
                "ok": False,
                "since": None,
                "reason": "no_status",
                "http_status": None,
            }
        updated = datetime.fromisoformat(written["updated_at"])
        age = (datetime.now(timezone.utc) - updated).total_seconds()
        # a clean stop is never refreshed, and stays stopped
        if written["reason"] != "stopped" and age > STATUS_STALE_S:
            return {
                "ok": False,
                "since": written["updated_at"],
                "reason": "stale",
                "http_status": None,
            }
        return {
            "ok": written["connected"],
            "since": written["since"],
            "reason": written["reason"],
            "http_status": written["http_status"],
        }

    @app.get("/health/cameras")
    def camera_health():
        report = []
        for camera in sorted(cameras(), key=lambda c: c.camera_id):
            newest = newest_video(camera.camera_id)
            age = None if newest is None else newest[1]
            report.append(
                {
                    "camera_id": camera.camera_id,
                    "metadata": metadata_status(camera.camera_id),
                    "frames": (
                        metadata_status(camera.camera_id, ".frames")
                        if "com.axis.scene.frame.v1" in camera.capture_topics
                        else None
                    ),
                    "video": {
                        "ok": age is not None and age <= VIDEO_STALE_S,
                        "age_s": None if age is None else round(age, 1),
                    },
                }
            )
        return report

    @app.get("/events", response_model=Timeline)
    def timeline(
        camera_id: int | None = None,
        event_type: str | None = None,
        class_type: str | None = None,
        detector: Literal["rule", "statistical"] | None = None,
        start: datetime | None = Query(None, description="event_time >= start"),
        end: datetime | None = Query(None, description="event_time < end"),
        limit: int = Query(100, ge=1, le=1000),
    ):
        rows = fetch(
            TIMELINE,
            {
                "camera_id": camera_id,
                "event_type": event_type,
                "class_type": class_type,
                "detector": detector,
                "start": utc(start),
                "end": utc(end),
                "limit": limit,
            },
        )
        return Timeline(events=[event(r) for r in rows])

    @app.get("/events/feed", response_model=Feed)
    def feed(
        after: int = Query(0, ge=0, description="cursor from the previous poll"),
        camera_id: int | None = None,
        event_type: str | None = None,
        class_type: str | None = None,
        detector: Literal["rule", "statistical"] | None = None,
        limit: int = Query(100, ge=1, le=1000),
    ):
        rows = fetch(
            FEED,
            {
                "after": after,
                "camera_id": camera_id,
                "event_type": event_type,
                "class_type": class_type,
                "detector": detector,
                "limit": limit,
            },
        )
        cursor = rows[-1]["seq"] if rows else after
        return Feed(events=[event(r) for r in rows], cursor=cursor)

    @app.get("/events/feed/cursor")
    def feed_cursor():
        """The current end of the feed: poll with after=cursor to start from now."""
        rows = fetch(db.FEED_CURSOR, None)
        return {"cursor": rows[0]["seq"]}

    @app.get("/events/{event_id}", response_model=Event)
    def one(event_id: str):
        rows = fetch(ONE, (event_id,))
        if not rows:
            raise HTTPException(404, f"no event {event_id}")
        return event(rows[0])

    @app.put("/events/{event_id}/reviewed", response_model=Event)
    def mark_reviewed(event_id: str):
        rows = fetch(REVIEW, (datetime.now(timezone.utc), event_id))
        if not rows:
            raise HTTPException(404, f"no event {event_id}")
        return event(rows[0])

    @app.delete("/events/{event_id}", status_code=204)
    def delete_event(event_id: str):
        """Hide the event and delete its clip and image. A file that cannot be
        deleted rolls the deletion back, so it is never left behind unseen."""
        with app.state.pool.connection() as conn, conn.transaction():
            now = datetime.now(timezone.utc)
            if not conn.execute(DELETE_EVENT, (now, event_id)).fetchall():
                raise HTTPException(404, f"no event {event_id}")
            for suffix in (".mp4", ".jpg"):
                (clips_dir / f"{event_id}{suffix}").unlink(missing_ok=True)

    def delete_files(rows):
        """The clip and image of each marked row; raises inside the caller's
        transaction, so a file that cannot be deleted rolls the marks back."""
        for row in rows:
            for suffix in (".mp4", ".jpg"):
                (clips_dir / f"{row['event_id']}{suffix}").unlink(missing_ok=True)

    @app.delete("/events")
    def delete_all_events():
        """Hide every event and delete their clips and images, as delete_event
        does: a file that cannot be deleted rolls the whole deletion back."""
        with app.state.pool.connection() as conn, conn.transaction():
            now = datetime.now(timezone.utc)
            rows = conn.execute(DELETE_ALL, (now,)).fetchall()
            delete_files(rows)
        return {"deleted": len(rows)}

    # POST, not DELETE with a body: proxies may drop it, and a list of ids
    # can be too long for a URL (#1160)
    @app.post("/events/delete")
    def delete_selected_events(body: Any = Body(None)):
        """Hide the listed events and delete their clips and images, as
        delete_all_events does, in one transaction."""
        try:
            event_ids = Selection.model_validate(body).event_ids
        except ValidationError as error:
            raise StatisticsError(422, rule_errors(error.errors())) from error
        with app.state.pool.connection() as conn, conn.transaction():
            now = datetime.now(timezone.utc)
            rows = conn.execute(DELETE_SELECTED, (now, event_ids)).fetchall()
            delete_files(rows)
        return {"deleted": len(rows)}

    def rule_target(camera_id, rule_type):
        """404 for a camera not in CAMERA_CONFIG or a type ADR 0016 does not name."""
        listed(camera_id)
        if rule_type not in RULE_TYPES:
            raise StatisticsError(404, {"error": "unknown_rule_type"})

    @app.put("/cameras/{camera_id}/rules/{rule_type}")
    def save_rule_configuration(camera_id: int, rule_type: str, body: Any = Body(None)):
        """Replace one type of the camera's rules; the other types are untouched.
        A rejected save keeps the saved configuration."""
        rule_target(camera_id, rule_type)
        model = RULE_TYPES[rule_type]
        request_errors = []
        if rule_type == "gathering":
            configuration, request_errors = gathering_request(
                body, rule_defaults[rule_type]["levels"]
            )
            request_errors += gathering_learning(
                configuration, ConfigurationStore().get(camera_id, rule_type)
            )
        elif isinstance(body, dict):
            configuration = {
                key: value for key, value in body.items() if key != "version"
            }
            if rule_type == "sudden_scatter":
                request_errors = version_errors(body)
            if rule_type == "blocked_view" and "version" in body:
                request_errors = version_errors(body)
        else:
            configuration = body
        try:
            # only enabled is saved (#1146, #1181)
            if rule_type in ("overcrowding", "dead_zone"):
                values = checked_overcrowding_switch(
                    configuration, rule_defaults[rule_type]
                )
            else:
                values = checked_rule(
                    rule_type, configuration, rule_defaults[rule_type]
                )
            if model is not None:
                values = model.model_validate(values, strict=True).model_dump()
        except ValidationError as error:
            raise StatisticsError(422, rule_errors(error.errors())) from error
        except RuleErrors as error:
            errors = error.errors
            if rule_type == "sudden_scatter":  # each with its allowed values
                settings = rule_defaults[rule_type]["settings"]
                errors = [
                    entry | {"allowed": settings[entry["field"]]["allowed"]}
                    if "allowed" in settings.get(entry["field"], {})
                    else entry
                    for entry in errors
                ]
            raise StatisticsError(422, {"errors": request_errors + errors}) from error
        except ValueError as error:
            raise StatisticsError(
                422, rule_errors([{"loc": (), "msg": str(error)}])
            ) from error
        if request_errors:
            raise StatisticsError(422, {"errors": request_errors})
        store = ConfigurationStore()
        try:
            version_check = (
                {"expected_version": body.get("version")}
                if "version" in body or rule_type == "blocked_view"
                else {}
            )
            store.save(camera_id, rule_type, values, **version_check)
        except VersionConflict as error:
            raise StatisticsError(
                409,
                {"error": "version_conflict", "current_version": error.current_version},
            ) from error
        except RuleErrors as error:
            raise StatisticsError(422, {"errors": error.errors}) from error
        except ValueError as error:  # a safety net
            raise StatisticsError(
                422, rule_errors([{"loc": (), "msg": str(error)}])
            ) from error
        saved = store.get(camera_id, rule_type)
        warnings = []
        if (
            rule_type == "long_dwell"
            and saved["max_seconds"]
            == rule_defaults[rule_type]["max_seconds"]["warning_at"]
        ):
            warnings.append(
                "The camera splits tracks after 10 minutes, so this limit "
                "may never be exceeded."
            )
        if rule_type in (
            "man_down",
            "vehicle_exit_entry",
            "bag_handover",
            "overcrowding",
            "dead_zone",
        ):
            saved = saved | {"saved": True}
        if rule_type == "camera_obstruction":
            saved = obstruction_state(saved, rule_defaults[rule_type])
        if rule_type == "gathering":
            saved = gathering_state(saved, rule_defaults[rule_type])
        if rule_type == "sudden_scatter":
            saved = scatter_state(saved, rule_defaults[rule_type])
        if rule_type == "blocked_view":
            saved = blocked_view_state(saved, rule_defaults[rule_type])
        return saved | {"warnings": warnings}

    @app.get("/cameras/{camera_id}/rules/{rule_type}")
    def rule_configuration(camera_id: int, rule_type: str):
        """The saved configuration of one type, so Admin opens on it (FR-027).
        A type in DEFAULTS_WHEN_MISSING answers its defaults before a save."""
        rule_target(camera_id, rule_type)
        store = ConfigurationStore()
        if rule_type == "man_down":  # the runtime's boundary (#553)
            configuration = man_down_configuration(
                store, camera_id, rule_defaults[rule_type]
            )
            del configuration["max_gap_seconds"]  # stays in the backend
            return configuration | {"saved": configuration["version"] is not None}
        saved = store.get(camera_id, rule_type)
        if rule_type in ("gathering", "sudden_scatter"):  # with screen tables
            defaults = rule_defaults[rule_type]
            if saved is None:
                saved = {"version": None, "camera_id": camera_id} | {
                    name: entry["default"]
                    for name, entry in defaults["settings"].items()
                }
            if rule_type == "sudden_scatter":  # (#1142)
                return scatter_state(saved, defaults)
            return gathering_state(saved, defaults)
        if rule_type == "camera_obstruction":  # with its screen table (#1166)
            defaults = rule_defaults[rule_type]
            if saved is None:
                saved = {"version": None, "camera_id": camera_id} | {
                    name: entry["default"]
                    for name, entry in defaults["settings"].items()
                }
            return obstruction_state(saved, defaults)
        if rule_type == "blocked_view":
            defaults = rule_defaults[rule_type]
            if saved is None:
                saved = {"version": None, "camera_id": camera_id} | {
                    name: entry["default"]
                    for name, entry in defaults["settings"].items()
                }
            return blocked_view_state(saved, defaults)
        if rule_type in ("vehicle_exit_entry", "bag_handover"):  # enabled only
            if saved is not None:
                return saved | {"saved": True}
            enabled = rule_defaults[rule_type]["enabled"]["default"]
            return {
                "version": None,
                "camera_id": camera_id,
                "enabled": enabled,
                "saved": False,
            }
        if rule_type == "overcrowding":  # enabled only, events on by default (#1146)
            if saved is not None:
                return saved | {"saved": True}
            return {
                "version": None,
                "camera_id": camera_id,
                "enabled": True,
                "saved": False,
            }
        if rule_type == "dead_zone":  # enabled only, events off by default (#1181)
            if saved is not None:
                return saved | {"saved": True}
            return {
                "version": None,
                "camera_id": camera_id,
                "enabled": False,
                "saved": False,
            }
        if rule_type in DEFAULTS_WHEN_MISSING:
            if saved is not None:
                return saved | {"saved": True}
            settings = rule_defaults[rule_type]["settings"]
            defaults = {name: entry["default"] for name, entry in settings.items()}
            return {
                "version": None,
                "camera_id": camera_id,
                **defaults,
                "saved": False,
            }
        if rule_type == "tailgating" and not configured(saved):
            saved = None  # a file from before A, B and the deltas (FR-285)
        if saved is None:
            raise StatisticsError(404, {"error": "rule_not_found"})
        return saved

    @app.get("/cameras/{camera_id}/rules/high_speed/parameters")
    def high_speed_parameters(camera_id: int):
        """Editor metadata, available before the camera has saved settings."""
        rule_target(camera_id, "high_speed")
        defaults = rule_defaults["high_speed"]
        return {
            "classes": defaults["classes"],
            "parameters": {
                name: {
                    "default": setting.get("default"),
                    "label": setting["label"],
                    "help": setting["help"],
                    "editable": name in defaults["class_settings"],
                    **setting.get("allowed", {}),
                }
                for name, setting in defaults["settings"].items()
            },
        }

    @app.post("/cameras/{camera_id}/rules/blocked_view/calibration", status_code=202)
    def request_blocked_view_calibration(camera_id: int):
        from company1.rules.blocked_view_calibration import request_capture

        listed(camera_id)
        return {"id": request_capture(ConfigurationStore().dir, camera_id)}

    @app.get("/cameras/{camera_id}/rules/blocked_view/calibration")
    def blocked_view_calibration_status(camera_id: int):
        from company1.rules.blocked_view_calibration import read_json, status_path

        listed(camera_id)
        path = status_path(load_settings(os.environ).status_dir, camera_id)
        status = read_json(path)
        if status is None:
            return {"camera_id": camera_id, "state": "no_reference", "updated_at": None}
        return status

    @app.delete("/cameras/{camera_id}/rules/{rule_type}", status_code=204)
    def delete_rule_configuration(camera_id: int, rule_type: str):
        """Delete one type of the camera's rules; 204 also when none was saved."""
        rule_target(camera_id, rule_type)
        ConfigurationStore().delete(camera_id, rule_type)

    @app.exception_handler(StatisticsError)
    def statistics_error(request, error):
        return JSONResponse(error.body, status_code=error.status)

    def listed(camera_id):
        if camera_id not in {camera.camera_id for camera in cameras()}:
            raise StatisticsError(
                404, {"error": "unknown_camera", "camera_id": camera_id}
            )

    def saved_statistics(store, camera_id, settings):
        """The camera's saved settings and file version, or the defaults and
        None before the first save."""
        statistics, version = store.get_versioned(camera_id, "statistics")
        if statistics is None:
            defaults = {name: settings[name]["default"] for name in STATISTICS_FIELDS}
            return defaults, None
        return statistics, version

    def baseline_folder(camera_id):
        folder = Path(os.environ.get("BASELINE_DIR", "data/real/baselines"))
        return folder / str(camera_id)

    @app.get("/cameras/{camera_id}/baselines")
    def baselines(camera_id: int):
        """List the run's last recorded baselines, or current files before it ran."""
        listed(camera_id)
        defaults = load_detector_defaults()["settings"]
        saved, _ = saved_statistics(ConfigurationStore(), camera_id, defaults)
        folder = baseline_folder(camera_id)
        result = {
            "camera_id": camera_id,
            "learning_enabled": saved["learning_enabled"],
            "n_min": saved["n_min"],
            "baselines": [],
        }
        # an unreadable history.json leaves out direction and dwell only
        paths = current_baseline_paths(folder) or {}

        def utc(value):
            if value is None:
                return None
            moment = datetime.fromisoformat(value)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

        for feature, path in paths.items():
            try:
                built = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as error:
                logging.getLogger(__name__).warning("%s: %s", path, error)
                continue
            baseline_path = path
            path = manifest_path(baseline_path)
            try:
                try:
                    manifest = json.loads(path.read_text(encoding="utf-8"))
                except FileNotFoundError:
                    manifest = {}
                source = manifest.get("source", "built")
                path = baseline_path
                start, end = None, None
                if feature == "dwell":
                    start, end = built.get("period_start"), built.get("period_end")
                elif source == "learned":
                    start = manifest.get("window_start")
                    end = manifest.get("window_end")
                elif manifest.get("hours"):
                    hours = manifest["hours"]
                    start = datetime.fromisoformat(min(hours)).isoformat()
                    end = (
                        datetime.fromisoformat(max(hours)) + timedelta(hours=1)
                    ).isoformat()
                entry = {
                    "feature": feature,
                    "detector_enabled": saved[f"{feature}_enabled"],
                    "baseline_id": built["id"],
                    "source": source,
                    "n": built["n"],
                    "active": built["n"] >= saved["n_min"],
                    "built_at": utc(built["built_at"]),
                    "data_from": utc(start),
                    "data_to": utc(end),
                }
                if feature == "dwell":
                    entry["counts_by_hour"] = built["counts"]
                result["baselines"].append(entry)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                logging.getLogger(__name__).warning("%s: %s", path, error)

        # Gathering (#1214, FR-287): the frame baseline for the current local
        # hour. Enablement stays detector_enabled;
        # learning_enabled false marks the baseline as frozen (#1014).
        # n counts only groups of at least the saved n_min_group, as the
        # detector scores (#1216, FR-371); counts_by_hour keeps every size.
        gathering = gathering_configuration(camera_id)
        now = datetime.now(timezone.utc)
        hour = now.astimezone(ZoneInfo(gathering["timezone"])).hour
        try:
            found = gathering_baseline(folder.parent, camera_id)
            if found is not None:
                n = sum(
                    size >= gathering["n_min_group"] for size in found["sizes"][hour]
                )
                result["baselines"].append(
                    {
                        "feature": "gathering",
                        "hour": hour,
                        "input": "frame",
                        "detector_enabled": gathering["enabled"],
                        "learning_enabled": learning_enabled(gathering),
                        "baseline_id": found["baseline_id"],
                        "source": found["source"],
                        "n": n,
                        "n_min": gathering["n_min_baseline"],
                        "active": n > 0 and n >= gathering["n_min_baseline"],
                        "built_at": utc(found["built_at"]),
                        "data_from": utc(found["data_from"]),
                        "data_to": utc(found["data_to"]),
                        "counts_by_hour": found["counts"],
                    }
                )
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Gathering frame baseline: %s", camera_id, error
            )
        # Sudden scatter readiness (#1222, FR-309): the frame copy's samples
        # of candidates with at least the saved n_min_scatter members, in
        # the copy's local hour, as the frame detector scores them.
        try:
            scatter = read_scatter_copy(folder.parent, camera_id)["baseline"]
            configuration = scatter_configuration(camera_id)
            local_hour = now.astimezone(ZoneInfo(scatter["timezone"])).hour
            counts = [
                sum(
                    sum(values.values())
                    for size, values in sizes.items()
                    if int(size) >= configuration["n_min_scatter"]
                )
                for sizes in scatter["value_counts"]
            ]
            n = counts[local_hour]
            result["baselines"].append(
                {
                    "feature": "scatter_size",
                    "input": "frame",
                    "detector_enabled": configuration["enabled"],
                    "baseline_id": scatter["baseline_id"],
                    "source": "learned",
                    "timezone": scatter["timezone"],
                    "hour_of_day": local_hour,
                    "n": n,
                    "n_min": configuration["n_min_baseline"],
                    "active": n >= configuration["n_min_baseline"],
                    "counts_by_hour": counts,
                }
            )
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Sudden scatter frame baseline: %s", camera_id, error
            )

        # High speed baseline readiness (#930, FR-189): read live, like
        # #928/#929, never through BASELINE_FILES' versioned history. Of
        # several saved baselines the newest by mtime is used (not pinned).
        # Without a readable baseline there is no entry.
        high_speed_dir = folder / "high_speed"
        high_speed_paths = sorted(
            (
                path
                for path in high_speed_dir.glob("*.json")
                if not path.name.endswith(".manifest.json")
            ),
            key=lambda path: (path.stat().st_mtime_ns, path.name),
        )
        if high_speed_paths:
            high_speed_path = high_speed_paths[-1]
            try:
                built = json.loads(high_speed_path.read_text(encoding="utf-8"))
                configuration = high_speed_configuration(camera_id)
                classes = high_speed_readiness(built, configuration)
                result["baselines"].append(
                    {
                        "feature": "high_speed",
                        "baseline_id": built["id"],
                        "n_min": configuration["n_min"],
                        "timezone": built["timezone"],
                        "n": sum(
                            sum(values["sample_counts"]) for values in classes.values()
                        ),
                        "classes": classes,
                    }
                )
            except (OSError, ValueError, KeyError, TypeError) as error:
                logging.getLogger(__name__).warning("%s: %s", high_speed_path, error)

        # Dead Zone readiness (#1077, FR-290): the frame runtime's copy, with
        # its observed dates before today for the current local hour in the
        # copy's timezone. Without a copy there is no entry.
        try:
            dead_zone = read_dead_zone_copy(folder.parent, camera_id)
            n_min = load_defaults("dead_zone")["settings"]["min_observed_dates"]
            local = now.astimezone(ZoneInfo(dead_zone["timezone"]))
            n = observed_prior_dates(
                dead_zone["date_hours"], local.date().isoformat(), local.hour
            )
            result["baselines"].append(
                {
                    "feature": "dead_zone",
                    "baseline_id": dead_zone["baseline_id"],
                    "source": "learned",
                    "n": n,
                    "n_min": n_min["default"],
                    "active": n >= n_min["default"],
                }
            )
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Dead Zone baseline: %s", camera_id, error
            )

        # Camera obstruction readiness (#1169, FR-201): the frame runtime's
        # copy, with the current local hour in the copy's timezone. Without a
        # copy there is no entry.
        try:
            obstruction = read_obstruction_copy(folder.parent, camera_id)
            local_hour = now.astimezone(ZoneInfo(obstruction["timezone"])).hour
            result["baselines"].append(
                {
                    "feature": obstruction["feature"],
                    "input": "frame",
                    "baseline_id": obstruction["baseline_id"],
                    "source": "learned",
                    "timezone": obstruction["timezone"],
                    "window_seconds": obstruction["window_seconds"],
                    "input_readiness": obstruction["input_readiness"],
                    "hour_of_day": local_hour,
                    "n": obstruction["sample_counts"][local_hour],
                    "expected": obstruction["expected"][local_hour],
                    "readiness": obstruction["readiness"][local_hour],
                    "counts_by_hour": obstruction["sample_counts"],
                }
            )
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Camera obstruction baseline: %s", camera_id, error
            )

        # Overcrowding readiness (#1229, FR-084, FR-256): the frame runtime's
        # copy, with the current local hour in the copy's timezone and
        # min_samples of the defaults file (ADR 0016). Without a copy there
        # is no entry.
        try:
            overcrowding = read_overcrowding_copy(folder.parent, camera_id)
            hours = overcrowding_hours(overcrowding)
            n_min = load_defaults("overcrowding")["settings"]["min_samples"]
            local_hour = now.astimezone(ZoneInfo(overcrowding["timezone"])).hour
            counts = [sum(hours.get(hour, {}).values()) for hour in range(24)]
            result["baselines"].append(
                {
                    "feature": "overcrowding",
                    "baseline_id": overcrowding["baseline_id"],
                    "source": "learned",
                    "timezone": overcrowding["timezone"],
                    "hour": local_hour,
                    "n": counts[local_hour],
                    "n_min": n_min["default"],
                    "active": counts[local_hour] >= n_min["default"],
                    "counts_by_hour": counts,
                    "built_at": utc(overcrowding["updated_at"]),
                }
            )
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Overcrowding baseline: %s", camera_id, error
            )
        return result

    # before the route below, which would take gathering as its feature
    @app.get("/cameras/{camera_id}/baselines/gathering/distribution")
    def gathering_distribution(
        camera_id: int,
        hour: int | None = None,
        input: str | None = None,
        gathering_percentile: float | None = None,
    ):
        """One input's Gathering baseline for a local hour as group-size bins,
        with what #878's scoring flags under the saved or a previewed
        gathering_percentile (#887, FR-184; data model 02, section 2.11)."""
        listed(camera_id)
        configuration = gathering_configuration(camera_id)
        errors = []
        if hour is None or not 0 <= hour <= 23:
            message = "Is missing" if hour is None else "Must be from 0 to 23"
            errors.append({"field": "hour", "value": hour, "message": message})
        if input != "frame":
            message = "Is missing" if input is None else "Must be frame"
            errors.append({"field": "input", "value": input, "message": message})
        if gathering_percentile is not None:
            allowed = rule_defaults["gathering"]["settings"]["gathering_percentile"][
                "allowed"
            ]
            finite = math.isfinite(gathering_percentile)  # nan is not JSON
            limits = (
                outside(gathering_percentile, allowed) if finite else "a finite number"
            )
            if limits:
                errors.append(
                    {
                        "field": "gathering_percentile",
                        "value": gathering_percentile if finite else None,
                        "message": f"Must be {limits}",
                    }
                    | allowed
                )
            configuration = configuration | {
                "gathering_percentile": gathering_percentile
            }
        if errors:
            raise StatisticsError(422, {"errors": errors})
        try:
            found = gathering_baseline(baseline_folder(camera_id).parent, camera_id)
            sizes = found["sizes"][hour] if found else None
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.getLogger(__name__).warning(
                "camera %s Gathering %s baseline: %s", camera_id, input, error
            )
            found = None
        if found is None:
            raise StatisticsError(
                404,
                {
                    "error": "baseline_not_found",
                    "camera_id": camera_id,
                    "feature": "gathering",
                    "input": input,
                },
            )
        n_min = configuration["n_min_baseline"]
        n_min_group = configuration["n_min_group"]
        # the detector ranks and counts only sizes from n_min_group and scores
        # nothing below n_min_baseline (#878, #1216); the bins keep every size
        scoring = [size for size in sizes if size >= n_min_group]
        active = len(scoring) > 0 and len(scoring) >= n_min

        def scored(size):
            return score_group_size(
                size,
                scoring,
                gathering_percentile=configuration["gathering_percentile"],
                n_min_group=n_min_group,
            )

        return {
            "baseline_id": found["baseline_id"],
            "n": len(scoring),
            "n_min": n_min,
            "active": active,
            "threshold": scored(n_min_group)["group_size_threshold"]
            if active
            else None,
            "bins": [
                {
                    "size": size,
                    "count": count,
                    "flagged": (size >= n_min_group and scored(size)["qualifies"])
                    if active
                    else None,
                }
                for size, count in sorted(Counter(sizes).items())
            ],
        }

    @app.get("/cameras/{camera_id}/baselines/high_speed/distribution")
    def high_speed_distribution(
        camera_id: int,
        class_type: str | None = Query(None, alias="class"),
        hour: str | None = None,
        percentile: str | None = None,
    ):
        """The run's High speed samples and threshold for one class/hour (#1102)."""
        listed(camera_id)
        configuration = high_speed_configuration(camera_id)
        errors = []
        if class_type not in rule_defaults["high_speed"]["classes"]:
            errors.append(
                {
                    "field": "class",
                    "value": class_type,
                    "message": "Is missing"
                    if class_type is None
                    else "Must be Human or Vehicle",
                }
            )
        raw_hour = hour
        try:
            hour = int(hour) if hour is not None else None
        except ValueError:
            hour = None
        if hour is None or not 0 <= hour <= 23:
            errors.append(
                {
                    "field": "hour",
                    "value": raw_hour,
                    "message": "Is missing"
                    if raw_hour is None
                    else "Must be from 0 to 23",
                }
            )
        if percentile is not None:
            try:
                percentile = float(percentile)
            except ValueError:
                percentile = math.nan
            allowed = rule_defaults["high_speed"]["settings"]["percentile"]["allowed"]
            finite = math.isfinite(percentile)
            limits = outside(percentile, allowed) if finite else "a finite number"
            if limits:
                errors.append(
                    {
                        "field": "percentile",
                        "value": percentile if finite else None,
                        "message": f"percentile must be {limits}",
                    }
                    | allowed
                )
        if errors:
            raise StatisticsError(422, {"errors": errors})
        if percentile is not None:
            configuration = configuration | {
                class_type: configuration[class_type] | {"percentile": percentile}
            }
        built = None
        try:
            paths = sorted(
                (
                    path
                    for path in (baseline_folder(camera_id) / "high_speed").glob(
                        "*.json"
                    )
                    if not path.name.endswith(".manifest.json")
                ),
                key=lambda path: (path.stat().st_mtime_ns, path.name),
            )
            if paths:
                candidate = json.loads(paths[-1].read_text(encoding="utf-8"))
                speeds = candidate["classes"][class_type]["speeds"][hour]
                n_min = configuration["n_min"]
                active = (
                    high_speed_compatibility(candidate, configuration)[class_type]
                    and len(speeds) >= n_min
                )
                threshold = (
                    reuse_high_speed_baseline(candidate, configuration)["classes"][
                        class_type
                    ]["thresholds"][hour]
                    if active
                    else None
                )
                bins = [
                    {
                        "from": bin["from_s"],
                        "to": bin["to_s"],
                        "count": bin["count"],
                        "flagged": bin["from_s"] > threshold if active else None,
                    }
                    for bin in duration_bins(speeds)
                ]
                built = candidate
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            logging.getLogger(__name__).warning(
                "camera %s High speed baseline: %s", camera_id, error
            )
        if built is None:
            raise StatisticsError(
                404,
                {
                    "error": "baseline_not_found",
                    "camera_id": camera_id,
                    "feature": "high_speed",
                },
            )
        return {
            "baseline_id": built["id"],
            "class": class_type,
            "hour": hour,
            "n": len(speeds),
            "n_min": n_min,
            "active": active,
            "percentile": configuration[class_type]["percentile"],
            "threshold": threshold,
            "bins": bins,
        }

    # before the generic route, which would take dead_zone as its feature
    @app.get("/cameras/{camera_id}/baselines/dead_zone/distribution")
    def dead_zone_distribution(camera_id: int):
        """Dead Zone's baseline as 24 local hours of Human-presence share over
        the observed dates before today in the copy's timezone, with
        readiness and whether each hour qualifies at the defaults file's
        settings (#1284, FR-184, FR-290, FR-291). It writes nothing."""
        listed(camera_id)
        path = baseline_folder(camera_id) / "dead_zone" / "baseline.json"
        try:
            found = read_dead_zone_copy(baseline_folder(camera_id).parent, camera_id)
            rows = found["date_hours"]
            if not isinstance(rows, list) or not all(
                isinstance(row["date"], str)
                and type(row["hour"]) is int
                and 0 <= row["hour"] <= 23
                and type(row["human"]) is bool
                and row["observed"] in (True, False, None)
                for row in rows
            ):
                raise ValueError("invalid Dead Zone date-hours")
            if not isinstance(found["baseline_id"], str):
                raise ValueError("invalid Dead Zone baseline_id")
            local = datetime.now(timezone.utc).astimezone(ZoneInfo(found["timezone"]))
            settings = distribution_settings(camera_id, "dead_zone")
            min_dates = settings["min_observed_dates"]
            max_share = settings["max_presence_share"]
            reference = local.date().isoformat()
            hours = []
            for hour in range(24):
                entry = hour_readiness(
                    rows, reference, hour, min_dates, Fraction(str(max_share))
                )
                share = entry["presence_share"]
                hours.append(
                    {"hour": hour}
                    | entry
                    | {"presence_share": None if share is None else float(share)}
                )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ) as error:
            distribution_read_error(camera_id, "dead_zone", error, baseline_path=path)
        return {
            "camera_id": camera_id,
            "baseline_id": found["baseline_id"],
            "timezone": found["timezone"],
            "reference_date": reference,
            "current_hour": local.hour,
            "min_observed_dates": min_dates,
            "max_presence_share": max_share,
            "detector_enabled": settings.get("enabled", False) is True,
            "hours": hours,
        }

    # before the route below, which would take overcrowding as its feature
    @app.get("/cameras/{camera_id}/baselines/overcrowding/distribution")
    def overcrowding_distribution(camera_id: int, hour: str | None = None):
        """An Overcrowding baseline hour as one bin per people count, with
        what the detector flags at the defaults file's percentile (#1229,
        FR-184, FR-257). There is no preview (ADR 0016)."""
        listed(camera_id)
        hour = distribution_hour(hour)
        try:
            found = read_overcrowding_copy(baseline_folder(camera_id).parent, camera_id)
            samples = count_samples(overcrowding_hours(found).get(hour, {}).items())
            ZoneInfo(found["timezone"])
            settings = distribution_settings(camera_id, "overcrowding")
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ) as error:
            distribution_read_error(
                camera_id,
                "overcrowding",
                error,
                baseline_path=baseline_folder(camera_id)
                / "overcrowding"
                / "baseline.json",
            )
        n_min = settings["min_samples"]
        percentile = settings["percentile"]
        n = sum(samples.values())
        enabled = settings.get("enabled", True)
        compatible = settings["timezone"] == found["timezone"]
        baseline_readiness = "Ready" if n >= n_min else "Insufficient baseline"
        readiness = (
            "Disabled"
            if not enabled
            else "Incompatible baseline"
            if not compatible
            else baseline_readiness
        )
        active = readiness == "Ready"
        # the detector's own nearest-rank threshold; high is strictly above it
        threshold = overcrowding_threshold(samples, percentile) if active else None
        return {
            "baseline_id": found["baseline_id"],
            "camera_id": camera_id,
            "timezone": found["timezone"],
            "hour": hour,
            "n": n,
            "n_min": n_min,
            "active": active,
            "detector_enabled": enabled,
            "baseline_readiness": baseline_readiness,
            "readiness": readiness,
            "sample_count": n,
            "unit": "people",
            "settings": settings,
            "condition": {
                "operator": ">",
                "value": threshold,
                "consecutive_intervals": 2,
                "interval_seconds": settings["interval_seconds"],
                "requires_no_active_event": True,
            },
            "percentile": percentile,
            "threshold": threshold,
            "bins": [
                {
                    "people": people,
                    "count": samples.get(people, 0),
                    "flagged": people > threshold if active else None,
                }
                for people in range(max(samples, default=-1) + 1)
            ],
        }

    @app.get("/cameras/{camera_id}/baselines/sudden_scatter/distribution")
    def scatter_distribution_route(
        camera_id: int, hour: str | None = None, n_min_scatter: str | None = None
    ):
        """Both Scatter distributions for the selected member minimum (FR-390/391)."""
        listed(camera_id)
        hour = distribution_hour(hour)
        try:
            settings = distribution_settings(camera_id, "sudden_scatter")
        except (OSError, ValueError, KeyError, TypeError) as error:
            distribution_read_error(camera_id, "sudden_scatter", error)
        if n_min_scatter is not None:
            raw_minimum = n_min_scatter
            try:
                n_min_scatter = int(n_min_scatter)
            except ValueError:
                n_min_scatter = None
            entry = load_defaults("sudden_scatter")["settings"]["n_min_scatter"]
            invalid = setting_error("n_min_scatter", n_min_scatter, entry)
            if invalid:
                invalid["value"] = raw_minimum
                raise StatisticsError(422, {"errors": [invalid]})
            settings = settings | {"n_min_scatter": n_min_scatter}
        try:
            found = read_scatter_copy(baseline_folder(camera_id).parent, camera_id)[
                "baseline"
            ]
            timezone = found["timezone"]
            zone = ZoneInfo(timezone)
            minimum = settings["n_min_scatter"]
            for key in ("buckets", "speed_buckets"):
                for bucket in found[key]:
                    for counts in bucket["counts"].values():
                        if any(type(n) is not int or n < 0 for n in counts.values()):
                            raise ValueError("invalid Scatter sample frequencies")
            sizes = scatter_hour_values(found["buckets"], hour, minimum)
            speeds = scatter_hour_values(found["speed_buckets"], hour, minimum)
            if len(sizes) != len(speeds) or any(
                not math.isfinite(value) or value < 0 for value in sizes + speeds
            ):
                raise ValueError("inconsistent Scatter distributions")
            compatible = timezone == settings["timezone"] and all(
                found["definition"][key] == settings[key]
                for key in ("r_origin", "t_window", "speed_floor")
            )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ) as error:
            distribution_read_error(
                camera_id,
                "sudden_scatter",
                error,
                baseline_path=baseline_folder(camera_id)
                / "sudden_scatter"
                / "frame.json",
            )
        n = len(sizes)
        baseline_readiness = (
            "Ready"
            if n and n >= settings["n_min_baseline"]
            else "Insufficient baseline"
        )
        readiness = (
            "Disabled"
            if not settings["enabled"]
            else "Incompatible baseline"
            if not compatible
            else baseline_readiness
        )
        active = readiness == "Ready"
        candidate = {
            "camera_id": camera_id,
            "moment": datetime(2000, 1, 1, hour, tzinfo=zone).isoformat(),
            "scatter_size": minimum,
        }
        baselines = {
            (camera_id, hour): {
                "baseline_id": found["baseline_id"],
                "sizes": sizes,
                "speeds": speeds,
            }
        }
        return {
            "camera_id": camera_id,
            "baseline_id": found["baseline_id"],
            "timezone": timezone,
            "hour": hour,
            "n": n,
            "sample_count": n,
            "n_min": settings["n_min_baseline"],
            "active": active,
            "detector_enabled": settings["enabled"],
            "baseline_readiness": baseline_readiness,
            "readiness": readiness,
            "settings": settings,
            "condition": {
                "minimum_tracks_moving_away": minimum,
                "percentile_rank_operator": ">=",
                "percentile_rank": settings["scatter_percentile"],
                "combine": "any",
                "requires_no_repeat": True,
            },
            "distributions": {
                "size": scatter_distribution(
                    sizes,
                    score_candidate,
                    candidate,
                    baselines,
                    settings,
                    active,
                    False,
                ),
                "speed": scatter_distribution(
                    speeds, score_speed, candidate, baselines, settings, active, True
                ),
            },
        }

    @app.get("/cameras/{camera_id}/baselines/camera_obstruction/distribution")
    def obstruction_distribution(camera_id: int, hour: str | None = None):
        """Complete healthy observation windows, including genuine zeros (FR-390)."""
        listed(camera_id)
        hour = distribution_hour(hour)
        try:
            found = read_obstruction_copy(baseline_folder(camera_id).parent, camera_id)
            samples = count_samples(found["hours"][hour])
            ZoneInfo(found["timezone"])
            settings = distribution_settings(camera_id, "camera_obstruction")
            expected, baseline_readiness = ObstructionDetector(settings).readiness(
                samples
            )
            compatible = (
                found["timezone"] == settings["timezone"]
                and found["window_seconds"] == settings["window_seconds"]
            )
            input_readiness = found["input_readiness"]
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
        ) as error:
            distribution_read_error(
                camera_id,
                "camera_obstruction",
                error,
                baseline_path=baseline_folder(camera_id)
                / "camera_obstruction"
                / "baseline.json",
            )
        readiness = (
            "Disabled"
            if not settings["enabled"]
            else "Incompatible baseline"
            if not compatible
            else baseline_readiness
            if baseline_readiness != "Ready"
            else "Data unavailable"
            if input_readiness != "Available"
            else "Ready"
        )
        active = readiness == "Ready"
        n = sum(samples.values())
        return {
            "camera_id": camera_id,
            "baseline_id": found["baseline_id"],
            "timezone": found["timezone"],
            "hour": hour,
            "n": n,
            "sample_count": n,
            "n_min": settings["n_min_baseline"],
            "unit": "distinct tracks per window",
            "window_seconds": found["window_seconds"],
            "active": active,
            "detector_enabled": settings["enabled"],
            "baseline_readiness": baseline_readiness,
            "readiness": readiness,
            "input_readiness": input_readiness,
            "expected": expected,
            "settings": settings,
            "condition": {
                "operator": "==",
                "value": 0 if active else None,
                "consecutive_windows": settings["k_windows"],
                "requires_healthy_windows": True,
                "minimum_expected_activity": settings["a_min"],
                "requires_no_active_event": True,
            },
            "bins": [
                {
                    "tracks": value,
                    "count": count,
                    "flagged": value == 0 if active else None,
                }
                for value, count in sorted(samples.items())
            ],
        }

    @app.get("/cameras/{camera_id}/baselines/{feature}/distribution")
    def baseline_distribution(
        camera_id: int,
        feature: str,
        hour: int | None = None,
        dwell_percentile: float | None = None,
        alpha: float | None = None,
    ):
        """The baseline in use as chart data, with the cut-off or the flagged
        bins its detector applies under the saved setting or a previewed one
        (data model 02, section 2.11)."""
        listed(camera_id)
        if feature not in ("dwell", "direction"):
            raise StatisticsError(404, {"error": "unknown_feature", "feature": feature})
        defaults = load_detector_defaults()["settings"]
        saved, _ = saved_statistics(ConfigurationStore(), camera_id, defaults)
        dwell = feature == "dwell"
        name, preview = (
            ("dwell_percentile", dwell_percentile) if dwell else ("alpha", alpha)
        )
        errors = []
        if preview is not None:
            invalid = setting_error(name, preview, defaults[name])
            if invalid:
                errors.append(invalid)
            saved = saved | {name: preview}
        if dwell and (hour is None or not 0 <= hour <= 23):
            message = "Is missing" if hour is None else "Must be from 0 to 23"
            errors.append({"field": "hour", "value": hour, "message": message})
        if errors:
            raise StatisticsError(422, {"errors": errors})
        settings = statistics_settings(saved)
        path = (current_baseline_paths(baseline_folder(camera_id)) or {}).get(feature)
        baseline = None
        if path is not None:
            try:
                baseline = (load_dwell_baseline if dwell else load_baseline)(path)
            except FileNotFoundError:
                pass
            except (OSError, ValueError, KeyError, TypeError) as error:
                logging.getLogger(__name__).warning("%s: %s", path, error)
        if baseline is None:
            raise StatisticsError(
                404,
                {
                    "error": "baseline_not_found",
                    "camera_id": camera_id,
                    "feature": feature,
                },
            )
        # the detectors flag nothing below n_min
        active = baseline.n > 0 and baseline.n >= settings.n_min
        result = {
            "baseline_id": baseline.id,
            "n": baseline.n,
            "n_min": settings.n_min,
            "active": active,
        }
        if not dwell:
            k = baseline.k
            return result | {
                "k": k,
                "alpha": settings.alpha,
                "bins": [
                    {
                        "index": i,
                        "from_deg": i * 360 / k,
                        "to_deg": (i + 1) * 360 / k,
                        "count": count,
                        "share": count / baseline.n if baseline.n else 0.0,
                        "flagged": flagged_bin(baseline, i, settings.alpha)
                        if active
                        else None,
                    }
                    for i, count in enumerate(baseline.counts)
                ],
            }
        hours, values, fallback = dwell_pool(baseline, hour, settings)
        cutoff, inclusive = (
            dwell_cutoff(values, settings.dwell_percentile) if active else (None, None)
        )
        return result | {
            "hour": hour,
            "hours_pooled": hours,
            "fallback_applied": fallback,
            "sample_count": len(values),
            "typical_s": median(values) if values else None,
            "dwell_percentile": settings.dwell_percentile,
            "cutoff_s": cutoff,
            "cutoff_inclusive": inclusive,
            "bins": duration_bins(values),
        }

    @app.get("/cameras/{camera_id}/statistics")
    def statistics(camera_id: int):
        """The camera's statistics settings, their versions, the level table
        and the parameter ranges."""
        listed(camera_id)
        defaults = load_detector_defaults()
        saved, version = saved_statistics(
            ConfigurationStore(), camera_id, defaults["settings"]
        )
        return (
            {"camera_id": camera_id}
            | settings_state(saved, version, defaults["levels"])
            | {
                "levels": level_table(defaults["levels"]),
                "parameters": parameter_table(
                    defaults["settings"], PARAMETERS, STATISTICS_INTEGERS
                ),
            }
        )

    @app.put("/cameras/{camera_id}/statistics")
    def save_statistics(camera_id: int, body: Any = Body(None)):
        """Replace the camera's statistics settings. Nothing is saved on 404,
        422 or 409."""
        listed(camera_id)
        defaults = load_detector_defaults()
        levels, settings = defaults["levels"], defaults["settings"]
        if isinstance(body, dict) and isinstance(body.get("statistics"), dict):
            # a named level wins over the number sent for its own threshold
            body["statistics"] = dict(body["statistics"])
            for key, threshold in LEVEL_THRESHOLDS.items():
                if isinstance(body.get(key), str) and body[key] in levels:
                    body["statistics"][threshold] = levels[body[key]][threshold]
        errors = validation_errors(body, levels, settings)
        if errors:
            raise StatisticsError(422, {"errors": errors})
        store = ConfigurationStore()
        try:
            version = store.save(
                camera_id,
                "statistics",
                body["statistics"],
                expected_version=body["file_version"],
            )
        except VersionConflict as error:
            raise StatisticsError(
                409,
                {
                    "error": "version_conflict",
                    "current_file_version": error.current_version,
                },
            ) from error
        saved = checked_settings(body["statistics"], defaults)
        return settings_state(saved, version, levels) | {
            "warnings": range_warnings(saved, settings)
        }

    def snapshot_path(camera_id):
        if camera_id not in {camera.camera_id for camera in cameras()}:
            raise HTTPException(404, f"no camera {camera_id}")
        return snapshot_dir / f"{camera_id}.jpg"

    def still(path):
        # no-cache: a retaken still keeps its address, so always revalidate
        return FileResponse(
            path, media_type="image/jpeg", headers={"Cache-Control": "no-cache"}
        )

    @app.get("/cameras/{camera_id}/snapshot")
    def snapshot(camera_id: int):
        path = snapshot_path(camera_id)
        if not path.exists():
            raise HTTPException(404, f"no still for camera {camera_id}")
        return still(path)

    @app.post("/cameras/{camera_id}/snapshot")
    def take_snapshot(camera_id: int):
        """Replace the still with the first frame of the camera's newest
        buffered segment."""
        path = snapshot_path(camera_id)
        newest, _ = fresh_video(camera_id)
        try:
            image = subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                 "-i", str(newest.path), "-frames:v", "1", "-f", "mjpeg", "pipe:1"],
                check=True, capture_output=True,
            ).stdout  # fmt: skip
        except subprocess.CalledProcessError as error:
            raise HTTPException(
                503, f"could not take a still: {error.stderr.decode().strip()}"
            ) from error
        path.parent.mkdir(parents=True, exist_ok=True)
        # next to the target, so the final rename never crosses file systems
        partial = path.with_name(f".{path.stem}.part.jpg")
        partial.write_bytes(image)
        partial.replace(path)
        return still(path)

    # mounted last, so every route above and /clips win over the UI's files
    ui_dir = ui_dir or env("UI_DIR")
    if ui_dir:
        app.mount("/", StaticFiles(directory=ui_dir, html=True), name="ui")

    return app


app = create_app()


def main():
    import uvicorn

    env = os.environ.get
    uvicorn.run(
        "company1.api.app:app",
        host=env("API_HOST", "127.0.0.1"),
        port=int(env("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
