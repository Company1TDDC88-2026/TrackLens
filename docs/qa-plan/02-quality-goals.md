# Quality goals

To make sure we focus on the right things, we use the ISO/IEC 25010 standard to describe quality.
Instead of vague goals, we try to use characteristics that can be measured.
Using a known standard means we do not have to invent our own words for quality, and measurable goals make it possible to say if a goal is met or not, instead of just having a feeling about it.
We chose the four characteristics below because they matter most for an operator who watches camera events: the events must be right, they must come fast, the system must keep running, and the screen must be easy to understand.

- **Functional suitability:**
  The system should be complete and correct.
  It should receive, process and store the tracking metadata from the cameras correctly, and show the right results in the user interface.

- **Performance efficiency:**
  The system handles streaming metadata, so it has to be fast.
  We measure response times and how much data the system can handle.

- **Reliability:**
  The system must be robust.
  It should handle incomplete or corrupt data without crashing.

- **Usability:**
  The user interface for the event log should be easy to use.
  The operator should quickly understand what happened and in which order.

The issue creation guidelines ask every issue to name the quality attribute it supports.
Our issue templates do not have a field for this yet, and the guidelines list other attributes, for example Security and Maintainability, than the four goals above.
Until this is fixed, the link from an issue to a quality goal is seen through the requirement the issue is linked to.
The fix is tracked in #717.

## Requirements as the base for quality

Every test is built from a requirement, so if a requirement is unclear, the test and the code will be unclear too.
This is how we try to keep the requirements good:

- **Who writes them:** the analysts write the requirements and take questions from R&D to Axis. Our questions to Axis and their answers are collected in a shared document in Teams, *Questions for Axis*.
- **Fixed format:** requirements are written in EARS form, so each has a result that can be tested. Most have a trigger ("WHEN …, the system shall …"), though some are written as a plain "the system shall …". Each requirement has an ID that is never reused, and its text ends with the user stories it belongs to (Associated US) and the requirements it depends on (Direct dependencies).
- **Linked to the work:** newer requirements are work items in GitLab, for example #58 (FR-018). The issue creation guidelines say that an issue that comes from a requirement is named after it, for example `CT3-FR053-01-…`, but this cannot always be done, because not every issue comes from a single requirement: cleanup, bugs and issues that cover several requirements have no single requirement to name them after.
- **Acceptance criteria:** the feature template asks for a user story and acceptance criteria, and the testers write the tests from the acceptance criteria and the requirement the issue relates to.
- **Ready before testing:** the Test Plan says testing of an issue can only start when its requirements are defined and it is agreed how they are tested.
- **Changes:** a requirement is changed through the team, not as a side effect of code (`AGENTS.md`). When a requirement changes, the tests linked to it are updated.
- **The camera's vocabulary:** the object classes and track states the camera can report are described in the Axis scene metadata reference (see Related documents), which Axis pointed us to on 6 November. Requirements and test data use those names, so a test cannot expect a class the camera never sends.

