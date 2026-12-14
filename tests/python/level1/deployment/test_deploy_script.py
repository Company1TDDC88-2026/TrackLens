"""W-T 41-317–331, 42-78–84, 44-4–11 and 47-CT1-140–145 (#186, #202, #316,
#332, #371, #711): scripts/deploy.sh
checks its inputs and the render before it changes the cluster, deploys in
order, checks the public address afterwards, and never shows a secret. Staging
is the only environment (#316). It keeps the names and label it got when it
shared the namespace with production, so every name, label and deployment
target belongs to staging (#202). Since #711 it also makes the /uplink/
location's password Secret and checks that /uplink/ asks for its own password.

Stubs in tests/data/mocks_data/kubectl stand in for Kustomize, the cluster,
curl and openssl; the manifests-render job checks the real manifests with the
real Kustomize. Every case also checks that no secret value reaches the
output, kubectl's or curl's arguments or the generated kustomization, and that
the temporary directory with the secret files is removed.
"""

import base64
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.issue(186)
ROOT = Path(__file__).resolve().parents[4]
STUB = ROOT / "tests/data/mocks_data/kubectl"
OVERLAYS = ROOT / "deployment/k8s/overlays"
NAMESPACE = "tddc88-2026-company1"  # the course's one namespace (#202)

IMAGE = "registry.example/company1"
IMAGE_REF = f"{IMAGE}@sha256:{'ab' * 32}"
RENDER_IMAGE_REF = f"{IMAGE}@sha256:{'0' * 64}"  # what render mode pins
POSTGRES_PASSWORD = "fictional-db-password-7Qx-0123456789"  # 36 characters
DEPLOY_TOKEN = "fictional-token-3Lm"
HTPASSWD = "operator:$apr1$fictional$Kd9Vw\n"
UPLINK_HTPASSWD = "lab-uplink:$2y$05$fictionaluplinkfictional\n"  # #711
UPLINK_SECRET = "{env}-uplink-basic-auth-9c4m7k2d5x"  # render-uplink-secret.yaml
CHECK_PASSWORD = "f1c7" * 16  # what the stub openssl rand prints
HOST = "staging.example.test"  # the stub render's Ingress host


def b64(text):
    return base64.b64encode(text.encode()).decode()


SECRETS = [
    POSTGRES_PASSWORD,
    b64(POSTGRES_PASSWORD),
    DEPLOY_TOKEN,
    b64(f"gitlab+deploy-token-1:{DEPLOY_TOKEN}"),
    HTPASSWD.strip(),
    b64(HTPASSWD),
    CHECK_PASSWORD,
    UPLINK_HTPASSWD.strip(),
    b64(UPLINK_HTPASSWD),
]


def namespace(env):
    text = (OVERLAYS / env / "kustomization.yaml").read_text()
    return re.search(r"^namespace: (\S+)", text, re.M).group(1)


def ci_variables():
    return {
        "KUBE_CONTEXT": "fictional/agent:context",
        "CI_REGISTRY": "registry.example",
        "CI_REGISTRY_IMAGE": IMAGE,
        "IMAGE_REF": IMAGE_REF,
        "CI_DEPLOY_USER": "gitlab+deploy-token-1",
        "CI_DEPLOY_PASSWORD": DEPLOY_TOKEN,
        "POSTGRES_PASSWORD": POSTGRES_PASSWORD,
        "UI_BASIC_AUTH_B64": b64(HTPASSWD),
        "UPLINK_BASIC_AUTH_B64": b64(UPLINK_HTPASSWD),
    }


def uplink_render():
    """render.yaml with the fourth Secret (#711) and the proxy's volume for it."""
    render = (STUB / "render.yaml").read_text()
    if "uplink-basic-auth" in render:
        return render
    secret = "".join(
        line
        for line in (STUB / "render-uplink-secret.yaml").read_text().splitlines(True)
        if not line.startswith("#")
    )
    service = "\n---\napiVersion: v1\nkind: Service\n"
    ui_volume = "          secretName: {env}-ui-basic-auth-7h2k9d4m6t\n"
    assert render.count(service) == render.count(ui_volume) == 1
    render = render.replace(service, f"\n---\n{secret}{service.removeprefix(chr(10))}")
    return render.replace(
        ui_volume,
        ui_volume + "      - name: uplink-basic-auth\n        secret:\n"
        f"          secretName: {UPLINK_SECRET}\n",
    )


