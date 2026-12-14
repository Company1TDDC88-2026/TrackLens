# Development overview

The overview is independent of the TrackLens runtime. It records evidence from
one pipeline: the latest successful staging deployment (when API access allows
it), job status, test outcomes and the remaining expected failures grouped by
issue/component. Separate timestamped read-only probes record staging operations;
the browser makes no live requests. It also shows line/branch coverage when
measured, deployment ownership and open Bug-labelled issues.

## Open the page

In a pipeline, open the `deploy-status` job and download its artifact. Extract the
archive and open `deploy-status-site/index.html`. CSS, JavaScript and embedded
report data are local files; no web server or browser credentials are needed.
`summary.json` is the versioned machine-readable equivalent. This standalone
`deploy-status` artifact expires after one year; MR snapshots are artifacts only.
It contains the pipeline evidence and any explicitly supplied local history.
Automatic retained report history is merged by the separate Pages publisher,
so read Pages or the `deploy-status-pages` artifact for that accumulated history.
The Pages artifact/history and Pages deployment have explicit non-expiring
retention, subject to project-owner management.

For a local report, with the normal project test environment active:

```sh
python -m pytest tests/python --ignore=tests/python/level2 \
  --ignore=tests/python/level3 \
  --status-json=reports/status/python-unit.json
python scripts/deploy_status.py --output reports/deploy-status
```

Open `reports/deploy-status/index.html`. Missing integration/UI reports are
shown explicitly. Do not use this partial local run as a full-suite baseline.

The Level 1 `ui-fast-test` source uses `reports/ui-fast/junit.xml`. Its
test titles retain the issue tags and appear under the frontend component.
On changes outside the frontend input list, CI marks this source and both
mocked browser shards as not required.

## Reports and interpretation

The landing view presents the same embedded report as a result ring, clickable
outcome counts, pending issue previews and a four-level evidence strip. Selecting
an outcome clears previous search/component filters and opens that outcome in
the existing test list. Selecting a pending issue filters its evidence and opens
the issue group. Shared tests still count once in totals. The preview shows up to
three issues, unexpected outcomes first; it does not assign release priority.
Tests without an issue remain accessible through a separate link.

The feature verification map shows passed / selected checks for each registered
feature. The denominator includes both observed selected checks and explicitly
missing checks; missing evidence uses a hatched bar. These are representative
checks, not full requirements coverage or product completion. Development
declarations and version-bound staging verification remain separate. Pending
checks linked through the feature’s registered issues are counted separately
and link to those issue groups; they do not change the selected-check denominator.
The map summary counts feature areas with all selected checks passing, a recorded
staging pass for the observed version, and linked pending checks separately.
Selected evidence levels are listed per feature without inferring coverage of
other levels or the full feature. Quick filters show all areas, linked pending
checks, missing selected-check evidence or areas without a staging pass for the
observed version. Filter counts describe feature areas and can overlap; they are
not additional test totals. A failed or earlier-version staging record does not
count as a pass for that version. Pending counts remain unknown and that filter
is disabled when aggregate test outcomes are unavailable. Empty matches offer a
keyboard-accessible reset; filtering preserves expanded feature evidence.
Expand a feature block for original outcomes, missing check identities, requirements,
provenance and demo paths. Delivery details, sprint/history, system flow,
operations, coverage and source reports remain available below the landing view.
No new data source, report schema or external browser request is introduced.

- Python jobs keep JUnit and also export one uniquely named JSON under
  `reports/status/`. Parameterized cases retain their complete node IDs.
- The optional reporter in `tests/ci/status_report.py` exports the actual pytest
  outcome, issue markers and expected-failure reason. It does not export
  tracebacks, captured output or fixture values. Setup/teardown errors stay errors.
- Playwright Level 2 uses `ui/shard-1/ui-results.json` and
  `ui/shard-2/ui-results.json`; the replay uses `deployed-ui-results.json`.
  Full runs show both shard sources and count each test once.
  A selected MR run writes results from the first shard. The overview marks the
  successful second job as not required when it sees the selection artifact.
  A spec-only MR can likewise mark Vitest as not required.
  Sprint comparisons retain the logical `ui-level2-test` identity, including
  baselines captured before sharding. Missing tests become "removed" only when
  both shard reports are available without collection errors.
  Outside CI, a normal local `ui-results.json` remains supported as one UI
  source. Use `CI=true` when building an overview from local shard reports;
  CI never substitutes an unsharded report for the two required shard reports.
  Only the final attempt counts, with retry/flakiness information retained.
- `python-issue-test` runs with `--runxfail` and is a separate diagnostic; its
  results never contribute to totals.
- Documentation-only pipelines mark application reports **Not required**, with
  the reason from the same CI rules used by application jobs. Level 3 is also
  not required on feature-branch pushes, and both `ui-level2-test` shards are not
  required when an application change leaves the UI's inputs unchanged
  (`UI_CHECKS=not_required`) or touches only the fast-test inputs
  (`UI_BROWSER_CHECKS=not_required`). This differs from a required job whose
  report is missing, invalid or skipped. Counts stay unavailable when no tests
  ran, and a reduced-scope snapshot cannot be used as a full-suite sprint baseline.
- Missing, invalid, skipped and not-run results differ. Counts cover only
  available reports. A failed collection is shown in report availability.
- An unexpected pass stays XPASS, including pytest's strict XPASS failure.
- Levels 4 and 5 are explicitly not activated. Existing CI gates are unchanged.
- Job status and deployment metadata are optional enrichment. Missing API access
  does not prevent the test overview from being built. No live API calls occur
  in the browser. A snapshot captured during `.post` cannot claim final pipeline
  success. Follow the pipeline link for current progress.
- The staging digest comes from the build in the last successful deployment's
  pipeline, not the latest branch build. A missing/expired artifact leaves it
  unavailable. This is deployment history, not a check of the currently running pod.

## Job evidence without API access

A portable default `after_script` writes a fixed allowlist of job ID/name/stage,
status, URL, pipeline ID and commit to `reports/status/jobs/<job-id>.txt`. Job
artifacts carry these files to the overview, so the core pipeline view works
without an API token. Only matching pipeline/commit files are accepted; the
latest job ID wins for retries. Jobs with their own artifact configuration keep
it; Python, UI, build and docs artifacts explicitly retain the evidence. API
results, when available, also show jobs that were skipped before execution.

## GitLab API access

The CI job first uses `CI_JOB_TOKEN`. Whether it can list jobs, pipelines and
successful deployments depends on instance version and job-token permissions.
If needed, configure `DEPLOY_STATUS_READ_TOKEN` as a **masked, protected** project
CI variable with `read_api`, granting only the project access required to read
jobs, deployments and artifacts. Protected variables are absent from unprotected
MR pipelines; those snapshots may show unavailable metadata. Never put a token
in the repository or page. The builder exports only explicitly selected fields.

