# Overall Workflow

When a cross-functional team creates an issue, it gets the red label "Test needed". The label blocks the issue, so no developer works on it until its tests are written.

The issue is unblocked when the testers have made sure of the following:

- all the necessary tests for an issue have been created and added to the CI/CD pipeline.
- the test id:s (W-T or W-TEAM-ID) are stated in the issue description.
- the red label "Test needed" is changed to the yellow "Ready for dev".
  Development can therefore only start after the necessary tests are written, in line with TDD.
  When a developer starts work, the label is changed to the blue "In progress".

When development is complete and all tests pass (on push and merge request), the CI/CD pipeline turns green and the changes are ready to merge. Testers also run tests on the main branch from time to time, to check that the quality criteria are met.

# Scope and objectives

- In scope: ensuring requirements of the product are met.

- Objective 1: all issues have at least one automated test before development, inline with TDD.
- Objective 2: no release to Axis with a failing test or an open critical bug
- Objective 3: find defects at the cheapest stage possible

# Test levels and approach

Tests follow a four-level pyramid. A level runs only when the previous level has passed. Nothing is merged unless every test in the pipeline (Levels 1–3) is green. Acceptance tests are carried out at every level of the pyramid, following each issue's acceptance criteria, but the customer is not involved in them.

- Levels 1–2 run on every push to a merge request (MR) and to main. A push to a branch without an MR starts no pipeline.
- The UI tests against mocks run only when the UI, its tests or its mock data change, because other changes cannot affect them.
- Levels 1–3 run on every merge request (MR).
- Level 4 is outside the CI/CD pipeline.

## Level 1: Fast checks

- Unit tests, lint and compile
- **Runs on every MR and on every push to main**

## Level 2: Contract and small integration

- API contract checks and basic ERD schema checks
- Small integration tests between a few functions and classes
- **Runs on every MR and on every push to main**; the UI tests against mocks run only when the UI or its mock data change

## Level 3: Integration tests

- Bigger integration tests across functions and classes
- Replay check: a recorded camera session is replayed through the whole system to measure response times
- **Runs on MR**

## Level 4: Human test (exploratory)

- The only test done by a human, and the final check before a release to Axis
- The tests are made by the QA Team and are used both to find bugs (normal and critical), and to measure quality metrics to ensure a qualitative product and release
- Problems found are reported as Bug issues; a critical bug stops the release
- The events are also tested live, with two cameras and people walking through set scenarios. How to do it is described in How to Test Metrics (`docs/how-to-test-metrics/`).

## Nightly quality measurements

The nightly tests are for internal use, so that a commit that makes the system slower or its detectors worse is found within a day. They run tests too slow for the merge pipeline and record values instead of passing or failing.

The nightly measurements follow the non-functional requirements (speed and load) over time on `main`, outside the pyramid, so they never block a merge. They run at 02:00 (`scripts/nightly.yml`), and the results are shown on the status page.

- Smoke: the nightly chain works, from a recorded value to the status page
- Performance: ten minutes of track updates through the whole system, measuring notification time (NFR-001), clip time (NFR-002) and whether the system keeps up (NFR-004)
- Detectors: every detector runs in one replay of a synthetic site, and its events reach the event store (NFR-004)

# Test levels time plan

For the first sprint of the project and the creation of the MVP, only Levels 1, 2 and 4 were used. During sprint 2, integration tests were implemented more widely.

Level 4 runs in relation to milestones, sign-offs and customer presentations, usually two days before each event.

# Test case design

Testers design the test cases for an issue before development starts:

1. Read the issue's acceptance criteria and the requirements it relates to.
2. List the inputs, outputs and states the feature has.
3. Choose test cases with the techniques below. Each case gets a test ID (see 'Test cases' below)
4. Put the input and expected output in `tests/data/` and write the test so it fails (xfail) until the feature exists.