def deploy(tmp_path, *args, render=None, inventory=None, **variables):
    """Run deploy.sh with the stubs; return the result and kubectl's calls.
    curl's calls are in tmp_path / "curl.log"."""
    image = RENDER_IMAGE_REF if args[0] == "render" else IMAGE_REF
    render = render or (STUB / "render.yaml").read_text()
    for placeholder, value in {
        "{env}": "staging",
        "{namespace}": namespace("staging"),
        "{image}": image,
        "{postgres_password}": b64(POSTGRES_PASSWORD),
    }.items():
        render = render.replace(placeholder, value)
    (tmp_path / "render.yaml").write_text(render)
    secrets = tmp_path / "secrets.tsv"
    if inventory:
        secrets.write_text((STUB / inventory).read_text())
    elif not secrets.exists():
        secrets.touch()
    for resource in ("statefulsets", "pods"):
        used = tmp_path / f"used-{resource}.txt"
        if not used.exists():
            used.write_text((STUB / f"used-{resource}.txt").read_text())
    log = tmp_path / "kubectl.log"
    log.unlink(missing_ok=True)
    result = subprocess.run(
        ["sh", str(ROOT / "scripts/deploy.sh"), *args],
        env={
            "PATH": f"{STUB}{os.pathsep}{os.environ['PATH']}",
            "STUB_LOG": str(log),
            "STUB_RENDER": str(tmp_path / "render.yaml"),
            "STUB_KUSTOMIZATION": str(tmp_path / "kustomization.yaml"),
            "STUB_WORK": str(tmp_path / "work"),
            "STUB_CURL_LOG": str(tmp_path / "curl.log"),
            "STUB_NETRC": str(tmp_path / "netrc"),
            "STUB_CHECK_PASSWORD": CHECK_PASSWORD,
            "STUB_SECRETS": str(secrets),
            "STUB_USED_STATEFULSETS": str(tmp_path / "used-statefulsets.txt"),
            "STUB_USED_PODS": str(tmp_path / "used-pods.txt"),
            **variables,
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    curls = tmp_path / "curl.log"
    seen = result.stdout + result.stderr + "\n".join(calls)
    seen += curls.read_text() if curls.exists() else ""
    if (tmp_path / "kustomization.yaml").exists():
        seen += (tmp_path / "kustomization.yaml").read_text()
    for secret in SECRETS:
        assert secret not in seen
    if (tmp_path / "work").exists():
        assert not Path((tmp_path / "work").read_text().strip()).exists()
    return result, calls


def test_41_317_render_passes_with_fictional_values(tmp_path):
    result, calls = deploy(tmp_path, "render", "staging")
    assert result.returncode == 0, result.stderr
    assert "staging renders and passes the checks" in result.stdout
    assert [call.split()[0] for call in calls] == ["kustomize"]
    kustomization = (tmp_path / "kustomization.yaml").read_text()
    assert f"namespace: {namespace('staging')}" in kustomization
    # Every Secret is hashed, ui-basic-auth too: the proxy mounts it (#332).
    assert "disableNameSuffixHash" not in kustomization


# UPLINK_BASIC_AUTH_B64 is 47-CT1-141 (#711).
@pytest.mark.parametrize(
    "name", sorted(set(ci_variables()) - {"UPLINK_BASIC_AUTH_B64"})
)
def test_41_318_apply_needs_every_variable(tmp_path, name):
    variables = ci_variables()
    del variables[name]
    result, calls = deploy(tmp_path, "apply", "staging", **variables)
    assert result.returncode != 0
    assert f"{name} is not set" in result.stderr
    assert calls == []


@pytest.mark.parametrize(
    "image_ref",
    [
        f"{IMAGE}:latest",
        f"other.example/company1@sha256:{'ab' * 32}",
        f"{IMAGE}@sha256:{'ab' * 31}",
        f"{IMAGE}@sha256:{'AB' * 32}",
    ],
)
def test_41_319_apply_needs_this_projects_image_by_digest(tmp_path, image_ref):
    variables = ci_variables() | {"IMAGE_REF": image_ref}
    result, calls = deploy(tmp_path, "apply", "staging", **variables)
    assert result.returncode != 0
    assert "IMAGE_REF" in result.stderr
    assert calls == []


@pytest.mark.parametrize(
    "module", ["company1.ingestion.capture", "company1.video.buffer"]
)
def test_41_320_staging_never_gets_the_camera(tmp_path, module):
    render = (STUB / "render.yaml").read_text().replace("company1.api.app", module)
    result, calls = deploy(
        tmp_path, "apply", "staging", render=render, **ci_variables()
    )
    assert result.returncode != 0
    assert "staging never connects to the camera" in result.stderr
    assert [call.split()[0] for call in calls] == ["kustomize"]


@pytest.mark.parametrize(
    "broken, message",
    [
        (("name: {env}-postgres-5b8t2c7m4f", "name: {env}-postgres"), "without a hash"),
        (  # the proxy's password file (#332)
            (
                "secretName: {env}-ui-basic-auth-7h2k9d4m6t",
                "secretName: {env}-ui-basic-auth",
            ),
            "without a hash",
        ),
        (("{image}", "company1"), "not pinned by digest"),
        (
            ("namespace: {namespace}", "namespace: elsewhere"),
            "not all in the namespace",
        ),
    ],
)
def test_41_321_a_bad_render_stops_the_deploy(tmp_path, broken, message):
    render = (STUB / "render.yaml").read_text().replace(*broken)
    result, calls = deploy(
        tmp_path, "apply", "staging", render=render, **ci_variables()
    )
    assert result.returncode != 0
    assert message in result.stderr
    assert [call.split()[0] for call in calls] == ["kustomize"]


def test_41_323_a_rejected_dry_run_applies_nothing(tmp_path):
    result, calls = deploy(
        tmp_path, "apply", "staging", STUB_DRY_RUN="1", **ci_variables()
    )
    assert result.returncode != 0
    assert "nothing was applied" in result.stderr
    applies = [call for call in calls if " apply " in f" {call} "]
    assert len(applies) == 1 and "--dry-run=server" in applies[0]


def test_41_324_a_failed_rollout_shows_tables_and_events_not_logs(tmp_path):
    result, calls = deploy(
        tmp_path, "apply", "staging", STUB_ROLLOUT="1", **ci_variables()
    )
    assert result.returncode != 0
    assert "postgres did not become ready" in result.stderr
    assert any("get statefulsets,pods,pvc" in call for call in calls)
    assert any("get events" in call for call in calls)
    assert not any(re.search(r"\b(logs|describe)\b|-o yaml", call) for call in calls)


def test_41_325_apply_checks_then_applies_then_waits(tmp_path):
    result, calls = deploy(tmp_path, "apply", "staging", **ci_variables())
    assert result.returncode == 0, result.stderr
    assert f"deploy.sh: staging runs {IMAGE_REF}\n" in result.stdout
    steps = [
        "kustomize",
        "get --ignore-not-found",
        "get statefulsets,pods",
        "get secrets",
        "--dry-run=server",
        "--server-side",
        "rollout status statefulset/staging-postgres",
        "rollout status statefulset/staging-app",
        "get secrets",
    ]
    assert len(calls) == len(steps)
    for call, step in zip(calls, steps, strict=True):
        assert step in call
    assert "--dry-run" not in calls[5]
    assert f"--namespace {namespace('staging')}" in calls[-1]


@pytest.mark.issue(202)
def test_41_328_render_gives_each_environment_its_own_names_and_label(tmp_path):
    assert namespace("staging") == NAMESPACE
    result, _ = deploy(tmp_path, "render", "staging")
    assert result.returncode == 0, result.stderr
    kustomization = (tmp_path / "kustomization.yaml").read_text()
    assert "namePrefix: staging-\n" in kustomization
    label = "app.kubernetes.io/instance: company1-staging\n    includeSelectors: true"
    assert label in kustomization
    url = "DATABASE_URL=postgresql://tracklens@staging-postgres:5432/tracklens"
    assert url in kustomization


@pytest.mark.issue(202)
@pytest.mark.parametrize(
    "broken, message",
    [
        (
            ("  name: {env}-postgres\n", "  name: other-postgres\n"),
            "not named for staging",
        ),
        (  # the postgres Service selects every environment's pods
            (
                "    app.kubernetes.io/instance: company1-{env}\n"
                "    app.kubernetes.io/name: postgres",
                "    app.kubernetes.io/name: postgres",
            ),
            "not limited to staging",
        ),
        (  # the postgres NetworkPolicy lets another environment's app in
            (
                "          app.kubernetes.io/instance: company1-{env}\n",
                "          app.kubernetes.io/instance: company1-other\n",
            ),
            "not limited to staging",
        ),
        (
            ("@{env}-postgres:", "@other-postgres:"),
            "DATABASE_URL does not name staging-postgres",
        ),
    ],
)
def test_41_329_a_render_for_another_environment_stops_the_deploy(
    tmp_path, broken, message
):
    render = (STUB / "render.yaml").read_text()
    assert broken[0] in render
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        render=render.replace(*broken),
        **ci_variables(),
    )
    assert result.returncode != 0
    assert message in result.stderr
    assert [call.split()[0] for call in calls] == ["kustomize"]


@pytest.mark.issue(202)
@pytest.mark.parametrize(
    "stub, message",
    [
        (
            {
                "STUB_LEFTOVERS": "statefulset.apps/app\npersistentvolumeclaim/data-app-0\n"
            },
            "#186 layout: statefulset.apps/app persistentvolumeclaim/data-app-0",
        ),
        ({"STUB_GET": "1"}, f"could not check {NAMESPACE}"),
    ],
)
def test_41_330_unprefixed_objects_in_the_namespace_stop_the_deploy(
    tmp_path, stub, message
):
    result, calls = deploy(tmp_path, "apply", "staging", **stub, **ci_variables())
    assert result.returncode != 0
    assert message in result.stderr
    assert any("networkpolicy/postgres pvc/data-app-0" in call for call in calls)
    assert not any(" apply " in f" {call} " for call in calls)


@pytest.mark.issue(202)
def test_41_331_apply_targets_only_this_environment(tmp_path):
    for run in ("ok", "failed"):
        (tmp_path / run).mkdir()
    result, calls = deploy(tmp_path / "ok", "apply", "staging", **ci_variables())
    assert result.returncode == 0, result.stderr
    assert all(f"--namespace {NAMESPACE} " in call for call in calls[1:])
    rollouts = [
        call.split("rollout status ")[1].split()[0]
        for call in calls
        if "rollout status " in call
    ]
    assert rollouts == ["statefulset/staging-postgres", "statefulset/staging-app"]

    result, calls = deploy(
        tmp_path / "failed", "apply", "staging", STUB_ROLLOUT="1", **ci_variables()
    )
    assert result.returncode != 0
    tables = [call for call in calls if "get statefulsets,pods,pvc" in call]
    assert len(tables) == 1
    assert "-l app.kubernetes.io/instance=company1-staging" in tables[0]


@pytest.mark.issue(316)
@pytest.mark.parametrize(
    "args",
    [
        ("render", "production"),
        ("apply", "production"),
        ("render", "staging", "camera"),  # the camera variant is gone
    ],
)
def test_42_78_only_staging_is_deployed(tmp_path, args):
    result, calls = deploy(tmp_path, *args, **ci_variables())
    assert result.returncode != 0
    assert "usage: deploy.sh render|apply staging" in result.stderr
    assert calls == []


def curl_calls(tmp_path):
    log = tmp_path / "curl.log"
    return log.read_text().splitlines() if log.exists() else []


@pytest.mark.issue(332)
def test_42_79_the_deploy_checks_the_public_address(tmp_path):
    for run in ("apply", "render"):
        (tmp_path / run).mkdir()
    auth = tmp_path / "apply" / "auth"
    result, _ = deploy(
        tmp_path / "apply", "apply", "staging", STUB_AUTH=str(auth), **ci_variables()
    )
    assert result.returncode == 0, result.stderr
    assert (
        f"https://{HOST} asks for the password, http redirects to https, "
        "and /health answers behind it"
    ) in result.stdout
    # The /uplink/ check (#711) is 47-CT1-145, the storage report (#1262) 49-CT1-25.
    curls = [
        c
        for c in curl_calls(tmp_path / "apply")
        if "/uplink/" not in c and "/health/storage" not in c
    ]
    assert [call.split()[-1] for call in curls] == [
        f"https://{HOST}/",
        f"http://{HOST}/",
        f"https://{HOST}/health",
    ]
    assert ["--netrc-file" in call for call in curls] == [False, False, True]
    # The check user gets a new SHA-crypt line; its password reaches curl only
    # in the netrc file, which goes with the temporary directory.
    assert (
        auth.read_text() == HTPASSWD + "deploy-check:$6$fictionalsalt$fictionalhash\n"
    )
    netrc = (tmp_path / "apply" / "netrc").read_text()
    assert netrc == f"machine {HOST} login deploy-check password {CHECK_PASSWORD}\n"

    auth = tmp_path / "render" / "auth"
    result, _ = deploy(tmp_path / "render", "render", "staging", STUB_AUTH=str(auth))
    assert result.returncode == 0, result.stderr
    assert curl_calls(tmp_path / "render") == []
    assert "deploy-check" not in auth.read_text()


@pytest.mark.issue(332)
@pytest.mark.parametrize(
    "https, message",
    [
        ("404", "does not route the host"),
        ("200", "without a password: the app is public"),
        ("000", "instead of asking for the password (401)"),
    ],
)
def test_42_80_the_check_fails_unless_https_asks_for_the_password(
    tmp_path, https, message
):
    result, _ = deploy(tmp_path, "apply", "staging", STUB_HTTPS=https, **ci_variables())
    assert result.returncode != 0
    assert message in result.stderr
    # It waits for the ingress controller (19 tries), then stops.
    assert curl_calls(tmp_path) == [curl_calls(tmp_path)[0]] * 19


@pytest.mark.issue(332)
@pytest.mark.parametrize(
    "http",
    ["401 ", "200 ", f"308 http://{HOST}/", "308 https://elsewhere.example.test/"],
)
def test_42_81_the_check_fails_unless_http_redirects_to_https(tmp_path, http):
    result, _ = deploy(tmp_path, "apply", "staging", STUB_HTTP=http, **ci_variables())
    assert result.returncode != 0
    assert f'http://{HOST}/ answers "{http}" instead of redirecting' in result.stderr
    assert not any(call.endswith("/health") for call in curl_calls(tmp_path))


@pytest.mark.issue(332)
@pytest.mark.parametrize("health", ["401", "502"])
def test_42_82_the_check_fails_unless_health_answers_behind_the_password(
    tmp_path, health
):
    result, _ = deploy(
        tmp_path, "apply", "staging", STUB_HEALTH=health, **ci_variables()
    )
    assert result.returncode != 0
    assert f"/health with the password answers {health} instead of 200" in result.stderr


@pytest.mark.issue(332)
@pytest.mark.parametrize(
    "lines, message",
    [
        ("operator:$2y$05$fictionalfictionalfictiona\n", None),  # bcrypt
        ("operator:$6$fictional$fictional\nsecond:$apr1$x$y\n", None),
        ("operator:$5$fictional$fictional", None),  # no final newline
        ("operator:{SHA}fictionalfictionalfictional=\n", "without a salted hash"),
        ("operator:fictional\n", "without a salted hash"),
        ("operator:abJ3kL9mN2pQ\n", "without a salted hash"),  # DES crypt
        ("operator:$apr1$x$y\nsecond:{SHA}x=\n", "without a salted hash"),
        ("deploy-check:$2y$05$fictional\n", "may not have the user deploy-check"),
    ],
)
def test_42_83_the_password_file_needs_salted_hashes(tmp_path, lines, message):
    variables = ci_variables() | {"UI_BASIC_AUTH_B64": b64(lines)}
    result, calls = deploy(tmp_path, "apply", "staging", **variables)
    if message is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0
        assert message in result.stderr
        assert calls == []


@pytest.mark.issue(332)
@pytest.mark.parametrize("length", [31, 32])
def test_42_84_a_short_postgres_password_is_refused(tmp_path, length):
    variables = ci_variables() | {"POSTGRES_PASSWORD": "f" * length}
    result, calls = deploy(tmp_path, "apply", "staging", **variables)
    if length < 32:
        assert result.returncode != 0
        assert "POSTGRES_PASSWORD is shorter than 32 characters" in result.stderr
        assert calls == []
    else:
        assert result.returncode == 0, result.stderr


def inventory_names(path):
    return {line.split()[0] for line in path.read_text().splitlines()}


def deleted_names(call):
    return set(call.split(" delete secret ", 1)[1].split(" --", 1)[0].split())


@pytest.mark.issue(371)
def test_44_4_full_quota_cleanup_protects_live_pods_and_statefulsets(tmp_path):
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory="secrets.tsv",
        STUB_SECRET_LIMIT="20",
        **ci_variables(),
    )
    assert result.returncode == 0, result.stderr
    assert inventory_names(tmp_path / "secrets.tsv") == inventory_names(
        STUB / "secrets-after.tsv"
    )
    deleted = [(i, deleted_names(c)) for i, c in enumerate(calls) if " delete " in c]
    assert len(deleted) == 2
    before, after = deleted
    stale = inventory_names(STUB / "secrets.tsv") - inventory_names(
        STUB / "secrets-live.tsv"
    )
    used = set((STUB / "used-statefulsets.txt").read_text().split())
    used.update((STUB / "used-pods.txt").read_text().split())
    assert before[1] == stale
    assert after[1] == used
    dry_run = next(i for i, call in enumerate(calls) if "--dry-run=server" in call)
    app_ready = next(
        i
        for i, call in enumerate(calls)
        if "rollout status statefulset/staging-app" in call
    )
    assert before[0] < dry_run < app_ready < after[0]
    for call in calls:
        if " get secrets " in call:
            assert "-l app.kubernetes.io/instance=company1-staging -o name" in call
        assert f"--namespace {NAMESPACE} " in call or call.startswith("kustomize ")
    references = next(c for c in calls if "get statefulsets,pods" in c)
    for field in (
        "secretName",
        "secretKeyRef.name",
        "secretRef.name",
        "imagePullSecrets",
    ):
        assert field in references


