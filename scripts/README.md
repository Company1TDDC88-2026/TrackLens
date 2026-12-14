# Scripts

Run commands from the repository root.

## Python jobs

[.gitlab-ci.yml](../.gitlab-ci.yml) includes [test.yml](test.yml).
This file specifies Python and Playwright jobs. Level 2 provisions PostgreSQL for
database/API tests and runs UI mocks. Level 3 provisions isolated services and
synthetic video for MRs targeting `main` and for pushes to `main`, including one
60-second smoke replay.
AI and Level 4 placeholders remain disabled. `deploy-staging` deploys
application-changing push pipelines on `main` to staging.

Use [Python checks](../tests/README.md#python-checks),
[Browser checks](../tests/README.md#browser-checks), and
[Replay](../tests/README.md#replay) for commands, and [Reports](../tests/README.md#reports) for artifacts.

## Pipeline scope

Application jobs share the `application-paths` list in `test.yml`. The map is
conservative: a change in a runtime or automation tree runs the full application
checks, even when that file is a nested README or documentation-build helper.

| Inputs | Why they require application checks |
| --- | --- |
| `src/**`, `config/**`, `pyproject.toml`, `alembic.ini` | Python and frontend code, dependencies/lockfiles, camera/statistics settings, migrations and status-page assets |
| `Dockerfile`, `.dockerignore` | Image recipe and build context; the image copies Python/frontend source, `config`, `pyproject.toml` and `alembic.ini` |
| `tests/**` | Every test level, browser configuration/dependencies, runners and test data, including documentation smoke tests |
| `deployment/**`, `docker-compose.yml`, `.env.example` | Cluster resources, local services and runtime configuration |
| `.gitlab-ci.yml`, `.gitlab/**`, `scripts/**` | CI definitions and helpers, image verification, deployment, reports and documentation automation |
| `.gitignore`, `.gitattributes` | Repository/build input handling |
| `docs/**`, root `*.md` such as `README.md` and `changelog.md` | Documentation-only inputs: documentation build/smoke checks, secret detection and the status snapshot |

The application set runs Python unit/lint/syntax, issue checks on issue-prefixed
branches, Level 2 Python/UI checks, status-page UI checks, manifest rendering,
image build and image smoke. The frontend jobs use the rules in `scripts/test.yml`. Level 3
additionally runs for MRs targeting the default branch and default-branch
pipelines. Mixed documentation/application
changes run both sets. Documentation automation and CI edits retain the full
application verification. Secret detection remains enabled in MR pipelines.

On documentation-only pushes to `main`, `build`, `image-smoke` and
`deploy-staging` are absent together. On application changes, `image-smoke` needs
`build`, deployment needs both, and build still waits for all preceding test
stages. Application failures remain mandatory gates. Optional Pages publishing
and the manual cluster diagnostic retain their existing availability.

GitLab compares MR changes with the target branch and pushes to `main` with the
previous commit. In particular, a push to `main` does not compare `main` with
itself. A push to any other branch starts no pipeline: `workflow` leaves branch
verification to the MR pipeline, also before the MR exists. Sources without a
push diff (manual/API/scheduled branch pipelines) conservatively run application
checks; manual branch pipelines also run documentation checks. Tags remain
excluded by `workflow`. See [GitLab's changes rules](https://docs.gitlab.com/ci/yaml/#ruleschanges).

The `deploy-status` job uses the same rules decision to label deliberately absent
application reports **Not required**. Missing or invalid required reports stay
visible, including an absent UI shard. Reduced-scope pipelines cannot become
full-suite sprint baselines. It waits for all earlier stages and downloads their
uniquely named artifacts without requiring jobs omitted by the rules.

Run the dependency-free rule contract and MR/main/branch scenarios with:

```sh
python -m pytest tests/python/level1/verification/test_pipeline_rules.py
```

The scenarios cover docs, code, mixed edits, dependency files, Docker and CI,
required `needs` producers and every tracked input's classification. New inputs
must be added to the map before treating them as documentation-only. This local
contract supports only the rule syntax used here and fails on unsupported
syntax; validate the complete included YAML with GitLab CI Lint as well.

### Frontend test selection

- Changes under `tests/frontend/fast/` alone run Vitest through `ui-fast-test`.
- In a detached merge request pipeline, changes to Level 2 spec files alone run
  those browser specs. An affected feature listed in `select-ui-tests.mjs` runs
  its specs and six shared user flows, alongside Vitest. Multiple mapped changes
  run the union. The first browser job runs the selection, and the second
  finishes before installing dependencies. Both jobs use the same selection
  artifact from the Level 1 job.
- Shared inputs, removed files, unfamiliar paths in a browser-triggering MR
  and unavailable diffs run the full suite. Merged-results pipelines and
  relevant default-branch push pipelines also run the full suite before deploy.
  A deleted spec runs the full remaining suite. Manual and scheduled pipelines
  retain full verification except when explicitly configured for reports only.

Maintain the feature-to-spec map when feature inputs move or gain shared
dependencies. The sharding test checks that the shared flow entries resolve
and the selected files keep their complete Playwright coverage.

## Development overview diagnostics

`deploy_status.py` builds the independent static overview. Its `--publish` mode
uses `status_publication.py` under the Pages resource group to restore retained
history, validate report freshness and publish atomically. `sprint_status.py`
keeps explicit baseline/scope and dated changes. `deployment_details.py` reads
the capability/system/issue-annotation register and optional metadata.

The default-branch read-only chain is `staging_runtime.sh` before the HTTP probe,
`operational_status.py`, then `staging_runtime.sh` again. Only allowlisted runtime
identity and bounded endpoint status/JSON-shape observations leave those jobs.
`status_transport.py` implements bounded HTTPS reads and artifact redirects that
drop credentials across origins. No browser credentials or live browser API calls
are used.

A default-branch **schedule** with `DEPLOY_STATUS_HEALTH_ONLY=true` runs only this
three-job chain and Pages publishing, preserving the latest test snapshot. It
does not run the general build/test/deploy/docs jobs or secret detection. Other
schedule sources retain the conservative normal pipeline behaviour. See the
[overview guide](../docs/deployment/deploy-status.md#owner-configuration-and-schedule)
for masked variables, private Pages/API permissions, retained-artifact recovery
and exact owner activation steps. A local read-only probe can be run with
`python scripts/operational_status.py`; without CI/runtime proof its version stays
unknown. It writes `reports/status/health.json`, never credentials or response bodies.

## Nightly quality report

[nightly.yml](nightly.yml) holds the report-only nightly pipeline (#420). With
`NIGHTLY=true` (the 02:00 default-branch schedule, or *Run pipeline* to try it on
a branch) only the nightly jobs (`nightly` matrix, `nightly-performance`,
`nightly-checks`) and `nightly-report` run; every other job
has a `NIGHTLY` guard and secret detection is off, as for the health-only
schedule. These jobs may fail without failing the pipeline, and the nightly
pipeline is never a merge gate. A new suite is a folder under
`tests/python/nightly/` and its name in the `SUITE` matrix list; see
[Nightly](../tests/README.md#nightly). `nightly-checks` runs the Level 1 tests
marked `nightly`, checks of the nightly test data (#1193).

`nightly_report.py` collects `reports/nightly/<suite>.json` into
`reports/nightly/nightly.json` and `quality-report.md`. The expected suites are the
folders under `tests/python/nightly/`, so a suite without results is reported as
missing. A suite that would take the report over 300 measurements is left out
as `too_many` (#1307). Run it locally after the nightly tests with
`python scripts/nightly_report.py`. Only the scheduled default-branch run lets
`deploy-status-pages` add the report to the status page; see the
[overview guide](../docs/deployment/deploy-status.md#nightly-quality).

## New scripts

- Use a name that identifies the task.
- Use one script for each task.
- Add instructions to this file.
- Make sure that the script also works outside GitLab.
- Do not put passwords, API keys, or tokens in scripts.

## Deployment

`deploy.sh` renders and checks the Kubernetes manifests in `deployment/k8s/`
and, in the deploy job, applies them. Staging is the only environment. To
check the manifests locally with fictional values, with kubectl installed:

```sh
sh scripts/deploy.sh render staging
```

`sh scripts/deploy.sh apply staging` deploys. It needs the deploy job's CI
variables and cluster access, so it runs only in `deploy-staging`. See
[Deployment to the course cluster](../docs/deployment/README.md#deployment-to-the-course-cluster-186).

## Documentation PDFs

Run `sh scripts/build-docs.sh` from the repository root with Git, Pandoc, and a LaTeX PDF engine installed.
CI uses `pandoc/latex:3.6` and installs Git in the job.
Fetch tags first with `git fetch --tags`; the local script uses the tags already available locally.

Each `docs/<name>/00-index.md` starts with YAML front matter containing a plain or quoted `document_id` using letters, digits, underscores, or hyphens.
The index is read first, followed by the remaining top-level `.md` files in filename order (C locale).
Use numbered chapter filenames.
Folders without `00-index.md` are skipped; no eligible documents is an error.
Image resources are searched in the original document folder, repository root, and `assets/`.

Place this block where the revision table belongs:

```markdown
::: revision-table
:::
```

The entire block is replaced with rows from annotated `<lowercase document_id>-v<version>` tags.
Rows are ordered by the committer date of the tagged commit and contain the version suffix, that date (`YYYY-MM-DD`), tagger name, and first annotation line.
Lightweight tags and tags for other documents are ignored.
No matching tags produces a header-only table.

PDFs are written to `public/<name>.pdf`, with a table of contents and numbered sections.
Temporary files are cleaned up; source documents and unrelated files under `build/` or `public/` are preserved.
Existing PDFs for the selected documents are overwritten after all builds succeed.
Other old PDFs in a local `public/` folder are not removed; consult the current document names when collecting output.

The docs job starts independently of Python checks, fetches full history and tags, and exposes `public/` as downloadable job artifacts.
It runs for documentation/build-configuration changes in branch and MR pipelines and for manually started branch pipelines.
Tag pipelines remain excluded.
For release steps, see [the documentation guide](../docs/guidelines/Routines-documentation-markdown-EN.md#step-8--release).
Draft stamps and diagram rendering are not implemented by this script.

The repository includes `docs/testing/00-index.md`, so the testing guide builds immediately as `public/testing.pdf`.
Additional document folders opt in by adding their own index and metadata; no pipeline changes are needed.
Documents without release tags build with a header-only revision table.

The docs job also runs `sh tests/docs/build-smoke.sh` using real Pandoc and LaTeX.
This test builds fictional documents with two annotated tags in a temporary local repository.
It publishes `reports/docs-smoke/revision-table.pdf` and `expected-tags.tsv` separately from project PDFs.
No tags are created in the project repository or pushed to GitLab.
Inspect the test PDF against the TSV, including the literal pipe in the second annotation.
