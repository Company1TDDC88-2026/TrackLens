# Tests

| Language | Source directory | Test directory |
| --- | --- | --- |
| Python | `src/main/python/` | `tests/python/` |
| JavaScript / Playwright | `src/frontend/` | `tests/frontend/` |

The `data/` directory contains test data.

Use [Run the tests locally](#run-the-tests-locally) to run the checks.

## Python test levels

Each folder holds the tests for one level of the test pipeline in `scripts/test.yml`.

| Folder | Level | Job | Runs on |
| --- | --- | --- | --- |
| `python/level1/` | Unit tests | `python-unit-test` | Every push |
| `python/level2/` | Contract and small integration tests | `python-level2-test` | Every push |
| `python/level3/` | Integration tests | `integration-test` | MRs targeting `main`, pushes to `main` |
| `python/nightly/` | Nightly quality measurements, report-only | `nightly: [<suite>]`, `nightly-performance` | Nightly schedule on `main` (`NIGHTLY=true`) |

`python-unit-test` also runs test files directly in `python/`, such as `test_docs_build.py`.
Level 4 is a manual test and has no folder.

The database/API tests are in `python/level2/api/` and `python/level2/store/`.
Video planning checks are in `python/level1/video/`; FFmpeg/service integration
checks are in `python/level3/video/`. Their existing assertions were preserved
when the imported tests were organized under #118 and assigned W-T 41-33–66.
`tests/ci/` contains shared replay/evidence helpers, outside application code.

CI Level 2 uses `--require-services` and Level 3 also uses `--require-video`:
missing dependencies, database access or FFmpeg/ffprobe fail the jobs.
Optional local runs without these flags can still skip absent services.
Tests of existing features use ordinary assertions, except the explicitly accepted known defect #121 (Events cleanup).
Its expectation is strict: unrelated failures and unexpected passes fail, and the defect implementation removes only its own expectation.
Existing TDD `xfail` tests for #51/#46 and the newly merged CT3 tests for #93–96 remain tied to their original issues.

The 60-second smoke `replay` tests are deselected unless `--run-replay` is supplied.
Only MRs targeting `main` and pushes to `main` supply that flag in CI. The Level 1 issue job
excludes Levels 2–4 so it never launches the replay.
See [Replay](#replay) for an explicit local run.

The `nightly` tests are deselected unless `--run-nightly` is supplied; only the
nightly pipeline supplies it. See [Nightly](#nightly).

Fast frontend tests live under `frontend/fast/`. They render the production
React components in jsdom and run pure unit tests in Node. Run from the repo
root using the Node 24 environment used for UI verification:

```sh
npm ci --prefix src/frontend
npm ci --prefix tests/frontend/fast
npm test --prefix tests/frontend/fast
```

Keep browser layout, input-device behaviour and navigation in Playwright.
See [frontend test migration](../docs/test-report/frontend-test-migration.md)
for the rule, grid and statistics coverage map and CI measurement protocol.

Playwright checks are in `frontend/level2/` (mocked API) and `frontend/level3/`
(running replay). Their titles carry the W-T ID and `@issue-118`, matching the
Python issue markers and the test report. Browser dependencies are pinned in
`tests/frontend/package.json`; setup is in [Browser checks](#browser-checks).

## Issue marker

Every test has the number of the issue it tests:

```python
@pytest.mark.issue(42)
@pytest.mark.xfail(reason="#42 not implemented yet")
def test_41_3_token_refresh():
    ...
```

- Testers add `xfail` while the issue is not implemented, so the test cannot block other merges.
- The developer removes `xfail` in the first commit on the issue branch.
- If a test marked `xfail` passes, the test run fails, so the marker cannot stay by mistake.
- Run the tests of one issue with `python -m pytest tests/python --issue 42`.
  Add `--runxfail` to ignore the `xfail` markers and see the real results.
- On branches named `<issue#>-...`, the `python-issue-test` job runs the issue's Level 1 tests with `--runxfail`.
  Service checks run in their own pipeline levels.

## Run the tests locally

The pipeline jobs and test levels are described in the test plan.
This section shows how to run the same checks on your own computer.

### Python checks

Use Python 3.12, as in GitLab.
An internet connection is necessary to install the tools.
Run these commands from the repository root on macOS or Linux.

1. Create a virtual environment:

   ```sh
   python3.12 -m venv .venv
   ```

2. Activate the virtual environment:

   ```sh
   . .venv/bin/activate
   ```

3. Install the package and test tools:

   ```sh
   python -m pip install '.[test]'
   ```

4. Run Level 1 without optional services:

   ```sh
   python -m pytest tests/python \
     --ignore=tests/python/level2 --ignore=tests/python/level3 \
     --junitxml=reports/python-junit.xml
   ```

   GitLab runs each level in its own job. See below for service tests.

5. Check the code:

   ```sh
   python -m ruff check src/main/python tests/python tests/ci
   ```

6. Check the format:

   ```sh
   python -m ruff format --check src/main/python tests/python tests/ci
   ```

7. Check the syntax:

   ```sh
   python -m compileall -q src/main/python tests/python tests/ci
   ```

To run only the tests of one issue, use `python -m pytest tests/python --issue <n>`.
Add `--runxfail` to also see the real results of tests marked `xfail`.
The [Issue marker](#issue-marker) section describes the `issue` marker and `xfail`.

After a Python source change, repeat step 3 before you run the tests.
[pyproject.toml](../pyproject.toml) specifies the package, test tools, and rules.

### Database, API and video

Install the full extras and start the documented local PostgreSQL server:

```sh
python -m pip install -e '.[capture,store,api,test]'
docker compose up -d
python -m pytest tests/python/level2 --require-services \
  --junitxml=reports/level2-junit.xml
python -m pytest tests/python/level3/video --require-services \
  --require-video --junitxml=reports/video-junit.xml
```

The fixtures create/migrate the isolated `tracklens_test` database and empty its
event/progress tables before each test. They do not truncate the local application's
database. `DATABASE_URL` selects the PostgreSQL server; its account needs permission
to create the test database. FFmpeg with H.264 encoding and ffprobe must be on PATH
for Level 3 video tests.

CI Level 2 provisions PostgreSQL 17.11 and installs the store/API/test extras.
Level 3 also supplies FFmpeg, the full Python extras, Node and Chromium.
`--require-services` makes missing dependencies/database access fail;
`--require-video` makes missing FFmpeg/ffprobe fail. Optional local runs without
these flags may skip absent services, so report those checks as skipped.

`python -m pytest` runs all available levels except the explicitly selected
60-second smoke replay. Existing `xfail` tests remain expected failures. See
[Browser checks](#browser-checks) and [Replay](#replay) below.

### Browser checks

`ui-level2-test 1/2` and `ui-level2-test 2/2` split the mocked UI checks into
two mandatory jobs. Both must pass before later levels/build can start.
They run when a change touches their inputs, the `ui-paths` list in
`scripts/test.yml`: `src/frontend/`, `tests/frontend/`,
`tests/data/mocks_data/ui/` and the CI files. Other changes skip them, and the
status page shows them as **Not required**. A pipeline started by hand runs them
always. If a mocked UI test reads a new repository path, add it to `ui-paths`;
`test_mocked_ui_tests_read_only_their_listed_inputs` fails until you do.
The project must keep **Pipelines must succeed** enabled and skipped pipelines
disallowed so a failing shard blocks merge.
It serves the actual UI, intercepts the API's health, feed, history, event-detail and clip endpoints, and supplies fictional responses from `tests/data/mocks_data/ui/`.
FFmpeg generates a playable H.264 test pattern under each shard's report folder
(`reports/ui/mock.mp4` for a normal local run).
Generated video and browser artifacts are not committed.

Each shard runs with two Playwright workers in CI; local runs default to four.
The shared CI runner was measured with a one-CPU limit; the lower CI worker count
keeps each job within its existing timeouts. The mock project uses
`fullyParallel` to balance individual tests across shards (currently 65 each).
Each test has its own browser context and mocked API state. Each shard generates
its own video once before workers start; reports and browser artifacts also have
separate paths. GitLab runs the shards in separate containers. Locally,
`CI_NODE_INDEX` selects the matching report folder and Vite port (5173 or 5174),
so both shards can run at once without sharing a server or overwriting output.
The Level 3 `replay` project keeps a one-worker limit and file ordering because
it shares services and handshake files.

To reproduce the two CI shards locally, launch these commands together and wait
for both exit statuses. The union must match a full run with no duplicate IDs:

```sh
CI=true CI_NODE_INDEX=1 CI_NODE_TOTAL=2 npm run test:ui --prefix tests/frontend -- --shard=1/2 --workers=2 &
first=$!
CI=true CI_NODE_INDEX=2 CI_NODE_TOTAL=2 npm run test:ui --prefix tests/frontend -- --shard=2/2 --workers=2 &
second=$!
first_status=0
wait "$first" || first_status=$?
second_status=0
wait "$second" || second_status=$?
test "$first_status" -eq 0 && test "$second_status" -eq 0
```

For an overview of these two local shard reports, run
`CI=true python scripts/deploy_status.py --reports reports`.
Without CI variables, the overview still supports the unsharded
`reports/ui-results.json` from a normal full local run.

Compare repeated full and sharded runs on the same commit and runner. Record the
wall time until both shards finish, per-shard times, IDs, failures, retries and
flaky outcomes. Local timings do not establish CI duration: queue time, runner
capacity and repeated dependency setup also affect the 3–4 minute CI target.
To compare worker counts on the same machine, run the complete suite separately:

```sh
npm run test:ui --prefix tests/frontend -- --workers=1
npm run test:ui --prefix tests/frontend -- --workers=2
npm run test:ui --prefix tests/frontend -- --workers=4
```

Tests written before the code call `missingFeature(<issue>, page)` as their first line, which marks them as strict expected failures.
Their page uses a 3-second default timeout, so they fail fast instead of waiting the full 15-second action timeout for UI that does not exist yet.
With `TRACKLENS_RUN_TDD_FAILURES=1` they run as ordinary tests with the normal timeouts, for debugging.
Calling `missingFeature` without `page` throws an error, so the mistake is not hidden as an expected failure.
When the feature is implemented, the developer removes the `missingFeature` call and the test runs with the normal timeouts.

Use Node 24, npm, FFmpeg and the Python environment above.
From the repo root:

```sh
npm ci --prefix src/frontend
npm ci --prefix tests/frontend
npm exec --prefix tests/frontend -- playwright install chromium
npm run test:ui --prefix tests/frontend
npm run build --prefix src/frontend
```

On Linux, browser system libraries must also be present; the CI jobs use the matching `mcr.microsoft.com/playwright:v1.63.0-noble` image.
For a fresh Linux workstation, Playwright's `install --with-deps chromium` installs the browser and its system libraries.

Run the browser tests of one issue with its title tag, and add `TRACKLENS_RUN_TDD_FAILURES=1` to see the real results of its expected failures:

```sh
TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-<n>'
```

Normal local results are written to `reports/ui.xml` and `reports/ui-results.json`.
CI shards use `reports/ui/shard-1/` and `reports/ui/shard-2/`, each containing
`ui.xml`, `ui-results.json`, `mock.mp4` and `browser-results/`.
GitLab collects both JUnit reports; the development overview reads both JSON
reports and keeps each shard's job status. A missing report remains incomplete.
Failed tests retain screenshots and traces under `reports/browser-results/`:

```sh
npm exec --prefix tests/frontend -- playwright show-trace \
  reports/browser-results/mock/<test>/trace.zip
```

W-T 41-32 in `tests/frontend/level3/deployed.spec.js` is launched by the Python replay runner, which supplies service URLs and the replay handshake files.
It observes event arrival, measures UI clip playback availability, plays each Human clip and checks that events remain accessible after navigation.
Run it through the [replay](#replay), rather than launching it without the runner.

### Replay

The replay is the Level 3 integration check. It runs in CI only for merge requests targeting `main` and for pushes to `main`.

The runner `tests/ci/deploy.py` starts the records follower, metadata watcher, loader, clip service, API, built UI and a synthetic video buffer against the isolated `tracklens_ci` database.
Metadata enters the raw store; generated video goes only to the video buffer/clip service, outside metadata processing.
There is no camera or staging deployment.
Temporary services and directories are cleaned up on exit.

The anonymized hallway sample contains 24 completed-track messages.
One cycle supplies all 24 updates over 60 seconds. Inter-arrival gaps are divided by five.
Each track and its expected events move together, preserving track duration and event-to-receipt timing; track IDs remain unique.
The runner saves `tests/data/samples_data/replay/hallway-rule.json` in an isolated
`RULES_DIR` before starting the watcher. This 3 x 4 rule marks column 1 as source
and column 3 as destination, covering all rows. The hallway Human tracks never reach
column 0. The watcher creates no default rule (#280); the saved replay rule is
required to produce the expected events.
`RECORDS_DIR` is also isolated for each run.

The frozen expected events in `tests/data/expected_results/replay/hallway-rule-events.json`
identify the three Human tracks ending in 023, 033 and 045. Each event uses the
first path point that reaches column 3 after visiting column 1, including its
timestamp and box, the saved rule's version and `zone_id: null`.
The runner does not ask the detector for its expected answers during the test.
W-T 41-20 also checks all 24 shifted messages through the records follower and
watcher against these frozen events, including an empty second watcher run.

Normal `python -m pytest` deselects the `replay` marker.
To reproduce the MR check, first install Python 3.12, FFmpeg/ffprobe, the full package extras and the browser tools described in [Browser checks](#browser-checks):

```sh
python -m pip install -e '.[capture,store,api,test]'
npm run build --prefix src/frontend
```

Provide an isolated PostgreSQL server and create a fresh `tracklens_ci` database.
Set `DATABASE_URL` to that database; the runner rejects a different database name.
The documented local Compose server can be used after `docker compose up -d`:

```sh
docker compose exec postgres psql -U tracklens -d tracklens \
  -c 'CREATE DATABASE tracklens_ci'
DATABASE_URL=postgresql://tracklens:tracklens@localhost:5432/tracklens_ci
export DATABASE_URL
python -m pytest tests/python/level3/us001 --run-replay \
  --require-services --require-video --junitxml=reports/replay-junit.xml
```

Use the credentials/port configured for your local server.
The replay assumes a fresh database; do not point it at an existing monitoring session.
Ports 8000, 4173 and 18554 must be free.
In CI, `--run-replay` also validates the MR source and `main` target, so an incorrectly configured push job fails immediately.

The replay does not prove NFR-003 (it needs the real camera), NFR-004 (the ten-minute run is in the nightly `performance` suite, see [Nightly](#nightly)) or NFR-005, and its time limits are never relaxed to make the pipeline green.

The runner reads `REPLAY_RUN_S`, `REPLAY_SPEED`, `REPLAY_SOURCE` and `REPLAY_EXPECTED`
(run length in seconds, speed, recording and expected events). Their defaults are the
values above (60, 5, the hallway sample and its frozen events), and `integration-test`
sets none of them.

With `REPLAY_ALL_DETECTORS=1` (#1194) the replay also starts the detectors staging
runs next to watch: the frame rules, which run Man down too (#1265), and the
statistical run, with
`FRAMES_DIR`, `RULES_DIR`, `BASELINE_DIR`, `DETECTOR_CONFIG_DIR` and `DERIVED_DIR`
in its temporary folder. It then also needs:

- `REPLAY_SITE`: an output folder of the
  [synthetic site generator](data/simulations_data/nightly/synthetic-site/README.md).
  Each camera's frames are written to `FRAMES_DIR` at their scheduled time, paced
  like the track updates and re-stamped to that time, so above speed 1 their
  durations shrink by the speed (Man down's lying time too). Each replay camera
  gets the site's image size, the site's forbidden zone and Man down switched on.
- `REPLAY_BASELINE`: a baseline folder (`<camera_id>/direction.json`, ...), copied
  into the temporary `BASELINE_DIR`, never a live one.

The loader must store every detector's events, which the replay reports per
`<event_type>.<detector>` (`events_by_detector`). A detector that exits during the
replay fails it with its log. The browser test is not run in this mode, because it
expects only the planned wrong-way events, so the notification and clip latency
checks are skipped unless UI users poll the feed (below). Without the variable the
replay is unchanged.

The stress suite (#1195) also sets two variables; their defaults leave the replay
unchanged:

- `REPLAY_CAMERAS` (default 1): replay cameras 1 to N. Camera 1 is the replay
  camera; cameras 2 to N are the ten-minute hallway generator's `camera-<id>.json`
  and `stream-<id>.jsonl` beside `REPLAY_SOURCE`, each written under its own host,
  with its own rule, status file and frames (`frames/<id>` of `REPLAY_SITE`). With
  more than one camera, a relay in the runner serves the one synthetic video to
  every camera's recorder.
- `REPLAY_UI_USERS` (default 0): that many UI users poll `GET /events/feed` every
  500 ms, as the UI does. Without the browser, an event's notification time is its
  first answer to any of them, and its clip is available when the runner could
  fetch it; the notification and clip latency checks then run. These are API
  times: the browser's drawing is not included.

The replay also reports `max_schedule_lag_s`, the largest delay of any track
update or frame behind its schedule.

### Nightly

The nightly pipeline (`scripts/nightly.yml`, #420) measures quality on `main`
every night and reports the values on the status page. It never gates a merge.
Each folder under `tests/python/nightly/` is one suite and one `nightly: [<suite>]`
job, except `performance`, `detectors` and `stress`, which have their own jobs (below). The first suite, `smoke`,
only checks that the chain works.

Nightly tests record values instead of asserting targets. They follow the normal
test rules (W-T ID, `@pytest.mark.issue`, a row in the test report) and are also
marked `@pytest.mark.nightly`. Each measurement goes through the `nightly_metric`
fixture:

```python
pytestmark = [pytest.mark.issue(<n>), pytest.mark.nightly]


def test_46_1_notification_latency(nightly_metric):
    p95 = ...  # measure
    nightly_metric("Notification latency p95", p95, unit="s", target="<= 1 s",
                   met=p95 <= 1, requirement="NFR-001", goal="Performance")
```

Level 1 tests of the nightly test data itself, such as the ten-minute hallway
generator's load options (W-T 49-QA-1–4, #1193) and the synthetic site
generator (W-T 49-QA-5–9, #1196), and of the all-detectors replay's parts
(W-T 49-QA-12–15, #1194, and 49-QA-20, #1195), and of the stress ramp's break rule
and steps (W-T 49-QA-16–19, #1195) and its adaptive levels (W-T 49-QA-49–52,
#1304), are also marked
`@pytest.mark.nightly`. The merge pipeline skips them; the `nightly-checks` job
runs them every night with
`python -m pytest tests/python/level1 -m nightly --run-nightly`. They record no
measurements.

To add a suite, create its folder and add its name to the `SUITE` list in
`scripts/nightly.yml`. A suite folder without results is reported as missing.
Run a suite and the report locally with:

```sh
python -m pytest tests/python/nightly/smoke --run-nightly
python scripts/nightly_report.py
```

The `performance` suite (#661, NFR-004) has its own `nightly-performance` job
instead of a matrix entry, because it needs the [Replay](#replay) services: PostgreSQL,
FFmpeg and the built UI with browsers. It generates the fictional
[ten-minute hallway stream](data/simulations_data/nightly/ten-minute-hallway/README.md)
(120 tracks, 30 wrong-way events) and replays it once at speed 1 for 600 s through the
whole stack. Its tests read that one run: updates supplied, processed and dropped, the
maximum input schedule lag, the replay duration, how many of the 30 events got a
notification and a playable clip, and the notification latency p50, p95 and maximum
(NFR-001, #662; an event without a notification counts as missing), and the clip
latency p50, p95 and maximum (NFR-002, #663; an event without a playable clip counts as
missing). The job takes about 15 minutes (25-minute timeout).
Run it locally with the Replay prerequisites and a fresh `tracklens_ci` database:

```sh
python -m pytest tests/python/nightly/performance --run-nightly \
  --require-services --require-video
```

The `detectors` suite (#1194, NFR-004) has the `nightly-detectors` job, which
extends `nightly-performance` for the same services and setup. It builds the Wrong
way and Long dwell baselines from one normal day of the synthetic site (seed 2) in a
temporary folder, keeps the frames of the site (seed 1, 1.2 h) from 20 s before its
injected Forbidden zone to 20 s after its injected Man down, and replays them with the
hallway stream of the same length (`--run-s`, about 744 s) at speed 1 and
`REPLAY_ALL_DETECTORS=1`. Its tests record the events stored per detector (Wrong
way from watch, Forbidden zone, Man down, statistical Wrong way, and the others
together) and that the two extra detector processes ran to the end and were
stopped. The job takes about 20 minutes (30-minute timeout). Run it locally like
`performance`, with `tests/python/nightly/detectors`.

The `stress` suite (#1195, NFR-004) has the `nightly-stress` job, which also extends
`nightly-performance` (60-minute timeout). It builds the same baseline, then ramps
one load dimension at a time while the others stay at the base level (speed 1,
1 camera, 0.2 tracks/s, 10 frames/s, 1 UI user). Each ramp checks its base level
in a 30 s step, then tests at most 3 levels one unit apart next to the limit of
earlier nights, read from the status page's published nightly history (#1304).
Without a usable night it uses the fixed levels: replay speed 1, 2, 5, 10, 20;
cameras 1, 2, 4, 8; tracks per second 0.2, 0.5, 1, 2, 5; frames per second per
camera 1, 5, 10, 25; UI users 1, 5, 10, 25. Each step generates its hallway stream
and site, resets `tracklens_ci` and replays 90 s with `REPLAY_ALL_DETECTORS=1`. A
step breaks when an update is dropped, a notification takes over 1 s (NFR-001), a
clip over 2 s (NFR-002), the replay falls over 1 s behind, or the replay fails; a
ramp going up stops at its first broken step, one going down at its first held
step, and the next ramp still runs. No step starts
that could end after 55 minutes of the job. The break rule and the steps are in
`tests/ci/stress.py`; each step's logs and measurements are kept in
`reports/stress/<dimension>-<level>/`. How to read the results is in
[the nightly README](python/nightly/README.md#stress).

The results are in `reports/nightly/`: `<suite>.json` per suite, plus
`nightly.json` and `quality-report.md` from the report script.
To try the whole pipeline on a branch, use *Build → Pipelines → Run pipeline* with
the variable `NIGHTLY=true`; only the default-branch schedule publishes.

### Reports

| Language | Test directory | JUnit XML report |
| --- | --- | --- |
| Python | `tests/python/` | `reports/python-junit.xml` |
| Level 2 Python | `tests/python/level2/` | `reports/level2-junit.xml` |
| Level 3 Python | `tests/python/level3/` | `reports/level3-junit.xml` |
| Mocked UI (CI, two shards) | `tests/frontend/level2/` | `reports/ui/shard-{1,2}/ui.xml` |
| Mocked UI (local full run) | `tests/frontend/level2/` | `reports/ui.xml` |
| Replay UI | `tests/frontend/level3/` | `reports/deployed-ui.xml` |
| Nightly suites | `tests/python/nightly/<suite>/` | `reports/nightly/<suite>.xml` |

GitLab keeps `reports/` for one week, including reports from failed jobs.
The nightly pipeline keeps only `reports/nightly/` (with `nightly.json` and
`quality-report.md`), for 90 days. `nightly-performance` also keeps its replay
logs and measurements in `reports/`.
Besides the JUnit reports, it holds `deploy-metrics.json`, the replay's input/plan/observation files, service logs, screenshots and failure traces.
Required missing Python packages, PostgreSQL, FFmpeg/ffprobe or browsers fail their jobs.
A green job with skipped service tests does not count as passing those checks.
The browser JSON reports retain actual and expected statuses for expected failures; Playwright JUnit alone counts an expected failure as passed.
The lint and syntax jobs show results in the job log.

### Documentation build

The Python unit job installs Git for `tests/python/test_docs_build.py`.
Run these tests locally with `python -m pytest tests/python/test_docs_build.py` with Git on PATH.
They create temporary repositories using fictional inputs under `tests/data/samples_data/docs-build/`,
use the Pandoc stub under `tests/data/mocks_data/docs-build/`, and compare transformed Markdown with `tests/data/expected_results/docs-build/`.
These tests exercise script behavior; they do not verify PDF rendering.
Check shell syntax with `sh -n scripts/build-docs.sh`.

Run `sh tests/docs/build-smoke.sh` locally with Git, Pandoc, and LaTeX to reproduce the real PDF test.
The test creates tags only in a temporary repository and requires no project releases.
A unit test also verifies that documents without tags build a header-only revision table.
