"""Evaluate the repository's CI rule subset against MR/push change scenarios.

This is a dependency-free contract check, not a replacement for GitLab CI Lint.
Unsupported rule syntax fails the test instead of silently assuming inclusion.
"""

import ast
import fnmatch
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SCENARIOS = json.loads(
    (ROOT / "tests/data/simulations_data/ci/pipeline-scenarios.json").read_text()
)
CONFIG = "\n".join(
    (ROOT / path).read_text()
    for path in (
        ".gitlab-ci.yml",
        "scripts/test.yml",
        "scripts/docs.yml",
        "scripts/deploy-status.yml",
        "scripts/nightly.yml",
    )
)
SECTIONS = dict(re.findall(r"^([\w.-]+):[^\n]*\n(.*?)(?=^\S|\Z)", CONFIG, re.M | re.S))
PATH_ANCHORS = {
    name: [line.strip()[2:] for line in items.splitlines()]
    for name, items in re.findall(r"changes: &([\w-]+)\n((?: {8}- [^\n]+\n)+)", CONFIG)
}
assert "application-paths" in PATH_ANCHORS, (
    "The shared application-input list must be explicit"
)
assert "ui-paths" in PATH_ANCHORS, "The mocked UI tests' input list must be explicit"
APPLICATION_PATHS = PATH_ANCHORS["application-paths"]
UI_PATHS = PATH_ANCHORS["ui-paths"]
UI_FAST_PATHS = PATH_ANCHORS["ui-fast-paths"]
APPLICATION_JOBS = {
    "python-unit-test",
    "python-issue-test",
    "python-lint",
    "python-syntax",
    "python-level2-test",
    "ui-fast-test",
    "ui-level2-test",
    "ui-status-test",
    "integration-test",
    "manifests-render",
    "build",
    "image-smoke",
}
NIGHTLY_JOBS = {
    "nightly",
    "nightly-checks",
    "nightly-performance",
    "nightly-detectors",
    "nightly-stress",
    "nightly-report",
    "nightly-statistical",
    "nightly-statistical-pool",
}


def block(section, key):
    match = re.search(rf"^  {key}:([^\n]*)\n(.*?)(?=^  \S|\Z)", section, re.M | re.S)
    return (match[1].strip(), match[2]) if match else None


def unquote(value):
    return value[1:-1] if value[:1] in ("'", '"') else value


def inline_list(section, key):
    value = block(section, key)
    if value is None:
        return []
    match = re.fullmatch(r"\[([\w., -]*)\](?: #.*)?", value[0])
    assert match and not value[1].strip(), f"Unsupported {key}: {value}"
    return [item.strip() for item in match[1].split(",") if item.strip()]


def job_rules(job):
    section = SECTIONS[job]
    rules = block(section, "rules")
    if rules is None:
        inherited = []
        for parent in inline_list(section, "extends"):
            inherited = job_rules(parent) or inherited
        return inherited
    assert not rules[0], f"Unsupported rules declaration: {job}"
    parsed = []
    for entry in re.split(r"^    - ", rules[1], flags=re.M)[1:]:
        lines = entry.rstrip().splitlines()
        if lines[0].startswith("!reference"):
            match = re.fullmatch(r"!reference \[([\w.-]+), rules\]", lines[0])
            assert match and len(lines) == 1, entry
            parsed.extend(job_rules(match[1]))
            continue
        rule = {}
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("if:"):
                rule["if"] = unquote(stripped[3:].strip())
            elif stripped.startswith("when:"):
                rule["when"] = stripped[5:].strip().split(" #")[0]
            elif stripped.startswith("changes:"):
                value = stripped[8:].strip()
                anchor = value[1:] if value[:1] in ("&", "*") else None
                assert not value or anchor in PATH_ANCHORS, line
                rule["changes"] = PATH_ANCHORS[anchor] if value else []
            elif stripped.startswith("- "):
                assert "changes" in rule, line
                if not any(rule["changes"] is paths for paths in PATH_ANCHORS.values()):
                    rule["changes"].append(unquote(stripped[2:]))
            elif stripped == "variables:":
                rule["variables"] = {}
            elif line.startswith(
                (
                    "        APPLICATION_CHECKS:",
                    "        UI_CHECKS:",
                    "        UI_BROWSER_CHECKS:",
                )
            ):
                assert "variables" in rule, line
                name, value = stripped.split(": ", 1)
                rule["variables"][name] = value
            elif line.startswith("        SECRET_DETECTION_DISABLED:"):
                assert "variables" in rule, line
                rule["variables"]["SECRET_DETECTION_DISABLED"] = unquote(
                    stripped.split(": ", 1)[1]
                )
            else:
                raise AssertionError(f"Unsupported rule syntax: {line}")
        parsed.append(rule)
    return parsed


