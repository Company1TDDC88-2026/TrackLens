"""#550, FR-177 and field attribution supporting FR-179 (test issue #573).

Approved internal test contract: company1.rules.man_down.validate_configuration
takes a mapping of logical R_lying, R_upright, T_upright, T_lying (seconds),
returns [] on success or a list of {field, code, message} errors. Codes are
positive_finite or threshold_order; an order error identifies both threshold
fields. Message wording is free. This pure boundary has no defaults, HTTP
representation, persistence or activation. Those belong to later integration.

The explicit missing-callable assertion is TDD red, not behavior verification.
Only that assertion is expected to fail; unrelated errors cannot hide as xfail.
"""

import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads((ROOT / "tests/data/samples_data/ct4/validation.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/validation.json").read_text()
)
MODULE = "company1.rules.man_down"


class MissingValidator(AssertionError):
    """The approved #550 production callable has not been implemented."""


def validator():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingValidator(f"#550 requires {MODULE}.validate_configuration")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "validate_configuration"):
        raise MissingValidator(f"#550 requires {MODULE}.validate_configuration")
    return module.validate_configuration


def values(case):
    result = copy.deepcopy(DATA["valid"][0]["values"])
    result.update(case.get("changes", {}))
    if "field" in case:
        result[case["field"]] = float(case["value"])
    return result


def errors_for(errors, code):
    assert isinstance(errors, list)
    for error in errors:
        assert isinstance(error["message"], str) and error["message"].strip()
        assert error["field"] in DATA["fields"]
    return {error["field"] for error in errors if error["code"] == code}


@pytest.mark.issue(550)
@pytest.mark.parametrize("case", DATA["valid"], ids=lambda case: case["id"])
def test_46_106_valid_configuration(case):
    assert validator()(copy.deepcopy(case["values"])) == EXPECTED["valid"]


@pytest.mark.issue(550)
@pytest.mark.parametrize("case", DATA["invalid"], ids=lambda case: case["id"])
def test_46_107_invalid_numeric_fields(case):
    errors = validator()(values(case))
    assert case["field"] in errors_for(errors, EXPECTED["numeric_code"])


@pytest.mark.issue(550)
@pytest.mark.parametrize("case", DATA["ordering"], ids=lambda case: case["id"])
def test_46_108_threshold_ordering(case):
    configuration = values(case)
    before = copy.deepcopy(configuration)
    errors = validator()(configuration)
    assert errors_for(errors, EXPECTED["ordering_code"]) == set(
        EXPECTED["ordering_fields"]
    )
    assert configuration == before


@pytest.mark.issue(550)
@pytest.mark.parametrize("case", DATA["invalid"], ids=lambda case: case["id"])
def test_46_109_validation_identifies_fields(case):
    errors = validator()(values(case))
    assert errors_for(errors, EXPECTED["numeric_code"]) == {case["field"]}


@pytest.mark.issue(550)
@pytest.mark.parametrize(
    "case",
    DATA["valid"] + DATA["invalid"] + DATA["ordering"],
    ids=lambda case: case["id"],
)
def test_46_110_validation_has_no_side_effects(case, tmp_path, monkeypatch):
    validate = validator()
    configuration = copy.deepcopy(case["values"]) if "values" in case else values(case)
    before = copy.deepcopy(configuration)
    monkeypatch.chdir(tmp_path)
    # Catch actual use of the existing store rather than substituting a validator.
    from company1.rules.config import ConfigurationStore

    saves = []

    def record_save(*args, **kwargs):
        saves.append((args, kwargs))
        raise AssertionError("pure validation must not save configuration")

    monkeypatch.setattr(ConfigurationStore, "save", record_save)
    validate(configuration)
    assert repr(configuration) == repr(before)
    assert saves == []
    assert list(tmp_path.iterdir()) == []
