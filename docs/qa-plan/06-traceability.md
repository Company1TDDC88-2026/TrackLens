# Traceability and collaborative workflow

To make the work between P&S and R&D go smoothly, we try to communicate openly and give constructive feedback on both information and code.
We keep traceability from the requirements from Axis, through design choices and issues, all the way to tests, code, faults and deliveries.
Sensitive metadata and Axis technology are kept confidential according to the signed Undertaking of Confidentiality.

Traceability lets us answer two questions at any time: is every requirement from Axis built and tested, and why does a certain piece of code or test exist?
It also shows what is affected when a requirement changes, so the right tests can be updated.

## How traceability works

| Link | How it is done |
|---|---|
| Requirement → design | The architecture notebook and the data models point out which requirement a design choice comes from. For example, the architecture notebook connects FR-018 to its goal that every result can be explained. |
| Requirement → issue | The requirements are in the system specification, and they also have work items in GitLab, for example #58 (FR-018). The issue that implements a requirement links to it, and the issue creation guidelines ask that its title names the team and the requirement, for example `CT3-FR053-01-…`. |
| Issue → tests | Every test is marked with `@pytest.mark.issue(<n>)`, and the issue lists the W-Team-T IDs of its tests. |
| Tests → code | The merge request that implements the issue removes the xfail markers from its tests and closes the issue. |
| Tests → results | The test report lists every test with W-Team-T ID, issue, requirement and result. |
| Fault → requirement | A problem that matches the definition of a bug gets its own issue with the `Bug` label, and the issue names the requirement that is not met. From a requirement, its faults are found by searching the issues for the requirement ID, and through its tests in the test report. |
| Fault → correction | The merge request that fixes the bug closes the bug issue, and the fix gets a regression test marked with the bug's issue number. So the bug leads to its fix and its test, and the fix leads back to the bug (see Fault management). |
| Delivery | Axis reviews the system at the end of each sprint, and the final system is delivered through Git (architecture notebook). Released document versions get a Git tag, for example `qaplan-v1.1`. |

## How an issue moves through the workflow

The links above are made at fixed steps, which follow `AGENTS.md` and the Test Plan.
The labels on the issue board show where an issue is.

| Step | Who | What happens |
|---|---|---|
| 1 | Analyst or developer | The issue is created from a requirement, with acceptance criteria, and gets the label *Test needed*. |
| 2 | Tester | Creates a test issue (`Test: #<n> …`), writes the tests from the acceptance criteria and marks them `xfail`, because the code does not exist yet. Each test gets a row in the test report with the status `xfailed`. |
| 3 | Developer and tester | The test merge request is reviewed, usually by the developer who will build the issue. After the merge the issue lists its W-Team-T IDs and gets the label *Ready for dev*. |
| 4 | Developer | Builds the feature on an issue branch (*In progress*). The first commit removes the `xfail` markers, and the rows in the test report are set to `xpassed`. A developer does not change a test to make it pass. |
| 5 | Tester | The pipeline is green and the tester checks that the feature's tests pass. For code a green pipeline is enough, so no separate approval is required (see Reviews and standards). The developer then merges, and the merge closes the issue. |
| 6 | Pipeline and QA Lead | Level 3 runs on `main`, the nightly pipeline measures the quality goals, and the Level 4 human test is done before a release to Axis. |

## Faults in both directions

A fault can be traced to its requirement and to its correction, and back again, through a chain of links that already exist in GitLab.
This is how the chain is followed in each direction:

**From a requirement to its faults.**
The requirement ID (for example FR-018) is in the requirement column of the test report, so the W-Team-T IDs that check it are found there.
When such a test fails on `main`, or a non-functional requirement's test fails, it is handled as a bug (see Fault management), and that bug issue names the requirement and the W-Team-T ID.
Searching the issues for the requirement ID finds the bugs reported against it, but the ID is written in more than one form (for example `FR-018` and, in some issue titles, `FR018`), so a search may need both.

**From a fault to its requirement.**
The bug issue names the requirement that is not met, or the acceptance criterion of the issue it came from, and that issue names its requirement.
The bug template has no field for the requirement yet, so the reporter writes it in the description.
Where the bug was found by a test, the test's row in the test report gives the requirement directly.

**From a fault to its correction.**
The fix is made on a branch named after the bug issue, the commits name the issue, and the merge request says `Closes #<n>`, so GitLab links the merge request to the bug and closes it on merge.
The regression test for the bug is marked with the bug's issue number, and the fix gets a line in the changelog under the release it went out in.

**From a correction back to the fault.**
A commit on `main` names its issue, and the merge request it came from is shown on the commit in GitLab, so from any line of code `git log` or `git blame` leads to the merge request and from there to the bug.
The changelog does the same for a release: each line names the issue.

Example #205: the bug issue (9 October) led to the regression tests in test issue #343 (!178, 15 October) and to the fix in !184, which closed the bug on 16 October.
From !184, the issue and the tests are one click away, and from the tests, the bug.

The weak point in the chain is the first link, from the bug to the requirement, because it depends on the reporter writing the requirement in.
No issue tracks adding a requirement field to the bug template yet, so for now this link rests on the reporter.

## Progress against the plan

The same links also show how far the work has come, so that actual progress can be compared with the plan.
Progress can be followed in several places, most of them produced by the tools (the test report is kept up to date by hand):

| Where | What it shows | Who it is for |
|---|---|---|
| The issue board | Which step each issue is at, through the labels *Test needed*, *Ready for dev* and *In progress*, and which issues are closed | The teams, daily |
| The test report | Every planned test: `xfailed` means the feature is not built yet, `xpassed` means it is built and works. The share of `xpassed` is the share of the planned work that is done. | Testers, QA Lead, supervisors |
| The [Development overview](https://company1-aada11.gitlab-pages.liu.se) | Built by every pipeline on `main`: test results per level, expected failures per issue, open bugs and whether the staging deploy worked | Anyone, at any time |
| The weekly status report | The Project Manager's summary in Teams every Monday, with the hours per person | Supervisors, the whole company |
| QA status in this plan | The quality numbers per sprint, side by side | Supervisors, management |

The test report is the most exact of these, because every test was written before the code from the acceptance criteria of its issue.
A sprint where many tests stay `xfailed` is a sprint where the plan was bigger than what was built, and that is visible without anyone having to say it.

## Example: FR-018

| Step | Item |
|---|---|
| Requirement | FR-018 (#58): every statistical Wrong way event must show why it was flagged, so the operator can understand it |
| Design | The second goal in the architecture notebook, that every result can be explained, and section 2.5 of data model 02, which lists the fields each event carries |
| Issue | #99 CT3: FR-018 Output explanation data with each statistical event |
| Tests (written first) | W-T 41-81 to 41-84, test issue #126, merged in !60 on 6 October |
| Code | !98 Add statistical event explanations (#99), merged on 7 October |
| Result | The test report shows 41-81 to 41-84 as xpassed |
| Delivery | The change was on `main` when Axis reviewed sprint 1 on 9 October |
