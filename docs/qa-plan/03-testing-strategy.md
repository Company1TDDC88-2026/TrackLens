# Testing strategy and the CI/CD pipeline

We do not leave testing until the end of the project. Quality is built continuously.
We use Test-Driven Development (TDD), which means that the tests for an issue are written from its acceptance criteria before anyone starts coding.
The specifics of how TDD is applied in this project are described in the [Test Plan](../test-plan/01-test_plan.md).
We work test-first because it forces us to agree on what a feature should do before it is built, and because a bug is much cheaper to fix when it is found right away than when Axis finds it in a demo.

Our rule is that no code is merged into main until it passes all pipeline stages.
We check our work on four levels, three in the pipeline and one by hand.
The fast and cheap checks run first, so that a simple mistake stops the pipeline within minutes, and the slower and bigger tests only run when the simple ones have passed:

- **Level 1 (Fast checks):**
  Unit tests, linting and compilation run on every push to a merge request and to main.

- **Level 2 (Contract and small integration):**
  API contract checks, database schema checks and small integration tests run on every push to a merge request and to main.
  UI tests against mocks run when the UI, its tests or its mock data change, because other changes cannot affect them.

- **Level 3 (Integration tests):**
  Bigger integration tests and the replay test run on merge requests and on the merged commit on main.
  The replay test sends a recorded camera session through the whole system and measures the time limits in the requirements (see Quality goals).

- **Level 4 (Human test):**
  Before a release or delivery to Axis, the system is used by hand, without a script, the way an operator or an admin would, to find the problems the automated tests cannot: usability, odd input and unexpected sequences. The Quality Team runs this Level 4 human test and defines the metrics and the test method for it. Each team also tests its own events against the cameras and reports bugs, whatever the role, developers included.
  The Test Plan says this is usually done about two days before each milestone or customer presentation. The first planned human test was done on 5 November in the lab, the day before the demo at Axis on 6 November.
  What it showed is described under sprint 2 in QA status.
  Since sprint 3 there are also scheduled sessions every week, on Wednesday and Friday, where testers and developers try the system against the real cameras. The Level 4 test now runs in these weekly sessions and in the group test days before a release, so it is no longer a one-off before each demo.