@pytest.mark.issue(371)
@pytest.mark.parametrize(
    "failure", ["STUB_DRY_RUN", "STUB_APPLY", "STUB_ROLLOUT", "STUB_APP_ROLLOUT"]
)
def test_44_5_failed_deploy_only_removes_preexisting_unused_secrets(tmp_path, failure):
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory="secrets.tsv",
        **{failure: "1"},
        **ci_variables(),
    )
    assert result.returncode != 0
    deletes = [c for c in calls if " delete " in c]
    assert len(deletes) == 1
    assert deleted_names(deletes[0]) == inventory_names(
        STUB / "secrets.tsv"
    ) - inventory_names(STUB / "secrets-live.tsv")
    assert sum(" get secrets " in c for c in calls) == 1
    assert inventory_names(STUB / "secrets-live.tsv") <= inventory_names(
        tmp_path / "secrets.tsv"
    )


@pytest.mark.issue(371)
@pytest.mark.parametrize("failure", ["STUB_USED_FAIL", "STUB_SECRETS_FAIL"])
def test_44_6_failed_inventory_read_stops_before_deletion(tmp_path, failure):
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory="secrets.tsv",
        **{failure: "1"},
        **ci_variables(),
    )
    assert result.returncode != 0
    assert not any(" delete " in c or " apply " in c for c in calls)
    assert inventory_names(tmp_path / "secrets.tsv") == inventory_names(
        STUB / "secrets.tsv"
    )


