"""Tests for #102: saving one forbidden movement rule per camera.

The configuration store's backend is deliberately unspecified. A fresh namespace
isolates each test while these tests exercise public save/read behavior.
"""

import json
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


class RuleContractNotImplemented(AssertionError):
    """An explicit ADR 0016 contract is not implemented yet (TDD red)."""


CASES = ROOT / "tests/data/samples_data/ct2/config/save-cases.json"


@pytest.fixture
def cases():
    return json.loads(CASES.read_text())


def assert_rule_matches(actual, expected):
    assert actual["camera_id"] == expected["camera_id"]
    assert actual["grid_resolution"] == expected["grid_resolution"]
    for key in ("source_cells", "destination_cells"):
        assert {(cell["row"], cell["column"]) for cell in actual[key]} == {
            (cell["row"], cell["column"]) for cell in expected[key]
        }


def isolated_store(store_type):
    return store_type(namespace=f"ct2-save-{uuid.uuid4().hex}")


@pytest.mark.issue(102)
def test_41_98_save_and_read_complete_camera_rule(cases):
    from company1.rules.config import ConfigurationStore

    store = isolated_store(ConfigurationStore)
    rule = cases["initial"]

    store.save(
        rule["camera_id"],
        "wrong_direction",
        {k: v for k, v in rule.items() if k != "camera_id"},
    )

    assert_rule_matches(store.get(rule["camera_id"], "wrong_direction"), rule)


@pytest.mark.issue(102)
def test_41_99_successful_save_replaces_previous_camera_rule(cases):
    from company1.rules.config import ConfigurationStore

    store = isolated_store(ConfigurationStore)
    original = cases["initial"]
    replacement = cases["replacement"]

    store.save(
        original["camera_id"],
        "wrong_direction",
        {k: v for k, v in original.items() if k != "camera_id"},
    )
    store.save(
        replacement["camera_id"],
        "wrong_direction",
        {k: v for k, v in replacement.items() if k != "camera_id"},
    )

    assert_rule_matches(
        store.get(original["camera_id"], "wrong_direction"), replacement
    )


@pytest.mark.issue(102)
def test_41_100_updating_one_camera_preserves_another(cases):
    from company1.rules.config import ConfigurationStore

    store = isolated_store(ConfigurationStore)
    original = cases["initial"]
    other = cases["other_camera"]
    replacement = cases["replacement"]

    store.save(
        original["camera_id"],
        "wrong_direction",
        {k: v for k, v in original.items() if k != "camera_id"},
    )
    store.save(
        other["camera_id"],
        "wrong_direction",
        {k: v for k, v in other.items() if k != "camera_id"},
    )
    store.save(
        replacement["camera_id"],
        "wrong_direction",
        {k: v for k, v in replacement.items() if k != "camera_id"},
    )

    assert_rule_matches(
        store.get(original["camera_id"], "wrong_direction"), replacement
    )
    assert_rule_matches(store.get(other["camera_id"], "wrong_direction"), other)


@pytest.mark.issue(102)
@pytest.mark.parametrize(
    "invalid_case",
    ["invalid_empty_source", "invalid_empty_destination"],
)
def test_41_101_empty_cell_set_rejected_without_replacing_rule(cases, invalid_case):
    from company1.rules.config import ConfigurationStore

    store = isolated_store(ConfigurationStore)
    previous = cases["previously_saved"]
    store.save(
        previous["camera_id"],
        "wrong_direction",
        {k: v for k, v in previous.items() if k != "camera_id"},
    )

    with pytest.raises(ValueError):
        store.save(
            cases[invalid_case]["camera_id"],
            "wrong_direction",
            {k: v for k, v in cases[invalid_case].items() if k != "camera_id"},
        )

    assert_rule_matches(store.get(previous["camera_id"], "wrong_direction"), previous)


# ADR 0016 tests for #279. Sprint 1 regressions above are intentionally retained.
ADR_CASES = ROOT / "tests/data/samples_data/ct2/issue-279-configurations.json"
ADR_EXPECTED = ROOT / "tests/data/expected_results/ct2/issue-279.json"


@pytest.fixture
def adr_cases():
    return json.loads(ADR_CASES.read_text())


def seed_rules(store, configurations):
    for camera, rules in configurations.items():
        for rule_type, configuration in rules.items():
            store.save(int(camera), rule_type, configuration)


def require_rule_store(store):
    """Assert the declared call contract in the test body, before persistence."""
    import inspect

    try:
        inspect.signature(store.save).bind(1, "long_dwell", {"max_seconds": 10})
        inspect.signature(store.get).bind(1, "long_dwell")
    except TypeError as error:
        raise RuleContractNotImplemented(
            "ADR 0016 requires save(camera_id, type, configuration), "
            "get(camera_id, type)"
        ) from error


