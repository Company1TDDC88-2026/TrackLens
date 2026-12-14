#!/bin/sh
# Render, check and apply the staging environment of deployment/k8s, see
# docs/deployment/README.md#deployment-to-the-course-cluster-186.
#
#   sh scripts/deploy.sh render staging
#   sh scripts/deploy.sh apply staging
#
# Staging is the only environment (#316). render uses fictional values and
# needs kubectl but no cluster. apply (the deploy-staging job) pins IMAGE_REF,
# makes the environment's CI variables into Secrets, prunes stale Secrets
# before apply and after the rollouts (#371), and checks the public address
# with curl (#332).
#
# Secret values pass through this script: never add `set -x` and never print
# the rendered manifests. Values reach files only through printf, a shell
# builtin, never as a command's arguments. The output is these messages,
# kubectl's apply and rollout lines, HTTP status codes and, on failure, object
# tables and events. Never container logs.
set -eu

fail() {
	echo "deploy.sh: $*" >&2
	exit 1
}

usage="usage: deploy.sh render|apply staging"
[ $# -eq 2 ] || fail "$usage"
mode=$1
env=$2
case $mode in render | apply) ;; *) fail "$usage" ;; esac
case $env in staging) ;; *) fail "$usage" ;; esac

k8s=$(cd "$(dirname "$0")/../deployment/k8s" && pwd)

namespace=$(sed -n 's/^namespace:[[:space:]]*\([^[:space:]#]*\).*/\1/p' "$k8s/overlays/$env/kustomization.yaml")
[ -n "$namespace" ] || fail "overlays/$env sets no namespace"

need() { # need NAME [hint]: fail when the variable NAME is unset or empty
	eval "value=\${$1:-}"
	[ -n "$value" ] || fail "$1 is not set${2:+: $2}"
}

if [ "$mode" = render ]; then
	CI_REGISTRY=registry.example
	CI_REGISTRY_IMAGE=$CI_REGISTRY/company1
	IMAGE_REF=$CI_REGISTRY_IMAGE@sha256:$(printf '%064d' 0)
	CI_DEPLOY_USER=render
	CI_DEPLOY_PASSWORD=fictional
	POSTGRES_PASSWORD=fictional-fictional-fictional-fictional
	UI_BASIC_AUTH_B64=$(printf 'render:$6$fictional$fictional\n' | base64 | tr -d '\n')
	UPLINK_BASIC_AUTH_B64=$(printf 'render-uplink:$6$fictional$fictional\n' | base64 | tr -d '\n')
else
	need KUBE_CONTEXT
	need CI_REGISTRY
	need CI_REGISTRY_IMAGE
	need IMAGE_REF "the build job's dotenv report is missing or its artifacts expired"
	need CI_DEPLOY_USER "create the deploy token gitlab-deploy-token"
	need CI_DEPLOY_PASSWORD "create the deploy token gitlab-deploy-token"
	need POSTGRES_PASSWORD "set it for the $env environment"
	need UI_BASIC_AUTH_B64 "set it for the $env environment"
	need UPLINK_BASIC_AUTH_B64 "set it for the $env environment"
