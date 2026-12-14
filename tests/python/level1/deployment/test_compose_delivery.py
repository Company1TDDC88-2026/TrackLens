"""docker-compose.yml runs the whole system for the delivery to Axis: the
staging pod's processes plus capture and the video buffer, behind profile
app, with staging's folders (docs/deployment/README.md, "Run everything with
Docker Compose").

The files are read as text, since the project has no YAML parser, like the
other tests in this folder. Starting the services is checked by hand, see
the issue.
"""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.issue(1338)
ROOT = Path(__file__).resolve().parents[4]
COMPOSE = (ROOT / "docker-compose.yml").read_text()
BASE = ROOT / "deployment/k8s/base"
STAGING_ONLY = {"company1.ingestion.receiver"}
CAMERA_ONLY = {"company1.ingestion.capture", "company1.video.buffer"}
# Kept so the staging pod's command still works (derivation/statistical.py).
ALIASES = {"company1.derivation.statistical": "company1.statistics.run"}


def compose_services():
    """Each service's text under services:, by name."""
    body = COMPOSE.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    parts = re.split(r"^  ([a-z-]+):\n", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def anchor():
    """The x-app block that every app service merges."""
    return re.search(r"^x-app: &app\n(.*?)(?=^\S)", COMPOSE, re.M | re.S).group(1)


def command(text):
    match = re.search(r"command: \[(.*?)\]", text)
    return [word.strip() for word in match.group(1).split(",")] if match else None


def process(words):
    """What a command runs: the module and its subcommand, or alembic."""
    if words[0] == "alembic":
        return " ".join(words)
    module = ALIASES.get(words[2], words[2])
    rest = words[3:4] if len(words) > 3 and not words[3].startswith("-") else []
    return " ".join([module, *rest])


def staging_commands():
    text = (BASE / "app-statefulset.yaml").read_text()
    return [
        [word.strip() for word in found.split(",")]
        for found in re.findall(r"image: company1.*\n\s+command: \[(.*?)\]", text)
    ]


def staging_env():
    text = (BASE / "kustomization.yaml").read_text()
    block = re.search(r"- name: app-env\n\s+literals:\n((?:\s+(?:- |#).*\n)+)", text)
    return dict(re.findall(r"^\s+- ([A-Z_]+)=(.*)$", block.group(1), re.M))


def compose_env():
    block = re.search(r"  environment: &app-env\n((?:    .*\n)+)", anchor()).group(1)
    return dict(re.findall(r"^    ([A-Z_]+): (.*)$", block, re.M))


def test_every_compose_command_names_a_real_module():
    for name, text in compose_services().items():
        words = command(text)
        if not words or words[0] != "python":
            continue
        path = ROOT / "src/main/python" / words[2].replace(".", "/")
        assert path.with_suffix(".py").is_file() or path.is_dir(), (name, words[2])


def test_compose_runs_the_staging_processes_and_the_camera_processes():
    staging = {process(words) for words in staging_commands()}
    compose = {
        process(words)
        for words in map(command, compose_services().values())
        if words is not None
    }

    assert compose == (staging - STAGING_ONLY) | CAMERA_ONLY


def test_compose_folders_are_those_of_staging_and_on_volumes():
    staging = {k: v for k, v in staging_env().items() if k.endswith("_DIR")}
    compose = {k: v for k, v in compose_env().items() if k.endswith("_DIR")}
    assert compose == staging

    mounts = set(re.findall(r"^    - [a-z]+:(/[a-z]+)$", anchor(), re.M))
    assert mounts == {"/data", "/video", "/frames"}
    for folder in compose.values():
        assert "/" + folder.split("/")[1] in mounts, folder

    statistical = command(compose_services()["statistical"])
    assert statistical[-4:] == [
        "--records",
        compose["RECORDS_DIR"],
        "--out",
        compose["DERIVED_DIR"],
    ]


def test_the_image_lets_the_app_user_write_to_the_volumes():
    dockerfile = (ROOT / "Dockerfile").read_text()
    setup, user = dockerfile.index("mkdir /data"), dockerfile.index("USER app:app")
    line = dockerfile[setup : dockerfile.index("\n", setup)]

    assert setup < user
    assert line == "mkdir /data /video /frames && chown app:app /data /video /frames"


def test_only_postgres_starts_without_the_app_profile():
    assert re.search(r"^  profiles: \[app\]$", anchor(), re.M)
    for name, text in compose_services().items():
        if name == "postgres":
            assert "profiles" not in text and "<<: *app" not in text
        else:
            assert text.startswith("    <<: *app\n"), name


def test_ports_are_published_on_this_computer_only():
    ports = re.findall(r'^      - "(.*)"$', COMPOSE, re.M)

    assert ports == ["127.0.0.1:${POSTGRES_PORT:-5432}:5432", "127.0.0.1:8000:8000"]