@pytest.mark.issue(371)
@pytest.mark.parametrize("secret", ["postgres", "registry-pull", "ui-basic-auth"])
def test_44_7_incomplete_render_never_reaches_cleanup(tmp_path, secret):
    documents = (STUB / "render.yaml").read_text().split("\n---\n")
    render = "\n---\n".join(
        doc
        for doc in documents
        if not ("kind: Secret\n" in doc and f"name: {{env}}-{secret}-" in doc)
    )
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        render=render,
        inventory="secrets.tsv",
        **ci_variables(),
    )
    assert result.returncode != 0
    assert "current Secrets" in result.stderr  # three, four with #711
    assert [c.split()[0] for c in calls] == ["kustomize"]


@pytest.mark.issue(371)
@pytest.mark.parametrize("inventory", ["secrets.tsv", "secrets-live.tsv"])
def test_44_8_failed_deletion_fails_the_job(tmp_path, inventory):
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory=inventory,
        STUB_DELETE="1",
        **ci_variables(),
    )
    assert result.returncode != 0
    assert "could not delete stale Secrets" in result.stderr
    assert sum(" delete " in c for c in calls) == 1
    assert any("--dry-run=server" in c for c in calls) == (
        inventory == "secrets-live.tsv"
    )


@pytest.mark.issue(371)
def test_44_9_no_stale_secrets_means_no_delete_command(tmp_path):
    result, calls = deploy(
        tmp_path, "apply", "staging", inventory="secrets-after.tsv", **ci_variables()
    )
    assert result.returncode == 0, result.stderr
    assert not any(" delete " in c for c in calls)
    assert inventory_names(tmp_path / "secrets.tsv") == inventory_names(
        STUB / "secrets-after.tsv"
    )