def condition(expression, env):
    expression = re.sub(
        r"(\$\w+) =~ /((?:\\.|[^/])*)/",
        lambda m: str(bool(re.search(m[2], env.get(m[1][1:], "")))),
        expression,
    )
    expression = (
        re.sub(r"\$(\w+)", lambda m: repr(env.get(m[1], "")), expression)
        .replace("&&", " and ")
        .replace("||", " or ")
    )

    def evaluate(node):
        if isinstance(node, ast.Constant):
            assert isinstance(node.value, (str, bool)), expression
            return node.value
        if isinstance(node, ast.BoolOp):
            values = [bool(evaluate(value)) for value in node.values]
            assert isinstance(node.op, (ast.And, ast.Or)), expression
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.Compare):
            assert len(node.ops) == 1 and isinstance(
                node.ops[0], (ast.Eq, ast.NotEq)
            ), f"Unsupported condition syntax: {expression}"
            equal = evaluate(node.left) == evaluate(node.comparators[0])
            return equal if isinstance(node.ops[0], ast.Eq) else not equal
        raise AssertionError(f"Unsupported condition syntax: {expression}")

    return bool(evaluate(ast.parse(expression, mode="eval").body))


def path_matches(path, pattern):
    """The used GitLab glob subset: *, **, ?, with dotfiles included."""
    assert not any(char in pattern for char in "{}[]!"), pattern

    def match(parts, patterns):
        if not patterns:
            return not parts
        if patterns[0] == "**":
            return any(
                match(parts[index:], patterns[1:]) for index in range(len(parts) + 1)
            )
        return (
            bool(parts)
            and fnmatch.fnmatchcase(parts[0], patterns[0])
            and match(parts[1:], patterns[1:])
        )

    return match(path.split("/"), pattern.split("/"))


def decision(job, env, paths):
    for rule in job_rules(job):
        if "if" in rule and not condition(rule["if"], env):
            continue
        if "changes" in rule:
            # GitLab has no diff for first-branch and non-push/MR sources.
            no_diff = env.get("CI_PIPELINE_SOURCE") not in (
                "push",
                "merge_request_event",
            )
            no_diff |= (
                env.get("CI_PIPELINE_SOURCE") == "push"
                and env.get("CI_COMMIT_BEFORE_SHA") == "0" * 40
            )
            if not no_diff and not any(
                path_matches(path, pattern)
                for path in paths
                for pattern in rule["changes"]
            ):
                continue
        return rule
    return {"when": "never"}


