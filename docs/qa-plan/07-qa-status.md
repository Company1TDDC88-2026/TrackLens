# QA status per sprint

This chapter is updated by the QA Lead at the end of every sprint.
It sums up how the quality work went, using numbers from GitLab and the test report.
Looking back after every sprint is how we find out what works and what does not, so that we can improve the way we work in the next sprint instead of repeating the same mistakes.
The evaluation of each sprint is also the QA Lead's input to the process evaluation in the Process Management Framework, which goes through the sprint retrospectives after every sprint.
A new section is added for every sprint, so the chapter grows through the project, and the table below is extended with one column per sprint.

## What we measure

Each sprint we report how the measurable targets in Quality goals were met.
We also count two things that show how much quality work was done: merged merge requests to `main`, and test issues (named `Test: …`) with their new test IDs in the test report.
Bugs are counted by the definition in Fault management, with or without the `Bug` label.
We also counted how many merged merge requests had an approval in GitLab, shown below, up to when approvals were no longer used; how review works now is described in Reviews and standards.

## The sprints side by side

| Measure | Sprint 1 | Sprint 2 | Sprint 3 | Sprint 4 |
|---|---|---|---|---|
| Merged merge requests | 115 | 146 | 179 | 293 |
| With an approval in GitLab | 114 | 52 | 16 | – (no longer used) |
| Test issues created | 48 | 54 | 90 | 131 |
| New test IDs in the test report | 297 | 326 | 473 | 1278 |
| Pipelines on `main` that passed, of those that finished | 91 of 103 | 53 of 130 | 109 of 115 | 187 of 202 |

The sprint 1 to 3 numbers were read on 15 November, and the sprint 4 numbers on 4 December.
The clear trend is that we write more tests each sprint and `main` is green again.
Sprint 5 and the final delivery week are not in the table: they were stabilisation and testing with little new development to count, so their quality work is described in the Sprint 5 and Final delivery sections below.

## Sprint 1 (28 September – 9 October)

Sprint goal, as described in the Test Plan: build a first working version of the whole system that Axis can review, and start working test-first in all teams.

### Numbers