fi
# The cluster now enforces the postgres NetworkPolicy: only the app pod can
# reach PostgreSQL. This password is an extra safeguard (ADR 0011, #405).
[ ${#POSTGRES_PASSWORD} -ge 32 ] ||
	fail "POSTGRES_PASSWORD is shorter than 32 characters: make one with openssl rand -hex 24, see Credential rotation"

case $IMAGE_REF in
"$CI_REGISTRY_IMAGE"@sha256:*) ;;
*) fail "IMAGE_REF is not $CI_REGISTRY_IMAGE pinned by digest" ;;
esac
digest=${IMAGE_REF#*@}
hex=${digest#sha256:}
[ ${#hex} -eq 64 ] && [ -z "$(printf '%s' "$hex" | tr -d 0-9a-f)" ] ||
	fail "IMAGE_REF has a malformed digest"

# A parent kustomization over the overlay, removed on exit. It is under k8s/
# because Kustomize resolves ../overlays relative to it; .gitignore lists it.
umask 077
work=$(mktemp -d "$k8s/.deploy.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

printf '%s' "$POSTGRES_PASSWORD" >"$work/postgres-password"
decode_password_file() { # VARIABLE BASE64 FILE: never print its contents
	auth_variable=$1
	auth_encoded=$(printf '%s' "$2" | tr -d '[:space:]')
	auth_file=$3
	# macOS base64 can ignore invalid characters instead of failing.
	printf '%s' "$auth_encoded" | LC_ALL=C grep -Eq '^([A-Za-z0-9+/]{4})*([A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$' ||
		fail "$auth_variable is not base64"
	printf '%s' "$auth_encoded" | base64 -d >"$auth_file" 2>/dev/null ||
		fail "$auth_variable is not base64"
	grep -Eq '^[^:]+:.' "$auth_file" || fail "$auth_variable is not an htpasswd file"
	# Salted hashes only (bcrypt, SHA-crypt or apr1).
	if grep -Ev '^[^:]+:\$(2[aby]|5|6|apr1)\$.+$' "$auth_file" | grep -q .; then
		fail "$auth_variable has a line without a salted hash: make each with htpasswd -nB <user>"
	fi
	! grep -q '^deploy-check:' "$auth_file" || fail "$auth_variable may not have the user deploy-check"
}
decode_password_file UI_BASIC_AUTH_B64 "$UI_BASIC_AUTH_B64" "$work/auth"
decode_password_file UPLINK_BASIC_AUTH_B64 "$UPLINK_BASIC_AUTH_B64" "$work/uplink-auth"
if [ "$mode" = apply ]; then
	# A user for the check after the deploy, with a new random password each
	# time. The password reaches files only through printf and openssl's stdin.
	check_password=$(openssl rand -hex 32)
	[ -z "$(tail -c 1 "$work/auth")" ] || printf '\n' >>"$work/auth"
	printf 'deploy-check:%s\n' "$(printf '%s' "$check_password" | openssl passwd -6 -stdin)" >>"$work/auth"
	grep -Eq '^deploy-check:\$6\$.+$' "$work/auth" || fail "could not make the deploy check's password line"
fi
registry_auth=$(printf '%s:%s' "$CI_DEPLOY_USER" "$CI_DEPLOY_PASSWORD" | base64 | tr -d '\n')
printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$registry_auth" >"$work/dockerconfig.json"

{
	cat <<EOF
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../overlays/$env
# Without it Kustomize leaves the references to the Secrets below unhashed.
namespace: $namespace
# Kept from when two environments shared the namespace (ADR 0011): selectors
# and volume claim names cannot change in place. Kustomize prefixes every
# name and reference, and adds the label to every selector.
namePrefix: $env-
labels:
  - pairs:
      app.kubernetes.io/instance: company1-$env
    includeSelectors: true
images:
  - name: company1
    newName: $CI_REGISTRY_IMAGE
    digest: $digest
configMapGenerator:
  # The prefix does not reach a name inside a value.
  - name: app-env
    behavior: merge
    literals:
      - DATABASE_URL=postgresql://tracklens@$env-postgres:5432/tracklens
generatorOptions:
  labels:
    app.kubernetes.io/part-of: company1
secretGenerator:
  # Hashed: a new value renames the Secret, so the pods that use it restart.
  - name: postgres
    files:
      - password=postgres-password
  - name: registry-pull
    type: kubernetes.io/dockerconfigjson
    files:
      - .dockerconfigjson=dockerconfig.json
  # The password file the proxy container mounts (#332).
  - name: ui-basic-auth
    files:
      - auth
  - name: uplink-basic-auth
    files:
      - auth=uplink-auth
EOF
} >"$work/kustomization.yaml"

rendered=$work/rendered.yaml
kubectl kustomize "$work" >"$rendered" || fail "Kustomize could not render $env"

namespaces=$(sed -n 's/^  namespace: //p' "$rendered" | sort -u)
[ "$namespaces" = "$namespace" ] || fail "the render is not all in the namespace $namespace"
others=$(sed -n 's/^  name: //p' "$rendered" | grep -v "^$env-" || true)
[ -z "$others" ] || fail "objects not named for $env: $others"
# Kustomize sorts keys, so in every selector and pod template the label comes
# right before app.kubernetes.io/name.
unlabelled=$(grep -B1 'app\.kubernetes\.io/name: ' "$rendered" |
	grep -v -e 'app\.kubernetes\.io/name: ' -e '^--$' -e "app\.kubernetes\.io/instance: company1-$env\$" || true)
[ -z "$unlabelled" ] || fail "selectors or pod labels not limited to $env"
grep -Eq "^  DATABASE_URL: postgresql://[^@/]*@$env-postgres:" "$rendered" ||
	fail "DATABASE_URL does not name $env-postgres"
unpinned=$(sed -n 's/^ *image: //p' "$rendered" | grep -Ev '@sha256:[0-9a-f]{64}$' || true)
[ -z "$unpinned" ] || fail "images not pinned by digest: $unpinned"
grep -q "^ *image: $IMAGE_REF\$" "$rendered" || fail "the app does not run IMAGE_REF"
unhashed=$({
	grep -E -A2 'secretKeyRef:|secretRef:|imagePullSecrets:' "$rendered" |
		grep -Eo 'name: (.*-)?(postgres|registry-pull)$'
	grep -Eo 'secretName: (.*-)?(postgres|registry-pull|ui-basic-auth|uplink-basic-auth)$' "$rendered"
} || true)
[ -z "$unhashed" ] || fail "Secret references without a hash: $unhashed"
# Capture and the buffer are the only processes that connect to the camera.
if grep -Eq 'company1\.(ingestion\.capture|video\.buffer)' "$rendered"; then
	fail "staging never connects to the camera"
fi
host=$(sed -n 's/^  - host: //p' "$rendered")
case $host in
"" | host.invalid | *[!a-z0-9.-]*) fail "the Ingress has no single host of its own" ;;
esac

# Kustomize's sorted YAML puts metadata after kind. Require the complete keep
# list before any cluster operation, so a partial render cannot cause deletion.
secret_names=$(sed -n '/^kind: Secret$/,/^---$/s/^  name: //p' "$rendered")
[ "$(printf '%s\n' "$secret_names" | wc -l)" -eq 4 ] ||
	fail "the render must contain the four current Secrets"
for secret in postgres registry-pull ui-basic-auth uplink-basic-auth; do
	printf '%s\n' "$secret_names" | grep -Eq "^$env-$secret-[a-z0-9]{10}$" ||
		fail "the render must contain the four current Secrets with hashed names"
done

if [ "$mode" = render ]; then
	echo "deploy.sh: $env renders and passes the checks"
	exit 0
fi

kc() {
	kubectl --context "$KUBE_CONTEXT" --namespace "$namespace" "$@"
}
diagnose() { # tables and events only, never logs or Secrets
	kc --request-timeout=30s get statefulsets,pods,pvc -o wide -l "app.kubernetes.io/instance=company1-$env" || true
	# Why each container last stopped, e.g. Error with exit code 1 on a full volume (#1262)
	kc --request-timeout=30s get pods -l "app.kubernetes.io/instance=company1-$env" \
		-o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .status.containerStatuses[*]}{"  "}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}{end}' || true
	kc --request-timeout=30s get events --sort-by=.lastTimestamp | tail -n 30 || true
}
prune() { # names only; keep the new render and, before apply, all live references
	keep=$secret_names
	if [ "${1:-}" = in-use ]; then
		# A Pod can still use the previous Secret while its StatefulSet already
		# has a newer template. Read both, including references outside our label.
		used=$(kc --request-timeout=30s get statefulsets,pods \
			-o jsonpath='{..secretName} {..secretKeyRef.name} {..secretRef.name} {..imagePullSecrets[*].name}') ||
			fail "could not read live Secret references; no Secrets were deleted"
		keep=$(printf '%s\n%s\n' "$keep" "$used" | tr '[:space:]' '\n')
	fi
	listed=$(kc --request-timeout=30s get secrets \
		-l "app.kubernetes.io/instance=company1-$env" -o name) ||
		fail "could not list staging Secrets; no Secrets were deleted by this cleanup"
	set --
	for secret in $listed; do
		case $secret in
		secret/"$env"-*) ;;
		*) fail "unexpected name in staging Secret inventory; no Secrets were deleted by this cleanup" ;;
		esac
		name=${secret#secret/}
		if ! printf '%s\n' "$keep" | grep -Fxq -e "$name"; then
			set -- "$@" "$name"
		fi
	done
	[ $# -gt 0 ] || return 0
	echo "deploy.sh: deleting stale Secrets: $*"
	kc --request-timeout=30s delete secret "$@" --ignore-not-found ||
		fail "could not delete stale Secrets"
}

# The unprefixed objects of the two-namespace layout (#186). Their selectors
# match staging's pods, and their volumes may hold data, so they are
# removed by hand first: see "Moving from the #186 layout" in the docs.
leftovers=$(kc --request-timeout=30s get --ignore-not-found -o name \
	statefulset/app statefulset/postgres service/app service/postgres ingress/app \
	networkpolicy/app networkpolicy/postgres pvc/data-app-0 pvc/pgdata-postgres-0) ||
	fail "could not check $namespace for objects from the #186 layout"
[ -z "$leftovers" ] ||
	fail "$namespace still has objects from the #186 layout: $(printf '%s' "$leftovers" | tr '\n' ' ')"

# Free quota even after an interrupted deploy, without touching a Secret used
# by a live Pod, a StatefulSet template or the incoming render.
prune in-use

# Server-side apply, so no last-applied annotation copies the Secrets' data.
echo "deploy.sh: checking $env against the cluster"
kc --request-timeout=60s apply --server-side --force-conflicts --field-manager=company1-deploy \
	--dry-run=server -f "$rendered" >/dev/null ||
	fail "the cluster rejected the manifests; nothing was applied"
kc --request-timeout=60s apply --server-side --force-conflicts --field-manager=company1-deploy \
	-f "$rendered" || {
	diagnose
	fail "apply failed"
}
kc rollout status "statefulset/$env-postgres" --timeout=5m || {
	diagnose
	fail "postgres did not become ready"
}
kc rollout status "statefulset/$env-app" --timeout=10m || {
	diagnose
	fail "the app did not become ready"
}
# Both pods now use the new render. Do this before the HTTP checks, so an
# ingress failure cannot leave another batch of old Secrets behind.
prune
echo "deploy.sh: $env runs $IMAGE_REF"

# The address as a browser sees it (#332): HTTPS asks for the password, HTTP
# redirects to HTTPS, and the API answers behind the password. Status codes
# only; the check password reaches curl only in the netrc file.
printf 'machine %s login deploy-check password %s\n' "$host" "$check_password" >"$work/netrc"
status() { # status URL [curl option...]: the HTTP status, 000 when nothing answers
	url=$1
	shift
	curl -sS -o /dev/null -m 10 -w '%{http_code}' "$@" "$url" 2>/dev/null || true
}
# The ingress controller needs a moment to pick up a changed Ingress.
tries=0
while :; do
	https=$(status "https://$host/")
	if [ "$https" = 401 ] || [ $tries -ge 18 ]; then
		break
	fi
	tries=$((tries + 1))
	sleep 5
done
case $https in
401) ;;
200) fail "https://$host/ answers 200 without a password: the app is public" ;;
404) fail "https://$host/ answers 404: the ingress controller does not route the host" ;;
*) fail "https://$host/ answers $https instead of asking for the password (401)" ;;
esac
http=$(curl -sS -o /dev/null -m 10 -w '%{http_code} %{redirect_url}' "http://$host/" 2>/dev/null || true)
case $http in
30[1278]" https://$host/"*) ;;
*) fail "http://$host/ answers \"$http\" instead of redirecting to https" ;;
esac
health=$(status "https://$host/health" --netrc-file "$work/netrc")
[ "$health" = 200 ] || fail "https://$host/health with the password answers $health instead of 200"
echo "deploy.sh: https://$host asks for the password, http redirects to https, and /health answers behind it"

