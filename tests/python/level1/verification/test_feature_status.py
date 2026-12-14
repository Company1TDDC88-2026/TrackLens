"""Capability declarations never promote selected tests into staging acceptance."""

import ast
import json

import pytest
from scripts.deploy_status import ROOT, summarize
from scripts.deployment_details import feature_snapshot, system_snapshot

DATA = ROOT / "tests/data/mocks_data/deploy-status"


def test_system_model_has_separate_versioned_metadata_video_and_ownership():
    fixture = json.loads((DATA / "publication.json").read_text())
    commit = fixture["commits"]["100"]
    result = system_snapshot(
        ROOT / "config/deploy-status-features.json",
        ROOT,
        {"CI_PROJECT_URL": fixture["projectUrl"], "CI_COMMIT_SHA": commit},
    )
    assert result["state"] == "available" and result["definitionOnly"]
    architecture = result["architecture"]
    assert architecture["commit"] == "76e2593"
    assert f"/-/blob/{architecture['commit']}/" in architecture["url"]
    assert architecture["ownership"]["people"] == ["@prias732", "@johlo529"]
    assert architecture["ownership"]["provenance"]["commit"] == commit
    assert f"/-/blob/{commit}/.gitlab/CODEOWNERS" in architecture["ownership"]["url"]
    steps = {row["id"]: row for row in result["metadataFlow"]}
    assert (
        list(steps).index("records")
        < list(steps).index("derivation")
        < list(steps).index("loader")
        < list(steps).index("store")
    )
    assert "rejections" in steps["records"]["detail"]
    assert "object_track.v1" in steps["camera"]["detail"]
    assert "manually started" in steps["derivation"]["detail"]
    assert result["videoFlow"][0]["title"] == "Camera RTSP"
    assert "not run camera capture" in result["stagingNote"]
    assert result["provenance"]["observedAt"] is None
    assert result["provenance"]["commit"] == commit
    assert (
        result["provenance"]["source"] == "config/deploy-status-features.json#/system"
    )


@pytest.mark.parametrize(
    "problem", ["schema", "source", "duplicate", "flow", "missing"]
)
def test_invalid_system_model_does_not_crash_report(tmp_path, problem):
    path = tmp_path / "system.json"
    config = json.loads((ROOT / "config/deploy-status-features.json").read_text())
    if problem == "schema":
        config["schemaVersion"] = 99
    elif problem == "source":
        config["requirementsSource"]["commit"] = "main"
    elif problem == "duplicate":
        config["system"]["videoFlow"][0]["id"] = config["system"]["metadataFlow"][0][
            "id"
        ]
    elif problem == "flow":
        config["system"]["metadataFlow"] = []
    else:
        config.pop("system")
    path.write_text(json.dumps(config))
    assert system_snapshot(path, ROOT, {})["state"] == (
        "unknown" if problem == "missing" else "invalid"
    )


@pytest.fixture
def scenario(tmp_path):
    config = json.loads((DATA / "features.json").read_text())
    summary = summarize(DATA / "overview", {})
    summary["generatedAt"] = config["fixture"]["generatedAt"]
    summary["pipeline"]["commit"] = config["fixture"]["pipelineCommit"]
    summary["deployment"] = {
        "commit": config["fixture"]["deploymentCommit"],
        "environment": "staging",
    }
    return config, summary, tmp_path / "features.json"


def snapshot(scenario):
    config, summary, path = scenario
    path.write_text(json.dumps(config))
    return feature_snapshot(summary, path)


@pytest.mark.parametrize(
    "status,expected",
    [
        ("passed", "passed"),
        ("xfailed", "pending"),
        ("failed", "failed"),
        ("error", "failed"),
        ("xpassed", "failed"),
        ("skipped", "partial"),
        ("not_run", "partial"),
    ],
)
def test_selected_outcomes_remain_separate_from_development_and_staging(
    scenario, status, expected
):
    config, summary, _ = scenario
    config["verifications"] = []
    summary["tests"][0]["status"] = status
    result = snapshot(scenario)["items"][0]
    assert result["development"]["state"] == "built"
    assert result["development"]["declared"]
    assert result["development"]["provenance"]["commit"] == "1111111"
    assert result["testEvidence"]["state"] == expected
    assert result["testEvidence"]["scope"] == "selected_checks"
    assert (
        result["testEvidence"]["pipelineCommit"] == config["fixture"]["pipelineCommit"]
    )
    assert result["stagingVerification"]["state"] == "unknown"