| Measure | Result |
|---|---|
| Merged merge requests | 115 |
| Test issues created | 48 |
| New tests (week 41) | 297 W-T IDs |
| Bugs reported | 2 with the `Bug` label (#171, #205). #122 was also a bug by our definition, but it had no label. |
| Bugs closed | 1 (#171) |
| Pipelines on `main` | 91 passed, 12 failed, 13 canceled |
| Why `main` failed | Staging deploy (7), integration test (2), document build (2), UI test (1) |
| NFR-001 (notification within 1 s) | Met, 41-29 passes |
| NFR-002 (clip within 2 s) | Not met, 41-30 fails (#122) |

### What happened in the sprint

| Date | What happened |
|---|---|
| 1 October | The Test Plan was released as version 1.0 (`tespla-v1.0`). |
| 5 October | The testers' way of working was set up in the repository: folders for each test level and a marker that links each test to its issue (#112). |
| 6 October | The tests that replay a recording were added to the pipeline (#118). They showed that clips take 15–17 s instead of 2 s, so #122 was created. |
| 8 October | Level 3 started to run on `main` as well, not only on merge requests (#170). The same morning it found a bug (#171), which was fixed about 15 minutes after it was reported. |
| 9 October | A new bug was reported (#205): after a restart, a detector could stop working for one camera. |

### Open quality problems after the sprint

- NFR-002 is not met: clips take much longer than 2 s (#122).
- #205 was still open: after a restart, a detector could stop working for one camera.

### Evaluation

This evaluation was written by the QA Lead in sprint 2, when this chapter was started.

**What went well:**
The Test Plan was released in the first week, so all teams had the same rules for testing from the start.
The test-first way of working was set up and used from the first sprint.
Running Level 3 on `main` paid off at once, since it found a bug that was fixed within minutes.

**What could be improved:**
The QA plan existed, but it was not released the way our documentation routine describes, with an inspection, a version number and a tag.
Seven of the twelve red pipelines on `main` came from the staging deploy, which made it harder to see when the product itself was broken.
Only two bugs were reported as issues, so smaller problems may have been fixed without being tracked.

**What we have changed since:**
The QA plan was inspected and released as version 1.0 on 29 October (#382).
The staging problem got its own issue in sprint 2 (#371).
Since version 1.3 the QA plan defines what counts as a bug.

## Sprint 2 (12 October – 6 November)

Sprint 2 ended with the demo at Axis on 6 November.

### Numbers

| Measure | Result |
|---|---|
| Merged merge requests | 146, of which 52 had an approval in GitLab |
| Test issues created | 54 |
| New tests (weeks 42–45) | 326 W-T IDs, of which 15 are marked "not implemented" |
| Bugs reported | 2 by our definition (#371, #405). Neither had the `Bug` label. The only issue that got the label (#386) is a feature. |
| Bugs closed | 4 (#205, #371, #122, #405) |
| Pipelines on `main` | 53 passed, 77 failed, 25 canceled |
| Why `main` failed | Staging deploy (73), integration test (3), and one pipeline on 18 October where every job failed because the CI minutes had run out |
| NFR-001 (notification within 1 s) | Met in the replay, 41-29 passes. Not met in the live test on 5 November, see below. |
| NFR-002 (clip within 2 s) | Met since 3 November, 41-30 passes (#122 closed) |
| Documents released | QA Plan 1.0 to 1.3, Test Plan 1.1 to 2.0, Test report 1.0, Architecture notebook 1.0, Risk document 1.0 |

### What happened in the sprint

| Date | What happened |
|---|---|
| 16 October | #205 from sprint 1 was fixed and closed. |
| 16 October – 3 November | `main` was red almost the whole time because the staging deploy failed (#371, and then #405). The first red pipeline was on 16 October and the last on 3 November. |
| 18 October | The group's CI minutes ran out for the first time. |
| 29 October | The QA plan was released as version 1.0 after a formal inspection (#382). |
| 3 November | The clip latency was fixed and #122 was closed, so NFR-002 is met. |
| 4 November | The Test Plan 2.0, the Test report 1.0, the Architecture notebook 1.0 and the Risk document 1.0 were released. |
| 5 November | The first planned human test (then called the Level 5 test, now Level 4) was done with the camera in the lab. |
| 6 November | The QA plan 1.3 was released, and the system was shown to Axis. |

### The human test on 5 November

The QA Lead prepared the test, and it was done in the lab with the camera.
During the test the notification time was measured for 47 events from 26 tracks.
From the moment the camera's message reached the system until the notification was shown, it took about 1.2 s, and 36 of the 47 notifications took more than 1 s.
The replay test 41-29 passes, so the limit in NFR-001 is met with recorded data but was not met in this live test.
The measurement also showed that the camera sends a track about 20 s after the person has left the view, so the operator sees the notification much later than the event.
This delay is in the camera and not in our system.

Two follow-ups were created in sprint 3: #658, where the Events page was found to block the browser when many events are loaded, and #662, which adds the notification time to the nightly measurements.
The test itself was not written into the test report as a manual test with a W-T ID, which the Test Plan asks for.
This is still open.

### Evaluation

**What went well:**
The biggest open problem from sprint 1, the clip latency (#122), was fixed and is now checked by a test.
Test-first continued in all teams, with 54 test issues and 326 new tests.
Five documents were released with version numbers and tags, and the QA plan had its first formal inspection.

**What could be improved:**
`main` was red for more than two weeks, and 73 of the 77 red pipelines had the same cause.
While `main` is red for a known reason, a new fault in the product can hide behind it.
The staging fault was handled as a normal issue without the `Bug` label, so it did not show up as a bug.
The human test gave useful results, but they were not recorded in the test report.

**What we changed:**
The QA plan 1.3 defines what counts as a bug, including a red `main` and a failed non-functional requirement.
The staging deploy was fixed (#371, #405), and the result is seen in sprint 3.

### Open quality problems after the sprint

- NFR-001 was not met in the live test, although the replay test passes.
- The human test of 5 November has no row in the test report.

## Sprint 3 (7–15 November)

Sprint 3 was the first one-week sprint, and it was finished on time: the man down and tailgating events, the learning baseline and their settings in the Admin page were shown live at the company meeting on 13 November.
The numbers were read on 15 November, the last day of the sprint.

### Numbers

| Measure | Result |
|---|---|
| Merged merge requests | 179, of which 16 had an approval in GitLab |
| Test issues created | 90 |
| New tests (week 46) | 473 W-T IDs: 395 `xpassed`, 71 `xfailed`, 2 "not implemented" and 5 with the status "passed", which is not a status in the test report |
| Bugs reported | 5 by our definition: 3 with the `Bug` label (#613, #655, #659) and 2 without (#535, #658) |
| Bugs closed | 3 (#613, #655, #535) |
| Pipelines on `main` | 109 passed, 6 failed, 68 canceled |
| Why `main` failed | Integration test (3), Level 2 tests (1), and two pipelines on 9 November where the CI minutes had run out |
| NFR-001 (notification within 1 s) | Met in the replay, 41-29 passes. Follow-ups from the live test are open (#658, #662). |
| NFR-002 (clip within 2 s) | Met, 41-30 passes. The check was unreliable in CI at the start of the sprint and was fixed on 11 November (#535). |
| NFR-004 (10 minutes of the test stream) | Measured every night since 13 November, 46-460 and 46-461 pass (#661) |
| Documents released | Roles and responsibilities 1.1, Process management framework 1.0, Risk document 1.1 |

### What happened in the sprint

| Date | What happened |
|---|---|
| 9 November | The CI minutes ran out a second time. The nightly pipeline was added (#420). |
| 9–10 November | Several testers wrote tests at the same time and picked the same W-T IDs, so some IDs were used twice on `main`. All testers add rows to the same table in the test report, which gave merge conflicts again and again. |
| 10 November | The duplicates were renumbered, and a Level 1 test now fails if a W-T ID is used twice (#613). |
| 10 November | The pipeline was changed so that it should use about half as many CI minutes (!340). The change also edited this QA plan and was merged before the QA Lead had reviewed it; the review was done afterwards in the merge request. |
| 9–12 November | The QA Lead worked as the tester of one core team: 39 tests for 11 issues (#523 to #532 and #577), all written before the code. All 39 now pass on `main`. |
| 10 November | The Process Management Framework 1.0 was released after a formal inspection. |
| 11 November | A tester proposed putting the core team in the W-T ID (week, team, number) so that two teams can never pick the same ID. The testers agreed to decide it at the end of the sprint, and on 13 November the change to `AGENTS.md` was requested from the Configuration Manager. |
| 11–13 November | The first scheduled sessions with the real cameras, where testers and developers tried the new events before the demo. Large parts of the company took part. |
| 12 November | The requirements moved into the system specification. The testers and the Pipeline and Deployment Manager worked a morning on shortening the pipeline (see Testing strategy). |
| 13 November | NFR-004 got its first full test, in the nightly pipeline (#661). The core teams held their sprint retrospectives. |
| 16 November | Test Plan 2.3 removed the AI test level, which was never turned on, and made the human test Level 4 (#720). |

### Evaluation

**What went well:**
`main` is green again: 109 of the 115 pipelines that finished passed, compared with 53 of 130 in sprint 2. Fixing the staging deploy made the difference.
More tests were written than in any sprint before, 473 in one week.
Problems were fixed fast when they were made visible: the duplicate IDs got a check the same day, and the CI minutes got a fix the day after they ran out.
Bugs are now labelled more often: three of five had the `Bug` label, compared with none of the real bugs in sprint 2.
The nightly pipeline gives the first real measurement of NFR-004.

**What could be improved:**
The folder `tests/` has no code owner yet, so a change to a test is not automatically routed to a tester. Adding the testers as code owners would close that gap.
The duplicate IDs and the conflicts in the test report cost the testers a lot of time. One effect was that the QA Lead's last tests were late: the plan was 10 November, but the tests for #532 were merged on the evening of 11 November and the test for #531 on 12 November, after development had started.
Five rows in the test report use a status that is not defined.
The human test of 5 November is still not in the test report.
The one-week sprint was finished on time, but the retrospectives said the same thing in every team: fitting requirements, tests and code into a few days gave a lot of deadline pressure, and the tests came late because of it.

**What we changed during the sprint:**
A Level 1 check now fails the pipeline when a W-T ID is used twice (#613), so the duplicate IDs of 9 and 10 November cannot happen again.
The pipeline uses about half as many CI minutes (!340).
The planned AI test level was dropped from the Test Plan instead of staying as a plan nobody worked on (#720).
Sprint 4 runs for two weeks instead of one, which is the company's answer to the deadline pressure.

**What we will change (proposed by the QA Lead, to be agreed by the group):**
Add the testers as code owners of `tests/`.
Put the core team in the W-T ID from sprint 4, as the testers proposed, so that IDs cannot clash and each team can have its own table in the test report.
Write the human test results into the test report, and do the next Level 4 test before the milestone on 20 November.

### Open quality problems on 15 November

- NFR-001 was not met in the live test (#658 and #662 are open).
- #659 is open (keeping the Human classification for Man down tracks).
- The human test of 5 November is not in the test report.
- Several members have passed 110 of the 160 hours, so the workload has to be rebalanced if the quality work is to keep the same pace to the end.

## Sprint 4 (16–27 November)

Sprint 4 was the second two-week sprint and the one where the teams were reorganised around the events.
Core Teams 2 to 5 became event teams that own their events end to end, including the statistics, the configuration and the settings in the UI, so there is no separate UI team any more.
Core Team 1 set up the deployment stage and the statistics view and then joined the Quality Team.
The numbers were read on 4 December.

### Numbers

| Measure | Result |
|---|---|
| Merged merge requests | 293 |
| Test issues created | 131 |
| New tests (weeks 47–48) | 1278 W-Team-T IDs in the test report, the large majority `xpassed`; 25 are `xfailed`, 140 are "not implemented", and about 143 are tests that were removed again as the events were reworked |
| Bugs reported | 7 by the definition, all labelled `Bug` this time (#972, #1006, #1015, #1030, #1189, #1190, #1227), all fixes to the new events |
| Pipelines on `main` | 187 passed, 15 failed, 103 canceled |
| NFR-001 (notification within 1 s) | Replay 41-29 passes, and the nightly test 47-1 was added (#662). The live-test follow-up #658 (the Events page re-renders too often) is still open |
| NFR-002 (clip within 2 s) | 41-30 passes, and the nightly test 47-2 was added |
| NFR-004 (10 minutes of the test stream) | Measured every night, 46-460 and 46-461 pass |
| Documents released | System specification 2.0, Test Plan 2.3 and 2.4, Test report 2.0, How to Test Metrics 1.0, Roles and responsibilities 1.2, Architecture notebook 1.1 |

### What happened in the sprint

| Date | What happened |
|---|---|
| 16 November | Sprint planning and the team reorganisation into event teams. The System specification 2.0, Test Plan 2.3, Test report 2.0 and Architecture notebook 1.1 were released. |
| From week 47 | The test ID gained the core team (W-Team-T, for example 47-CT4-130), so two teams can no longer pick the same ID, and each team has its own table in the test report. The event teams wrote the tests for their events test-first. |
| 17 November | #662 was closed: the notification time (NFR-001) is now measured every night (47-1). |
| 20 November | #659 was closed: the Man down detector keeps the Human classification. |
| 25 November | How to Test Metrics 1.0 was released, the method for the live event tests, together with Test Plan 2.4. |
| 26 November | QA plan 1.5 was merged to `main`, and Roles and responsibilities 1.2 was released. |

### Evaluation

**What went well:**
`main` stayed green: 187 of the 202 pipelines that finished passed, like sprint 3.
The W-Team-T ID solved the duplicate-ID problem from sprint 3, so each team now has its own ID space and its own table in the test report.
Unlike sprint 2, where real bugs were missed by the `Bug` label, every bug this sprint was labelled, so the label count and the definition count match.
The method for the live event tests was written down and released as How to Test Metrics 1.0, so the metrics work has a shared starting point.
The system specification was inspected and released as version 2.0.

**What could be improved:**
The reorganisation brought a lot of test churn: about 143 of the week 47–48 rows are tests that were removed again, and 140 are still "not implemented", so the test report grew fast but not all of it is settled.
#658 is still open: the Events page re-renders too often, which is the live side of NFR-001.
The reliability and usability targets the Quality Team was to define were not agreed during the sprint; they are now set by NFR-013 and NFR-015 in the system specification (see Quality goals).

**What we changed:**
The W-Team-T ID was introduced from week 47 (the Configuration Manager changed `AGENTS.md`), as proposed at the end of sprint 3.
The Quality Team wrote down the metrics it owes Axis, detection accuracy per event and performance, to be produced for VSSE (Valla Software and Systems Expo) and the evaluation report.

### Open quality problems after the sprint

- #658 is open: the Events page re-renders too often (the live side of NFR-001).
- The reliability and usability targets were open after the sprint; they are now set by NFR-013 and NFR-015 (see Quality goals).
- The human test of 5 November is still not written into the test report.

## Sprint 5 (30 November – 4 December): stabilisation and the metrics for Axis

Sprint 5 was the last one-week sprint (week 49) before the final delivery week.
Its focus was stabilising the product and the first live metrics test, not new events.

**The plan.**
No new events were added; the sprint was about stabilising the product and producing the method for the metrics for Axis.
Each team tested its own events against the cameras and reported bugs, and a bug that changed a requirement went through the team's analyst before the issue was created, so the documentation matched the code.
The Quality Team leads the Level 4 human test, defines the metrics and the test method for Axis, and runs the live metrics tests; the per-event testing against the cameras is done by each team on its own events.

**The first metrics test (1 December).**
The Quality Team ran the first live metrics test in the A building with two cameras, following How to Test Metrics.
Its purpose was to establish *how* we test the metrics, not to produce the official numbers for Axis.
Test A, the rule-based events, was run three times, and Test B once.
Across the three rounds of Test A there were 94 real events; the cameras caught 77 of them (82 %), and 94 % of the flags were correct. Per event:

- Forbidden zone and Long dwell: every event caught, no false alarms.
- Wrong way: 47 of 54 caught; the 7 misses were all in round 1, and after the speed threshold was changed every wrong-way walk was caught.
- Man down: 10 of 12 caught, no false alarms.
- High speed: the weakest on precision. It missed two runs in round 1, and the threshold was then lowered from 20 % to 5 %, which caught every run afterwards but gave 5 false alarms, so it now looks too sensitive.
- Bag handover: the weakest overall, 4 of 10 caught, but part of this is the test set. The detector counts a backpack or a handbag as a bag, but not a plastic shopping bag, so the yellow shopping bag in round 2 was never a bag it should flag. The result also depended on the camera angle, with the rear camera catching every handover and the front camera none. A rule change is being prepared (not yet merged) so that a handover counts when both the person handing over and the person receiving are seen for at least two frames within four seconds.

In the one round of Test B, Gathering and Sudden scatter (statistical) caught 4 of 6 each with no false alarms, and Tailgating caught 4 of 6 but gave a false alarm because two overlapping zones can both trigger within the time window.
Isak Gunnarsson produced a side-by-side video that lines up the raw camera video with what the UI shows, and how many events flagged against how many should have, so the results can be checked.

**What the first test showed for the quality work.**
The method works, but it needs refining before the official metrics: the sample per event is small (one round of Test B is six events), the high-speed threshold and the tailgating zones need tuning, and bag handover needs a clearer definition of what counts as a bag (a backpack or a handbag, not a plastic bag) and a better camera setup.
Performance, the second part of those metrics, was not measured on 1 December; the test focused on detection accuracy.
The team also considered filming in Kårallen for a larger, less staged sample, to see how the statistical baseline learns.

## Final delivery (week 50, 7–11 December)

The final week is the delivery week, outside the numbered sprints: the product is frozen and the official metrics for Axis are produced.
The main dates are the feature freeze on 7 December, the final metrics test on 8 December, the VSSE presentation complete on 9 December, and VSSE with the final delivery on 10 December.

**Scope at the freeze.**
All 13 events are part of the final product. Camera obstruction was at risk going into the final week; its blocked-view checks were merged around the freeze (7 to 9 December) and it was tested in the final session.

**The final metrics test (8 December).**
The Quality Team ran the final live metrics test on 8 December to produce the official numbers for Axis: 30 attempts per event across both cameras, and 10 attempts for the statistical Test B events (Gathering, Sudden scatter) and for Camera obstruction. The test scored 10 of the 13 events. Time and hours in the final week were limited, so the Quality Team measured the events it judged most useful for the delivery to Axis. Overcrowding, Dead zone and Vehicle exit and entry were not scored live in this session, but they remain part of the final product and are covered by automated tests in the test report.

| Event | Config | Attempts | Detected | Correct | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| Wrong way | Rule | 30 | 30 | 30 | 1.00 | 1.00 | 1.00 |
| Wrong way | Statistical | 30 | 27 | 25 | 0.93 | 0.83 | 0.88 |
| Long dwell | Rule | 30 | 30 | 30 | 1.00 | 1.00 | 1.00 |
| Long dwell | Statistical | 30 | 30 | 30 | 1.00 | 1.00 | 1.00 |
| High speed | Rule | 30 | 24 | 23 | 0.96 | 0.77 | 0.85 |
| Forbidden zone | Rule | 30 | 30 | 29 | 0.97 | 0.97 | 0.97 |
| Man down | Rule | 30 | 30 | 25 | 0.83 | 0.83 | 0.83 |
| Bag handover | Rule | 30 | 22 | 20 | 0.91 | 0.67 | 0.77 |
| Tailgating | Rule | 30 | 29 | 29 | 1.00 | 0.97 | 0.98 |
| Gathering | Statistical | 10 | 8 | 8 | 1.00 | 0.80 | 0.89 |
| Sudden scatter | Statistical | 10 | 8 | 8 | 1.00 | 0.80 | 0.89 |
| Camera obstruction | Rule | 10 | 10 | 10 | 1.00 | 1.00 | 1.00 |
| All scored events | | 300 | 278 | 267 | 0.96 | 0.89 | 0.92 |

Over the scored events the system caught 267 of 300 acted-out events (recall 0.89) and most of its flags were correct; the plain average across the twelve event-and-configuration rows is precision 0.97, recall 0.89 and F1 0.92. These numbers are high, but they are not measured against a confirmed Axis target: NFR-006 and NFR-008 are still proposed and not yet confirmed, and not all of their conditions were checked, so the plan does not claim the requirements are met. In particular the statistical Wrong way recall (0.83) is below 0.90, and the false-alarm limit of at most 5 % of normal walks was not measured. The weak points are the ones already seen on 1 December: bag handover has the lowest recall (0.67) and stays the hardest event; man down drops when a person lies towards the camera, because the bounding box stays tall and the aspect ratio never triggers; and rule-based high speed lost runs where several runners blocked each other, so its true recall is probably higher than the 0.77 measured.
Only detection accuracy was measured in the final test; the performance side of the metrics the Quality Team had set out to deliver was not measured, so it was not part of the numbers given to Axis.
The final numbers go to the analyst who writes the evaluation report to Axis, as a short report or spreadsheet rather than formatted into the evaluation itself.

**Open quality problems at the final delivery.**

- #658 is still open: the Events page re-renders too often, which is the live side of NFR-001.
- The live metrics tests of 1 and 8 December and the human test of 5 November are not yet entered in the test report as Level 4 rows.
- NFR-013 and NFR-015 are set as targets in the specification but were not run as dedicated tests.