# How full the data volume is (#1262). A warning, never a failure, so a deploy
# can still bring a fix. Only the numbers are printed, never the body.
storage=$(curl -sS -m 10 --netrc-file "$work/netrc" "https://$host/health/storage" 2>/dev/null || true)
percent=$(printf '%s' "$storage" | sed -n 's/.*"percent":\([0-9.]*\).*/\1/p')
database=$(printf '%s' "$storage" | sed -n 's/.*"database_bytes":\([0-9]*\).*/\1/p')
case $storage in
*'"status":"ok"'*) echo "deploy.sh: the data volume is $percent% full, and the database uses $((${database:-0} / 1048576)) MiB" ;;
*'"status":"full"'*) echo "deploy.sh: warning: the data volume is $percent% full; free space before it fills, see Limits in docs/deployment/README.md" >&2 ;;
*) echo "deploy.sh: warning: https://$host/health/storage did not report the storage use" >&2 ;;
esac

# The UI's temporary check user must never authenticate an upload.
uplink=$(status "https://$host/uplink/")
[ "$uplink" = 401 ] || fail "https://$host/uplink/ answers $uplink without a password instead of 401"
uplink_ui=$(status "https://$host/uplink/" --netrc-file "$work/netrc")
[ "$uplink_ui" = 401 ] || fail "https://$host/uplink/ with the UI's password answers $uplink_ui instead of 401"
echo "deploy.sh: https://$host/uplink/ asks for its own password and refuses the UI's user"
