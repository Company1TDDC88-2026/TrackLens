"""FR-240 / #882: the approved Gathering defaults and parameter metadata.

The settings/levels layout follows config/defaults/statistics.json. Labels and
help wording are free; custom sensitivity is an explicit percentile, not a
fourth fixed preset. This one test does not cover store or API validation.
"""

import json
import re
from pathlib import Path

import pytest

from company1.rules.config import load_defaults


def assert_installation_help(event):
    from tests.python.ct4_readiness_support import CASE, ROOT

    entries = json.loads((ROOT / f"config/defaults/{event}.json").read_text())[
        "settings"
    ]
    changes = CASE["gathering_changes" if event == "gathering" else "scatter_changes"]
    for name in changes:
        help_text = entries[name]["help"].lower()
        for pattern in ("installation_text", "view_text", "leave_text"):
            assert re.search(CASE[pattern], help_text), (
                event,
                name,
                pattern,
                help_text,
            )
    if event == "sudden_scatter":
        for name, entry in entries.items():
            assert not re.search(CASE["obsolete_text"], entry["help"], re.I), name


ROOT = Path(__file__).resolve().parents[4]
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/gathering_defaults.json").read_text()
)


@pytest.mark.issue(882)
def test_47_ct4_2_gathering_defaults_match_approved_parameters(monkeypatch):
    directory = ROOT / "config/defaults"
    assert (directory / "gathering.json").is_file(), (
        "#882 requires config/defaults/gathering.json"
    )
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    defaults = load_defaults("gathering")
    assert isinstance(defaults, dict)
    settings = defaults.get("settings")
    assert isinstance(settings, dict), "Gathering must use the settings convention"

    for name, expected in EXPECTED["settings"].items():
        setting = settings.get(name)
        assert isinstance(setting, dict), f"missing Gathering setting: {name}"
        assert setting.get("default") == expected["default"], name
        if name in EXPECTED["integer_settings"]:
            assert type(setting["default"]) is int, name
        if isinstance(expected["default"], bool):
            assert type(setting["default"]) is bool, name
        if "allowed" in expected:
            assert setting.get("allowed") == expected["allowed"], name
        if "recommended" in expected:
            recommended = setting.get("recommended")
            assert isinstance(recommended, dict), name
            # A recommended endpoint may inherit the same allowed endpoint,
            # as dwell_percentile already does in statistics.json.
            for bound, value in expected["recommended"].items():
                assert recommended.get(bound, setting["allowed"].get(bound)) == value, (
                    f"{name}: recommended {bound}"
                )
        for text in ("label", "help"):
            assert isinstance(setting.get(text), str) and setting[text].strip(), (
                f"{name}: {text} must be nonempty"
            )

    levels = defaults.get("levels")
    assert isinstance(levels, dict), "Gathering must use the levels convention"
    for name, expected in EXPECTED["levels"].items():
        assert isinstance(levels.get(name), dict), f"missing sensitivity: {name}"
        assert levels[name].get("gathering_percentile") == expected, name


@pytest.mark.issue(1223)
def test_48_ct4_172_gathering_sample_help_explains_installation():
    assert_installation_help("gathering")


@pytest.mark.issue(1223)
def test_48_ct4_174_deployment_help_explains_sample_settings_and_loss():
    from tests.python.ct4_readiness_support import CASE

    text = (ROOT / "docs/deployment/README.md").read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^(#{1,6}) .*$", text))
    sections = []
    for index, heading in enumerate(headings):
        end = next(
            (
                later.start()
                for later in headings[index + 1 :]
                if len(later[1]) <= len(heading[1])
            ),
            len(text),
        )
        sections.append(text[heading.start() : end])
    matching = [
        section
        for section in sections
        if "gathering" in section.lower() and "sudden scatter" in section.lower()
    ]
    assert matching, "#1223 needs a Gathering and Sudden scatter installation step"
    section = min(
        (s for s in matching if re.search(CASE["installation_text"], s, re.I)),
        key=len,
        default="",
    )
    assert section, "#1223 the deployment step must explain installation"
    for name in CASE["gathering_changes"] | CASE["scatter_changes"]:
        assert any(term in section.lower() for term in CASE["setting_terms"][name]), (
            name
        )
    for pattern in ("view_text", "deployment_restart_text", "delete_text"):
        assert re.search(CASE[pattern], section, re.I | re.S), pattern
    assert "learning_window_days" in section or re.search(
        r"shorter.*window", section, re.I | re.S
    )
    assert not re.search(
        r"camera\s+#?\d+[^\n]*(?:r_gather|r_origin|t_confirm|t_window|a_min)\s*[:=]",
        section,
        re.I,
    )
