"""W-T 47-CT1-134–139 (#711, FR-183, IF-008, SC-011, SC-012): staging runs the
receiver behind a second password-protected proxy location, /uplink/, and runs
Man down and the frame rules on the uploaded frames (ADR 0011, update of
2026-11-16, and ADR 0020).

The manifests in deployment/k8s/base are read as text, since the project has
no YAML parser; the manifests-render job checks them with the real Kustomize.
deploy.sh's side of #711 (the fourth Secret and the check after a deploy) is
in test_deploy_script.py. The assumptions are in the comment on #711
(note_712123): the Secret is called uplink-basic-auth, and the ephemeral-storage
values are the developer's, as long as every app container sets them and their
limits add up to more than the emptyDirs' size limits.

47-CT1-138 and 47-CT1-139 hold today and guard the change, so they run
without xfail.
"""

import posixpath
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.issue(711)
ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / "deployment/k8s/base"
APP = BASE / "app-statefulset.yaml"
POSTGRES = BASE / "postgres-statefulset.yaml"
PROXY = BASE / "proxy/default.conf"
QUOTA_MIB = 4 * 1024  # the namespace's memory request quota (ADR 0011, ADR 0020)
DETECTORS = {
    "frame-rules": "company1.derivation.frame_rules",
}
NEW = {"receiver": "company1.ingestion.receiver", **DETECTORS}
UNITS = {
    "": 1 / 2**20,
    "Ki": 1 / 2**10,
    "Mi": 1,
    "Gi": 2**10,
    "Ti": 2**20,
    "k": 1e3 / 2**20,
    "M": 1e6 / 2**20,
    "G": 1e9 / 2**20,
    "T": 1e12 / 2**20,
}


