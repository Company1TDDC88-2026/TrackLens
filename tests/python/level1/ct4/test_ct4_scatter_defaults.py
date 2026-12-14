"""#1141 / FR-318: canonical defaults and the real per-camera rule store."""

import math

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    OTHER_CAMERA,
    SETTINGS,
    SETTINGS_CASES,
    SETTINGS_SPEC,
    TYPE,
    MissingScatter,
    files,
    production_defaults,
)

from company1.rules.config import CONFIGURATION_TYPES, ConfigurationStore, RuleErrors


@pytest.mark.issue(1141)
def test_48_ct4_55_complete_defaults_and_metadata():
    defaults = production_defaults()
    entries = defaults["settings"]
    assert set(entries) == set(SETTINGS)
    for name, spec in SETTINGS_SPEC["settings"].items():
        entry = entries[name]
        assert entry["default"] == spec["default"], name
        assert type(entry["default"]) is type(spec["default"]) or (
            name not in SETTINGS_SPEC["integer_settings"]
            and type(entry["default"]) in {int, float}
            and type(spec["default"]) in {int, float}
        ), name
        for key in ("label", "help"):
            assert isinstance(entry[key], str) and entry[key].strip(), (name, key)
        if "allowed" in spec:
            assert entry["allowed"] == spec["allowed"], name
            actual = entry["allowed"] | entry["recommended"]
            assert {key: actual[key] for key in spec["recommended"]} == spec[
                "recommended"
            ]
            assert entry["unit"].strip(), name
    assert {
        name: level["scatter_percentile"] for name, level in defaults["levels"].items()
    } == (SETTINGS_SPEC["levels"])


@pytest.mark.parametrize(
    "field,value,valid",
    SETTINGS_CASES["numeric_boundary_cases"]
    + [
        ("speed_floor", value, False)
        for value in (None, True, math.nan, math.inf, -math.inf)
    ]
    + [
        ("n_min_scatter", 2.5, False),
        ("n_min_baseline", 10.5, False),
        ("learning_window_days", 1.5, False),
        ("timezone", "Asia/Kolkata", True),
        ("timezone", "Mars/Olympus", False),
        ("sensitivity_level", "impossible", False),
        ("enabled", 0, False),
    ],
)
@pytest.mark.issue(1141)
def test_48_ct4_56_allowed_bounds_and_named_levels(
    monkeypatch, tmp_path, field, value, valid
):
    production_defaults()
    if TYPE not in CONFIGURATION_TYPES:
        raise MissingScatter(f"{TYPE} is not registered in the configuration store")
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    values = SETTINGS | {field: value}
    if valid:
        store.save(CAMERA, TYPE, values)
        assert store.get(CAMERA, TYPE)[field] == value
    else:
        with pytest.raises(RuleErrors) as errors:
            store.save(CAMERA, TYPE, values)
        assert field in {error["field"] for error in errors.value.errors}
        assert not store.path(CAMERA, TYPE).exists()


@pytest.mark.issue(1141)
def test_48_ct4_57_camera_and_type_config_isolation(monkeypatch, tmp_path):
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(CAMERA, "long_dwell", {"max_seconds": 120})
    long_dwell = files(tmp_path)
    assert long_dwell
    production_defaults()
    if TYPE not in CONFIGURATION_TYPES:
        raise MissingScatter(f"{TYPE} is not registered in the configuration store")
    store.save(OTHER_CAMERA, TYPE, SETTINGS)
    before = files(tmp_path)
    changes = SETTINGS_CASES["replacement"]
    store.save(CAMERA, TYPE, SETTINGS | changes)
    after = files(tmp_path)
    assert after.keys() - before.keys() == {f"default/{CAMERA}/{TYPE}.json"}
    assert {path: after[path] for path in before} == before
    assert {key: store.get(CAMERA, TYPE)[key] for key in changes} == changes


@pytest.mark.issue(1141)
@pytest.mark.issue(1142)
@pytest.mark.parametrize("level", list(SETTINGS_SPEC["levels"]))
@pytest.mark.parametrize("sent", [None, 0, 1, True], ids=str)
def test_48_ct4_78_named_level_ignores_sent_percentile(
    monkeypatch, tmp_path, level, sent
):
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(
        CAMERA,
        TYPE,
        SETTINGS | {"sensitivity_level": level, "scatter_percentile": sent},
    )
    assert (
        store.get(CAMERA, TYPE)["scatter_percentile"]
        == (SETTINGS_SPEC["levels"][level])
    )


@pytest.mark.issue(1223)
def test_48_ct4_173_scatter_sample_help_explains_installation():
    from tests.python.level1.ct4.test_ct4_gathering_defaults import (
        assert_installation_help,
    )

    assert_installation_help("sudden_scatter")
