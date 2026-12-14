# 0011. Deployment topology and environments

**Status:** Accepted, 2026-10-09 (proposed 2026-10-08; environments revised for #202, 2026-10-09)
**Deciders:** Prithvi Raj A (Architect), Isak Mattsson (infrastructure owner)
**Requirements:** SC-012, SC-013

## Context

The system runs as several processes from one image (#185): the records
follower, the watcher, the loader, the clip service and the Query API, plus
capture and the video buffer when a camera is connected. They hand data to each
other through files on one disk ([ADR 0009], [ADR 0010]). Two of them must
never run twice: the records follower holds a lock file per camera
([ADR 0009]) and exactly one loader writes to an event store ([ADR 0007]).
Events go to PostgreSQL.

#186 deploys the system to the LiU course Kubernetes cluster. Every `main`
pipeline is to reach a staging environment, and production is to get exactly
the image that staging ran, after an approval. The operator UI has no login of
its own, the cluster is shared with other course groups, and stored video is
personal data (SC-012, SC-013).

The course provides one namespace, `tddc88-2026-company1`, and one agent
access for the project, which is not limited per environment (#202).

## Decision

- **One pod for the app.** A StatefulSet `app` with one replica runs every
  process as its own container in the pod `app-0`, with migrations
  (`alembic upgrade head`) as an init container. The pod's containers share
  one volume, so the file handovers work as on one computer. Kubernetes never
  creates a second `app-0` while one exists, so no writer runs twice. The pod
  management policy is `Parallel`, so a later deployment can replace a pod that
  never became ready. With one replica that does not weaken the guarantee.
- **A shared process namespace in the app pod.** Only the buffer and the API
  handle SIGTERM themselves, and Linux ignores SIGTERM for a container's PID 1
  without a handler. With `shareProcessNamespace`, the pause container is PID 1,
  so every process stops at once instead of being killed after the grace period.
- **PostgreSQL in its own StatefulSet**, with its own volume, so the app
  restarts without restarting the database.
- **The video buffer is not kept.** It is an `emptyDir` that goes with the pod;
  only clips are stored on the volume.
- **Two environments in one namespace.** Staging gets every `main` pipeline.
  Production gets the same image digest (`IMAGE_REF`) from the same pipeline,
  started by hand and approved in the protected GitLab environment
  `production`. Every object's name starts with its environment
  (`staging-app`, `production-postgres`), and the label
  `app.kubernetes.io/instance` (`company1-staging`, `company1-production`) is
  on every object and in every selector. Each environment therefore has its
  own app pod, PostgreSQL, volumes, ConfigMaps and Secrets, and its Services
  and NetworkPolicies select only its own pods. The deploy script checks the
  render for this before it changes the cluster.
- **Access.** Only an HTTPS Ingress with basic auth reaches the app.
  NetworkPolicies let only the ingress controller reach the app and only the
  app reach PostgreSQL. Secrets come from protected, environment-scoped CI
  variables.
- **The camera is optional.** Capture and the buffer are a separate component
  that only production may include, once the cluster can reach the camera.
  Staging never connects to it.

## Consequences

- The app is down during every rollout, for the few seconds the new pod takes
  plus any migrations. The processes cannot be scaled or placed apart.
- Rolling back works only to an image with the same database migrations,
  because an older `migrate` fails on a newer schema.
- Every container in the app pod can read the other processes' environment and
  command line. That includes the database password and, with the camera, the
  RTSP address with the camera's credentials. The pod is the trust boundary;
  all its containers run the same image as the same user.
- Staging deploys only from `main`, so it cannot test a merge request before the
  merge, and Level 4 cannot run against it per merge request.
- Both environments' CI jobs have the same access to the namespace, so
  `deploy-staging` can change production. Names, labels and NetworkPolicies
  keep the environments' traffic and data apart; they are no access boundary.
  Production depends on review of what reaches `main`, and the protected
  environment guards only the `deploy-production` job.
- Both environments share the namespace's quota.
- The environment label is in the StatefulSets' immutable selectors: changing
  it means deleting the StatefulSets with `--cascade=orphan` and deploying again.
- The deployment depends on the course cluster: the agent's permissions in the
  namespace, an ingress controller that honours the basic-auth settings, and
  enforced NetworkPolicies. `docs/deployment/README.md` lists the assumptions.
- A pod must never be force-deleted, or Kubernetes could start a second one
  while the first still runs.

## Alternatives considered

- **A Deployment with the Recreate strategy.** It can start the new pod while
  a deleted pod is still terminating, so two writers could overlap.
- **One pod per process.** Every pod would need the same volume, which needs a
  ReadWriteMany storage class, and the writers would need another way to stay
  single.
- **An init process (tini) or SIGTERM handlers in the code** instead of a
  shared process namespace. That keeps the containers apart but changes the
  image or every process; it can replace the shared namespace later.
- **Staging per merge request.** The agent's access is limited to protected
  branches, so merge request pipelines cannot deploy.
- **One namespace per environment, with access limited per environment**
  (the first version of this decision). A staging job could then not change
  production. The course provides only one namespace and one access for the
  project (#202). It becomes possible if the course adds a namespace and
  environment-scoped access.

## Update 2026-10-09

Accepted. The state of the deployment on this date:

- Staging is deployed by the `main` pipeline, and its pods are ready. Its
  address answers 404 over HTTP and HTTPS. The cause is not confirmed; a
  mismatch with the cluster's ingress controller is the leading explanation
  (#203).
- #203 proposes to move the password check from the Ingress into a proxy
  container in the app pod. That would change the "Access" point of this
  decision and the statement that all containers of the pod run the same
  image. If it is done, this record is updated in the same merge request, as
  #203 states.
- Production is not deployed. #203 records a storage quota of 10Gi for the
  namespace, and production's two volumes request 15Gi.
- The pod does not start the statistical run. Issue #201 asks for that
  container and was set to Done on 9 October 2026, but no manifest on `main`
  contains it. Decided on 12 October 2026: it becomes one more container of
  the app pod, and its settings and baselines are kept on the `data` volume,
  under `DETECTOR_CONFIG_DIR` and `BASELINE_DIR` (ADR 0014, ADR 0015), which
  answers the first criterion of #200. This fits the decision above: one more
  process that hands over through files on the shared disk.
- The camera config names the camera by a private address, `192.168.0.95`.
  Whether the cluster can reach it is not established
  (`docs/deployment/README.md`), so today capture and the video buffer run
  only on a computer on the camera's network.

## Update 2026-10-14

Decided by the infrastructure owner on 14 October 2026 (#316): **staging is
the only environment**, and production will never be used. Axis receives the
code through Git and runs the system on their own machines, so no environment
on the course cluster is handed over to them.

- The production overlay, the `deploy-production` job and the camera
  component are removed. `scripts/deploy.sh` deploys only staging and refuses
  a render that contains capture or the video buffer, so the cluster never
  connects to the camera. Live-camera work runs on a computer on the camera's
  network.
- The rest of the decision stands: one app pod, PostgreSQL in its own
  StatefulSet, the video buffer not kept, and access only through the
  Ingress. The points about two environments and the optional camera no
  longer apply, and neither do the consequences about one environment's CI
  job changing the other and sharing the quota with it.
- Staging keeps its name prefix `staging-` and its label
  `app.kubernetes.io/instance=company1-staging`. They are in the object names,
  the volume claim names and the StatefulSets' immutable selectors, so
  removing them would delete the StatefulSets and start staging on new, empty
  volumes.

## Update 2026-10-15

Decided by the architect and the infrastructure owner on 14 October 2026
(#332), after a probe of the cluster's Ingress (#331). The probe found that
the cluster's Traefik serves the class `nginx-public`, ignores the ingress-nginx
annotations for basic auth and the HTTPS redirect (an Ingress with them is
public, also over plain HTTP), and that **the cluster does not enforce
NetworkPolicies**: any pod in the shared cluster can reach our pods.

This changes the "Access" point of the decision:

- **The password is asked in the app pod.** A proxy container (nginx,
  `nginxinc/nginx-unprivileged`, pinned by digest) is the only way to the
  Query API. It redirects plain HTTP to HTTPS before it asks for a password, so
  a password never travels unencrypted, then checks basic auth and forwards to
  the API without the password. The Ingress (class `nginx-public`) sends all
  traffic to the proxy.
- **The API listens only on `127.0.0.1` in the pod**, so a pod elsewhere in the
  cluster cannot bypass the password. The kubelet checks the API with a command
  inside its container and the proxy on a health port of its own; `/health` is
  not opened to the outside.
- **PostgreSQL is protected by its password alone.** The proxy does not cover
  it, and the NetworkPolicy that admits only the app is not enforced.
  `scripts/deploy.sh` refuses a `POSTGRES_PASSWORD` shorter than 32
  characters. The NetworkPolicies stay for the day the cluster enforces them.
- **Salted hashes only.** `scripts/deploy.sh` refuses password-file lines
  without a salted hash (bcrypt, SHA-crypt or apr1).
- **Every deploy checks the address.** After the rollout, `scripts/deploy.sh`
  checks that HTTPS without a password answers 401, that HTTP redirects to
  HTTPS, and that `/health` answers 200 with the password of a check user it
  creates with a new random password each time. It prints no credentials.

Consequences: the statement under Consequences that all containers of the pod
run the same image no longer holds; the proxy runs its own image, as its own
user. The proxy's image comes from Docker Hub, like PostgreSQL's, until both
are mirrored into the project registry (#333). The pod uses 10m CPU and 16 MiB
of memory more.

## Update 2026-11-03

Since LiU IT's fix of 2 November 2026 the course cluster enforces
NetworkPolicies, which the probe of 14 October (#331) found it did not. The
`app` policy admitted only pods, so the cluster's ingress could no longer reach
the password proxy: the staging address gave no response, and `deploy-staging`
failed at its address check. #405, merged on 4 November 2026, lets every source
reach the proxy's port and keeps the `postgres` policy, which admits only the
app pod; the first deploy after it passed the address check. The proxy still
asks for the password, and PostgreSQL keeps its own long password, so the points
of the update of 2026-10-15 hold, except that PostgreSQL no longer relies on its
password alone.

## Update 2026-11-16

Decided with Isak Mattsson for FR-183 (#711, ADR 0020). Staging receives the
lab computer's uploads:

- The app pod gets three containers: `receiver`, `man-down` and
  `frame-rules`. It also gets a `frames` emptyDir of 512Mi.
- A second proxy location, `/uplink/`, has its own password from a fourth
  Secret, built from the CI variable `UPLINK_BASIC_AUTH_B64`.
- Every container gets explicit `ephemeral-storage` requests and limits, and
  the namespace stays within its 4 GiB memory quota.
- Staging still never connects to a camera or to the lab computer, and
  `deploy.sh` still refuses capture and the video buffer there.
- The size of the `data` volume is open (ADR 0020, decision 8).

[ADR 0007]: 0007-single-loader.md
[ADR 0009]: 0009-track-completed-records-as-files.md
[ADR 0010]: 0010-forbidden-movement-rules-as-json-files.md