def pipeline_env(context):
    env = {
        "CI_DEFAULT_BRANCH": "main",
        "CI_PIPELINE_SOURCE": "push",
        "CI_COMMIT_BEFORE_SHA": "a" * 40,
    }
    if context == "mr":
        env.update(
            CI_PIPELINE_SOURCE="merge_request_event",
            CI_COMMIT_BEFORE_SHA="0" * 40,
            CI_MERGE_REQUEST_SOURCE_BRANCH_NAME="123-example",
            CI_MERGE_REQUEST_TARGET_BRANCH_NAME="main",
        )
    else:
        env["CI_COMMIT_BRANCH"] = "main" if context == "main" else "123-example"
    return env


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["name"])
@pytest.mark.parametrize("context", ["mr", "main", "branch"])
def test_change_scenarios_preserve_mandatory_gates(scenario, context):
    env = pipeline_env(context)
    paths = scenario["paths"]
    assert scenario["application"] or not scenario["ui"]
    expected = APPLICATION_JOBS if scenario["application"] else set()
    fast_only = scenario.get("ui_fast_only", False)
    if not scenario["ui"]:
        expected = expected - {"ui-fast-test", "ui-level2-test"}
    if fast_only:
        expected = expected - {"ui-level2-test"}
    if context == "branch":
        expected = expected - {"integration-test"}
    if context == "main":
        expected = expected - {"python-issue-test"}
    included = {
        job
        for job in APPLICATION_JOBS
        if decision(job, env, paths).get("when") != "never"
    }
    assert included == expected
    assert (decision("docs", env, paths).get("when") != "never") == scenario["docs"]
    assert (decision("deploy-staging", env, paths).get("when") != "never") == (
        scenario["application"] and context == "main"
    )
    status = decision("deploy-status", env, paths)
    assert status.get("when") != "never"
    assert status["variables"]["APPLICATION_CHECKS"] == (
        "required" if scenario["application"] else "not_required"
    )
    # A deliberately skipped UI suite is reported as not required, never missing.
    assert status["variables"].get("UI_CHECKS") == (
        "not_required" if scenario["application"] and not scenario["ui"] else None
    )
    assert status["variables"].get("UI_BROWSER_CHECKS") == (
        "not_required" if fast_only else None
    )
    if "ui-level2-test" in included:
        assert "ui-fast-test" in included
    # The nightly report only runs with NIGHTLY=true, never as a merge gate.
    assert all(decision(job, env, paths).get("when") == "never" for job in NIGHTLY_JOBS)
    # The included GitLab template owns detection rules; preserve MR opt-in.
    assert 'AST_ENABLE_MR_PIPELINES: "true"' in CONFIG
    assert "- template: Jobs/Secret-Detection.gitlab-ci.yml" in CONFIG
    assert "rules:" not in SECTIONS["secret_detection"]


@pytest.mark.parametrize("context", ["mr", "main", "branch"])
@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["name"])
def test_no_selected_job_needs_an_omitted_producer(context, scenario):
    env = pipeline_env(context)
    for job in ("build", "image-smoke", "deploy-staging", "deploy-status-pages"):
        if decision(job, env, scenario["paths"]).get("when") == "never":
            continue
        needs = block(SECTIONS[job], "needs")
        dependencies = (
            inline_list(SECTIONS[job], "needs") if needs is None or needs[0] else []
        )
        if needs and not needs[0]:
            # The publisher deliberately accepts either the report or health producer.
            entries = re.findall(
                r"    - job: ([\w-]+)\n      optional: (true|false)\n", needs[1]
            )
            assert entries and len(entries) == needs[1].count("- job:")
            dependencies = [name for name, optional in entries if optional == "false"]
        for dependency in dependencies:
            assert (
                decision(dependency.strip(), env, scenario["paths"]).get("when")
                != "never"
            )
    # Build waits for every preceding stage; no needs can bypass mandatory tests.
    assert block(SECTIONS["build"], "needs") is None


def test_every_tracked_path_has_an_explicit_classification():
    paths = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    unknown = [
        path
        for path in paths
        if path
        and not path.startswith("docs/")
        and not ("/" not in path and path.endswith(".md"))
        and not any(path_matches(path, pattern) for pattern in APPLICATION_PATHS)
    ]
    assert unknown == [], (
        f"Classify new repository inputs before skipping checks: {unknown}"
    )


@pytest.mark.parametrize("suite", ["browser", "fast"])
def test_ui_suites_read_only_their_listed_inputs(suite):
    sources = [
        *ROOT.glob("src/frontend/*.js"),
        *ROOT.glob("src/frontend/src/**/*.js*"),
    ]
    paths = UI_PATHS
    if suite == "browser":
        sources += [
            *ROOT.glob("tests/frontend/*.js"),
            *ROOT.glob("tests/frontend/level2/*.js"),
        ]
    else:
        sources += [
            *ROOT.glob("tests/frontend/fast/*.js"),
            *ROOT.glob("tests/frontend/fast/components/*.jsx"),
            *ROOT.glob("tests/frontend/fast/unit/*.js"),
        ]
        paths = UI_PATHS + UI_FAST_PATHS
    inputs = set()
    for source in sources:
        text = source.read_text()
        # Repository paths spelled out, e.g. path.join(root, "tests/data/...").
        inputs.update(
            re.findall(
                r"[\"'`]((?:src|tests|config|docs|scripts|deployment)/[^\"'`\s]*)",
                text,
            )
        )
        # Relative imports, resolved from the importing file.
        for target in re.findall(
            r"(?:\bfrom|\bimport)\s*\(?\s*[\"'](\.\.?/[^\"']+)[\"']", text
        ):
            path = (source.parent / target).resolve()
            inputs.add(path.relative_to(ROOT).as_posix())
    unlisted = sorted(
        path
        for path in inputs
        if not any(
            path_matches(candidate, pattern)
            for candidate in (path, f"{path}/file")  # a directory's contents
            for pattern in paths
        )
    )
    assert inputs and unlisted == [], (
        f"Add these {suite} inputs to the UI job rules: {unlisted}"
    )


