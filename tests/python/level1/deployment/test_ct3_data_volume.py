"""Test for #526 CT3-FR095-01: the statistics settings and baseline folders
are on the data volume (FR-095), Cleanup Tasks Test 18 from "CT3 Sprint 3 -
Cleanup tasks" (8 Nov).

The app-env ConfigMap in deployment/k8s/base/kustomization.yaml sets
DETECTOR_CONFIG_DIR and BASELINE_DIR under /data, and the api and statistical
containers, which read app-env, both mount the data volume at /data, so the
API's saves and the run read the same files and keep them over a restart.
Whether a setting survives a real pod restart is Cleanup Tasks Test 10, a step
in Thursday's integration checklist on staging.

The manifests are read as text, since the project has no YAML parser; the
manifests-render job checks them with the real Kustomize. The ConfigMap was
changed before this test was written, so it runs without xfail.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / "deployment/k8s/base"


def app_env():
    """The literals of the app-env ConfigMap, as a dict."""
    text = (BASE / "kustomization.yaml").read_text()
    block = re.search(r"- name: app-env\n\s+literals:\n((?:\s+(?:- |#).*\n)+)", text)
    assert block, "no app-env ConfigMap with literals"
    return dict(
        re.match(r"\s+- ([A-Z_]+)=(.*)", line).groups()
        for line in block.group(1).splitlines()
        if re.match(r"\s+- [A-Z_]+=", line)
    )


def container(name):
    """The text of one container in app-statefulset.yaml."""
    text = (BASE / "app-statefulset.yaml").read_text()
    match = re.search(
        rf"\n( +)- name: {name}\n(.*?)(?=\n\1- name: |\n {{0,6}}\w|\Z)", text, re.S
    )
    assert match, f"no {name} container"
    return match.group(2)


@pytest.mark.issue(526)
def test_46_53_statistics_and_baseline_folders_are_on_the_data_volume():
    env = app_env()

    assert env.get("DETECTOR_CONFIG_DIR", "").startswith("/data/"), env
    assert env.get("BASELINE_DIR", "").startswith("/data/"), env
    assert env["DETECTOR_CONFIG_DIR"] != env["BASELINE_DIR"]
    for name in ("api", "statistical"):
        text = container(name)
        assert re.search(r"configMapRef:\s+name: app-env", text), name
        assert re.search(r"- name: data\s+mountPath: /data\s", text + "\n"), name
