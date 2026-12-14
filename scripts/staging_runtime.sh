#!/bin/sh
# Read-only allowlist. No Secret, environment, manifest, log or response output.
set -eu
umask 077
output=${1:-reports/status/runtime-before.json}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
kc() { kubectl --context "${KUBE_CONTEXT:-}" --namespace "${POD_NAMESPACE:-tddc88-2026-company1}" --request-timeout=5s "$@" 2>/dev/null; }
kc get pod staging-app-0 -o 'jsonpath={.metadata.uid}{"\n"}{.metadata.labels.controller-revision-hash}{"\n"}{.spec.containers[?(@.name=="api")].image}{"\n"}{.status.containerStatuses[?(@.name=="api")].imageID}{"\n"}{.status.containerStatuses[?(@.name=="api")].ready}{"\n"}{.status.conditions[?(@.type=="Ready")].status}{"\n"}' >"$work/runtime" || true
kc get statefulset staging-app -o 'jsonpath={.status.currentRevision}{"\n"}{.status.updateRevision}{"\n"}{.status.readyReplicas}{"\n"}{.status.updatedReplicas}{"\n"}' >>"$work/runtime" || true
runtime_json=null
if [ "$(wc -l <"$work/runtime" | tr -d ' ')" = 10 ]; then
  uid=$(sed -n '1p' "$work/runtime")
  revision=$(sed -n '2p' "$work/runtime")
  image=$(sed -n '3p' "$work/runtime")
  image_id=$(sed -n '4p' "$work/runtime")
  api_ready=$(sed -n '5p' "$work/runtime")
  pod_ready=$(sed -n '6p' "$work/runtime")
  current=$(sed -n '7p' "$work/runtime")
  updated=$(sed -n '8p' "$work/runtime")
  ready=$(sed -n '9p' "$work/runtime")
  replicas=$(sed -n '10p' "$work/runtime")
  if printf '%s\n' "$uid" "$revision" | grep -Eqv '^[a-zA-Z0-9-]+$'; then
    :
  elif printf '%s\n' "$image" "$image_id" | grep -Eqv '^[a-zA-Z0-9./:_@-]+$'; then
    :
  elif [ "$api_ready/$pod_ready/$ready/$replicas" = 'true/True/1/1' ] && [ "$revision" = "$current" ] && [ "$current" = "$updated" ] && printf '%s' "$image" | grep -Eq '@sha256:[a-f0-9]{64}$' && printf '%s' "$image_id" | grep -Eq 'sha256:[a-f0-9]{64}$'; then
    runtime_json=$(printf '{"podUID":"%s","revision":"%s","imageRef":"%s","imageID":"%s","ready":true,"stable":true}' "$uid" "$revision" "$image" "$image_id")
  fi
fi
job=${CI_JOB_ID:-0}
case $job in ''|*[!0-9]*) job=0 ;; esac
pipeline=${CI_PIPELINE_ID:-0}
case $pipeline in ''|*[!0-9]*) pipeline=0 ;; esac
namespace=${POD_NAMESPACE:-tddc88-2026-company1}
case $namespace in ''|*[!a-zA-Z0-9-]*) namespace=unknown ;; esac
mkdir -p "$(dirname "$output")"
printf '{"schemaVersion":1,"environment":"staging","namespace":"%s","pipelineId":"%s","checkedAt":"%s","jobId":"%s","runtime":%s}\n' "$namespace" "$pipeline" "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$job" "$runtime_json" >"$output"
echo 'staging_runtime.sh: wrote allowlisted runtime metadata'