@pytest.mark.parametrize("source", ["web", "schedule", "api"])
def test_non_diff_sources_keep_full_application_verification(source):
    env = pipeline_env("main") | {"CI_PIPELINE_SOURCE": source}
    for job in (APPLICATION_JOBS | {"deploy-staging"}) - {"python-issue-test"}:
        assert decision(job, env, ["README.md"]).get("when") != "never"
    for job in NIGHTLY_JOBS:
        assert decision(job, env, ["README.md"]).get("when") == "never"


def selected_jobs(env):
    """Concrete jobs a flag-selected pipeline runs (detection is template-owned)."""
    jobs = {
        name
        for name, section in SECTIONS.items()
        if not name.startswith(".")
        and name not in ("workflow", "default")
        and (
            block(section, "script")
            or block(section, "stage")
            or block(section, "extends")
        )
    }
    return {
        name
        for name in jobs
        if name != "secret_detection"
        and decision(name, env, ["src/frontend/src/main.js"]).get("when") != "never"
    }


def test_explicit_health_schedule_selects_only_probe_chain_and_publisher():
    env = pipeline_env("main") | {
        "CI_PIPELINE_SOURCE": "schedule",
        "DEPLOY_STATUS_HEALTH_ONLY": "true",
        "DEPLOY_STATUS_PAGES": "true",
    }
    workflow = decision("workflow", env, [])
    assert workflow["variables"]["SECRET_DETECTION_DISABLED"] == "true"
    selected = selected_jobs(env)
    assert selected == {
        "staging-runtime-before",
        "staging-health",
        "staging-runtime-after",
        "deploy-status-pages",
    }
    assert inline_list(SECTIONS["staging-health"], "needs") == [
        "staging-runtime-before"
    ]
    assert inline_list(SECTIONS["staging-runtime-after"], "needs") == ["staging-health"]
    assert "expire_in: never" in SECTIONS["deploy-status-pages"]
    assert "resource_group: deploy-status-pages" in SECTIONS["deploy-status-pages"]


@pytest.mark.parametrize(
    "source,branch", [("web", "main"), ("push", "main"), ("schedule", "feature")]
)
def test_health_only_flag_cannot_bypass_workflow_scope(source, branch):
    env = pipeline_env("main") | {
        "CI_PIPELINE_SOURCE": source,
        "CI_COMMIT_BRANCH": branch,
        "DEPLOY_STATUS_HEALTH_ONLY": "true",
    }
    assert decision("workflow", env, []).get("when") == "never"


@pytest.mark.parametrize("source", ["schedule", "web"])
@pytest.mark.parametrize("branch", ["main", "123-example"])
def test_nightly_flag_selects_only_the_nightly_report(source, branch):
    env = pipeline_env("main") | {
        "CI_PIPELINE_SOURCE": source,
        "CI_COMMIT_BRANCH": branch,
        "NIGHTLY": "true",
        "DEPLOY_STATUS_PAGES": "true",
    }
    workflow = decision("workflow", env, [])
    assert workflow["variables"]["SECRET_DETECTION_DISABLED"] == "true"
    # Only the default-branch schedule publishes; a run by hand is a trial.
    publishes = source == "schedule" and branch == "main"
    assert selected_jobs(env) == NIGHTLY_JOBS | (
        {"deploy-status-pages"} if publishes else set()
    )
    assert "allow_failure: true" in SECTIONS[".nightly"]
    assert inline_list(SECTIONS["nightly"], "extends")[-1] == ".nightly"
    # Level 1 tests marked nightly run only here (#1193).
    assert inline_list(SECTIONS["nightly-checks"], "extends")[-1] == ".nightly"
    assert inline_list(SECTIONS["nightly-report"], "extends") == [".nightly"]
    # The ten-minute replay has its own setup: nothing from scripts/test.yml (#661).
    assert inline_list(SECTIONS["nightly-performance"], "extends") == [".nightly"]
    # The all-detectors replay reuses that setup unchanged (#1194).
    assert inline_list(SECTIONS["nightly-detectors"], "extends") == [
        "nightly-performance"
    ]
    # So does the stress ramp, with room for its 22 steps (#1195).
    assert inline_list(SECTIONS["nightly-stress"], "extends") == ["nightly-performance"]
    assert "timeout: 60 minutes" in SECTIONS["nightly-stress"]
    # The statistical checks run a seed a job, then pool the seeds (#1198).
    for job in ("nightly-statistical", "nightly-statistical-pool"):
        assert inline_list(SECTIONS[job], "extends")[-1] == ".nightly"
    assert "timeout: 120 minutes" in SECTIONS["nightly-statistical"]
    assert inline_list(SECTIONS["nightly-statistical-pool"], "needs") == [
        "nightly-statistical"
    ]


