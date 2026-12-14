# 0012. Kustomize for the Kubernetes manifests

**Status:** Accepted, 2026-10-09
**Deciders:** Prithvi Raj A (Architect), Isak Mattsson (infrastructure owner)
**Requirements:** None directly; it carries out [ADR 0011] (SC-012, SC-013)

## Context

#186 deploys the same system to two environments, staging and production
([ADR 0011]). They share a namespace, so every name and selector must belong
to one environment (#202). They differ in host and volume sizes, and only
production may add the camera processes. The deploy job has to pin the image
digest the pipeline built and turn CI variables into Secrets without printing
them. Pods should restart when a Secret they use changes. The CI jobs already
use a pinned kubectl image.

## Decision

The manifests are plain YAML in `deployment/k8s/`, structured for Kustomize:

- `base/` holds everything both environments run.
- `overlays/staging/` and `overlays/production/` set the namespace, host and
  sizes.
- `components/camera/` adds capture and the video buffer; an overlay lists it to
  enable the camera.

`scripts/deploy.sh` writes a temporary parent kustomization over an overlay.
It pins `IMAGE_REF` with `images:` and creates the Secrets with
`secretGenerator` from files written from the CI variables. It adds the
environment's name with `namePrefix` and its label with `labels` and
`includeSelectors`, so they cover the generated Secrets too. It then renders,
checks and applies the result with `kubectl`.

## Consequences

- No new tool: Kustomize is built into kubectl, so the existing pinned image
  renders and applies the manifests, and anyone with kubectl can render them
  locally.
- Generated Secrets and ConfigMaps get a hash of their contents in their name,
  so a changed value restarts exactly the pods that use it.
- Kustomize renames those references only within one namespace. The parent
  kustomization therefore sets the namespace, and `deploy.sh` refuses a render
  that still has an unhashed reference.
- Kustomize prefixes the references it knows: StatefulSet `serviceName`, the
  Ingress backend, ConfigMap and Secret references, and the ingress-nginx
  `auth-secret` annotation (checked with Kustomize 5.8.1). The basic-auth
  Secret keeps a fixed name in each environment, without a hash; the ingress
  controller reloads it.
- Kustomize does not rename a name inside a value. `deploy.sh` therefore sets
  `DATABASE_URL`'s host itself and checks it in the render.
- Old hashed Secrets stay in the namespace after a rotation until someone
  deletes them.
- The manifests stay readable YAML without templates; overlays change them only
  through patches.

## Alternatives considered

- **Helm.** Templates and releases, but an extra binary in the CI image and
  templating that the two small environments do not need.
- **`envsubst` or `sed` over YAML.** No extra tool either, but no hashed names,
  so pods would not restart when a Secret changes, and no structure for the
  optional camera.
- **A GitOps controller** (Flux or Argo CD) in the cluster. The course
  owns the cluster and its agent, and the deploy jobs must report the rollout
  result in the pipeline.

## Update 2026-10-14

Staging is the only environment (#316, [ADR 0011] update of 2026-10-14). The
production overlay and the camera component are removed; `overlays/staging/`
is the only overlay. The decision itself, Kustomize with a parent
kustomization written by `scripts/deploy.sh`, is unchanged.

## Update 2026-10-27

The #371 cleanup supersedes the consequence that old hashed Secrets must be
deleted by hand. Before the server dry run, `deploy.sh` deletes staging-labelled
Secrets absent from both the incoming render and live StatefulSet/Pod
references. This frees quota while retaining a Pod's previous Secret during
an interrupted rollout. After both rollouts succeed, it deletes labelled
Secrets absent from the new render, before checking the public HTTP address.
An inventory read failure prevents deletion by that cleanup pass, and a failed
apply or rollout skips the final pass. Secret values are never printed.
Kustomize, hashed names and the existing deployment serialization remain.

[ADR 0011]: 0011-deployment-topology-and-environments.md
