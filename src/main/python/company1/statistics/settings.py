"""The settings of the Statistical Anomaly Detector.

A camera's statistics settings file (ADR 0014) holds the 12 flat keys of
STATISTICS_FIELDS. Each statistical detector has its own version over its own
keys, and the file version is the hash of the saved bytes, used only against
outdated saves. Defaults, ranges and sensitivity levels are data, in
config/defaults/statistics.json. A key of REMOVED_STATISTICS in a saved file
is dropped when it is read, and the next save writes the file without it.

ConfigurationStore saves statistics.json beside the camera's rule files
and reads <DETECTOR_CONFIG_DIR>/<camera_id>.json only as a legacy fallback.
"""

import hashlib
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STATISTICS_FIELDS = (
    "timezone",
    "k",
    "alpha",
    "d_min",
    "n_min",
    "direction_enabled",
    "dwell_enabled",
    "dwell_percentile",
    "dwell_neighbour_hours",
    "learning_enabled",
    "learning_window_days",
    "learning_update_minutes",
)
# learning has no settling delay any more (ADR 0014, update of 2026-11-08)
REMOVED_STATISTICS = ("learning_settling_minutes",)
DETECTOR_DEFAULTS = "config/defaults/statistics.json"


@dataclass(frozen=True)
class StatisticsSettings:
    timezone: str
    k: int
    alpha: float
    d_min: float
    n_min: int
    direction_enabled: bool
    dwell_enabled: bool
    dwell_percentile: float
    dwell_neighbour_hours: int
    learning_enabled: bool
    learning_window_days: int
    learning_update_minutes: int


def statistics_settings(values):
    """The settings of STATISTICS_FIELDS, the one way the baseline command, the
    run and learning read them. Values written before a key was removed, such
    as the run's settings history, still load. k and n_min load as integers and
    alpha and d_min as finite floats, as config_version normalizes them (ADR
    0013, #198); any other value of theirs is a ValueError naming it."""
    settings = {name: values[name] for name in STATISTICS_FIELDS}
    for name in ("k", "n_min"):
        settings[name] = integer_value(name, settings[name])
    for name in ("alpha", "d_min"):
        settings[name] = finite_value(name, settings[name])
    return StatisticsSettings(**settings)


def load_statistics_settings(path):
    settings = json.loads(Path(path).read_text())
    missing = [name for name in STATISTICS_FIELDS if name not in settings]
    if missing:
        raise ValueError(f"statistics settings {path} are missing {', '.join(missing)}")
    return statistics_settings(settings)


def load_detector_defaults(path=None):
    """Defaults, allowed and recommended ranges and sensitivity levels."""
    if path is None:
        path = (
            Path(os.environ.get("DEFAULTS_DIR", "config/defaults")) / "statistics.json"
        )
    return json.loads(Path(path).read_text())


def integer_value(name, value):
    """An integer or integral float as int (ADR 0013)."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or (isinstance(value, float) and not value.is_integer())
    ):
        raise ValueError(f"{name} must be an integer")
    return int(value)


def finite_value(name, value):
    """A finite number as float, with -0.0 as 0.0 (ADR 0013)."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a finite number")
    return 0.0 if value == 0 else float(value)


def fingerprint(values):
    canonical = json.dumps(
        values,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def config_version(config):
    """Fingerprint normalized detector parameter values (ADR 0013)."""
    k = integer_value("k", config.k)
    n_min = integer_value("n_min", config.n_min)
    alpha = finite_value("alpha", config.alpha)
    d_min = finite_value("d_min", config.d_min)
    return fingerprint({"k": k, "alpha": alpha, "d_min": d_min, "n_min": n_min})


def dwell_config_version(settings):
    """Fingerprint normalized Long dwell settings (ADR 0014). The time zone is
    hashed as the saved name."""
    if not isinstance(settings.timezone, str):
        raise ValueError("timezone must be a time zone name")
    return fingerprint(
        {
            "dwell_percentile": finite_value(
                "dwell_percentile", settings.dwell_percentile
            ),
            "dwell_neighbour_hours": integer_value(
                "dwell_neighbour_hours", settings.dwell_neighbour_hours
            ),
            "n_min": integer_value("n_min", settings.n_min),
            "timezone": settings.timezone,
        }
    )


def file_version(path):
    """The first 16 hex of SHA-256 over the saved file's bytes (ADR 0014)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


BOOLEAN_SETTINGS = ("direction_enabled", "dwell_enabled", "learning_enabled")
FLOAT_SETTINGS = ("alpha", "d_min", "dwell_percentile")
LIMIT_WORDS = {
    "min": "at least",
    "min_exclusive": "above",
    "max": "at most",
    "max_exclusive": "below",
}


def outside(value, allowed):
    """The allowed range in words when value is outside it, otherwise None."""
    if (
        value < allowed.get("min", -math.inf)
        or value <= allowed.get("min_exclusive", -math.inf)
        or value > allowed.get("max", math.inf)
        or value >= allowed.get("max_exclusive", math.inf)
    ):
        return " and ".join(
            f"{word} {allowed[key]}"
            for key, word in LIMIT_WORDS.items()
            if key in allowed
        )
    return None


def checked_setting(name, value, entry):
    """The normalized value of one setting, or ValueError naming it."""
    if name == "timezone":
        if not isinstance(value, str):
            raise ValueError("timezone must be a time zone name")
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ValueError(f"timezone {value!r} is not a known time zone") from None
        return value
    if name in BOOLEAN_SETTINGS:
        if not isinstance(value, bool):
            raise ValueError(f"{name} must be true or false")
        return value
    if name in FLOAT_SETTINGS:
        value = finite_value(name, value)
    else:
        value = integer_value(name, value)
    limits = outside(value, entry.get("allowed", {}))
    if limits:
        raise ValueError(f"{name} must be {limits}")
    return value


def checked_settings(settings, defaults):
    """The complete settings, normalized and in ADR 0014 key order, without a
    removed key. A ValueError names every unknown, missing or invalid field."""
    errors = [
        f"unknown setting {name}"
        for name in settings
        if name not in (*STATISTICS_FIELDS, *REMOVED_STATISTICS)
    ]
    values = {}
    for name in STATISTICS_FIELDS:
        if name not in settings:
            errors.append(f"{name} is missing")
            continue
        try:
            values[name] = checked_setting(
                name, settings[name], defaults["settings"][name]
            )
        except ValueError as error:
            errors.append(str(error))
    if errors:
        raise ValueError("; ".join(errors))
    return values