@pytest.mark.parametrize("source", ["push", "merge_request_event", "api", "trigger"])
def test_nightly_flag_cannot_start_other_pipelines(source):
    env = pipeline_env("main") | {"CI_PIPELINE_SOURCE": source, "NIGHTLY": "true"}
    assert decision("workflow", env, []).get("when") == "never"


def test_new_branch_keeps_conservative_verification():
    env = pipeline_env("branch") | {"CI_COMMIT_BEFORE_SHA": "0" * 40}
    for job in APPLICATION_JOBS - {"integration-test"}:
        assert decision(job, env, ["README.md"]).get("when") != "never"


def test_target_branch_still_controls_integration():
    env = pipeline_env("mr") | {"CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "release"}
    assert decision("integration-test", env, ["Dockerfile"])["when"] == "never"
    assert decision("build", env, ["Dockerfile"]).get("when") != "never"


def test_every_concrete_ci_job_has_a_scope_contract():
    non_jobs = {"include", "workflow", "variables", "default", "stages"}
    jobs = {name for name in SECTIONS if not name.startswith(".")} - non_jobs
    assert jobs == APPLICATION_JOBS | NIGHTLY_JOBS | {
        "secret_detection",
        "docs",
        "deploy-staging",
        "deploy-status",
        "deploy-status-pages",
        "status",
        "ai-schema-review",
        "human-test",
        "staging-runtime-before",
        "staging-health",
        "staging-runtime-after",
    }


@pytest.mark.parametrize("expression", ["$CI_COMMIT_BRANCH.lower()", "$A in $B"])
def test_rule_evaluator_rejects_unsupported_condition_syntax(expression):
    with pytest.raises(AssertionError, match="Unsupported condition syntax"):
        condition(expression, {"CI_COMMIT_BRANCH": "main", "A": "a", "B": "b"})


def test_rule_evaluator_rejects_unsupported_inheritance_and_needs_syntax():
    with pytest.raises(AssertionError, match="Unsupported extends"):
        inline_list("  extends: .every-push\n", "extends")
    with pytest.raises(AssertionError, match="Unsupported needs"):
        inline_list("  needs:\n    - job: build\n", "needs")


def test_workflow_verifies_branch_pushes_only_by_mr_and_excludes_tags():
    paths = ["README.md"]
    assert decision("workflow", pipeline_env("mr"), paths).get("when") != "never"
    assert decision("workflow", pipeline_env("main"), paths).get("when") != "never"
    branch = pipeline_env("branch")
    # Also the first push, before the MR exists, waits for the MR pipeline (#583).
    for open_mrs in ("", "1"):
        env = branch | {"CI_OPEN_MERGE_REQUESTS": open_mrs}
        assert decision("workflow", env, paths)["when"] == "never"
    for source in ("web", "api", "schedule"):
        env = branch | {"CI_PIPELINE_SOURCE": source}
        assert decision("workflow", env, paths).get("when") != "never"
    assert (
        decision(
            "workflow",
            {"CI_PIPELINE_SOURCE": "push", "CI_COMMIT_TAG": "example"},
            paths,
        )["when"]
        == "never"
    )