@pytest.fixture
def adr_store(tmp_path, monkeypatch):
    """Isolate real storage; missing contract assertions belong in the test."""

    from company1.rules.config import ConfigurationStore

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    store = ConfigurationStore(namespace="adr16-tests")
    return store, tmp_path / "rules" / "adr16-tests"


def file_bytes(directory):
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*.json")
    }


@pytest.mark.issue(279)
def test_42_40_saving_one_rule_preserves_other_rules(adr_store, adr_cases):
    store, directory = adr_store
    require_rule_store(store)
    seed_rules(store, adr_cases["initial_configurations"])
    expected = json.loads(ADR_EXPECTED.read_text())["expected"]["initial_versions"]
    for camera, rules in adr_cases["initial_configurations"].items():
        for rule_type, configuration in rules.items():
            assert store.get(int(camera), rule_type) == {
                "camera_id": int(camera),
                **configuration,
                "version": expected[camera][rule_type],
            }
    before = file_bytes(directory)
    replacement = adr_cases["replace"]
    store.save(
        replacement["camera_id"], replacement["type"], replacement["configuration"]
    )
    after = file_bytes(directory)
    selected = f"{replacement['camera_id']}/{replacement['type']}.json"
    assert set(after) == set(before)
    assert after[selected] != before[selected]
    assert {k: v for k, v in after.items() if k != selected} == {
        k: v for k, v in before.items() if k != selected
    }
    for camera, rules in adr_cases["initial_configurations"].items():
        for rule_type, configuration in rules.items():
            if (int(camera), rule_type) != (
                replacement["camera_id"],
                replacement["type"],
            ):
                assert store.get(int(camera), rule_type) == {
                    "camera_id": int(camera),
                    **configuration,
                    "version": expected[camera][rule_type],
                }
    saved = store.get(replacement["camera_id"], replacement["type"])
    assert all(saved[k] == v for k, v in replacement["configuration"].items())
    store.save(
        replacement["camera_id"], replacement["type"], replacement["configuration"]
    )
    assert store.get(replacement["camera_id"], replacement["type"]) == saved


@pytest.mark.issue(279)
def test_42_41_grids_are_independent_and_may_overlap(adr_store, adr_cases):
    store, _ = adr_store
    require_rule_store(store)
    for rule_type, configuration in adr_cases["cross_type_overlap"].items():
        store.save(1, rule_type, configuration)
    for rule_type, configuration in adr_cases["cross_type_overlap"].items():
        assert all(store.get(1, rule_type)[k] == v for k, v in configuration.items())


@pytest.mark.issue(279)
@pytest.mark.parametrize("rule_type", ["wrong_direction", "forbidden_zone"])
def test_42_42_empty_grid_selections_are_saved_disabled(
    adr_store, adr_cases, rule_type
):
    store, directory = adr_store
    require_rule_store(store)
    configuration = adr_cases["disabled_grid_configurations"][rule_type]
    store.save(1, rule_type, adr_cases["initial_configurations"]["1"][rule_type])
    store.save(1, rule_type, configuration)
    assert (directory / "1" / f"{rule_type}.json").is_file()
    assert all(store.get(1, rule_type)[k] == v for k, v in configuration.items())


@pytest.mark.issue(279)
@pytest.mark.parametrize(
    "rule_type,index",
    [("wrong_direction", i) for i in range(3)] + [("long_dwell", i) for i in range(8)],
)
def test_42_43_invalid_rule_save_preserves_previous(
    adr_store, adr_cases, rule_type, index
):
    store, directory = adr_store
    require_rule_store(store)
    seed_rules(store, adr_cases["initial_configurations"])
    previous = store.get(1, rule_type)
    invalid = adr_cases[f"invalid_{rule_type}"][index]
    if rule_type == "wrong_direction":
        invalid = {**adr_cases["initial_configurations"]["1"][rule_type], **invalid}
    before = file_bytes(directory)
    # ADR fixes HTTP 422, but does not fix a Python exception class. Check the
    # actual persisted result; do not invent a new store exception contract.
    try:
        store.save(1, rule_type, invalid)
    except ValueError:
        pass
    assert store.get(1, rule_type) == previous
    assert file_bytes(directory) == before


@pytest.mark.issue(279)
@pytest.mark.parametrize(
    "configuration", json.loads(ADR_CASES.read_text())["valid_long_dwell"]
)
def test_42_44_dwell_max_seconds_boundaries_are_validated(adr_store, configuration):
    store, _ = adr_store
    require_rule_store(store)
    store.save(1, "long_dwell", configuration)
    assert store.get(1, "long_dwell")["max_seconds"] == configuration["max_seconds"]
