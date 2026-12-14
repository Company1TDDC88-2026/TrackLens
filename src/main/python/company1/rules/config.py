"""Per-camera configurations, synced writes and per-type defaults.

The API and store share checked_rule, as decided in ADR 0016 on 2026-11-09.
Defaults are read from DEFAULTS_DIR (default config/defaults), evaluated on every load. Relative paths use the current
working directory; there is no source-tree fallback (FR-118).

checked_rule raises RuleErrors with every wrong field, including FR-177.
"""

import hashlib
import json
import math
import os
import threading
from functools import partial
from pathlib import Path

from company1.statistics.settings import (
    REMOVED_STATISTICS,
    checked_setting,
    checked_settings,
    finite_value,
    integer_value,
    outside,
)

GATHERING_FIELDS = (
    "enabled",
    "r_gather",
    "t_confirm",
    "t_gap",
    "n_min_group",
    "n_min_baseline",
    "gathering_percentile",
    "learning_window_days",
    "timezone",
)
GATHERING_INTEGERS = ("n_min_group", "n_min_baseline", "learning_window_days")
# Optional, so files saved before #1014 stay valid; readers default it to true.
GATHERING_OPTIONAL = ("learning_enabled",)
# Sudden scatter saves sensitivity_level, unlike Gathering (FR-318, #1141)
SUDDEN_SCATTER_FIELDS = (
    "enabled",
    "r_origin",
    "t_window",
    "speed_floor",
    "n_min_scatter",
    "n_min_baseline",
    "learning_window_days",
    "scatter_percentile",
    "sensitivity_level",
    "timezone",
)
SUDDEN_SCATTER_INTEGERS = ("n_min_scatter", "n_min_baseline", "learning_window_days")
# High speed's unit, saved with its settings: a file without it holds a
# speed_limit in image units per second, from before #1246
HIGH_SPEED_UNIT = "box heights per second"
# Vehicle exit and entry's thresholds are a defaults file only (FR-274); its
# saved file holds only the camera's enabled (FR-363)
VEHICLE_EXIT_ENTRY_SETTINGS = (
    "vehicle_classes",
    "minimum_class_score",
    "next_to_margin",
    "stopped_movement_limit",
    "stopped_window",
    "memory",
    "max_gap_seconds",
    "edge_margin",
    "minimum_exit_length",
    "second_entry_wait",
    "second_entry_max_start_speed",
    "second_entry_min_travel",
)
# Overcrowding's settings are a defaults file only (ADR 0016, 2026-11-16); its
# saved file holds only the camera's enabled, events on without one (#1146)
OVERCROWDING_SETTINGS = ("interval_seconds", "percentile", "min_samples", "timezone")
# Bag handover's thresholds are a defaults file only (FR-344); its per-camera
# enabled is FR-364
BAG_HANDOVER_SETTINGS = (
    "minimum_class_score",
    "bag_frame_count",
    "bag_window",
    "no_bag_time",
    "minimum_time_seen",
    "meeting_margin",
    "handover_window",
    "max_gap_seconds",
)
BAG_HANDOVER_INTEGERS = ("bag_frame_count",)
# Camera obstruction's saved settings (FR-209, #1170); baseline_reset is the
# optional Reset baseline token of #1169
CAMERA_OBSTRUCTION_FIELDS = (
    "enabled",
    "window_seconds",
    "k_windows",
    "a_min",
    "lower_percentile",
    "n_min_baseline",
    "timezone",
)
BLOCKED_VIEW_FIELDS = ("enabled", "confirmation_seconds")


def load_defaults(type):
    """Read this type's defaults using DEFAULTS_DIR at the time of loading."""
    directory = Path(os.environ.get("DEFAULTS_DIR", "config/defaults"))
    return json.loads((directory / f"{type}.json").read_text())