@pytest.mark.issue(371)
def test_44_10_repeated_deploys_keep_the_secret_count_stable(tmp_path):
    result, _ = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory="secrets.tsv",
        STUB_SECRET_LIMIT="20",
        **ci_variables(),
    )
    assert result.returncode == 0, result.stderr
    first = inventory_names(tmp_path / "secrets.tsv")
    current_auth = next(
        line.split()[0]
        for line in (tmp_path / "secrets.tsv").read_text().splitlines()
        if line.split()[1] == "company1-staging"
        and line.startswith("staging-ui-basic-auth-")
    )
    expected = inventory_names(STUB / "secrets-next.tsv")
    next_auth = next(n for n in expected - first)
    render = (
        (STUB / "render.yaml")
        .read_text()
        .replace(
            current_auth.removeprefix("staging-"), next_auth.removeprefix("staging-")
        )
    )
    result, _ = deploy(tmp_path, "apply", "staging", render=render, **ci_variables())
    assert result.returncode == 0, result.stderr
    assert inventory_names(tmp_path / "secrets.tsv") == expected
    assert len(expected) == len(first) == 6


@pytest.mark.issue(371)
def test_44_11_http_probe_failure_still_cleans_up_after_ready_rollouts(tmp_path):
    result, _ = deploy(
        tmp_path,
        "apply",
        "staging",
        inventory="secrets.tsv",
        STUB_HEALTH="502",
        **ci_variables(),
    )
    assert result.returncode != 0
    assert "answers 502" in result.stderr
    assert inventory_names(tmp_path / "secrets.tsv") == inventory_names(
        STUB / "secrets-after.tsv"
    )