| Technique                  | How we use it                                                             | Example W-T IDs                                                                          |
| -------------------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Boundary value analysis    | Test just below, at and just above every limit in a requirement or config | 41-16/41-17 (d_min), 41-73–41-75 (n_min), 41-121 (0.5 s clock), 41-95 (equal timestamps) |
| Equivalence partitioning   | One test per class of input: valid, invalid, missing                      | 41-2 (missing field), 41-79 (non-person track), 41-127 (invalid messages)                |
| Negative testing           | Invalid input is rejected and leaves the system unchanged                 | 41-101 (empty cell set), 41-111 (rejected save)                                          |
| State transition testing   | Test each change between states, and what stays the same                  | 41-108–41-112 (draft, save, reject, delete a rule)                                       |
| Expected-result comparison | Compare output with a stored, reviewed result (golden file)               | 41-128 (hallway recording), replay events                                                |
| Repeatability              | The same input always gives the same output                               | 41-71, 41-129                                                                            |
| Regression testing         | A found bug gets a test that keeps it fixed                               | 41-139                                                                                   |
| Performance testing        | Measure against the time limits in the requirements                       | 41-29 (NFR-001), 41-30 (NFR-002)                                                         |
| Exploratory testing        | Unscripted human testing at Level 4                                       | —                                                                                        |

Mocks replace the camera, database and API where the real system is not needed (`tests/data/mocks_data/`). Anonymised recordings from the camera are replayed for realistic input (`tests/data/samples_data/`).

# Test cases

Every test has its own test ID. From week 47, the format of the test ID:s changed, to resolve merge conflicts in the test report. Below is the following test ID formats:

- W-T ID (week-test): the week it was written, a dash, then the test number (for example 42-124 = week 42, test 124.)
- W-TEAM-T ID (week-cross-functional-team-test ID): the week it was written, a dash, the cross-functional team that the tester who writes the test belongs to, a dash, and then the test number (for example 47-CT4-130 = week 47, core team (cross-functional team) 4, test 130)

A test ID belongs to one test case: it is used in one test file and has at most one row in the
test report. The Level 1 check `tests/python/level1/verification/test_wt_ids.py` fails otherwise.
All current tests, with description, issue, requirement and result, are listed in the
test report (`docs/test-report/01-test-report.md`), one table per week.

# Traceability

- Every issue has at least one automated test attached to it, with its own test ID (a W-T ID or a W-TEAM-T ID)
- Every automated test is named `test_<week>_<test-number>_<test-name>()` (for example `test_12_14_login()` for W-T ID 12-14) or `test_<week>_ct<team>_<test-number>_<test-name>()` (for example `test_47_ct4_130_learning_window_resize()` for W-TEAM-T ID 47-CT4-130), since a Python name cannot contain a dash
- Every automated test is marked with the issue it tests, `@pytest.mark.issue(<issue-number>)`
- Every test, passed or failed, is added to the test report (`docs/test-report/01-test-report.md`)
- Tests written before development are marked `xfail(strict=True)`, so they fail without blocking the pipeline. The developer deletes the marker when the feature is done (see `tests/README.md`)
- Manual tests also get a W-T ID or W-TEAM-T ID, and are listed in the test report as "Manual, Level 4"; their evidence goes in the issue or merge request

# Entry and exit criteria

| Criterion       | Entry (testing can start)                                       | Exit (testing is done)                                                                     |
| --------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Issue level     | Requirements are defined, and it is agreed how they are tested. | All linked tests pass, no open critical bugs.                                              |
| Merge request   | Level 1–2 checks pass on push.                                  | Levels 1–3 pass.                                                                           |
| Release to Axis | The pipeline on main is green.                                  | The Level 4 human test is done, no tests are failing, and there are no open critical bugs. |

A bug is a fault as defined in the QA plan (Fault management, "What counts as a bug"). A bug is critical when one of these is true:

- a requirement of a Priority 1 (must have) user story fails, and there is no workaround;
- the system stops, or loses or corrupts stored data.

When it is unclear whether a bug is critical, the QA Lead decides. An open critical bug always stops a release to Axis.

# Roles and responsibilities

| Task                                       | Role                            |
| ------------------------------------------ | ------------------------------- |
| Requirements                               | Analysts                        |
| Writing unit, integration and system tests | Testers, led by QA Lead         |
| Pipeline and deploy jobs                   | Pipeline and Deployment Manager |
| Environments and branching                 | Config Manager                  |
| Release decision                           | Company 1                       |

# Test environment and data

