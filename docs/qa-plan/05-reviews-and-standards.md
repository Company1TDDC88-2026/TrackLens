# Reviews and standards

Tests find bugs in the code, but reviews can find problems in both code and documents before they are merged or released.
A second pair of eyes catches mistakes the author does not see, and it also spreads knowledge, since the reviewer learns what the change does.

## Code review

The rules below come from the [developer GitLab workflow](../guidelines/Developer_GitLab_Workflow.md) and the Test Plan.

- `main` is protected, so every change is made through a merge request from an issue branch.
- The tests and the pipeline are the approval: a green pipeline shows the change does what the issue asks, so no one approves a merge request by hand, and the Approver and Reviewer fields are not used. GitLab blocks a merge while the pipeline is failing.
- When the pipeline is green, the author merges their own merge request.
- If the author wants someone to look at a change before merging, they ask that person in the merge request and wait for the answer. Fixes go on the same branch, so the discussion stays in one merge request.

At the P&S scrum on 18 November the group agreed how far this goes for different kinds of change:

- **Code:** a green pipeline is enough; the developer merges, with no required review.
- **Documents and shared configuration:** before merging, the author asks a named person in the merge request to look at the change and waits for their answer. It is the same "ask in the merge request" step, but required rather than optional, because a wrong document or config misleads later work.

Formal inspection is still required for version 1.0, a new major version and tollgates (see Document review and inspection).
QA status notes for each sprint how the review step was followed for document and config changes.

## Document review and inspection

All documents follow the [documentation routine](../guidelines/Routines-documentation-markdown-EN.md):

| Change | Review |
|---|---|
| Typo, formatting or broken link | A quick approval of the merge request |
| Content change | A content review of the merge request |
| Version 1.0, a new major version or a tollgate | A formal inspection |

A formal inspection is done by two or more readers, and at least one of them must be someone who did not write the document. They all read the same PDF, built from one commit that is not changed during the inspection.
They use the checklist in the `document-inspection` issue template and write down their findings in the issue.
All findings with high severity must be fixed before the document is approved.
The formal inspection of version 1.0 of this QA plan is found in #382.

Every released version gets an annotated Git tag, for example `qaplan-v1.0`, and the revision history in the PDF is built from these tags.
Released versions are uploaded as PDF to Teams under `General/Files/Output`.

In sprint 3 the formal inspection was used for two more documents: the Process Management Framework 1.0 was released after its inspection, and the system specification was inspected and released as version 2.0 (#427).
So the routine is no longer something only the QA plan and the Test Plan follow.

## Document change management

Our documents live in `docs/` in the GitLab repository, next to the code, and they change the same way the code does.
This is how the five questions about a document are answered:

| Question | Where the answer is |
|---|---|
| What was changed? | The merge request shows the exact diff, line by line, and the revision history in the PDF lists the released versions. |
| By whom? | The author of the commits and the merge request. Each document also names its owner and deputy on the front page. |
| Why? | The merge request comes from an issue that says what was wrong or what was asked for, for example a review comment from a supervisor or a finding in an inspection. The merge request description links to it. |
| How was quality assured? | The review that the documentation routine requires for the size of the change (see the table above), and the pipeline, which builds the PDF and fails if the document does not build. Inspection findings are logged in a `document-inspection` issue, for example #382 for QA plan 1.0. |
| Where is each version? | The annotated tags in Git, one per released version, and the PDFs in Teams under `General/Files/Output`. Any older version can be rebuilt from its tag. |

Anyone with access to the repository can follow a document backwards from the PDF in Teams to the tag, from the tag to the merge requests since the previous version, and from each merge request to the issue that caused it.
That is how a supervisor can see how and why a document has changed without asking the author.

## Standards

- ISO/IEC 25010 for our quality goals.
- The [Process Management Framework](../process-management-framework/00-index.md) (version 1.0, released 10 November) for how our processes are created, documented and evaluated. Every process has an owner and an evaluation frequency in the process tracker, and the processes in this plan are owned by the QA Lead.
- The documentation routine for how documents are written and released.
- The issue creation guidelines for how issues are named and linked to requirements.
- Ruff for linting and formatting of the Python code, checked at Level 1.
- The test naming in the Test Plan, `test_<week>_ct<core team>_<number>_<name>()`, with a W-Team-T ID for every test.

## Learning the way we work

Everyone needs to know the rules in this plan to follow them, so we train in two ways.

**Sessions.** Most of the training so far has been about Git and GitLab: how we use branches, merge requests and reviews.
The testers have also had an internal session on how tests are written in this project, test-first and with W-Team-T IDs.

**Written guides.** The way we work is written down in the repository, so that it can be read again later and by new members:

- the [developer GitLab workflow](../guidelines/Developer_GitLab_Workflow.md) and the [notification guidelines](../guidelines/Notifications_GitLab_guidelines.md) for branches, merge requests and reviews
- the [code owner guide](../guidelines/Codeowner_Gitlab_Guidelines.md) and `.gitlab/CODEOWNERS` for who reviews which folder. The folders `tests/` and `.gitlab/` have no code owner yet, which is why adding the testers as code owners of `tests/` is one of the planned improvements (see QA status)
- the [issue creation guidelines](../guidelines/GitLab_Issue_Creation_Guidelines.md) for how issues are named and linked to requirements
- the [documentation routine](../guidelines/Routines-documentation-markdown-EN.md) for writing, inspecting and releasing documents
- the [guide for working with an AI agent](../guidelines/ai-workflow.md) and `AGENTS.md` for how AI tools may be used in the repository
- the repository's [README](../../README.md) for how to run the system and, in "Adding a new event type", how a new detector, its configuration type, route, events and tests are added
- `tests/README.md` and the Test Plan for how tests are written test-first

From version 1.4, new rules in this plan are shared with the group before they are used, so that nobody has to find them by chance.
The Process Management Framework asks for the same thing: a change to a process is announced to the people it affects, in the role's channel for a small change and to everyone in Teams for a bigger one.

**Learning from the sessions with the cameras.** Since sprint 3 the weekly sessions with the real cameras are also where new members learn how the system behaves outside the test data.
In sprint 2 the QA Lead did the first human test together with people from R&D who explained the system, which worked well and is the model for the sessions.