def generated_file(copy, kustomization, secret):
    """The file deploy.sh gave the Secret `secret` in its secretGenerator."""
    match = re.search(
        rf"- name: {secret}\n(?: +.*\n)*? +files:\n +- (\S+)", kustomization
    )
    assert match, f"no {secret} in the secretGenerator"
    return (copy / match.group(1).split("=", 1)[-1]).read_text()


@pytest.mark.issue(711)
def test_47_ct1_140_deploy_makes_the_uplink_password_secret(tmp_path):
    for run in ("apply", "render"):
        (tmp_path / run).mkdir()
    copy = tmp_path / "apply" / "copy"
    result, _ = deploy(
        tmp_path / "apply",
        "apply",
        "staging",
        render=uplink_render(),
        STUB_WORK_COPY=str(copy),
        **ci_variables(),
    )
    assert result.returncode == 0, result.stderr
    kustomization = (tmp_path / "apply" / "kustomization.yaml").read_text()
    uplink = generated_file(copy, kustomization, "uplink-basic-auth")
    assert uplink.splitlines() == UPLINK_HTPASSWD.splitlines()
    # The deploy check's user is only in the UI's file, so /uplink/ refuses it.
    assert "deploy-check:" in generated_file(copy, kustomization, "ui-basic-auth")
    assert "disableNameSuffixHash" not in kustomization

    copy = tmp_path / "render" / "copy"
    result, _ = deploy(
        tmp_path / "render",
        "render",
        "staging",
        render=uplink_render(),
        STUB_WORK_COPY=str(copy),
    )
    assert result.returncode == 0, result.stderr
    kustomization = (tmp_path / "render" / "kustomization.yaml").read_text()
    uplink = generated_file(copy, kustomization, "uplink-basic-auth")
    assert re.fullmatch(r"([^:\n]+:\$(2[aby]|5|6|apr1)\$.+\n?)+", uplink), uplink
    assert "deploy-check" not in uplink


