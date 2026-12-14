"""Tests for #292 CT3-FR086-01 statistics GET and PUT routes (test issue #302,
updated to the contract of 15-16 October).

Written before development: each test is marked xfail until company1.api.app
has GET and PUT /cameras/{camera_id}/statistics. Like the rule route tests
(test_rule_save.py), TestClient does not enter the database lifespan, and the
routes save through the real store, company1.rules.config.ConfigurationStore
(#524), beside the camera's rules.

The bodies are those of CT3's document "CT3 -> CT4: interfaces for sprint 2",
in the shape agreed with CT4 on 15 October (draft !188, and CT4's tests in
tests/data/mocks_data/ui/statistics.json). Its errors were final only with
CT1's approval; the errors here are the ones CT1 decided on 16 October (data
model 01, section 8). Examples are in expected_results/ct3/statistics-api.json:

- GET returns camera_id, saved, file_version, config_versions {direction,
  dwell}, the two sensitivity levels, statistics (the 13 saved keys), levels
  and parameters. levels lists each level of config/defaults/statistics.json in
  its order, with the document's label, a rate "about 1 in N tracks" for
  N = round(1/alpha), and its two thresholds. parameters gives each parameter
  the settings screen shows
  its default and, when editable, its allowed and recommended bounds. A level
  is inferred for each detector on its own: a threshold equal to a level's
  value gives that level, any other value gives custom.
- PUT takes file_version, the two levels and the 13 keys inside statistics. A
  level other than custom replaces its own threshold only. The route checks
  the camera (404), then every field (422), then file_version (409), and then
  saves through the store, which returns the file version.
- 200: saved, file_version, config_versions, the two levels, statistics and
  warnings (strings). 422: {"errors": [...]} with an entry per invalid field:
  field (the key's own name, also inside statistics), value (null when
  missing), message, and the field's allowed bounds from the defaults file.
  409: {"error": "version_conflict", "current_file_version": ...}.
  404: {"error": "unknown_camera", "camera_id": ...}.
- An unknown camera is one that is not in CAMERA_CONFIG (ADR 0014, update of
  2026-10-14). For a listed camera without <RULES_DIR>/default/<id>/statistics.json,
  GET returns the defaults with saved false and file_version null, and the
  first PUT sends file_version null and creates the file.

Sample-count warnings (FR-092) are not tested here: where the route finds the
baselines is pinned with #297. Their policy is in statistics-api-cases.json.
"""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct3/config"
STATISTICS = CONFIG / "statistics"
CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
DEFAULTS = ROOT / "config/defaults/statistics.json"
STORE_CASES = json.loads((CONFIG / "statistics-cases.json").read_text())
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct3/api/statistics-api-cases.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct3/statistics-api.json").read_text()
)
VERSIONS = json.loads(
    (ROOT / "tests/data/expected_results/ct3/statistics-versions.json").read_text()
)
FILE_1 = VERSIONS["files"]["1.json"]["file_version"]
# the saved fixtures still hold the key removed in #525 (see 46-61); the API
# drops it, so the expected settings leave it out
REMOVED = "learning_settling_minutes"
KEYS = set(json.loads((STATISTICS / "1.json").read_text())) - {REMOVED}
BOUNDS = {"min", "min_exclusive", "max", "max_exclusive"}
# the store's cases go inside statistics; a level word or a file version is a
# valid key of the PUT itself, so those two are left out
STORE_INVALID = [
    case
    for case in STORE_CASES["save_invalid"]
    if case["name"] not in ("level-word", "file-version")
]
INVALID = STORE_INVALID + CASES["put_invalid"]


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1, 2 and 3 listed, 1 and 2 saved, CT2's rules beside them, and
    no baseline."""
    shutil.copytree(CONFIG / "statistics-rules", tmp_path / "rules")
    statistics = tmp_path / "rules/default"
    for name in ("1.json", "2.json"):
        # \n line endings, so camera 1's file version is the pinned one
        text = (STATISTICS / name).read_text().replace("\r\n", "\n")
        path = statistics / Path(name).stem / "statistics.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(text.encode("utf-8"))
    (tmp_path / "baselines").mkdir()
    monkeypatch.setenv(
        "CAMERA_CONFIG",
        ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2, 3)),
    )
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client
    client.close()


def saved(name="1.json", **changes):
    return json.loads((STATISTICS / name).read_text()) | changes


def stored(name="1.json", **changes):
    """saved() as the API returns and stores it, without the removed key."""
    values = saved(name, **changes)
    values.pop(REMOVED, None)
    return values


def default_statistics():
    settings = json.loads(DEFAULTS.read_text())["settings"]
    return {name: value["default"] for name, value in settings.items()}


def request(
    name="1.json", direction="custom", dwell="custom", file_version=FILE_1, **changes
):
    """What the UI sends: both levels, the version and the complete settings
    inside statistics, with these settings changed."""
    return {
        "file_version": file_version,
        "direction_sensitivity_level": direction,
        "dwell_sensitivity_level": dwell,
        "statistics": saved(name, **changes),
    }


def put(client, body, camera=1):
    return client.put(f"/cameras/{camera}/statistics", json=body)


def loaded_version(client, camera=1):
    """The file version a GET gives, as the UI loads it before a save."""
    response = client.get(f"/cameras/{camera}/statistics")
    assert response.status_code == 200, response.text
    return response.json()["file_version"]


def files(folder):
    """Every file under folder, with its bytes."""
    return {
        path.relative_to(folder): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


@pytest.mark.issue(292)
def test_42_24_get_returns_settings_levels_versions_and_metadata(api, tmp_path):
    expected = EXPECTED["get_200"]["body"]
    defaults = json.loads(DEFAULTS.read_text())
    before = files(tmp_path)

    response = api.get("/cameras/1/statistics")

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == set(expected)
    assert expected["statistics"] == stored()
    for key in (
        "camera_id",
        "saved",
        "file_version",
        "config_versions",
        "direction_sensitivity_level",
        "dwell_sensitivity_level",
        "statistics",
        "levels",
        "parameters",
    ):
        assert body[key] == expected[key], key
    # the expected level table is the defaults file's, in its order, with the
    # labels and rates of the interface document
    assert [level["level"] for level in expected["levels"]] == list(defaults["levels"])
    for level in expected["levels"]:
        numbers = defaults["levels"][level["level"]]
        assert level["alpha"] == numbers["alpha"]
        assert level["dwell_percentile"] == numbers["dwell_percentile"]
        assert level["rate"] == f"about 1 in {round(1 / numbers['alpha']):,} tracks"
    # and the expected parameters the defaults file's values
    for name, parameter in expected["parameters"].items():
        assert parameter["default"] == defaults["settings"][name]["default"], name
    assert files(tmp_path) == before


@pytest.mark.issue(292)
@pytest.mark.parametrize(
    "case", CASES["levels_get"], ids=[case["name"] for case in CASES["levels_get"]]
)
def test_42_25_get_infers_each_level_independently(api, tmp_path, case):
    path = tmp_path / "rules/default/1/statistics.json"
    path.write_text(json.dumps(saved(**case["change"]), indent=2) + "\n")

    response = api.get("/cameras/1/statistics")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["direction_sensitivity_level"] == case["direction_level"]
    assert body["dwell_sensitivity_level"] == case["dwell_level"]
    # the file stores the numbers only
    assert body["statistics"] == stored(**case["change"])
    assert body["file_version"] == sha(path)
    if case["name"] in EXPECTED["level_versions"]:
        assert body["config_versions"] == EXPECTED["level_versions"][case["name"]]


@pytest.mark.issue(292)
def test_42_26_put_saves_complete_settings_and_get_agrees(api, tmp_path, monkeypatch):
    from company1.rules.config import ConfigurationStore

    returned = []
    save = ConfigurationStore.save

    def recording_save(self, *args, **kwargs):
        returned.append(save(self, *args, **kwargs))
        return returned[-1]

    monkeypatch.setattr(ConfigurationStore, "save", recording_save)
    expected = EXPECTED["put_200"]["body"]
    path = tmp_path / "rules/default/1/statistics.json"

    # brief test 2: dwell very_rare, direction left as it was
    response = put(api, EXPECTED["put_request"]["body"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == set(expected)
    for key in (
        "saved",
        "statistics",
        "direction_sensitivity_level",
        "dwell_sensitivity_level",
    ):
        assert body[key] == expected[key], key
    assert json.loads(path.read_text()) == expected["statistics"]
    # a dwell change keeps the direction version
    assert body["config_versions"] == expected["config_versions"]
    # the version the store returned, which is the hash of the saved bytes
    assert returned == [body["file_version"]]
    assert body["file_version"] == sha(path) != FILE_1
    assert all(isinstance(warning, str) for warning in body["warnings"])

    loaded = api.get("/cameras/1/statistics")

    assert loaded.status_code == 200, loaded.text
    got = loaded.json()
    for key in ("saved", "file_version", "config_versions", "statistics"):
        assert got[key] == body[key], key
    assert got["direction_sensitivity_level"] == "custom"
    assert got["dwell_sensitivity_level"] == "very_rare"


@pytest.mark.issue(292)
@pytest.mark.parametrize(
    "case", CASES["level_put"], ids=[case["name"] for case in CASES["level_put"]]
)
def test_42_27_named_level_sets_only_its_own_threshold(api, tmp_path, case):
    body = request(
        direction=case["direction_level"], dwell=case["dwell_level"], **case["change"]
    )

    response = put(api, body)

    assert response.status_code == 200, response.text
    stored_file = json.loads((tmp_path / "rules/default/1/statistics.json").read_text())
    assert stored_file == stored(**case["change"]) | case["saved"]
    assert response.json()["statistics"] == stored_file


@pytest.mark.issue(292)
def test_42_28_put_keeps_hidden_fields_and_saves_only_flat_keys(api, tmp_path):
    loaded = api.get("/cameras/2/statistics")
    assert loaded.status_code == 200, loaded.text
    current = loaded.json()
    # the UI sends back what it loaded, with one Advanced value changed
    body = {
        "file_version": current["file_version"],
        "direction_sensitivity_level": current["direction_sensitivity_level"],
        "dwell_sensitivity_level": current["dwell_sensitivity_level"],
        "statistics": current["statistics"] | {"dwell_neighbour_hours": 1},
    }

    response = put(api, body, camera=2)

    assert response.status_code == 200, response.text
    stored_file = json.loads((tmp_path / "rules/default/2/statistics.json").read_text())
    assert set(stored_file) == KEYS
    assert stored_file == stored("2.json", dwell_neighbour_hours=1)
    # k, timezone and learning are not shown in the UI and keep camera 2's values
    assert (
        stored_file["k"],
        stored_file["timezone"],
        stored_file["learning_enabled"],
    ) == (
        12,
        "UTC",
        True,
    )


@pytest.mark.issue(292)
def test_42_29_put_leaves_ct2_rules_and_other_camera_byte_identical(api, tmp_path):
    before = files(tmp_path)

    response = put(api, request(alpha=0.02, dwell_percentile=0.99))

    assert response.status_code == 200, response.text
    after = files(tmp_path)
    changed = {path for path in after if after[path] != before.get(path)}
    assert changed == {Path("rules/default/1/statistics.json")}
    # no temporary file, event file or baseline is left behind
    assert set(after) == set(before)


@pytest.mark.issue(292)
def test_42_30_invalid_put_lists_every_field_and_saves_nothing(api, tmp_path):
    example = EXPECTED["put_422"]
    expected = {error["field"]: error for error in example["body"]["errors"]}
    before = files(tmp_path)

    # brief test 4: three invalid fields in one request
    response = put(api, request(**example["request_change"]))

    assert response.status_code == 422, response.text
    body = response.json()
    assert set(body) == {"errors"}
    errors = {error["field"]: error for error in body["errors"]}
    assert set(errors) == set(expected)
    for field, error in errors.items():
        assert error["value"] == expected[field]["value"], field
        assert isinstance(error["message"], str) and error["message"], field
    # the decided limits; learning_window_days's range is still a proposal
    for field in ("alpha", "dwell_percentile"):
        bounds = {key: value for key, value in expected[field].items() if key in BOUNDS}
        given = {key: value for key, value in errors[field].items() if key in BOUNDS}
        assert given == bounds, field
    assert files(tmp_path) == before
    assert loaded_version(api) == FILE_1


@pytest.mark.issue(292)
@pytest.mark.parametrize("case", INVALID, ids=[case["name"] for case in INVALID])
def test_42_31_each_invalid_field_is_rejected_by_name(api, tmp_path, case):
    body = request()
    target = body["statistics"] if case in STORE_INVALID else body
    target.update(case.get("change", {}))
    for key in case.get("remove", []):
        del target[key]
    before = files(tmp_path)

    response = put(api, body)

    assert response.status_code == 422, response.text
    errors = [e for e in response.json()["errors"] if e["field"] == case["field"]]
    assert len(errors) == 1
    expected = case["change"][case["field"]] if "change" in case else None
    assert errors[0]["value"] == expected
    assert files(tmp_path) == before


@pytest.mark.issue(292)
def test_42_32_stale_file_version_gives_409_and_saves_nothing(api, tmp_path):
    example = EXPECTED["put_409"]
    stale = example["request_file_version"]
    before = files(tmp_path)

    # brief test 5
    response = put(api, request(file_version=stale, dwell_percentile=0.99))

    assert response.status_code == 409, response.text
    assert response.json() == example["body"]
    assert files(tmp_path) == before

    # values are checked before the version
    response = put(api, request(file_version=stale, alpha=0.0005))

    assert response.status_code == 422, response.text
    assert [error["field"] for error in response.json()["errors"]] == ["alpha"]
    assert files(tmp_path) == before


@pytest.mark.issue(292)
def test_42_33_second_save_from_same_version_cannot_overwrite_first(api, tmp_path):
    path = tmp_path / "rules/default/1/statistics.json"
    loaded = loaded_version(api)

    first = put(api, request(file_version=loaded, dwell_percentile=0.99))
    assert first.status_code == 200, first.text
    first_bytes = path.read_bytes()
    # a second operator saves from the same loaded copy
    second = put(api, request(file_version=loaded, alpha=0.02))

    assert second.status_code == 409, second.text
    assert second.json() == {
        "error": "version_conflict",
        "current_file_version": first.json()["file_version"],
    }
    assert path.read_bytes() == first_bytes


@pytest.mark.issue(292)
def test_42_34_unknown_camera_gives_404_without_creating_a_file(api, tmp_path):
    example = EXPECTED["not_found_404"]["body"]
    assert example == {"error": "unknown_camera", "camera_id": 7}
    before = files(tmp_path)

    # brief test 6: camera 7 is not in CAMERA_CONFIG
    responses = [api.get("/cameras/7/statistics"), put(api, request(), camera=7)]

    for response in responses:
        assert response.status_code == 404, response.text
        assert response.json() == example
    assert files(tmp_path) == before


@pytest.mark.issue(292)
def test_42_35_threshold_outside_recommended_range_saves_with_warning(api, tmp_path):
    path = tmp_path / "rules/default/1/statistics.json"

    # brief test 15: learning on, so a flagged track is also left out of learning
    for case in CASES["recommended_warnings"]:
        current = loaded_version(api)
        body = request(file_version=current, learning_enabled=True, **case["change"])

        response = put(api, body)

        assert response.status_code == 200, response.text
        # found by the key they name, so sample-count warnings do not count
        named = [w for w in response.json()["warnings"] if case["field"] in w]
        if case["warns"]:
            assert len(named) == 1, case["name"]
            assert "flag" in named[0].lower(), case["name"]
            assert "learn" in named[0].lower(), case["name"]
        else:
            assert named == [], case["name"]

    current = loaded_version(api)
    before = path.read_bytes()

    response = put(api, request(file_version=current, alpha=1.0))

    assert response.status_code == 422, response.text
    assert [error["field"] for error in response.json()["errors"]] == ["alpha"]
    assert path.read_bytes() == before


# Written for #322 (test issue #367) and moved to #292 in the contract update:
# a listed camera without <RULES_DIR>/default/<camera_id>/statistics.json gets the
# defaults from GET with saved false and file_version null, and its first PUT
# sends file_version null and creates the file (ADR 0014, update of
# 2026-10-14). The routes of #292 build this.


@pytest.mark.issue(292)
def test_42_225_statistics_routes_know_every_listed_camera(api, tmp_path):
    expected = EXPECTED["get_unsaved_200"]["body"]
    defaults = default_statistics()
    path = tmp_path / "rules/default/3/statistics.json"

    # camera 3 is listed and has no file: the defaults, and nothing is written
    before = files(tmp_path)
    response = api.get("/cameras/3/statistics")
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == set(expected)
    assert body["statistics"] == defaults
    for key in (
        "camera_id",
        "saved",
        "file_version",
        "config_versions",
        "direction_sensitivity_level",
        "dwell_sensitivity_level",
    ):
        assert body[key] == expected[key], key
    assert files(tmp_path) == before

    # its first save sends file_version null and creates the file
    response = put(
        api,
        {
            "file_version": None,
            "direction_sensitivity_level": "custom",
            "dwell_sensitivity_level": "custom",
            "statistics": defaults | {"alpha": 0.05},
        },
        camera=3,
    )
    assert response.status_code == 200, response.text
    assert json.loads(path.read_text()) == defaults | {"alpha": 0.05}
    assert response.json()["saved"] is True
    assert response.json()["file_version"] == sha(path)

    loaded = api.get("/cameras/3/statistics")
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["saved"] is True
    assert loaded.json()["file_version"] == sha(path)


# #525 CT3-CLEANUP-02 (test issue #564), US-014 Brief Test 15 (FR-078).
# learning_settling_minutes was removed on 8 Nov. Camera 1's saved file,
# statistics/1.json, still holds it: GET loads the file without error and
# does not return the key, and the next save writes the file without it. The
# saved file is statistics.json in the camera's rule folder after #524, and
# <DETECTOR_CONFIG_DIR>/1.json before. That the run loads such a file is
# already checked by 42-22, which runs with statistics/1.json.


def saved_file(tmp_path, camera=1):
    new = tmp_path / "rules/default" / str(camera) / "statistics.json"
    return new if new.is_file() else tmp_path / "statistics" / f"{camera}.json"


@pytest.mark.issue(525)
def test_46_61_settings_file_with_the_removed_settling_key_loads_and_saves_without_it(
    api, tmp_path
):
    assert "learning_settling_minutes" in json.loads(saved_file(tmp_path).read_text())

    loaded = api.get("/cameras/1/statistics")

    assert loaded.status_code == 200, loaded.text
    assert "learning_settling_minutes" not in loaded.json()["statistics"]
    assert "learning_settling_minutes" not in loaded.json()["parameters"]

    body = request(file_version=loaded.json()["file_version"])
    del body["statistics"]["learning_settling_minutes"]
    response = put(api, body)

    assert response.status_code == 200, response.text
    assert "learning_settling_minutes" not in response.json()["statistics"]
    on_disk = json.loads(saved_file(tmp_path).read_text())
    assert "learning_settling_minutes" not in on_disk
    assert on_disk == body["statistics"]


# #532 CT3-FR119-01 (test issue #641): Cleanup Tasks Test 8 and US-014 Brief
# Test 17. Every setting of the statistics defaults file has a label and a
# help text, GET returns them in parameters, and the three learning settings
# are editable; learning_window_days allows 1 to 7.

LEARNING = ("learning_enabled", "learning_window_days", "learning_update_minutes")


@pytest.mark.issue(532)
def test_46_420_every_parameter_has_a_label_and_a_help_text(api):
    response = api.get("/cameras/1/statistics")

    assert response.status_code == 200, response.text
    parameters = response.json()["parameters"]
    assert {"k", "timezone", *LEARNING} <= set(parameters)
    for name, parameter in parameters.items():
        for field in ("label", "help"):
            value = parameter.get(field)
            assert isinstance(value, str) and value.strip(), f"{name}: {field}"
            assert value != name, f"{name}: the {field} is the raw key"
    assert parameters["k"]["editable"] is False
    assert parameters["timezone"]["editable"] is False
    for name in LEARNING:
        assert parameters[name]["editable"] is True, name
    assert parameters["learning_window_days"]["min"] == 1
    assert parameters["learning_window_days"]["max"] == 7


@pytest.mark.issue(532)
def test_46_421_learning_window_of_8_days_is_rejected_and_7_is_saved(api, tmp_path):
    path = tmp_path / "rules/default/1/statistics.json"
    before = path.read_bytes()

    def body(days):
        return {
            "file_version": loaded_version(api),
            "direction_sensitivity_level": "custom",
            "dwell_sensitivity_level": "custom",
            "statistics": stored(learning_enabled=True, learning_window_days=days),
        }

    rejected = put(api, body(8))

    assert rejected.status_code == 422, rejected.text
    fields = [error["field"] for error in rejected.json()["errors"]]
    assert fields == ["learning_window_days"], rejected.text
    assert path.read_bytes() == before

    accepted = put(api, body(7))

    assert accepted.status_code == 200, accepted.text
    saved_now = json.loads(path.read_text())
    assert saved_now["learning_window_days"] == 7
    assert saved_now["learning_enabled"] is True


SWITCH_LABELS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/statistics-switch-labels-1111.json"
    ).read_text()
)


@pytest.mark.issue(1111)
def test_48_ct1_20_switches_have_the_enable_labels_and_learning_help(api):
    response = api.get("/cameras/1/statistics")

    assert response.status_code == 200, response.text
    parameters = response.json()["parameters"]
    for name in ("direction_enabled", "dwell_enabled", "learning_enabled"):
        shown = {field: parameters[name][field] for field in ("label", "help")}
        assert shown == SWITCH_LABELS[name], name