Until Test Plan 2.3 the plan had five levels, with an AI system test as Level 4.
That level was never turned on, and on 16 November the testers removed it and made the human test Level 4 (#720, Test Plan 2.3).
This plan follows the Test Plan's numbering from version 1.5.
Earlier sprints in QA status refer to the human test as the Level 5 test, because that was its name at the time.

Besides the four levels, a nightly pipeline has run on `main` since sprint 3 (#420).
It measures things that take too long for every merge, for example a ten-minute replay that measures NFR-001, NFR-002 and NFR-004, and writes them to a nightly report.
These measurements never stop a merge. They show the QA Lead and the testers if a quality goal is slowly getting worse. These nightly numbers are for internal monitoring only; they are not the performance figures the Quality Team set out to report to Axis.

## The four levels and the V-model

Many projects describe testing with the V-model, where each development step has a matching test step.
We do not use those names, but our four levels cover the same steps:

| V-model step | Where we do it |
|---|---|
| Unit testing | Level 1 |
| Integration testing | Level 2 (small integrations) and Level 3 (bigger integrations) |
| System testing | The replay test at Level 3, which runs a recorded session through the whole system, and the live sessions with the cameras |
| Acceptance testing | Every test is written from the acceptance criteria of its issue, so acceptance is checked at all levels. Level 4 and the review by Axis at the end of each sprint check the whole release. |

The Test Plan says that the customer is not part of our acceptance tests, so the review by Axis is feedback on the release, not a formal acceptance test.

## Quality gates

The Test Plan has entry and exit criteria that work as quality gates.
We use them so that the same rules decide when work is done, no matter which team did it:

| Gate | Passed when |
|---|---|
| Issue | All tests linked to the issue pass and no critical bug is open |
| Merge request | Levels 1–3 pass. For code the green pipeline is enough and the author merges; a document or shared-config change is shown to a named person in the merge request first |
| Release to Axis | The pipeline on `main` is green, the Level 4 human test is done, no test fails and no critical bug is open, and the company decides together that it is good enough and which parts to demonstrate |
| Final delivery to Axis | Everything above for the final release, plus the final-deliverables list Axis sent us in Teams (General channel): the source code on GitHub under the MIT license, the documentation and the scripts needed to set the system up, a README that explains the setup (a container with everything in it is welcome), the evaluation of the solution that the assignment asks for, and a recorded final demo. The QA Lead goes through the list before the email to Axis is sent. |

The last gate is new in version 1.5.
Axis described the final deliverables in writing after we asked for it at the sprint review, so that the last sprints can be planned against a known list instead of a guess.

## Test tools and how test results are reported

Our tests are written with pytest (Python tests), Playwright (browser tests of the UI) and httpx (API calls in contract tests), and Ruff checks the code style.
GitLab CI/CD runs all of them, with pinned versions, as described in the Test Plan.
The results are reported in five places, so that everyone can see them without asking the testers:

| Where | What it shows | Who looks at it |
|---|---|---|
| The merge request | The pipeline result and the test results of every job, so a failing test is seen before the merge | The developer, and anyone they ask to look |
| [Development overview](https://company1-aada11.gitlab-pages.liu.se) | A page built by the `deploy-status` job in each pipeline on main, with test results per level, failing jobs, the staging deploy, expected failures per issue and open `Bug` issues | Anyone who wants a quick overview |
| Test report | Every test with W-Team-T ID, issue, requirement and status. Testers add tests as `xfailed`, developers change them to `xpassed`, and the report is version-tagged (`tesrep-v1.0` and `tesrep-v2.0`) | Testers, QA Lead, supervisors |
| Level 4 results | Manual tests get a W-Team-T ID and are listed in the test report as "Manual, Level 4", with the evidence in the issue or merge request. Problems become `Bug` issues | QA Lead, Product Manager, Project Manager |
| QA status | The summary per sprint in this plan | Everyone, supervisors |

## Staging

After every merge, the pipeline deploys `main` to the staging environment.
From 16 October the deploy failed because the cluster had reached its limit of Secrets. This was tracked in #371, which was closed on 1 November.
The deploy still failed after that, and from 2 November the cause was that the cluster started to enforce network rules that blocked the traffic to our app (#405).
There was no green pipeline on `main` from 16 October until late on 3 November. Of the 77 failed pipelines in that time, 73 failed on the staging deploy.
Since then the staging deploy has worked again, and the later environment setup, including the lab uplink to staging, is described in the architecture decisions.

## CI minutes and the length of the pipeline

The pipeline is only useful if it can run.
Our GitLab CI minutes are shared with Company 2 and the labs, and they ran out on 18 October and again on 9 November.
Both times every pipeline failed until the school gave us more minutes.
On 10 November the Pipeline and Deployment Manager changed the pipeline so that it should use about half as many minutes (!340).

A long pipeline is also a quality problem in itself: the testers said in sprint 2 that waiting for a green pipeline had become the slowest part of writing a test.
Two more changes are being looked at by the testers and the Pipeline and Deployment Manager:

- Run Level 2 and Level 3 in parallel instead of one after the other. This saves time but changes the rule in the Test Plan that a level runs only when the previous one has passed, so the Test Plan owners decide.
- Shorten the pipeline that runs on `main` after a merge, since the same tests have just passed on the merge request. Level 3 on `main` has caught a problem before that only showed up there (#171 in sprint 1, where the replay check was skipped outside merge requests), so the QA Lead's view is that the tests should stay and only the duplicated builds go.

By the end of the project neither change had been made, so the pipeline still runs the levels in order.