@pytest.mark.issue(711)
def test_47_ct1_141_apply_needs_the_uplink_password(tmp_path):
    variables = ci_variables()
    del variables["UPLINK_BASIC_AUTH_B64"]
    result, calls = deploy(
        tmp_path, "apply", "staging", render=uplink_render(), **variables
    )
    assert result.returncode != 0
    assert "UPLINK_BASIC_AUTH_B64 is not set" in result.stderr
    assert calls == []


@pytest.mark.issue(711)
@pytest.mark.parametrize(
    "value, message",
    [
        (b64("lab-uplink:$2y$05$fictionalfictionalfictiona\n"), None),  # bcrypt
        (b64("lab-uplink:$6$fictional$fictional"), None),  # no final newline
        (
            b64("lab-uplink:{SHA}fictionalfictionalfictional=\n"),
            "without a salted hash",
        ),
        (b64("lab-uplink:fictional\n"), "without a salted hash"),
        (b64("deploy-check:$2y$05$fictional\n"), "may not have the user deploy-check"),
        (b64("fictional\n"), "is not an htpasswd file"),
        ("not base64!", "is not base64"),
    ],
)
def test_47_ct1_142_the_uplink_password_file_needs_salted_hashes(
    tmp_path, value, message
):
    variables = ci_variables() | {"UPLINK_BASIC_AUTH_B64": value}
    result, calls = deploy(
        tmp_path, "apply", "staging", render=uplink_render(), **variables
    )
    if message is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0
        assert "UPLINK_BASIC_AUTH_B64" in result.stderr
        assert message in result.stderr
        assert calls == []


@pytest.mark.issue(711)
@pytest.mark.parametrize(
    "broken, message",
    [
        *(
            (f"drop {secret}", "four current Secrets")
            for secret in (
                "postgres",
                "registry-pull",
                "ui-basic-auth",
                "uplink-basic-auth",
            )
        ),
        (
            (f"  name: {UPLINK_SECRET}\n", "  name: {env}-uplink-basic-auth\n"),
            "four current Secrets",
        ),
        (
            (f"secretName: {UPLINK_SECRET}\n", "secretName: {env}-uplink-basic-auth\n"),
            "without a hash",
        ),
    ],
)
def test_47_ct1_143_the_render_needs_the_four_current_secrets(
    tmp_path, broken, message
):
    render = uplink_render()
    if isinstance(broken, str):
        secret = broken.removeprefix("drop ")
        render = "\n---\n".join(
            doc
            for doc in render.split("\n---\n")
            if not ("kind: Secret\n" in doc and f"name: {{env}}-{secret}-" in doc)
        )
    else:
        assert broken[0] in render
        render = render.replace(*broken)
    result, calls = deploy(
        tmp_path, "apply", "staging", render=render, **ci_variables()
    )
    assert result.returncode != 0
    assert message in result.stderr
    assert [call.split()[0] for call in calls] == ["kustomize"]