class RuleErrors(ValueError):
    """Every wrong field of a configuration, each as {field, message}."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(error["message"] for error in errors))


# Man down's saved keys and their FR-177 names (data model 01, section 5)
MAN_DOWN_NUMBERS = {
    "upright_ratio_threshold": "R_upright",
    "lying_ratio_threshold": "R_lying",
    "upright_confirmation_duration": "T_upright",
    "lying_confirmation_duration": "T_lying",
}
MAN_DOWN_SETTINGS = ("enabled", *MAN_DOWN_NUMBERS)
_ORDER_MESSAGES = {
    "lying_ratio_threshold": (
        "lying_ratio_threshold must be less than upright_ratio_threshold"
    ),
    "upright_ratio_threshold": (
        "upright_ratio_threshold must be greater than lying_ratio_threshold"
    ),
}


def checked_rule(type, configuration, defaults, *, thresholds_only=False):
    """Return the configuration or all field errors, before any write.

    Bag handover uses thresholds_only for its defaults; camera files hold
    only enabled (FR-344, FR-364).
    """
    errors = []

    def reject(field, message):
        if not any(error["field"] == field for error in errors):
            errors.append({"field": field, "message": message})

    if not isinstance(configuration, dict):
        model = {
            "wrong_direction": "WrongWay",
            "forbidden_zone": "ForbiddenZone",
            "long_dwell": "LongDwell",
            "tailgating": "Tailgating",
        }.get(type)
        message = (
            f"Input should be a valid dictionary or instance of {model}"
            if model
            else "configuration must be an object"
        )
        raise RuleErrors([{"field": "body", "message": message}])
    if type == "man_down":
        if not isinstance(configuration.get("enabled"), bool):
            reject("enabled", "enabled must be true or false")
        missing = [key for key in MAN_DOWN_NUMBERS if key not in configuration]
        for key in missing:
            reject(key, f"{key} is required")
        valid = {}
        for key in (
            "lying_ratio_threshold",
            "upright_ratio_threshold",
            "upright_confirmation_duration",
            "lying_confirmation_duration",
        ):
            value = configuration.get(key)
            valid[key] = (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value > defaults[key]["allowed"]["min_exclusive"]
            )
            if key not in missing and not valid[key]:
                reject(key, f"{key} must be a finite number greater than 0")
        if (
            valid["lying_ratio_threshold"]
            and valid["upright_ratio_threshold"]
            and configuration["lying_ratio_threshold"]
            >= configuration["upright_ratio_threshold"]
        ):
            for key in ("lying_ratio_threshold", "upright_ratio_threshold"):
                reject(key, _ORDER_MESSAGES[key])
        fields = {
            key: configuration[key] for key in MAN_DOWN_SETTINGS if key in configuration
        }
    elif type == "gathering":
        settings = defaults["settings"]
        for name in configuration:
            if name not in GATHERING_FIELDS + GATHERING_OPTIONAL:
                reject(name, f"unknown field {name}")
        fields = {}
        for name in GATHERING_FIELDS + GATHERING_OPTIONAL:
            if name not in configuration:
                if name not in GATHERING_OPTIONAL:
                    reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                if name == "timezone":
                    value = checked_setting(name, value, settings[name])
                elif name in ("enabled", "learning_enabled"):
                    if not isinstance(value, bool):
                        raise ValueError(f"{name} must be true or false")
                else:
                    value = (
                        integer_value(name, value)
                        if name in GATHERING_INTEGERS
                        else finite_value(name, value)
                    )
                    limits = outside(value, settings[name]["allowed"])
                    if limits:
                        raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except (ValueError, OverflowError) as error:
                reject(name, str(error))
    elif type == "sudden_scatter":
        settings = defaults["settings"]
        for name in configuration:
            if name not in SUDDEN_SCATTER_FIELDS:
                reject(name, f"unknown field {name}")
        # a named level supplies the percentile whatever was sent, as
        # Gathering (#883); custom checks the number sent (#1142)
        level = configuration.get("sensitivity_level")
        if isinstance(level, str) and level in defaults["levels"]:
            configuration = configuration | defaults["levels"][level]
        fields = {}
        for name in SUDDEN_SCATTER_FIELDS:
            if name not in configuration:
                reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                if name == "timezone":
                    value = checked_setting(name, value, settings[name])
                elif name in ("enabled", "sensitivity_level"):
                    choices = settings[name]["allowed"]["values"]
                    # a bare `in` would accept 0 or 1 for a boolean
                    if not any(
                        isinstance(value, bool) == isinstance(choice, bool)
                        and value == choice
                        for choice in choices
                    ):
                        raise ValueError(
                            f"{name} must be one of {', '.join(map(str, choices))}"
                        )
                else:
                    value = (
                        integer_value(name, value)
                        if name in SUDDEN_SCATTER_INTEGERS
                        else finite_value(name, value)
                    )
                    limits = outside(value, settings[name]["allowed"])
                    if limits:
                        raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except (ValueError, OverflowError) as error:
                reject(name, str(error))
    elif type == "long_dwell":
        limits = defaults["max_seconds"]["allowed"]
        seconds = configuration.get("max_seconds")
        if not isinstance(seconds, int) or isinstance(seconds, bool):
            reject(
                "max_seconds",
                "Input should be a valid integer"
                if "max_seconds" in configuration
                else "Field required",
            )
        elif not limits["min"] <= seconds <= limits["max"]:
            reject(
                "max_seconds",
                f"Value error, max_seconds must be from {limits['min']} to {limits['max']}",
            )
        fields = {"max_seconds": seconds}
    elif type == "high_speed":
        settings = defaults["settings"]
        classes = defaults["classes"]
        class_settings = defaults["class_settings"]
        camera_settings = defaults["camera_settings"]
        booleans = set(defaults["boolean_settings"])
        integers = set(defaults["integer_settings"])
        for name in configuration:
            if name not in classes and name not in camera_settings:
                reject(name, f"unknown field {name}")
        fields = {}
        for class_type in classes:
            if class_type not in configuration:
                reject(class_type, f"{class_type} is missing")
                continue
            class_body = configuration[class_type]
            if not isinstance(class_body, dict):
                reject(class_type, f"{class_type} must be an object")
                continue
            class_fields = {}
            for name in class_settings:
                if name not in class_body:
                    reject(f"{class_type}.{name}", f"{name} is missing")
                    continue
                value = class_body[name]
                try:
                    if name in booleans:
                        if not isinstance(value, bool):
                            raise ValueError(f"{name} must be true or false")
                    else:
                        value = finite_value(name, value)
                        limits = outside(value, settings[name]["allowed"])
                        if limits:
                            raise ValueError(f"{name} must be {limits}")
                    class_fields[name] = value
                except ValueError as error:
                    reject(f"{class_type}.{name}", str(error))
            fields[class_type] = class_fields
        for name in camera_settings:
            if name not in configuration:
                reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                if name == "timezone":
                    value = checked_setting(name, value, settings[name])
                else:
                    value = (
                        integer_value(name, value)
                        if name in integers
                        else finite_value(name, value)
                    )
                    limits = outside(value, settings[name]["allowed"])
                    if limits:
                        raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except ValueError as error:
                reject(name, str(error))
    elif type == "vehicle_exit_entry" or (
        type == "bag_handover" and not thresholds_only
    ):
        # only the camera's switch is saved (FR-363); the detector checks the
        # thresholds with checked_vehicle_thresholds
        for name in configuration:
            if name != "enabled":
                reject(name, f"unknown field {name}")
        if not isinstance(configuration.get("enabled"), bool):
            reject("enabled", "enabled must be true or false")
        fields = {"enabled": configuration.get("enabled")}
    elif type == "overcrowding":
        # integers, since the detector computes its percentile with integers
        settings = defaults["settings"]
        for name in configuration:
            if name not in OVERCROWDING_SETTINGS:
                reject(name, f"unknown field {name}")
        fields = {}
        for name in OVERCROWDING_SETTINGS:
            if name not in configuration:
                reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                if name == "timezone":
                    fields[name] = checked_setting(name, value, settings[name])
                    continue
                value = integer_value(name, value)
                limits = outside(value, settings[name]["allowed"])
                if limits:
                    raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except ValueError as error:
                reject(name, str(error))
    elif type == "camera_obstruction":
        settings = defaults["settings"]
        for name in configuration:
            if name not in (*CAMERA_OBSTRUCTION_FIELDS, "baseline_reset"):
                reject(name, f"unknown field {name}")
        fields = {}
        for name in CAMERA_OBSTRUCTION_FIELDS:
            if name not in configuration:
                reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                if name == "timezone":
                    value = checked_setting(name, value, settings[name])
                elif name == "enabled":
                    if not isinstance(value, bool):
                        raise ValueError(f"{name} must be true or false")
                else:
                    value = (
                        integer_value(name, value)
                        if name in defaults["integer_settings"]
                        else finite_value(name, value)
                    )
                    limits = outside(value, settings[name]["allowed"])
                    if limits:
                        raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except ValueError as error:
                reject(name, str(error))
        # the confirmation period keeps the clip inside the video retention
        # (ADR 0020, decision 4)
        cap = defaults["max_confirmation_seconds"]
        if (
            "window_seconds" in fields
            and "k_windows" in fields
            and fields["window_seconds"] * fields["k_windows"] > cap
        ):
            reject(
                "k_windows",
                f"k_windows must make window_seconds × k_windows at most {cap}",
            )
        reset = configuration.get("baseline_reset")
        if reset is not None and (not isinstance(reset, str) or not reset):
            reject(
                "baseline_reset", "baseline_reset must be null or a non-empty string"
            )
        fields["baseline_reset"] = reset
    elif type == "blocked_view":
        for name in configuration:
            if name not in BLOCKED_VIEW_FIELDS:
                reject(name, f"unknown field {name}")
        enabled = configuration.get("enabled")
        if not isinstance(enabled, bool):
            reject("enabled", "enabled must be true or false")
        duration = configuration.get("confirmation_seconds")
        try:
            duration = integer_value("confirmation_seconds", duration)
            limits = outside(
                duration, defaults["settings"]["confirmation_seconds"]["allowed"]
            )
            if limits:
                raise ValueError(f"confirmation_seconds must be {limits}")
        except ValueError as error:
            reject("confirmation_seconds", str(error))
        fields = {"enabled": enabled, "confirmation_seconds": duration}
    elif type == "bag_handover":
        # FR-344's ranges are the "allowed" entries of the defaults file
        for name in configuration:
            if name not in BAG_HANDOVER_SETTINGS:
                reject(name, f"unknown field {name}")
        fields = {}
        for name in BAG_HANDOVER_SETTINGS:
            if name not in configuration:
                reject(name, f"{name} is missing")
                continue
            value = configuration[name]
            try:
                value = (
                    integer_value(name, value)
                    if name in BAG_HANDOVER_INTEGERS
                    else finite_value(name, value)
                )
                limits = outside(value, defaults[name]["allowed"])
                if limits:
                    raise ValueError(f"{name} must be {limits}")
                fields[name] = value
            except ValueError as error:
                reject(name, str(error))
    else:
        # Tailgating's A and B follow Wrong way's cell rules (#850)
        keys = (
            ("forbidden_cells",)
            if type == "forbidden_zone"
            else ("source_cells", "destination_cells")
        )
        grid = configuration.get("grid_resolution")
        dimensions = {}
        if not isinstance(grid, dict):
            reject(
                "grid_resolution",
                "Field required"
                if "grid_resolution" not in configuration
                else "Input should be a valid dictionary or instance of GridResolution",
            )
        else:
            for dimension in ("rows", "columns"):
                size = grid.get(dimension)
                minimum = defaults["grid_resolution"][dimension]["allowed"]["min"]
                if not isinstance(size, int) or isinstance(size, bool):
                    reject(
                        f"grid_resolution.{dimension}",
                        "Field required"
                        if dimension not in grid
                        else "Input should be a valid integer",
                    )
                elif size < minimum:
                    reject(
                        f"grid_resolution.{dimension}",
                        f"Value error, {dimension} must be at least {minimum}",
                    )
                else:
                    dimensions[dimension] = size
        valid_cells = {}
        for key in keys:
            cells = configuration.get(key)
            if not isinstance(cells, list):
                reject(
                    key,
                    "Field required"
                    if key not in configuration
                    else "Input should be a valid list",
                )
                continue
            if (
                type == "tailgating"
                and len(cells) < defaults[key]["allowed"]["min_items"]
            ):
                reject(key, f"{key} must contain at least one cell")
            shape_valid = True
            for index, cell in enumerate(cells):
                if not isinstance(cell, dict):
                    reject(
                        f"{key}.{index}",
                        "Input should be a valid dictionary or instance of Cell",
                    )
                    shape_valid = False
                    continue
                for coordinate in ("row", "column"):
                    value = cell.get(coordinate)
                    if not isinstance(value, int) or isinstance(value, bool):
                        reject(
                            f"{key}.{index}.{coordinate}",
                            "Field required"
                            if coordinate not in cell
                            else "Input should be a valid integer",
                        )
                        shape_valid = False
            if not shape_valid:
                continue
            if len(dimensions) == 2 and any(
                not (
                    defaults["cells"]["row"]["allowed"]["min"]
                    <= cell["row"]
                    < dimensions["rows"]
                    and defaults["cells"]["column"]["allowed"]["min"]
                    <= cell["column"]
                    < dimensions["columns"]
                )
                for cell in cells
            ):
                reject(key, "Value error, every cell must lie within grid_resolution")
            else:
                valid_cells[key] = cells
        fields = {
            key: configuration[key]
            for key in ("grid_resolution", *keys)
            if key in configuration
        }
        if type == "tailgating":
            # the passage interval in seconds, 0 <= min_delta <= max_delta
            deltas = {}
            for key in ("min_delta", "max_delta"):
                if key not in configuration:
                    reject(key, "Field required")
                    continue
                try:
                    finite_value(key, configuration[key])
                    limits = outside(configuration[key], defaults[key]["allowed"])
                    if limits:
                        raise ValueError(f"{key} must be {limits}")
                    deltas[key] = configuration[key]
                except ValueError as error:
                    reject(key, str(error))
            if len(deltas) == 2 and deltas["min_delta"] > deltas["max_delta"]:
                reject("min_delta", "min_delta must be at most max_delta")
                reject("max_delta", "max_delta must be at least min_delta")
            enabled = configuration.get("enabled")
            if not isinstance(enabled, bool):
                reject("enabled", "enabled must be a boolean")
            fields.update(
                min_delta=configuration.get("min_delta"),
                max_delta=configuration.get("max_delta"),
                enabled=enabled,
            )
        if "destination_cells" in valid_cells:
            sources = valid_cells.get("source_cells", [])
            destinations = valid_cells["destination_cells"]
            if type == "wrong_direction" and bool(sources) != bool(destinations):
                reject(
                    "destination_cells",
                    "Value error, source_cells and destination_cells must both be empty or both have cells",
                )
            if any(
                (cell["row"], cell["column"])
                in {(other["row"], other["column"]) for other in destinations}
                for cell in sources
            ):
                reject(
                    "destination_cells",
                    "Value error, a cell cannot be in both source_cells and destination_cells",
                )
    if errors:
        raise RuleErrors(errors)
    return fields


def checked_vehicle_thresholds(configuration, defaults):
    """The twelve values of vehicle_exit_entry.json, or RuleErrors naming every
    invalid field. FR-280's limits are the "allowed" entries of the file."""
    errors = []
    for name in configuration:
        if name not in VEHICLE_EXIT_ENTRY_SETTINGS:
            errors.append({"field": name, "message": f"unknown field {name}"})
    fields = {}
    for name in VEHICLE_EXIT_ENTRY_SETTINGS:
        if name not in configuration:
            errors.append({"field": name, "message": f"{name} is missing"})
            continue
        value = configuration[name]
        try:
            if name == "vehicle_classes":
                if (
                    not isinstance(value, list)
                    or not value
                    or not all(isinstance(item, str) and item for item in value)
                    or len(set(value)) != len(value)
                ):
                    raise ValueError(
                        f"{name} must be a non-empty list of distinct, non-empty strings"
                    )
            else:
                finite_value(name, value)
                limits = outside(value, defaults[name].get("allowed", {}))
                if limits:
                    raise ValueError(f"{name} must be {limits}")
        except ValueError as error:
            errors.append({"field": name, "message": str(error)})
            continue
        fields[name] = value
    if errors:
        raise RuleErrors(errors)
    return fields