Pages predecessor lookup uses the deployment ledger's exact job ID and pipeline
ID, then the paginated `GET /projects/:id/pipelines/:pipeline_id/jobs` endpoint
with `include_retried=true`. It does not use `GET /projects/:id/jobs/:job_id` or
an additional singular pipeline lookup. Including retries keeps an earlier
successful Pages job visible when a later retry has failed. The exact ledger job
must match once; selecting another job with the same name is not permitted.

GitLab's [fine-grained job-token permissions](https://docs.gitlab.com/ci/jobs/fine_grained_permissions/#jobs-endpoints)
include pipeline-job listing under `READ_JOBS`; the
[general job-token access matrix](https://docs.gitlab.com/ci/jobs/ci_job_token/#job-token-access)
is narrower. Effective access still depends on the instance and token
configuration. Replacing the incompatible singular route does not grant any new
permissions or guarantee that every `CI_JOB_TOKEN` can read the required API.

## Optional GitLab Pages

The separate `deploy-status-pages` job is disabled by default. An owner must
confirm Pages availability on the LiU instance and restrict Pages access to
project members before setting `DEPLOY_STATUS_PAGES=true`. Existing Pages
installations must retain private access and grant the publisher read access to
the previous Pages deployment and its artifacts. Verify these permissions as the
project owner before enabling the health-only schedule.

Pages publishes `status-public/`, separate from the documentation job's `public/`.
Only default-branch pipelines publish. A resource group serializes publication;
inside that lock a read of default-branch pipelines rejects an older report
when a newer pipeline actually contains the report job. Health-only schedules
do not supersede a pending normal report. The incoming report's pipeline and
commit must match its publishing job. API denial also refuses
publication rather than allowing an unverified snapshot to overwrite the page.
These checks require pipeline/job/deployment-list and artifact-read permissions. The optional
Pages job allows failure, so publishing cannot turn application failures green
or block the application's existing deployment gates.

The page displays the capture time and age. Canceled pipelines, infrastructure
failures or a failed report job can leave a previous snapshot visible; always
check its timestamp. No token or cluster credentials are included in the site.

## Extension points

`summary.json` has `schemaVersion: 1`, `pipeline`, `deployment`, `sources`,
`counts`, `tests`, `issueChecks`, `disabledLevels`, `sprint`, `coverage`, `contact`, `operations` and `notices`. The frontend reads
only this format. Additional data sources should be normalized in
`scripts/deploy_status.py`, without changing the existing test classification.

Schema 1 also permits the additive `features`, `issueMetadata`, `system` and `history`
sections. Existing field names, test outcomes and baseline semantics are retained;
older schema-1 reports without these additions remain supported. Consumers must
treat absent additions as unknown, rather than as empty or successful evidence.

Evidence records use `state`, `reason` and `provenance`. The provenance fields are
always present: `source` identifies the actual report, API/job or versioned config;
`observedAt` is a timezone-aware evidence timestamp; `commit` and `environment`
identify the version and environment checked. Missing values are JSON `null`.
The overview's `generatedAt` is its build time and never substitutes for a
measurement timestamp. Invalid or timezone-less report timestamps become `null`
without discarding otherwise valid legacy outcomes. CI tests have no implied
staging environment. Playwright reports without commit metadata have a `null`
commit, even when the enclosing pipeline has a known commit.

- `sources`, `tests`, `issueChecks` and `coverage` carry `provenance`. New pytest
  reports include `generatedAt`; older reports keep their outcomes with unknown
  measurement time. Playwright uses its report's `stats.startTime` when supplied.
- `features` reads the explicit capability register described below. An absent
  register has `state: "unknown"`; a malformed register has `state: "invalid"`.
  Passing selected checks does not establish a completed or deployed feature.
- `issueMetadata` contains the issue IDs observed in aggregate tests. Each item's
  `title`, `owner`, tracker `issueState` and `url` come from optional GitLab
  enrichment (`--gitlab`); unavailable fields remain `null`. `impact` and
  `nextStep` remain `null` without an explicit source. Per-issue `metadata`
  evidence identifies the actual API request and observation time; `testSources`
  only establishes where the issue reference was observed. A closed tracker
  issue does not establish completion, deployment or staging verification.
- `sprint.evidence` records the baseline config, capture time and baseline commit.
  The legacy sprint `state` still distinguishes not configured, invalid and
  available. `history` has `state: "unknown"` and `entries: []` until explicit
  dated history is available; the current snapshot is not invented history.
- `operations.health.checks` contains separate `api`, `database`, `access` and `flow`
  records. Deployment-trace checks have `scope: "deployment"` and use their own
  deployment commit/environment/time, independently of the newer pipeline.
  Historical passed checks require the authenticated success marker and complete
  staging provenance; current checks use the bracketing runtime proof below.
  Missing provenance remains `unknown`. The legacy aggregate
  `health.state` is retained for older consumers. Neither form claims current
  uptime or verifies a newly built commit against an older deployment's result.

The builder remains a standard-library-only adapter. `tests/ci/status_report.py`
produces pytest JSON; `scripts/deploy_status.py` normalizes reports and embeds
JSON in `src/deploy-status/index.html`; `deployment_details.py` reads optional
coverage, ownership and deployment evidence; `sprint_status.py` compares the
explicit baseline. `scripts/deploy-status.yml` builds the snapshot in `.post`,
then optionally publishes through the existing freshness-checked Pages job.
The browser reads only the embedded JSON and makes no authenticated API calls.

## Remaining work by issue

The page follows the operator's decision order: Current state → Features on
staging → Sprint/latest changes → Blockers/pending work → System flow →
Operations → Nightly quality → Technical details. The compact introduction and section navigation
lead to three summary cards: latest recorded deployment with version-bound MR
description when available, unexpected failures separately from expected/deferred
work and evidence gaps, and a recorded next step or explicit unknown. Available
reports with collection/runner errors also count as evidence gaps. Neither a
missing annotation nor an expected failure invents a release blocker.

Technical reports, coverage, pipeline jobs and rerun diagnostics are expandable.
Test-level explanations distinguish unit/static, contract/mock and integration
evidence from human staging acceptance; inactive Levels 4/5 remain explicit.
The skip link moves keyboard focus into the main content. Navigation, filters
and native details work by keyboard, with visible focus; status always includes
text as well as colour.

The work-ahead panel groups filtered tests by issue, with the issue's title,
impact, owner and next step above expandable test evidence. Unknown metadata is
shown explicitly. Native details/summary controls open with Enter or Space and
have a visible focus indicator. Results without an issue reference appear in a
separate group. A test linked to several issues appears in each applicable group;
the reported-test count and pipeline totals count each test once.

Search matches issue IDs/titles/owners and test names, reasons and components,
combined with the result and component filters. The default still shows expected
failures, failures, errors and unexpected passes. Expand a group to inspect each
test's result and level. Changing filters recomputes the groups.

GitLab enrichment exports only selected fields: no issue descriptions, assignee
email addresses or response/error bodies. It requests up to 50 issue IDs per
batch with `state=all`, `scope=all`, `per_page=100`; fewer than 100 requested IDs
means no pagination is needed, and unrequested response IDs are ignored. Missing
or inaccessible issues remain unknown individually. To keep the independent
report available during API trouble, enrichment starts at most three requests
within a 30-second start budget. Each uses the existing 15-second API timeout,
so a final in-flight request may finish after the start budget (at most roughly
45 seconds total). Authorization denial or timeout stops further batches; other
batch failures do not hide successful batches. Every unattempted ID remains in
the report with an explicit budget/stop reason. This limit affects metadata only,
never aggregate test counts or the presence of an issue's tests.

### Recording impact and next steps

`config/deploy-status-features.json` has an optional `issueAnnotations` list.
The committed list is empty: no actual planning facts are guessed. After the team
records an impact/next step, add a reviewed entry using its actual issue, source
document/version and observation time. For example, with fictional values:

```json
{
  "iid": "123",
  "impact": "The reviewed consequence for the operator",
  "nextStep": "The team's recorded next action",
  "source": "docs/planning/the-actual-source.md",
  "commit": "1234567890abcdef1234567890abcdef12345678",
  "observedAt": "2026-11-04T12:00:00+01:00"
}
```

One of `impact`/`nextStep` may be `null`; at least one must be recorded. IDs must
be unique numeric strings, timestamps timezone-aware and not future, and source
commits immutable hexadecimal revisions. A source may also be an actual HTTP(S)
evidence link. Only issues already observed in tests are annotated; this never
adds sprint scope, invents ownership or overrides GitLab title/tracker state.
The annotation's config path and CI commit are retained separately from the
referenced evidence path/commit. Unknown config versions remain null in local
previews. Invalid annotations are shown explicitly without losing issue groups,
test counts or API metadata. Search includes the recorded impact/next step;
health-only publication preserves annotations and their original source versions.

## Capability register and version-bound verification

The same versioned register contains `system.metadataFlow` and `system.videoFlow`.
The report's additive `system` section describes documented architecture only:
`state: available` means that model is valid, never that its processes run on
staging. Notebook links pin `requirementsSource.commit`; each flow step cites
its decision anchor and documented CT responsibility. Actual documentation
owners come separately from `.gitlab/CODEOWNERS` at the report commit, with their
own provenance. Health-only publication preserves both source versions unchanged.

The metadata path explicitly includes completed `object_track.v1` capture, raw
storage, the records follower's normalisation/rejections, rules/statistics, event
files, loader, PostgreSQL, Query API and operator UI. Frame topics are no longer
captured (#318). The RTSP buffer/clip/playback path is displayed separately;
metadata selects clips but no video pixels enter analysis. Capture and the video
buffer run on the camera network rather than staging; the staging clip service
has no live camera buffer. The notebook's statistical run is manually started
outside the deployed pod. This architecture definition is not a runtime health
observation or evidence that camera/video behaviour is verified on staging.

`config/deploy-status-features.json` is a version-controlled schema-1 register of
six documented capability areas. It is a selected overview, not a complete
acceptance catalogue. Each entry has a stable `id`, title, requirement/issue
references, documented core `team`, nullable human `owner` and `demo` path,
development declaration and exact selected job/test IDs. No test-prefix matching
is used; parameterized tests need their full collected IDs. UI shards share the
existing logical job identity, so shard movement does not change a selected ID.
Use `--feature-config /path/to/register.json` to review another register locally.

The register explicitly cites the Architecture Notebook at `76e2593`, which
documents the GitLab requirement numbering as of 2 November 2026. The older
numbers in `docs/requirements/` are different, including the video buffer. The
register preserves its requirement-source commit and numbering explanation.
CT1–CT4 describe the notebook's team responsibility, not an assigned human issue
owner. Human owner and demo remain `null` where no actual path/owner is recorded.
The statistical capability records the controlled synthetic local replay added
by #200 at source commit `1d9e3733158d802e36268efc47f308133d1c0f77`, in
`tests/data/simulations_data/ct3/right-to-left-demo/README.md`. This is a local
demonstration instruction path, not measured camera traffic or staging evidence;
the separate development declaration still cites notebook `76e2593`.

Three independent records are generated per capability:

- `development` is the cited document's **declared** built/partly-built/etc.
  status at that source commit, with its limitations. It does not assert that
  later commits have the same state. For example, the notebook's unfinished
  statistical settings/switch notes predate their later implementation.
- `testEvidence` covers only the registered representative checks in the current
  pipeline. Selected checks pass only if every exact selected test was reported
  passed and every corresponding report source is available without collection
  errors. Expected failures remain pending, unexpected failures/errors/XPASS
  remain failed, skips/unrun/partial sources remain partial and missing checks
  remain unknown. Missing IDs stay listed. Even all selected checks passing is
  not complete feature acceptance. The pipeline commit is kept separately; a
  report without version provenance does not gain a fabricated evidence commit.
- `stagingVerification` starts unknown. It requires an explicit historical
  verification entry whose feature ID, exact commit and `staging` environment
  match the deployment, with a source, timezone-aware observation time and
  `passed`/`failed` result. Future timestamps are rejected. A matching pipeline
  commit or closed issue alone never supplies this record. Valid entries are
  labeled historical and show their date; they are not current availability.

After actually checking a capability against the deployed version, the owner
may add a reviewed record under the register's `verifications` array:

```json
{
  "featureId": "configured-rules",
  "commit": "the-exact-full-deployed-commit",
  "environment": "staging",
  "observedAt": "2026-11-04T12:00:00+01:00",
  "source": "https://gitlab.example/project/-/issues/123#note_456",
  "state": "passed"
}
```

Replace these example values with the actual observation and evidence link;
do not create a passed entry from automated test totals. Keep failed evidence as
well. The latest valid record for that deployed feature/version is shown. A new
deployment without its own explicit entry is unknown again. Register validation
errors are displayed without stopping test-report generation or losing counts.

## Sprint baseline

Sprint comparison uses `config/deploy-status-sprint.json`. Until the team supplies
an explicit sprint ID, issue list and complete report, the page displays that no
baseline is configured. It never infers a sprint from test week IDs.

At sprint start, download a complete pipeline's overview artifact, then capture
its `summary.json` with the actual sprint issues (the values below are examples).
A merge that leaves the UI unchanged skips the mocked UI checks, so its pipeline is
not complete: start one by hand on `main` (*Build → Pipelines → Run pipeline*),
which runs every check:

```sh
python scripts/deploy_status.py \
  --capture-baseline /path/to/deploy-status-site/summary.json \
  --sprint iteration-42 --goal "The team's actual sprint goal" \
  --starts-on 2026-11-04 --ends-on 2026-11-18 --issues 280 320 321
```

Review and commit `config/deploy-status-sprint.json` on the normal issue branch.
It retains the snapshot timestamp, pipeline, original issue scope and the complete
suite's tests as durable, version-controlled data. Comparisons select only the
configured sprint issues; unrelated outcomes never become sprint progress. The
capture command rejects partial reports, collection
errors and unrun tests, and refuses to overwrite an existing baseline. Review
removal/replacement when starting a new sprint. No history depends on expiring
CI artifacts. Historical sprint baselines remain in Git history. No real sprint
scope is configured in this change: the team will choose it later. Use the actual
goal, dates and issue IDs in place of the example above. Dates must be ordered ISO
dates; omitted legacy goal/dates remain explicitly unknown.

New baselines retain `baseline.issues` and `baseline.fullSuite: true`. Editing the
current top-level `issues` list produces explicit added/removed scope, while the
original baseline scope stays intact. Removing an issue from scope is never
resolved work. Older schema-1 scoped baselines still work; absent original-scope
metadata remains unknown rather than inventing a scope change.

The overview compares stable job/test IDs. An expected failure that now passes
is resolved even if its issue marker was removed. New expected failures, tests
that remain xfail, regressions, removed tests, skipped tests and missing evidence
are shown separately. A test missing from an unavailable job is unreported,
never removed. These comparisons do not measure product completion percentage.

## Persistent dated report history

Report history is independent of sprint configuration. Capture a downloaded
snapshot for review with:

```sh
python scripts/deploy_status.py \
  --capture-history /path/to/deploy-status-site/summary.json \
  --history-dir config/deploy-status-history
```

With an actual sprint config, its ID, goal, dates and issue scope accompany the
observation; otherwise `sprint` is `null`. History accepts partial reports so a
failed/missing runner is visible rather than erasing the observation. Full-suite
and collection/no-unrun restrictions still apply to sprint **baseline** capture.
Each dated JSON file is created exclusively, with the original `snapshotAt`, a
separate storage `capturedAt`, pipeline ID/commit, allowlisted tests/sources and
recorded deployment metadata. Existing history/feature/issue sections are never
nested into another snapshot. Test measurement provenance is preserved, including
unknown times in older reports.

An evidence fingerprint identifies the pipeline, source reports, test evidence,
deployment record and explicit sprint metadata independently of report build
time. Rebuilding the same evidence does not create another observation; the
capture command refuses duplicates and same-instant files. A genuinely different
pipeline at the same commit can be recorded later. Reads validate schemas,
outcomes, test/source identities, fingerprints and unique observation times;
corrupt history remains visibly invalid. Invalid prior history must not be
replaced by a fresh empty history during publication.

Chronological report deltas cover **all reported tests**, separately from the
sprint-scoped baseline comparison. They distinguish expected failures now passing,
newly failing checks, recovered failures, unchanged failures, new passing checks,
new expected failures, removals, skips and missing evidence. Unavailable sources
and collection errors cannot establish removal or resolution. Explicit sprint
start/end and issue additions/removals accompany the report delta. A newly
observed successful deployment record is labeled as metadata history; its changed
commit/job ID is not proof of new product functionality or runtime verification.

Every normal Pages publication automatically restores the latest successful
deployment of the `deploy-status` environment, validates its actual Pages
job/pipeline/default-branch identity and retained restore data, and appends the
new observation under the publication lock. This works without a sprint. The
retained artifact and Pages deployment both have explicit `expire_in: never`.
Do not erase the `deploy-status` environment's deployment ledger: an empty
successful ledger confirms first publication. Access denial, timeout, missing,
expired or corrupt predecessors refuse publication and retain the existing page.
The known pre-history schema-1 page is migrated into its first dated point;
modern snapshots missing their manifest never initialize empty history.

The ledger deployment and exact Pages job must both be successful, name the
default branch and agree on their pipeline ID and immutable commit. The ledger
deployable and matched job must be named `deploy-status-pages`. The ledger
environment must be `deploy-status`; a job environment, if returned, must agree.
Missing, duplicate or mismatched job identities stop before artifact reads. The
overall application pipeline may have failed: a successful diagnostic Pages job
still provides valid predecessor evidence. Its pipeline is not required to be
successful.

`manifest.json` v2 binds project/branch/environment and SHA-256 hashes of
`restore-summary.json`, `history.zip` and each dated history file. The restore
summary omits rendered history, which is rebuilt from the validated archive.
It has the same 5,000,000-byte limit on read and before publication. The complete
report remains available as `summary.json`. To migrate a v1 publication, restore
reads its full summary with a 16 MiB limit and verifies the v1 summary hash.
Restore reads only fixed artifact paths
over verified HTTPS. An object-storage redirect drops authentication headers
permanently; ordinary API redirects across origins are refused. History entries
are read in memory without archive extraction paths: only UTC JSON basenames are
accepted, with no duplicates, symlinks or encrypted entries. During publication,
dated observations are written as compact JSON. This also converts restored
observations that used indented JSON, preserving their data and identities. The
archive stores the same bytes as the individual files, and the manifest records
their new hashes. Retention limits are 1,000 points, 5 MB per point, 256 MiB
expanded and 16 MiB compressed. A limit violation stops publication and
preserves the existing history. The deployment owner must review and archive
the existing retained history, adjust the reviewed limits or start a
deliberately documented new retention period before resuming.

Health-only updates preserve the original `pipeline`, `generatedAt`, tests,
coverage and history identity and never append a test-history point. They update
`operations.checkedDeployment` separately; `deployment` remains the test
snapshot's recorded version. Feature staging evidence is revalidated against the
current observed deployment, and current merged-MR metadata is fetched for that
commit or marked unavailable. Older feature/MR observations remain historical.

## Diagnosing a refused publication

`--publish` exits with status 1 and prints a fixed diagnostic, for example:

```text
Publication refused: stage=pipeline_jobs category=http http_status=403; published state is preserved.
```

Only allowlisted stage/category codes and an integer HTTP status from 100 to 599
are printed; the status field is omitted for non-HTTP or invalid status values.
URLs, paths from exceptions, query strings, headers, bodies, raw exception text
and tracebacks are never formatted by the CLI. Internal causes remain available
to tests. Do not enable raw response/debug logging or print tokens to diagnose a
refusal.

`stage=previous_summary category=size_limit` means the retained snapshot exceeded
its read limit. `stage=retention category=size_limit` means the new restore summary
would exceed the reader's limit, so publication stopped before replacing the site.

| Stage | Check that stopped |
| --- | --- |
| `freshness` | Default-branch report inventory; a newer normal report may supersede this one |
| `deployment_ledger` | Previous successful Pages deployment and its nested identity |
| `pipeline_jobs` | Pipeline-job inventory including retries, or exact predecessor-job binding |
| `previous_summary` | Retained summary download, JSON parsing or report validation |
| `previous_manifest` | Retained manifest download, parsing or identity/hash validation |
| `history_restore` | Retained archive download/validation or controlled legacy migration |
| `incoming_report` | Incoming report identity, or a health-only run without a prior test snapshot |
| `assembly` | Combining normalized deployment, health and report data |
| `history_update` | Local history import, observation append or history validation |
| `coverage` | Retained coverage download during a health-only update |
| `render` | Preparing the static site files |
| `retention` | Packing retained history, enforcing bounds or writing the manifest |
| `output` | Promoting the prepared local site for CI publication |
| `initialization`, `publication` | Setup, publication policy or an error outside a narrower stage |

Categories are `http`, `timeout`, `network`, `json`, `archive`, `validation`,
`filesystem` and `runtime`. For `http` 401/403, the owner can check effective
access to the named API stage without changing or exposing credentials. A 404
from retained artifacts is not evidence of first publication. The allowed
manifest-404 migration of a verified legacy snapshot succeeds silently; a modern
snapshot missing its manifest remains a refusal. For `validation` at `freshness`,
check whether a newer normal report already exists. Retention failures require
the documented owner review rather than deleting history or disabling validation.

Optional metadata enrichment still degrades to unknown when unavailable. Core
publication failures keep the existing published page and retained artifacts;
they never substitute empty history. A successful local mocked replay does not
verify live CI authorization. After merging this fix, the owner must verify
an actual default-branch Pages job succeeds, retained history survives and the
private page advances to that report.

## Verification

```sh
python -m pytest tests/python/level1/verification/test_deploy_status.py \
  tests/python/level1/verification/test_sprint_status.py \
  tests/python/level1/verification/test_feature_status.py \
  tests/python/level1/verification/test_operational_status.py \
  tests/python/level1/verification/test_status_publication.py \
  tests/python/level1/verification/test_pipeline_rules.py
python -m ruff check scripts/deploy_status.py scripts/deployment_details.py \
  scripts/sprint_status.py scripts/operational_status.py scripts/status_publication.py \
  scripts/status_transport.py tests/ci/status_report.py tests/python/level1/verification
python -m ruff format --check scripts/deploy_status.py scripts/deployment_details.py \
  scripts/sprint_status.py scripts/operational_status.py scripts/status_publication.py \
  scripts/status_transport.py tests/ci/status_report.py tests/python/level1/verification
sh -n scripts/staging_runtime.sh
```

The independent `ui-status-test` CI job runs the page's browser regression tests:

```sh
cd tests/frontend
npx playwright test --config status.config.js
```

It verifies offline viewing, exact result counts, combined filtering, hostile
text rendering, section order, keyboard focus/details, collection-error summaries,
deployment-version separation, expiry while open and mobile layout, using existing
Playwright dependencies. Python regressions cover legacy JSON, strict source
validation, baseline/history transitions, bounded API failure, runtime/probe
sanitization, redirect credential boundaries, corrupt archives and racing normal/
health-only publications. CI-rule scenarios verify the dedicated schedule inventory.
Run GitLab CI Lint against the fully included configuration before enabling the
schedule; local rule-contract tests do not validate the remote template itself.

Fixtures under `tests/data/mocks_data/deploy-status/` are fictional, including
isolated intentionally failing tests for reporter verification.

## Deployment details and health evidence

The staging panel links to the deployed commit, its associated merged MRs and
its deployment job, alongside the deployment time, environment, branch and image
digest. This version is independent of the pipeline snapshot's version.

After the existing staging deploy, three diagnostic jobs run in order:
`staging-runtime-before`, `staging-health`, `staging-runtime-after`. They also run
on the dedicated schedule below. The runtime jobs use the existing kubectl image
to read only selected pod/StatefulSet identity/readiness fields; they never exec,
read Secrets, dump manifests or logs. The Python stdlib HTTP probe uses the fixed
staging HTTPS origin, bounded responses, TLS verification and finite timeouts.
Credentials never follow redirects. No new application endpoint is introduced.

The API/database check requires an authenticated JSON `/health` response exactly
`{"status":"ok"}`, which the existing API emits after `SELECT 1`. HTTP 200 with
HTML/login/unexpected JSON does not pass. Access checks require unauthenticated
HTTPS 401, the expected HTTP-to-HTTPS redirect and successful authentication.
A separate read-only `GET /events?limit=1` requires the expected event-list shape;
an empty list is valid. No write, camera or video operation is performed. Bodies,
database error text, credentials and raw request headers are never exported.

Version binding requires the same pipeline, namespace, pod UID, controller
revision, readiness and actual API container image digest before and after the
HTTP interval. The actual imageID digest must match the podspec digest. The
recorded deployment/build digest can then bind an exact commit; GitLab deployment
history alone is never runtime proof. A rollout, changed pod or missing proof
leaves the version unknown. Endpoint observations and their time/source remain
visible, including failures even when the runtime version cannot be verified.
Each check links its HTTP source and both bracketing runtime artifacts.

Evidence expires after one hour. Both publication and the offline browser
re-evaluate expiry; the browser checks again each minute without network calls.
Expired results show **Stale**, retaining their previous observed outcome/time.
This is a timestamped observation, not a continuous uptime claim. Old deployment
trace markers remain historical only and never make a current check green.

### Owner configuration and schedule

These configuration steps are documented for the deployment owner; this change
does not create credentials, schedules or live permissions:

1. Confirm private Pages access and enable the existing `DEPLOY_STATUS_PAGES=true`
   protected project variable. Supply read-only API access as described above;
   artifact/deployment permissions must include the retained Pages predecessor.
2. Store an existing authorized staging Basic-auth account in masked, protected
   `STATUS_HEALTH_USERNAME` and `STATUS_HEALTH_PASSWORD` CI variables. This account
   must be permitted to read `/health` and `/events`; never use repository values
   or expose them in schedule variables. Deployment's short-lived `deploy-check`
   password rotates and is not a persistent monitoring credential. Missing or
   invalid credentials leave authenticated checks unknown/failed explicitly.
3. Let a normal default-branch pipeline publish the first real test snapshot.
   A health-only run cannot bootstrap one. Download its Pages artifact and verify
   `manifest.json`, `history.zip` and the displayed original test timestamp.
4. Create a protected default-branch pipeline schedule (for example every
   30 minutes, `*/30 * * * *`) owned by the deployment owner, with only
   `DEPLOY_STATUS_HEALTH_ONLY=true`. Keep `DEPLOY_STATUS_PAGES=true` available to
   that ref. Run it once and inspect the four diagnostics/publication jobs.

The explicit flag is accepted only for scheduled default-branch pipelines. Its
effective inventory is exactly the three probe jobs and Pages publication; it
does not run build, tests, deployment, docs, manual status or secret detection.
The schedule restores prior test evidence and merges the newest valid health
observation instead of building an empty test report. A subsequent pending
normal report can still publish, keeping a newer compatible health observation.
Retries cannot replace a newer test report or newer valid health evidence.

If credentials/API access fail, inspect job status and evidence timestamps;
publication fails closed instead of replacing a valid predecessor. Restore
permissions or recover the retained artifact through the owner before retrying.
Never delete retained artifacts or initialize empty history to bypass a failure.

Deployment contacts are read from `/deployment/` in `.gitlab/CODEOWNERS` with a
link to that file. Open issues labelled `Bug` are listed from GitLab with their
issue links. Unavailable API access differs from an empty bug list. Expected
failures remain pending implementation, separate from confirmed bugs. Test
counts are additionally grouped by levels 1–3; unavailable levels stay unknown.

### Nightly quality

Section 08 shows the nightly quality report (#420, #1073) as one row per NFR
(NFR-001, NFR-002, NFR-004 today). Measurements whose requirement is not an NFR,
such as the smoke test, stay in `nightly.json` and `quality-report.md` but are
not shown on the page, unless their group belongs to the Detection quality
section below. Each row has a badge for last night (Met if every assessed
measurement met its target, Missed if any missed, otherwise Not measured), a
headline value and a small chart of the retained nights: a latency requirement
draws its max latency per night against the dashed target, the others draw one
bar per night. *Show details* grows the chart in place, adds p95 and p50 for a
latency requirement, and rolls open the measurement table. Measurements with
`met = null` show "Trend only". The (i) buttons show the `what` and `why` texts
the nightly tests record. The chart can be read by hovering or with the arrow
keys after focusing it. Suites without results stay visible as missing,
invalid or too many measurements. The measurements are report-only; a missed target does not fail a
pipeline or block a merge.

The stress suite's measurements (`suite` "stress", #1195) are not part of the
NFR-004 row. Below the NFR rows, a "Stress (NFR-004)" group has one row per load
dimension, one per "Stress · <dimension>" group (#1303). Its headline names
last night's limit, e.g. "Held 4 cameras · broke at 8 cameras (clip latency)",
"Held 25 users · every level held" or "Held 5x · time budget ran out at 10x";
the checks come from the "Broken by: …" start of the broken level's `what`
text. The rows are trend only, as NFR-004 has no capacity target. An (i)
button next to each dimension's name says in one sentence what it measures,
e.g. "Stress testing for different numbers of UI users." The chart draws only
the highest level held per night, as straight lines between the nights, against
the levels held, from the dimension's first recorded night; a later night shows
n/m when nothing was recorded and none when even the first level broke. The
tooltip also names the level broken and a level the time budget left out. Its
values are matched by name, so each stress
measurement's name starts with its dimension ("Cameras: highest level held").
Only last night's tooltip names the checks: the history keeps values only.

Below Stress, a "Detection quality" section (#1199) has one row per detector,
one per "Detection quality · <detector>" group of the detection suite (#1197),
and, under "Statistical detectors: checks A, B and C", one row per
"Statistical quality · <detector>" group of the statistical suite (#1198).
These measurements have no NFR, so the rows show "—" in place of an NFR ID,
no requirement (i) button, and "Trend only". A detector row's headline sums
last night's false alarms and misses over the sources and names the lowest
recall with its source, e.g. "3 false alarms · 4 misses · recall 0.8333
(Synthetic site, anomaly day)". Its chart draws the false alarms and misses per
night; the tooltip adds recall and precision per source. A statistical row's
headline names the likely cause and check C's count with its 99 % interval,
e.g. "Likely cause: none · C 14 false alarms (99 % interval 3–18)", from the
`target` texts. Its chart draws checks B and C per night; the tooltip adds
check A and the recall per size, and only last night's tooltip names the
likely cause, as the history keeps values only. Values are matched by name, so
each name starts with its detector ("long_dwell (rule), Scenarios: recall",
"Long dwell (statistical), C: false alarms, learned baseline"). The charts
start at each detector's first recorded night and show n/m on a night without
values. *Show details* opens the same measurement table as the NFR rows.

The Stress and Detection quality sections always show their heading. A section
without measurements in the latest night shows "No measurements yet".

The (i) button next to a row's NFR ID shows that requirement's statement in-line
(#1191): the first paragraph under its `### NFR-nnn {#nfr-nnn}` heading in
`docs/system-specification/03-functional-and-non-functional-requirements.md`.
Every publication reads it from the checked-out specification into
`nightly.requirements`, so the text follows the specification on `main`. An NFR
without a heading there gets no button.

Each nightly publication appends one entry (time, pipeline, commit and every
measurement's value and result) to `nightly.history`, keeping the latest 60
nights; a retried nightly pipeline replaces its own entry. Normal and health-only
publications carry the history forward unchanged. An unusable retained history
is dropped and the charts start again from the next night. Nights before #1073
was released are not backfilled.

A night's report holds at most 300 measurements (`MAX_METRICS` in
`scripts/nightly_report.py`, #1307); the same limit applies to one suite's report
and to one history night. The suites are added in alphabetical order. A suite
that would take the report over the limit is left out with the state
`too_many`, and the page shows "Suite <name> has no results this night: Too many
measurements". Suites after it that still fit are published, so the same input
always leaves out the same suites. A suite report with more than 300 measurements
of its own is invalid. With 60 nights of 300 measurements the history is about
1.8 MB of the page's HTML (about 100 bytes per measurement per night): measured
on the test fixture page, the page grew from 1.1 MB to 3.0 MB (0.15 MB to 0.18 MB
compressed) and took about 60 ms longer to load and render in Chromium.

The nightly schedule publishes like the health-only schedule: it restores the
published test snapshot, replaces only the sanitised `nightly` section and keeps
history, coverage and health. It cannot bootstrap the first test snapshot.
Normal and health-only publications carry the latest nightly section forward,
and a newer nightly pipeline does not block a normal report's freshness check.
An unusable retained nightly section is dropped, and the page shows
"No nightly run recorded yet."

To activate it, the owner creates a second protected default-branch pipeline
schedule, for example "Nightly quality report", `0 2 * * *` in Europe/Stockholm,
with only `NIGHTLY=true`, and keeps `DEPLOY_STATUS_PAGES=true` available to that
ref. Run it once with *Play* and check that `nightly: [smoke]`, `nightly-report`
and `deploy-status-pages` succeed and the page shows the smoke measurement. A
nightly pipeline started by hand never publishes.

## Code coverage input

Coverage is optional measurement evidence, separate from pass rates and sprint
progress. The existing `python-unit-test` job now runs under coverage.py with branch
measurement enabled for the installed `company1` package. It retains the
original pytest exit status, so failed tests still fail the job. There is no
new percentage threshold. This measurement covers Level 1 runtime code executed
in the test process; it does not include browser code, service/replay jobs or
child Python processes. Missing measurement artifacts still show as not measured.

A measuring job must retain these artifacts under `reports/coverage/`:

- `cobertura.xml`: Cobertura totals `lines-covered`, `lines-valid`,
  `branches-covered`, and `branches-valid`.
- `metadata.json`: the same job's provenance, e.g.:

```json
{
  "pipelineId": "123",
  "commit": "the-full-commit-sha",
  "job": "python-unit-test",
  "measuredAt": "2026-10-16T10:00:00+00:00"
}
```

The pipeline ID and commit must match the overview's pipeline. The job must be
one of `python-unit-test`, `python-level2-test`, or `integration-test`; diagnostic
`--runxfail` reruns are excluded. Each snapshot accepts one explicitly scoped
measurement, not an average of overlapping job percentages. The panel shows the
scope, measurement time, actual covered/total counts, source job and downloadable
XML. Zero coverage remains 0%; a zero denominator is N/A. Invalid counters,
foreign provenance and invalid XML remain visibly invalid. No percentage is
inferred from test outcomes. Line/branch coverage measures executed code, not
fulfilled requirements; an xfail may stop before behaviour is reached.

The generator/parser remain stdlib-only. Instrumentation uses the approved,
pinned `coverage==7.16.2` test dependency. `reports/coverage/` travels with the
existing test artifacts to the overview; the downloadable XML preserves counts
and provenance rather than inferring coverage from test outcomes.

## Progress & forecast: test-based throughput

### Requirement-focused view (model `requirements-1`)

The page leads with four values for **the subset of GitLab-numbered requirements
described in the Architecture Notebook**: report-backed test-complete now,
additional test-complete by the deadline in a known-test scenario, their total,
and the remainder in that described subset. These are not formal acceptance or
deployment claims. The full Requirements.xlsx catalog is referenced from the
System Specification but is not available to this publisher. The older-numbered
`docs/requirements/` definitions must not be joined by ID to the GitLab-numbered
test report. The notebook explicitly records that the same FR ID can mean a
different requirement. Report-linked IDs without a notebook description are
listed separately, with the count of affected unique tests, and are outside
the cards. Notebook descriptions carry neither current priority nor formal
status, so this model makes neither claim.

The publisher reads the notebook at each imported report commit and again at
the publication commit. Historical counts begin at the first snapshot with an
explicit GitLab-numbered notebook table. The same ID's direct links are retained
across later report versions: removing a waiting test cannot make its requirement
test-complete. Both `Requirement` and `Requirements` report headers identify
the same column, so a header change preserves existing links. A requirement is
**report-backed test-complete** only if at least
one directly linked W-T ID exists and every such ID is currently `xpassed`.
`Enables` and `supports` links are shown as supporting evidence but never prove
that state. Missing, removed, `xfailed`, planned or skipped direct tests leave
the requirement incomplete or uncertain. The report declaration does not prove
that its test plan covers every acceptance criterion.
If a formerly direct W-T ID moves to another requirement or becomes supporting
only, both the historical step and current requirement state treat the old
direct association as incomplete. Its trace labels the changed association even
when the test itself remains `xpassed`.

The requirement rate counts unique directly linked IDs transitioning
`xfailed → xpassed` over `(asOf − 7 days, asOf]`; notebook numbering must cover
that full window. Capacity is floor of that rate multiplied by exact remaining
days through the end of 10 December 2026 in Stockholm. Only incomplete
requirements whose direct tests are all current `xpassed` or `xfailed` enter
the named forecast. Because the notebook has no priority, it picks smallest
known remaining workload first, breaking ties by ID. One shared pending W-T ID
consumes capacity once even if it finishes multiple requirements. Removed and
unplanned tests stay outside that numeric scenario; they remain in the
remainder and are labelled uncertain. The model assumes an unchanged rate and
current test plan. It is a scenario, never a delivery promise.

Separately, the calculation section reports a mean, median, and observed
minimum/maximum weighted direct-test count from currently test-complete
requirements, plus sample size. Shared tests split evenly among their directly
linked described requirements for this sizing sample. Dividing uncapped test
capacity by those workloads gives a generic requirement-capacity range **if
enough comparable requirements and tests existed**. The visible **Unlimited
scope** panel shows the additional test-complete requirements at the sample
mean, rounded down. The sizing details show the median and observed range.
The green steps show the named scenario. The blue dashed line projects the
published unlimited-scope estimate from the current total to the deadline at
a constant pace. Hover, tap, or use the focused SVG's arrow/Home/End keys to
compare both totals and see how many additional requirements the unlimited
scenario estimates for that date, rounded down. Escape closes the readout. The
valid zero-addition scenario draws a flat dashed step and labels future values
as a scenario; insufficient history has no projected step and says the future
is unavailable. The exact deadline tooltip names the end of 10 December in
Stockholm.
The original W-T-ID cards, charts, windows, CI source links and calculation trace
remain under “Test throughput and calculation evidence.”

`summary.json.progress` is an additive schema-1 section. It is independent of
pytest outcome counts, requirement counts, the configured sprint and retained
Pages observations. One **W-T-ID** in `docs/test-report/01-test-report.md` is one
test, including parameterized tests. The report's `xpassed` is a development
declaration (implementation done, xfail removed, test passing), not pytest XPASS.

`scripts/progress_forecast.py` imports the complete report history on main's
**first-parent** chain, pinned to the publishing pipeline's commit. A transition's
time and source are the integrating main commit's committer time/SHA, not the
feature branch's author date or the week in an ID. This relies on the project's
merge-commit workflow; Git alone cannot recover the server arrival time of a
fast-forwarded branch. Offline builds read a complete local `origin/main`; a
shallow checkout or missing reference never establishes seven-day coverage.
The Pages job requests a full checkout (`GIT_DEPTH: "0"`) and installs Git in
its existing Python image. With `DEPLOY_STATUS_HISTORY_FROM_CHECKOUT=true`, it
reads the report and requirement notebook from that checkout at `CI_COMMIT_SHA`.
This works with the standard GitLab job token, which can fetch the checkout
but cannot list repository commits through the REST API. Optional pipeline
metadata still uses the API.

The API importer remains available for environments that explicitly provide
repository commit listing access. A raw-file 404 proves deletion only when the
complete, commit-pinned parent tree confirms that the file is absent.
Local `git show` failures likewise require a successful tree check at that SHA.
The last imported report must equal the report at the pinned publishing
commit. An unverified read, tree, or mismatch makes the forecast unavailable
while the rest of the report still publishes. CI logs the error category or
HTTP status without exposing response bodies or credentials. The import is
bounded to 2,000 report commits; the API route also limits the number of tree
entries and concurrent requests and enforces a shared 150-second import budget.

Both historical `Result` / `Test function` and current `Status` / `Test` columns
are read by name. `xfail` maps to `xfailed`, and historical `passed` maps to
`xpassed`. Both semicolon and comma separated historical outcomes are read,
including numbered outcomes and parameter labels in parentheses. Any waiting
parameter in a mixed row, such as `3 passed; 9 xfail` or `2 passed, 1 xfail`,
keeps that entire ID waiting. Only a wholly passed row becomes complete. Unknown
or ambiguous parts invalidate the import. Reordered
rows, renamed functions, PDF wrap characters and column changes preserve ID
identity. For report revisions before merge commit [`09c5b991`](https://gitlab.liu.se/tddc88-2026/company1/-/commit/09c5b9913b986c833361731e55ba30f7d4c10cbe),
the importer recognizes the specific old ID, issue and test name combinations
renumbered in #613 and in the earlier merge `cd8bf62`. Both forecasts use the
corrected ID throughout history and keep links to the original report rows.
Renumbering does not count as test completion. An unrecognized duplicate,
including two different tests with identical outcomes, pauses the forecast
with `conflicting_test_id`. The CI log identifies the commit, ID and both
line numbers. Unrecognized formats also make the import unavailable.
Planned, not-run, skipped and removed tests never imply completion.

The calculation is frozen at `progress.asOf`:

- Current throughput: unique IDs with `xfailed → xpassed` in `(asOf − 7 days, asOf]`.
- Previous throughput: the same rule in `(asOf − 14 days, asOf − 7 days]`.
- Pending scope: current report IDs with normalized status `xfailed`.
- Additional completions: floor of throughput × remaining elapsed days / 7,
  capped at today's pending scope. The deadline includes the whole Swedish
  calendar day **10 December 2026**, ending at `2026-12-11T00:00:00+01:00`.
- Remaining at deadline: today's pending scope minus projected completions.

The first report is a baseline, not a batch of inferred completions. New IDs
introduced complete are listed separately and excluded from throughput. A repeated
completion of the same ID counts once per seven-day window. Reopenings are shown
as events, and reopened waiting IDs remain in scope. Removals are scope changes,
not completed work; restored IDs are tracked separately and cannot masquerade as
new tests introduced complete or an observed pending-to-complete transition.
Removed-row links point to the previous report where the row actually exists.

With less than seven days of history, metrics are null and the page shows
**Insufficient history / otillräckligt underlag**. Comparison needs fourteen days;
otherwise only the comparison is unknown. Zero throughput gives zero projected
completions and no estimated finish. A passed deadline gives zero additional
completions. Every scenario assumes unchanged throughput and scope and expresses
**test-based throughput**, never requirements completed or a delivery commitment.

The page displays the publication date, main commit, three metrics, an accessible
SVG chart and expandable lists for both periods, new complete tests, reopenings,
removals, restorations and pending IDs. The solid line shows cumulative unique
completions deduplicated once across the whole displayed historical window. Each
seven-day card deduplicates independently within its own window; a reopened and
recompleted ID can appear in both card counts but once on the line. The page
prints both exact `(start, end]` windows and counts, with the left boundary
excluded and right boundary included. All forecast dates, including the deadline
heading, source rows and chart description, use `Europe/Stockholm` visibly and
derive their day and year from published deadline data. The dashed line adds projected
work from today's scope at the weekly pace, then plateaus when that scope is
exhausted. The browser only renders published numbers/points; it does not recalculate
using the viewer's clock. JSON download and embedded UI receive the same object.
At zero pending scope, no forecast line or estimated finish is shown. At or after
the exact deadline instant, projected additional completions are zero and the
forecast line is absent.
Health-only publications retain the original forecast and its provenance.
The published `sources`, `events` and current `tests` also retain the full compact
W-T history ledger, so the same `asOf` and `commit` can reproduce the calculation
directly from report JSON without fetching GitLab again.

### Capacity without the pending-scope cap

`progress.capacityCompletions` is floor of the latest weekly rate multiplied by
the exact remaining elapsed time divided by seven days, without the pending-scope
cap. `projectedCompletions` remains limited to the currently waiting W-T-ID count.
The extra capacity card and separate `chart.capacity` curve show **additional**
tests from zero at `asOf` through the deadline. They assume enough comparable work
is available to sustain the rate; they do not assert that those additional tests
already exist or that requirements have the same size. The current-scope chart
and remaining-at-deadline value retain their existing definitions.

Capacity is null with insufficient history, zero with zero pace or a passed
deadline, and can be positive even when the current pending scope is empty.
Older reports without the capacity fields display an unknown capacity value.
Both figures expose a crosshair and dated value on pointer movement or touch.
Keyboard users can focus a chart and use left/right arrows, Home, End and Escape.
Historical readouts use the last recorded step; forecast readouts interpolate
the published curve and round down to whole tests. They never use the viewer's
clock to recalculate the forecast. Tooltips stay inside the figure on mobile.

Each counted completion references an immutable report row and main commit.
Available commit-bound pipeline ID/status/URL are supplementary CI metadata;
missing evidence stays explicit and a green pipeline alone never asserts that a
particular test passed. CI metadata for completion sources in the latest fourteen
days is requested with bounded concurrency. The UI labels its scope separately
from the report's completion declaration.

Verify with the existing environment and dependencies:

```sh
PYTHONPATH=src/main/python python -m pytest tests/python/level1/verification/test_progress_forecast.py \
  tests/python/level1/verification/test_status_publication.py
python -m ruff check scripts/progress_forecast.py
cd tests/frontend
npx playwright test --config status.config.js
```

Regression fixtures are fictional. The tests cover duplicate completions,
parameterized legacy rows, ID preservation, scope removal/restoration, reopening,
main merge time, missing/invalid history, zero pace, deadline boundaries, scope
capping, source links, offline rendering and JSON/UI equality. During rollout,
verify that a real default-branch Pages job uses a full checkout and that its
published date, commit, source rows and metric values match `summary.json`.