| Environment | What it is                                                                                                                                         | Data                                                                                                                                         | Used for                                                                                                     |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Local       | Developer's computer: Python 3.12, PostgreSQL 17.11 in Docker Compose, FFmpeg, Node with Playwright. Tests use their own `tracklens_test` database | Mocks, samples and expected results from `tests/data/`                                                                                       | Writing and running tests before pushing (Levels 1–3)                                                        |
| CI          | GitLab pipeline with pinned images: Python 3.12 (Level 1), plus a PostgreSQL 17.11 service (Level 2), plus FFmpeg, Node and Chromium (Level 3)     | Same as local; Level 3 replays an anonymised hallway recording (24 tracks in 60 s) with synthetic video into its own `tracklens_ci` database | Levels 1–3, automatically                                                                                    |
| Staging     | The course Kubernetes cluster, deployed automatically after every push to `main`; HTTPS with basic auth. **No camera**                             | No live data                                                                                                                                 | Checking that a release deploys and starts                                                                   |
| Live camera | The Axis camera on the lab network, with the full system run locally                                                                               | Real metadata and video; never committed                                                                                                     | Measuring notification time, clip time and clock alignment against the real camera; needs booked camera time |

Test data in `tests/data/` is fictional or anonymised: `samples_data/` (realistic input, including recordings from the camera), `mocks_data/` (stand-ins for the camera, database, API and UI), `simulations_data/` (larger scenarios) and `expected_results/`. Real recordings are never committed.

| Tool                | Used for                                                                                       |
| ------------------- | ---------------------------------------------------------------------------------------------- |
| pytest              | Python unit, contract and integration tests; `@pytest.mark.issue`, strict xfail, JUnit reports |
| Playwright          | Browser tests of the UI, against mocks (Level 2) and the running system (Level 3)              |
| Ruff                | Lint and format checks (Level 1)                                                               |
| httpx               | Calls to the Query API in contract tests                                                       |
| PostgreSQL, Alembic | Database and migration tests                                                                   |
| FFmpeg              | Synthetic video for the video buffer and clip tests                                            |
| GitLab CI/CD        | Runs the levels (`scripts/test.yml`); tool versions and images are pinned                      |

# Deliverables

- Test_Plan.md
- Test_Report.md: test status - expected fail (xfailed), expected pass (xpassed), not implemented

# Risks and mitigation

| Risk                                                                     | Mitigation                                                                                                         |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ |
| The tests are poorly implemented.                                        | Test on main from time to time, to find bugs and defects and check that the quality criteria are met.              |
| Tests are too strict, so nothing is merged.                              | Write mock code when needed, and be precise in the tests.                                                          |
| Our fake test data may not look like real camera data.                   | Make test data from recorded camera data.                                                                          |
| We may not get enough time with the real camera.                         | Use recorded camera data and mocks, and book camera time early (see Test environment and data).                    |
| Performance (speed) tests may give different results each time they run. | Run performance (speed) tests on the same machine every time, with an agreed margin of error.                      |
| Some requirements don't say how they should be tested.                   | Testers and Analysts agree on how to test them before development starts.                                          |
| If testers fall behind, developers can't start work.                     | Write tests for the most important issues first, and get help from developers when needed.                         |
| Requirements may change after the tests are written.                     | Tests are linked to requirements (through the issue description), so update the test when the requirement changes. |
| The pipeline may get so slow that developers wait too long.              | Keep the push checks fast, run slow tests only on merge requests, and change the MR checks if they take too long.  |

# Version handling

- Every change to the test plan, however small, raises its version by 0.1 (1.2 to 1.3) in the same merge request: `version`, `subtitle` and `date` in `00-index.md`. Every change is then visible in the revision history and can be found again.
- After the merge, the author creates an annotated tag `tespla-v<version>` on the merge commit, with a one-line message saying what changed (no vertical bar). The revision history in the PDF is built from these tags.
- If two open merge requests change the test plan, the one merged second takes the next number when it is updated from `main`.
- About once per month, the testers agree that the current version becomes the next major version (for example 1.7 to 2.0). This goes through the formal inspection in step 8.2 of the documentation routine (`docs/guidelines/Routines-documentation-markdown-EN.md`).
- Only major versions are published in Teams under `General/Files/Output`, unless a minor version contains something the course lead should know about.
- The test report is versioned at the end of every sprint. The test report is then tagged `tesrep-v<version>` but can only be tagged V1.0, V2.0, etcetera. Minor changes from merge requests are not versioned one by one.
- The version change in the same merge request deviates from step 8.3 of the documentation routine.