def checked_overcrowding_switch(configuration, defaults):
    """Overcrowding's saved file: exactly enabled, a boolean (#1146), or
    RuleErrors naming every wrong field. checked_rule("overcrowding") checks
    the detector settings of the defaults file, which are not saved. Dead
    Zone's saved file is checked the same way (#1181)."""
    if not isinstance(configuration, dict):
        message = "configuration must be an object"
        raise RuleErrors([{"field": "body", "message": message}])
    errors = [
        {"field": name, "message": f"unknown field {name}"}
        for name in configuration
        if name != "enabled"
    ]
    if not isinstance(configuration.get("enabled"), bool):
        errors.append({"field": "enabled", "message": "enabled must be true or false"})
    if errors:
        raise RuleErrors(errors)
    return {"enabled": configuration["enabled"]}


# A new type adds its checks to checked_rule and config/defaults/<type>.json,
# with no validator of its own (ADR 0016, update of 2026-11-10).
CONFIGURATION_TYPES = {
    name: partial(checked_rule, name)
    for name in (
        "wrong_direction",
        "forbidden_zone",
        "long_dwell",
        "tailgating",
        "man_down",
        "gathering",
        "high_speed",
        "vehicle_exit_entry",
        "bag_handover",
        "sudden_scatter",
        "camera_obstruction",
        "blocked_view",
    )
}
CONFIGURATION_TYPES["statistics"] = checked_settings
CONFIGURATION_TYPES["overcrowding"] = checked_overcrowding_switch
CONFIGURATION_TYPES["dead_zone"] = checked_overcrowding_switch
_SAVE_LOCK = threading.Lock()
_UNSET = object()