def test_missing_selected_test_and_partial_source_cannot_pass(scenario):
    _, summary, _ = scenario
    summary["sources"][0]["collectionErrors"] = 1
    assert snapshot(scenario)["items"][0]["testEvidence"]["state"] == "partial"
    summary["tests"].pop(0)
    result = snapshot(scenario)["items"][0]["testEvidence"]
    assert result["state"] == "unknown"
    assert len(result["missing"]) == 1


def test_ui_shard_movement_keeps_selected_identity_but_both_reports_are_required(
    scenario,
):
    config, summary, _ = scenario
    config["features"][0]["tests"][0]["job"] = "ui-level2-test"
    summary["tests"][0]["job"] = "ui-level2-test 2/2"
    for source in summary["sources"][3:5]:
        source["state"] = "available"
    assert snapshot(scenario)["items"][0]["testEvidence"]["state"] == "passed"
    summary["sources"][3]["state"] = "missing"
    assert snapshot(scenario)["items"][0]["testEvidence"]["state"] == "partial"


def test_only_explicit_deployed_version_verification_is_historical_evidence(scenario):
    config, summary, _ = scenario
    result = snapshot(scenario)["items"][0]
    assert result["stagingVerification"]["state"] == "passed"
    assert result["stagingVerification"]["scope"] == "historical"
    assert (
        result["stagingVerification"]["provenance"]["commit"]
        == config["fixture"]["deploymentCommit"]
    )
    assert (
        result["stagingVerification"]["provenance"]["commit"]
        != summary["pipeline"]["commit"]
    )
    summary["deployment"]["commit"] = summary["pipeline"]["commit"]
    assert snapshot(scenario)["items"][0]["stagingVerification"]["state"] == "unknown"


@pytest.mark.parametrize(
    "field,value",
    [
        ("environment", "other"),
        ("source", None),
        ("observedAt", "bad-time"),
        ("observedAt", "2026-10-16T09:00:00"),
    ],
)
def test_incomplete_or_wrong_environment_verification_is_unknown(
    scenario, field, value
):
    config, _, _ = scenario
    config["verifications"][0][field] = value
    assert snapshot(scenario)["items"][0]["stagingVerification"]["state"] == "unknown"


def test_future_verification_is_not_accepted(scenario):
    config, _, _ = scenario
    config["verifications"][0]["observedAt"] = config["fixture"]["futureTime"]
    assert snapshot(scenario)["items"][0]["stagingVerification"]["state"] == "unknown"


@pytest.mark.parametrize(
    "change", ["schema", "duplicate", "missing-field", "wrong-tests"]
)
def test_invalid_register_is_visible_without_crashing(scenario, change):
    config, _, _ = scenario
    if change == "schema":
        config["schemaVersion"] = 2
    if change == "duplicate":
        config["features"].append(config["features"][0])
    if change == "missing-field":
        del config["features"][0]["team"]
    if change == "wrong-tests":
        config["features"][0]["tests"] = [None]
    assert snapshot(scenario)["state"] == "invalid"


def test_real_register_python_references_exist_and_have_exact_unparameterized_ids():
    config = json.loads((ROOT / "config/deploy-status-features.json").read_text())
    for feature in config["features"]:
        for reference in feature["tests"]:
            filename, name, *project = reference["id"].split("::")
            if filename.endswith(".py"):
                tree = ast.parse((ROOT / filename).read_text())
                node = next(
                    n
                    for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == name
                )
                assert not any(
                    isinstance(d, ast.Call)
                    and isinstance(d.func, ast.Attribute)
                    and d.func.attr == "parametrize"
                    for d in node.decorator_list
                )
                expected_job = (
                    "python-unit-test"
                    if "/level1/" in filename
                    else "python-level2-test"
                )
                assert reference["job"] == expected_job
            else:
                assert project == ["mock"]
                assert (
                    f'test("{name}"' in (ROOT / "tests/frontend" / filename).read_text()
                )