@pytest.mark.issue(711)
def test_47_ct1_144_cleanup_keeps_the_current_uplink_secret(tmp_path):
    result, calls = deploy(
        tmp_path,
        "apply",
        "staging",
        render=uplink_render(),
        inventory="secrets-uplink.tsv",
        **ci_variables(),
    )
    assert result.returncode == 0, result.stderr
    deleted = set().union(*(deleted_names(c) for c in calls if " delete " in c))
    assert deleted == {"staging-uplink-basic-auth-old0000011"}
    assert UPLINK_SECRET.format(env="staging") in inventory_names(
        tmp_path / "secrets.tsv"
    )


@pytest.mark.issue(711)
@pytest.mark.parametrize(
    "stub",
    [
        None,
        {"STUB_UPLINK": "200"},
        {"STUB_UPLINK": "404"},
        {"STUB_UPLINK_CHECK": "200"},  # the UI's user gets in
        {"STUB_UPLINK_CHECK": "502"},
    ],
)
def test_47_ct1_145_the_deploy_checks_that_uplink_asks_for_its_own_password(
    tmp_path, stub
):
    result, _ = deploy(
        tmp_path,
        "apply",
        "staging",
        render=uplink_render(),
        **(stub or {}),
        **ci_variables(),
    )
    url = f"https://{HOST}/uplink/"
    if stub is None:
        assert result.returncode == 0, result.stderr
        uplink = [c for c in curl_calls(tmp_path) if c.split()[-1] == url]
        # Without a password, and with the deploy check's UI user.
        assert sorted("--netrc-file" in c for c in uplink) == [False, True]
    else:
        assert result.returncode != 0
        assert url in result.stderr
        assert next(iter(stub.values())) in result.stderr


@pytest.mark.issue(1262)
def test_49_ct1_25_the_deploy_reports_how_full_the_data_volume_is(tmp_path):
    result, _ = deploy(tmp_path, "apply", "staging", **ci_variables())
    assert result.returncode == 0, result.stderr
    storage = [
        c for c in curl_calls(tmp_path) if c.split()[-1].endswith("/health/storage")
    ]
    assert [c.split()[-1] for c in storage] == [f"https://{HOST}/health/storage"]
    assert "--netrc-file" in storage[0]
    # 20.3% and 47185920 bytes in health-storage.json; only the numbers
    assert (
        "the data volume is 20.3% full, and the database uses 45 MiB" in result.stdout
    )
    assert "used_bytes" not in result.stdout + result.stderr
    assert "warning" not in result.stderr


@pytest.mark.issue(1262)
@pytest.mark.parametrize(
    "answer, message",
    [
        ("health-storage-full.json", "the data volume is 85.0% full"),
        (None, "/health/storage did not report the storage use"),  # no answer
    ],
)
def test_49_ct1_26_a_full_or_missing_storage_report_warns_but_deploys(
    tmp_path, answer, message
):
    path = STUB / answer if answer else tmp_path / "no-answer.json"
    result, _ = deploy(
        tmp_path, "apply", "staging", STUB_STORAGE=str(path), **ci_variables()
    )
    assert result.returncode == 0, result.stderr
    assert "deploy.sh: warning: " in result.stderr
    assert message in result.stderr


@pytest.mark.issue(1262)
def test_49_ct1_27_a_failed_rollout_shows_why_each_container_stopped(tmp_path):
    result, calls = deploy(
        tmp_path, "apply", "staging", STUB_APP_ROLLOUT="1", **ci_variables()
    )
    assert result.returncode != 0
    assert "the app did not become ready" in result.stderr
    reasons = [c for c in calls if " get pods " in f" {c} " and "jsonpath" in c]
    assert len(reasons) == 1
    for field in (
        "restartCount",
        "lastState.terminated.reason",
        "lastState.terminated.exitCode",
    ):
        assert field in reasons[0]
    assert "app.kubernetes.io/instance=company1-staging" in reasons[0]
    assert not any(re.search(r"\b(logs|describe)\b|-o yaml", call) for call in calls)


@pytest.mark.issue(1335)
def test_rendered_staging_enables_testing_only_on_api():
    kubectl = shutil.which("kubectl")
    if kubectl is None:
        pytest.skip("kubectl is required to render the staging overlay")
    rendered = subprocess.run(
        [kubectl, "kustomize", str(OVERLAYS / "staging")],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    [app] = [
        document
        for document in rendered.split("\n---\n")
        if "\nkind: StatefulSet\n" in document and "\n  name: app\n" in document
    ]
    containers = re.search(r"(?ms)^      containers:\n(.*?)(?=^      \w|\Z)", app)
    assert containers is not None
    [api] = [
        container
        for container in containers[1].split("\n      - ")
        if "\n        name: api\n" in container
    ]
    assert app.count("name: TESTING_PAGE_ENABLED\n") == 1
    assert '        - name: TESTING_PAGE_ENABLED\n          value: "1"\n' in api
