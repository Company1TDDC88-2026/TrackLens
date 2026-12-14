# Fault management

We use three words from the course: an *error* is a mistake made by a person, a *fault* (a bug) is the result of that mistake in the code or a document, and a *failure* is when the system does not do what it should because of a fault.
Tests and users see failures, and our process is about finding and removing the faults behind them.

Errors will happen during development, so we have a simple process for handling them.
Every bug is reported in the same way so that nothing is forgotten, and so that we can see how many problems we have and how fast they are fixed.
When a tester, a developer or the pipeline finds a problem, it goes through these steps:

- **Report:**
  The problem is reported as an issue in GitLab with the `bug` template and the `Bug` label.
  The template asks for steps to reproduce, what should happen, what actually happens, and the environment.
  The reporter also names the requirement or the acceptance criterion that is not met, so the fault can be traced to its requirement.
  The template has no field for this yet, so it is written in the description.

- **Classification:**
  The bug is classified against the definition of a critical bug (see below); when it is unclear whether a bug is critical, the QA Lead decides.

- **Fix:**
  The bug is assigned to the developers in R&D.
  Following the Test Plan, every bug that is found gets a regression test, so we notice if it ever comes back.
  The developer finds the cause, fixes it and creates a merge request.

- **Close:**
  The fix follows the same merge rule as other code: all tests must pass and the pipeline must be green before it is merged (see Reviews and standards).
  The merge request closes the issue.

The chain from a failed requirement to a bug and from the bug to its fix, in both directions, is described step by step in Traceability.

## What counts as a bug

A problem is reported as a bug when one of these is true:

- The system does not do what a requirement or the acceptance criteria of an issue say.
- The pipeline on `main` fails because of a fault. One fault is one bug issue, even if it makes many pipelines fail.
- A test for a non-functional requirement fails.

A missing feature or a new idea is not a bug. It gets a feature issue instead.

Before this definition, some real faults were tracked as normal issues without the `Bug` label.
For example, #122 (clips took 15–17 s instead of 2 s) and #371 (the staging deploy failed on `main` for about two weeks) were never labelled as bugs, while #386 got the label even though it is a new feature.
This means that counting the `Bug` label alone gives a number that is too low, so the QA status counts bugs by this definition instead.

## Critical bugs

We call a bug critical when a requirement of a Priority 1 (must have) user story fails and there is no workaround, or when the system stops or loses or corrupts stored data. When it is unclear whether a bug is critical, the QA Lead decides.
We do not release anything to Axis while a critical bug is open.
Both rules come from the Test Plan.

## Example: #205

| Step | What happened |
|---|---|
| Report | #205 (`Bug`): if the system stopped in the middle of saving data, the Wrong way detector could stop working for that camera after a restart. |
| Regression test | The testers wrote tests that reproduce the bug (test issue #343, merged in !178 on 15 October). |
| Fix | The developers fixed the bug in !184, which closed the issue on 16 October. |