def mib(quantity):
    """A Kubernetes quantity such as 96Mi or 2Gi, in MiB."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([KMGT]i|[kMGT])?", quantity)
    assert match, f"not a quantity: {quantity}"
    return float(match.group(1)) * UNITS[match.group(2) or ""]


def items(text, key):
    """The entries of the list under `key:`, by name, as text."""
    match = re.search(rf"^( *){key}:\n", text, re.M)
    assert match, f"no {key}"
    indent = len(match.group(1))
    found, name, item_indent = {}, None, None
    for line in text[match.end() :].splitlines():
        depth = len(line) - len(line.lstrip())
        if line.strip() and not line.lstrip().startswith("#") and depth <= indent:
            break
        start = re.match(r"( *)- name: (\S+)$", line)
        if start and item_indent in (None, len(start.group(1))):
            item_indent, name = len(start.group(1)), start.group(2)
            found[name] = ""
        elif name:
            found[name] += line + "\n"
    return found


def mapping(text, key):
    """`key: {a: b}` or a block mapping under `key:`, as a dict of strings."""
    flow = re.search(rf"^ *{key}: *\{{(.*)\}} *$", text, re.M)
    if flow:
        pairs = [pair.split(":", 1) for pair in flow.group(1).split(",") if pair]
    else:
        block = re.search(rf"^( *){key}:\n((?:\1 +.*\n?)*)", text, re.M)
        pairs = (
            re.findall(r"^ *([\w.-]+): *(\S+)", block.group(2), re.M) if block else []
        )
    return {k.strip(): v.strip().strip("\"'") for k, v in pairs}


def resources(container):
    """The requests and limits of one container."""
    block = re.search(r"^( *)resources:\n((?:\1 +.*\n?)*)", container, re.M)
    text = block.group(2) if block else ""
    return mapping(text, "requests"), mapping(text, "limits")


def mounts(container):
    return dict(re.findall(r"- name: (\S+)\n\s+mountPath: (\S+)", container))


def app_env():
    """The literals of the app-env ConfigMap, as a dict."""
    text = (BASE / "kustomization.yaml").read_text()
    block = re.search(r"- name: app-env\n\s+literals:\n((?:\s+(?:- |#).*\n)+)", text)
    assert block, "no app-env ConfigMap with literals"
    return dict(re.findall(r"^\s+- ([A-Z_]+)=(.*)$", block.group(1), re.M))


def emptydir_limits():
    """The sizeLimit of each emptyDir volume of the app pod, in MiB."""
    found = {}
    for name, text in items(APP.read_text(), "volumes").items():
        if "emptyDir:" in text:
            size = re.search(r"sizeLimit: (\S+)", text)
            assert size, f"the emptyDir {name} has no sizeLimit"
            found[name] = mib(size.group(1))
    return found


def locations():
    """The body of each location in the proxy config, comments removed."""
    conf = re.sub(r"#.*", "", PROXY.read_text())
    found = {}
    for match in re.finditer(r"location\s+(?:=\s*)?(\S+)\s*\{", conf):
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(conf[end], 0)
            end += 1
        found[match.group(1)] = conf[match.end() : end - 1]
    return conf, found


def command(container, module):
    flow = rf"command: *\[ *python, *-m, *{re.escape(module)} *\]"
    block = rf"command:\n *- python\n *- -m\n *- {re.escape(module)}\n"
    return re.search(flow, container) or re.search(block, container)


def test_47_ct1_134_receiver_and_frame_detectors_run_in_the_app_pod():
    containers = items(APP.read_text(), "containers")
    assert "man-down" not in containers, "Man down must run only in frame-rules (#1265)"
    for name, module in NEW.items():
        assert name in containers, f"no {name} container"
        text = containers[name]
        assert command(text, module), f"{name} does not run python -m {module}"
        assert re.search(r"image: company1\b", text), name
        assert re.search(r"configMapRef:\s+name: app-env", text), name
        requests, limits = resources(text)
        # Like records and watch.
        assert mib(requests.get("memory", "0")) == 96, (name, requests)
        assert requests.get("cpu") == "20m", (name, requests)
        assert mib(limits.get("memory", "0")) == 256, (name, limits)
        assert "cpu" not in limits, (name, limits)


def test_47_ct1_135_upload_folders_and_mounts():
    env = app_env()
    assert env.get("FRAMES_DIR") == "/frames", env
    assert env.get("STATUS_DIR") == "/data/status", env
    assert env.get("RECEIVER_PORT") == "8001", env
    assert env.get("VIDEO_BUFFER_DIR") == "/video", env
    assert emptydir_limits().get("frames") == 512, emptydir_limits()

    containers = items(APP.read_text(), "containers")
    expected = {"data": "/data", "video": "/video", "frames": "/frames"}
    assert mounts(containers.get("receiver", "")) == expected
    for name in DETECTORS:
        assert mounts(containers.get(name, "")) == {
            "data": "/data",
            "frames": "/frames",
        }, name


@pytest.mark.issue(1290)
def test_staging_blocked_view_shares_runtime_paths():
    manifest = APP.read_text()
    containers = items(manifest, "containers")
    assert re.search(r"^  replicas: 1$", manifest, re.M)
    assert manifest.count("company1.video.blocked_view") == 1
    detector = containers["blocked-view"]
    assert command(detector, "company1.video.blocked_view")
    assert not re.search(r"^\s+(?:args|env):", detector, re.M)

    for name in ("blocked-view", "receiver", "api", "loader", "clips"):
        container = containers[name]
        assert re.search(r"^\s+image: company1$", container, re.M)
        assert re.search(r"configMapRef:\s+name: app-env\b", container)
        assert mounts(container)["data"] == "/data"

    assert mounts(detector) == {"data": "/data", "video": "/video"}
    assert re.findall(r"^\s+readOnly: (\S+)$", detector, re.M) == ["true"]
    assert re.search(r"mountPath: /video\n\s+readOnly: true", detector)
    assert re.search(
        r"volumeClaimTemplates:\n\s+- metadata:\n\s+name: data\n", manifest
    )
    assert mounts(containers["receiver"])["video"] == "/video"
    assert mounts(containers["clips"])["video"] == "/video"
    requests, limits = resources(detector)
    assert requests == {"cpu": "100m", "memory": "128Mi", "ephemeral-storage": "64Mi"}
    assert limits == {"cpu": "500m", "memory": "256Mi", "ephemeral-storage": "256Mi"}

    env = app_env()
    assert env["CAMERA_CONFIG"]
    assert env["VIDEO_BUFFER_DIR"] == "/video"
    for name in ("DERIVED_DIR", "RULES_DIR", "STATUS_DIR"):
        assert posixpath.commonpath(["/data", env[name]]) == "/data"


def test_47_ct1_136_uplink_location_has_its_own_password():
    conf, found = locations()
    assert "/uplink/" in found, f"no location /uplink/: {sorted(found)}"
    ui, uplink = found["/"], found["/uplink/"]

    # HTTP is redirected before the password is asked, as in /.
    redirect = re.compile(
        r'if \(\$http_x_forwarded_proto != "https"\) \{\s*'
        r"return 308 https://\$host\$request_uri;\s*\}"
    )
    assert redirect.search(ui)
    match = redirect.search(uplink)
    assert match, "/uplink/ does not redirect HTTP to HTTPS like /"
    assert match.end() < uplink.index("auth_basic ")
    # No other return: it would answer before auth_basic.
    assert len(re.findall(r"\breturn\b", uplink)) == 1

    files = [re.search(r"auth_basic_user_file\s+(\S+);", body) for body in (ui, uplink)]
    assert all(files), "a location without its password file"
    ui_file, uplink_file = (file.group(1) for file in files)
    assert posixpath.dirname(ui_file) != posixpath.dirname(uplink_file)

    # Only uploads may be large; / keeps nginx's default.
    assert re.findall(r"client_max_body_size\s+(\S+);", conf) == ["8m"]
    assert re.search(r"client_max_body_size\s+8m;", uplink)
    # No URI part, so the /uplink/ prefix reaches the receiver unchanged.
    proxy_pass = re.findall(r"proxy_pass\s+(\S+);", uplink)
    assert proxy_pass == ["http://127.0.0.1:8001"], proxy_pass

    # The password file comes from its own Secret, mounted in the proxy.
    text = APP.read_text()
    proxy = items(text, "containers")["proxy"]
    volumes = items(text, "volumes")
    by_path = {path: name for name, path in mounts(proxy).items()}
    for file, secret in (
        (ui_file, "ui-basic-auth"),
        (uplink_file, "uplink-basic-auth"),
    ):
        volume = by_path.get(posixpath.dirname(file))
        assert volume, f"the proxy does not mount the folder of {file}"
        assert re.search(rf"secretName: {secret}\n", volumes[volume]), (file, volume)


def test_47_ct1_137_every_app_container_sets_ephemeral_storage():
    text = APP.read_text()
    containers = items(text, "containers")
    every = {**items(text, "initContainers"), **containers}
    assert set(NEW) <= set(containers), sorted(containers)
    limits = {}
    for name, container in every.items():
        requested, limited = resources(container)
        assert "ephemeral-storage" in requested, f"{name} has no request"
        assert "ephemeral-storage" in limited, f"{name} has no limit"
        limits[name] = mib(limited["ephemeral-storage"])
        assert mib(requested["ephemeral-storage"]) <= limits[name], name
    # The pod is evicted when its volumes and containers together use more
    # than the sum of the containers' limits (the LimitRange gives 256Mi each).
    total = sum(limits[name] for name in containers)
    assert total > sum(emptydir_limits().values()), (limits, emptydir_limits())


def pod_memory_request(path):
    """A pod's effective memory request as the quota counts it, in MiB."""
    text = path.read_text()
    totals = []
    for key in ("containers", "initContainers"):
        if not re.search(rf"^ *{key}:\n", text, re.M):
            continue
        found = []
        for name, container in items(text, key).items():
            memory = resources(container)[0].get("memory")
            assert memory, f"{path.name}: {name} has no memory request"
            found.append(mib(memory))
        totals.append(sum(found) if key == "containers" else max(found))
    return max(totals)


def test_47_ct1_138_memory_requests_stay_within_the_quota():
    # The quota counts requests; limits may exceed it (#1261).
    total = pod_memory_request(APP) + pod_memory_request(POSTGRES)
    assert total <= QUOTA_MIB, f"{total} MiB of memory requests, quota {QUOTA_MIB}"


def test_47_ct1_139_no_egress_and_only_the_proxy_port_is_admitted():
    text = (BASE / "network-policies.yaml").read_text()
    code = re.sub(r"#.*", "", text)
    assert not re.search(r"Egress|^\s*egress:", code, re.M)
    app = next(
        doc for doc in code.split("\n---") if re.search(r"^  name: app$", doc, re.M)
    )
    assert re.findall(r"- port: (\S+)", app) == ["8080"]