class VersionConflict(Exception):
    def __init__(self, current_version):
        self.current_version = current_version
        super().__init__(f"version conflict: current version {current_version}")


class ConfigurationStore:
    def __init__(self, namespace="default"):
        self.dir = Path(os.environ.get("RULES_DIR", "data/real/rules")) / namespace

    def path(self, camera_id, type):
        if type not in CONFIGURATION_TYPES:
            raise ValueError("unknown rule type")
        return self.dir / str(int(camera_id)) / f"{type}.json"

    def save(self, camera_id, type, values, expected_version=_UNSET):
        """Validate, check the version and sync/replace under one shared lock.

        An omitted version is unconditional; None expects no saved file.
        """
        path = self.path(camera_id, type)
        with _SAVE_LOCK:
            _, current_version = self.get_versioned(camera_id, type)
            if expected_version is not _UNSET and expected_version != current_version:
                raise VersionConflict(current_version)
            fields = CONFIGURATION_TYPES[type](values, load_defaults(type))
            if type == "statistics":
                rule = fields
                content = (json.dumps(rule, indent=2) + "\n").encode("utf-8")
                version = hashlib.sha256(content).hexdigest()[:16]
            else:
                rule = {"camera_id": camera_id, **fields}
                if type == "high_speed":
                    # marks speed_limit as box heights per second (#1246)
                    rule["speed_unit"] = HIGH_SPEED_UNIT
                content = json.dumps(rule, sort_keys=True).encode()
                version = hashlib.sha256(content).hexdigest()[:16]
                rule = {"version": version, **rule}
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            try:
                with tmp.open("w", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(rule, indent=2) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
            return version

    def get_versioned(self, camera_id, type):
        """Read values and version from the same bytes, with legacy statistics fallback."""
        path = self.path(camera_id, type)
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            if type != "statistics":
                return None, None
            legacy = Path(os.environ.get("DETECTOR_CONFIG_DIR", "data/real/statistics"))
            try:
                content = (legacy / f"{camera_id}.json").read_bytes()
            except FileNotFoundError:
                return None, None
        values = json.loads(content)
        if type == "sudden_scatter" and "a_min" in values:
            # saved before speed_floor replaced a_min (#1231): read with the
            # default speed_floor; the version stays that of the saved bytes
            del values["a_min"]
            values["speed_floor"] = load_defaults(type)["settings"]["speed_floor"][
                "default"
            ]
        if type == "high_speed" and values.get("speed_unit") != HIGH_SPEED_UNIT:
            # speed_limit saved in image units per second, before #1246: it
            # has no exact conversion, so it is cleared and the rule is off
            # until a new limit is saved; the version stays that of the bytes
            for class_type in load_defaults(type)["classes"]:
                values[class_type]["speed_limit"] = None
                values[class_type]["rule_enabled"] = False
        if type != "statistics":
            return values, values["version"]
        # a removed key is dropped; the version stays that of the saved bytes
        for name in REMOVED_STATISTICS:
            values.pop(name, None)
        return values, hashlib.sha256(content).hexdigest()[:16]

    def get(self, camera_id, type):
        """Return the selected saved configuration, or None when absent."""
        return self.get_versioned(camera_id, type)[0]

    def delete(self, camera_id, type):
        """Remove only this camera's selected type; other files are untouched."""
        with _SAVE_LOCK:
            self.path(camera_id, type).unlink(missing_ok=True)


def man_down_configuration(store, camera_id, defaults=None):
    """The camera's saved Man down settings with their version, or the
    defaults with version None, plus the backend's max_gap_seconds (G_max),
    which is never saved per camera (data model 01, section 5)."""
    defaults = defaults or load_defaults("man_down")
    saved = store.get(camera_id, "man_down")
    if saved is None:
        saved = {"version": None, "camera_id": camera_id} | {
            name: defaults[name]["default"] for name in MAN_DOWN_SETTINGS
        }
    return saved | {"max_gap_seconds": defaults["max_gap_seconds"]["default"]}
