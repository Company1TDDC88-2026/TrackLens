# kubectl stub

Stands in for the cluster and Kustomize in the `scripts/deploy.sh` tests
(`tests/python/level1/deployment/`), so they run without kubectl or a cluster.

- `kubectl`: put this folder first on `PATH`. It logs each call's arguments to
  `$STUB_LOG`, prints `$STUB_RENDER` for `kubectl kustomize` and copies the
  generated `kustomization.yaml` to `$STUB_KUSTOMIZATION` (and the password
  file to `$STUB_AUTH`, and every generated file to `$STUB_WORK_COPY`, when
  set). `STUB_LEFTOVERS`
  (the objects `get --ignore-not-found` finds), `STUB_GET`, `STUB_DRY_RUN`,
  `STUB_APPLY` and `STUB_ROLLOUT` set its answers. `STUB_APP_ROLLOUT` fails
  only the application rollout, after PostgreSQL succeeds.
- `render.yaml`: a minimal render with placeholders the test fills in,
  including definitions of all four generated Secrets.
- `render-uplink-secret.yaml`: the fourth Secret, `uplink-basic-auth` (#711).
  Its document and the proxy's reference to it are included in `render.yaml`.
- `secrets.tsv`, `secrets-live.tsv`, `secrets-after.tsv`, `secrets-next.tsv`:
  fictional Secret names and instance labels. `-` means unlabelled.
  `secrets.tsv` starts at the 20-Secret quota; the others describe live,
  cleaned and next-deploy inventories. The cleaned and next-deploy inventories
  include the new uplink Secret; the starting inventories model an upgrade
  from the three-Secret deployment. `secrets-uplink.tsv` holds the current
  four Secrets and a stale uplink Secret (#711). The test copies one into
  `$STUB_SECRETS`.
  The stub filters the inventory for staging, models Secret creation during
  apply and removal during delete, and enforces `$STUB_SECRET_LIMIT` when set.
  `STUB_SECRETS_FAIL` and `STUB_DELETE` inject list and deletion failures.
- `used-statefulsets.txt`, `used-pods.txt`: fictional live Secret references
  that deliberately differ, as after an interrupted rollout. The test copies
  these to `$STUB_USED_STATEFULSETS` and `$STUB_USED_PODS`. A successful app
  rollout switches both to the current render; `STUB_USED_FAIL` fails the read.
- `curl`, `openssl`, `sleep`: for the check after a deploy (#332). `curl` logs
  its arguments to `$STUB_CURL_LOG`, copies the netrc file it gets to
  `$STUB_NETRC` and answers from `STUB_HTTPS`, `STUB_HTTP` and `STUB_HEALTH`,
  and for `/uplink/` (#711) from `STUB_UPLINK` and `STUB_UPLINK_CHECK`.
  For `/health/storage` (#1262) it prints the file `STUB_STORAGE`, by default
  `health-storage.json`.
  `openssl` prints `$STUB_CHECK_PASSWORD` and a fixed SHA-crypt line, because
  macOS's LibreSSL has no `passwd -6`. `sleep` returns at once.
- `health-storage.json`, `health-storage-full.json`: fictional
  `GET /health/storage` answers for a 5Gi volume, at 20.3% (`ok`) and at 85%
  (`full`) (#1262).

The `manifests-render` CI job checks the real manifests with the real Kustomize.