Since 12 November the requirements are part of the system specification, which is the main place to read them.
The system specification was released as version 2.0 after its formal inspection (#427) in sprint 4, and has since been updated to version 3.0 (#1312).

## Selected measurable targets

The non-functional requirements give us targets that can be measured.
The table below lists the ones we track directly. The full list is NFR-001 to NFR-015 in the system specification; the targets for NFR-006 and NFR-008 are still proposed and not yet confirmed by Axis.

| Requirement | Quality goal | Target | Tested by |
|---|---|---|---|
| NFR-001 Notification latency | Performance efficiency | The wrong-direction notification is shown within 1 s, counted from when the system receives the track update that first satisfies the event condition | 41-29, 47-1 (nightly) |
| NFR-002 Clip preparation latency | Performance efficiency | The clip can be played within 2 s, counted from when both the needed video and the metadata have arrived, whichever came last | 41-30, 47-2 (nightly) |
| NFR-003 Video–metadata alignment | Functional suitability | Video and metadata timestamps are aligned with an error of at most 1 s when event footage is selected | 41-121, 41-139 |
| NFR-004 Processing capacity | Performance efficiency | Every valid track update is processed without loss during 10 minutes of the agreed single-camera stream at its recorded rate, while notifications and clips are delivered | 46-460, 46-461 (nightly) |
| NFR-005 Processing constraint | Design constraint | Wrong-way events are found with computation and statistics, without running extra AI models | Verified through design and code inspection |
| NFR-013 Configuration reliability | Reliability | A configuration save can be interrupted 20 times with no corrupted or partial configuration file | Interrupted-save tests (not yet run as a set) |
| NFR-015 Settings usability | Usability | Three participants outside CT3, without statistics training, each change a camera's direction or Long dwell sensitivity and one advanced setting and save within 1 minute | Usability test (not yet run) |

NFR-004 had no full test until sprint 3: the replay test 41-28 runs for 60 s and is sped up five times, not 10 minutes at the recorded rate.
Since 13 November two nightly tests (46-460 and 46-461, #661) replay ten minutes at the recorded rate every night on `main`.
They report the result and do not stop a merge (see Testing strategy).
The same nightly replay also measures the notification latency (NFR-001, 47-1) and the clip latency (NFR-002, 47-2).
These nightly tests measure when the event and the clip become available through the API, not when the notification is drawn in the operator UI, so the time an operator actually sees on screen is checked in the live camera sessions.
NFR-005 is a rule for how the system is built rather than a quality goal, so it can only be checked by inspecting the design, not by a running test.

Reliability and usability now have measurable targets too.
NFR-013 requires that 20 interrupted configuration saves leave no corrupted or partial configuration file. NFR-015 requires that three participants outside CT3 and without statistics training can each change a camera's direction or Long dwell sensitivity and one advanced setting, and save the changes without help within one minute.
Neither was run as a dedicated test in this period, so the plan records them as targets from the specification that are not yet verified: NFR-013 is checked by the interrupted-save tests and NFR-015 by a usability test.
Reliability is also checked by tests with invalid and broken input, and usability in the Level 4 human test and when Axis reviews the system at the end of each sprint.
The concrete usability work Axis asked for is the operator help in the admin interface: the (i) info buttons that explain each event, each setting's unit and the effect of changing it, and the rule-based versus statistical choice (#424, #517, #532), together with charts that stay readable and say when a detector has too little data to evaluate (#675 to #677 for Long dwell and Wrong way; #1258 for Sudden scatter's richer version).
Because the system specification now sets the reliability and usability quality-attribute targets (NFR-013 and NFR-015), the Quality Team did not need to define its own; the process indicators it follows each sprint (see below) are a separate thing.

Most non-functional requirements do not say how they should be verified: the system specification gives the requirement text and its user stories, but no verification method, so the testers choose it.
The exceptions are NFR-013 and NFR-015, whose text includes a concrete verification setup.
The Test Plan says that testers and analysts agree on how a requirement is tested before development starts.

## How each quality goal is tested

Each quality goal is checked at one or more of the test levels in the Test Plan.
The example tests are W-Team-T IDs from the test report.

| Quality goal | Test levels | How it is checked | Example tests |
|---|---|---|---|
| Functional suitability | Level 1–3, Level 4 | Every issue gets automated tests before development (TDD). Video and metadata alignment (NFR-003) is also checked at Level 1 and Level 3. Level 4 checks the whole release by hand. | 41-2, 41-101, 41-128, 41-121 |
| Performance efficiency | Level 3, nightly, Level 4 | The replay test measures the time limits in NFR-001 and NFR-002. The nightly tests measure NFR-004. The live sessions with the cameras measure the real notification time. | 41-29 (notification within 1 s), 41-30 (clip within 2 s) |
| Reliability | Level 2–3 | Invalid input is rejected without stopping the system. A found bug gets a regression test. | 41-127, 41-139 |
| Usability | Level 2, Level 4 | UI tests check what the operator sees. The Level 4 human test checks that the UI is easy to use. | 44-1 to 44-3 |

## How we follow the quality goals

To know if a quality goal is met, each goal has one or more indicators that we can follow every sprint.
The QA Lead collects them for the QA status chapter.
Where a requirement or the Test Plan already gives a target, we use it.
The other targets are proposed by the QA Lead and stay marked *proposed*: the group did not formally agree them during the project, and not all of them were followed in QA status every sprint.

| Quality goal | Indicator | Where it comes from | Target |
|---|---|---|---|
| Functional suitability | Share of the tests in the test report that pass | Test report | No failing test at a release to Axis (Test Plan) |
| Functional suitability | Requirements that have at least one test | Test report (requirement column) | All requirements (proposed) |
| Performance efficiency | NFR-001, NFR-002 and NFR-004 met or not | Level 3 replay test and a nightly test for each of the three | The values in the requirements |
| Reliability | Bugs reported and closed, and the time from report to fix | GitLab issues that match the bug definition | Critical bugs fixed within two working days (proposed) |
| Reliability | Share of pipelines on `main` that pass, and why the others failed | GitLab pipelines | At least 85 % per sprint (proposed) |
| Usability | Problems found in the Level 4 human test, and feedback from Axis | Level 4 rows in the test report, Axis review | No open critical bug at a release to Axis (Test Plan) |

The indicators are read at the end of each sprint and written into QA status, so the same numbers can be compared from sprint to sprint.
A target that is missed is not hidden: it is listed under the open quality problems of the sprint, with the issue that tracks it.
