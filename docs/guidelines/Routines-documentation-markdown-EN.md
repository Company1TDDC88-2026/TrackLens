---
title: "Routines and protocols for documentation in Markdown"
document_id: DOCPROC
author: "Isak Gunnarsson"
deputy: "Johan Löttiger"
status: approved
version: "1.1"
---

# Purpose and scope

This document describes how the company writes, reviews, version-controls, and
publishes the project's documentation. The routines apply to all governing
documents, i.e. the Architecture and Design Specification, System
Specification, Test Plan, and Quality Assurance Plan, as well as other
documents placed in the documentation repo.

The purpose is threefold:

1. The documents shall be *living artifacts* that are used and updated
   continuously, not submissions produced at a deadline.
2. Every change shall be traceable: what was changed, by whom, why, how it
   was quality-assured, and where each version can be found.
3. The connection between requirements, architecture decisions, backlog
   items, tests, defects, commits, and deliveries shall be documented and
   verifiable.

The routines are described in the Quality Assurance Plan in summarized form.
This document is the full description and constitutes the normative text in
cases of doubt.

# Tools and basic principles

| Area | Choice |
|---|---|
| Format | Markdown (GitHub Flavored Markdown) |
| Build tool | Pandoc via GitLab CI |
| Publishing | PDF in MS Teams, `General/Files/Output` |

Three basic principles apply without exception:

**GitLab is the single source of truth.** There is no parallel copy in
Overleaf, Google Docs, or Teams that constitutes "the real version". PDF
files in Teams are published snapshots, never working material.

**The main branch is protected.** No one pushes directly to main. All
changes go through a merge request.

**The person who merges is never the author.** Every change has passed
under at least two pairs of eyes.

# Repo structure

```
company1/
├── .gitlab-ci.yml
├── .gitlab/
│   ├── merge_request_templates/document-alterations.md
│   └── issue_templates/document-inspection.md
├── docs/
│   ├── system-spec/
│   │   ├── 00-index.md
│   │   ├── 01-introduction.md
│   │   └── 02-functional-requirements.md
│   ├── architecture/
│   ├── test-plan/
│   └── qa-plan/
├── assets/
│   ├── diagrams/
│   └── images/
├── scripts/
└── README.md
```

**One chapter per file.** This is the single most important structural
rule. It allows several people to work on the same document at the same
time without ending up in conflict, since they are in practice working in
different files.

# Writing rules for Markdown

## Line breaks: one sentence per line

Break the line after every sentence. Do not write paragraphs as a single
long line.

```markdown
The system shall allow for X
X shall be done in manner Y
X shall exhibit characteristic Z
etc.
```

The reason is technical. Git compares line by line. With one sentence per
line, two people can change different sentences in the same paragraph
without conflict, and the diff in a merge request shows exactly which
sentence was changed. In the built PDF the result is identical, since
Markdown merges line breaks within a paragraph.

## Metadata in every document

Every document's `00-index.md` begins with YAML front matter:

```yaml
---
title: System Specification
document_id: SYSSPEC
owner: "Firstname Lastname"
deputy: "Firstname Lastname"
status: draft          # draft | review | approved
version: 1.2
---
```

The `status` field records the document review state.
The current PDF pipeline does not render a DRAFT stamp.
Review the status metadata before distributing a PDF; a successful build does not imply approval.

## Identifiers and anchors

Every requirement, architecture decision, and test case has a stable ID and
an anchor:

| Artifact type | Prefix | Example |
|---|---|---|
| Functional requirement | `FR-` | `FR-12` |
| Non-functional requirement | `NFR-` | `NFR-04` |
| Architecture decision | `AD-` | `AD-03` |
| Test case | `TC-` | `TC-07` |

IDs are never reused. A struck requirement is marked as `Status: struck` and
keeps its number, so that older references can still be interpreted.

## Template for a requirement

```markdown
### FR-12 Login with Microsoft Authenticator {#fr-12}

The system shall allow authentication via Microsoft Authenticator.

| Field | Value |
|---|---|
| Priority | Must |
| Status | Active |
| Source | Customer meeting 2026-09-18 |
| Verified by | [TC-07](../test-plan/02-testcase.md#tc-07) |
| Architecture | [AD-03](../architecture/03-decision.md#ad-03) |
```

The links are the traceability itself. They are checked automatically on
every change, see section 7.

## Other writing rules

- Heading levels are used hierarchically; do not jump from `##` to `####`.
- Images and diagrams are placed in `assets/`, never as pasted binary files
  in the document directory.
- Terminology follows the course's English terms where such exist, for
  example merge request, backlog item, and traceability.

## AI usage statement

All written documents (e.g System Specification, Test Plan and QA-plan) that go in the output folder each contain an AI usage statement.
The statement is placed in its own file, `99-ai-usage-statement.md`, so that it is always the last chapter of the PDF.

The statement uses the following template:

```markdown
# AI usage statement

## What we used AI for

## What we did ourselves

## What we learned
```

| Heading | Content |
|---|---|
| What we used AI for | Which AI tools were used, and for which parts of the document |
| What we did ourselves | What the authors wrote, decided, and reviewed without AI |
| What we learned | What the authors learned from working with AI on the document |

If no AI was used, this is stated under "What we used AI for".

# Roles and responsibilities

| Role | Responsibility |
|---|---|
| Document owner | Responsible for the content of a given document, approves merge requests, decides on release |
| Deputy | Steps in when the document owner is unavailable |
| Technical writer | Owns the process, the templates, and the pipeline; trains and supports |
| Author | The person carrying out an individual change |
| Reviewer | Reviews a merge request; may never be the author |

Every document has a designated owner and a deputy. These are stated in the
document's YAML header and in the repo's README. The technical writer
should not be the owner of every document, since that creates a bottleneck
and a single point of dependency. However, if there are no other suitable candidates 
for the role, the technical writer may be assigned as deputy. 

# The workflow step by step

## Step 1 – Issue

Every change is registered as an issue in GitLab, even if the person
creating the issue is going to carry out the change themselves.

```
Title:      Update FR-12 after customer meeting 2026-09-18
Description:
  The customer clarified that login shall be via Microsoft Authenticator, not
  local accounts. Affects FR-12 and probably AD-03.
  Related: #31 (meeting notes)
```

It is at this step that traceability arises. The issue is the answer to the
question of why a requirement looks the way it does.

## Step 2 – Branch and draft merge request

Create the branch directly from the issue using
**Create branch** . The branch is named automatically after the
issue, for example `42-update-fr-12-after-customer-meeting`.


## Step 3 – Editing

Two equivalent options:

**The browser.** Open GitLab's Web IDE and edit
directly. Nothing needs to be installed. This is the standard path for
someone making a one-off change.

**Locally.**

```bash
git fetch
git switch 42-update-fr-12-after-customer-meeting
# edit in the editor of your choice
git add docs/system-spec/02-functional-requirements.md
git commit -m "Change FR-12 to authentication via Microsoft Authenticator (#42)"
git push
```

Commit often and small rather than rarely and large. The history forms part
of the basis for assessing the project.

## Step 4 – Consequential changes

Check whether the change affects other documents. In the example above,
both AD-03 and TC-07 are likely affected. Since all documents are in the
same repo, the consequential changes are made in the same branch and
reviewed together.

If a consequential change requires other expertise, a separate issue is
created instead and linked to the original. The merges shall then happen
close together in time, so that main never contains mutually contradictory
documents.

## Step 5 – Automatic checks

The pipeline runs on every push. See section 7.

## Step 6 – Review

Create a Merge Request from your branch to main. Assign a
reviewer according to the rule that the reviewer is never the author.

The reviewer reads the diff in GitLab and comments directly on the affected
lines. The author fixes the issues and marks the threads as resolved. The
comment threads constitute the log of the review and answer the question of
how quality was assured. They are never deleted.

The review covers factual content, terminological consistency with the
other documents, and that the traceability fields are filled in.

## Step 7 – Merge

Once the reviewer has approved and the pipeline is green, the branch is
merged into main and deleted. The issue is closed automatically via
`Closes #42` in the merge request description. The pipeline then builds an
updated PDF from main.

## Step 8 – Release
 
Most merges do not lead to a new published version.
When the document owner judges that the changes taken together constitute a
new version, the release follows the steps below.
 
### 8.1 Decide whether a formal inspection is required
 
A formal inspection is required before:
 
- version 1.0 of a document,
- a new major version (1.x → 2.0),
- every tollgate.
Minor versions (1.x → 1.(x+1)) are released without a formal inspection.
The merge request reviews in Step 6 are sufficient for them.
 
### 8.2 Formal inspection
 
The document owner acts as moderator and leads the inspection.
 
1. **Open the inspection issue.**
   Create a new issue from the `document-inspection` template under
   **Plan → Work Items → New Item** and select the inspection template in the
   description template dropdown.
   The quick-create on the issue board does not offer templates.
   Fill in the document, the commit to be inspected, and at least two
   inspectors, of whom at least one has not written the document.
   The inspected commit is not changed during the inspection.
2. **Individual reading.**
   Each inspector reads the PDF from the pipeline of that commit against the
   checklist in the issue, and logs findings in the findings table.
3. **Review meeting.**
   The moderator and the inspectors meet briefly, agree on the severity of
   each finding, and decide on an action.
   A finding that will not be fixed is given a written reason in the table.
4. **Fixes.**
   Findings are fixed through pushing to the formal inspection MR.
5. **Decision.**
   When every finding is fixed or has a written reason, the moderator records
   one of three decisions in the issue: approved, approved after fixes, or new
   inspection required.
   All findings of high severity must be fixed before approval.
   The moderator then closes the issue.
A document is not released as version 1.0 or as a new major version while its
inspection issue is open.
 
### 8.3 Raise the version
 
Update `version` in the document's YAML header through its own merge request.
If the release follows an approved inspection, set `status` to `approved` in
the same merge request.
The version in the header and the version in the tag must always agree, which
is why this is a separate merge request: it creates a commit whose content
matches the version being tagged.
In the same merge request, the document owner updates the document's AI usage statement, see [AI usage statement](#ai-usage-statement).
 
### 8.4 Create the tag
 
Create an annotated tag on the commit of that merge, either with `git tag -a`
or in GitLab under **Code → Tags → New tag**:
 
| Field | Value |
|---|---|
| Tag name | `<lowercase document_id>-v<version>`, for example `sysspec-v1.0` |
| Create from | `main`, after verifying that the latest commit on `main` is the version merge |
| Message | Required. A short description of the changes since the previous version. Do not use the vertical bar character, since it breaks the revision table. |
| Release notes | Leave empty |
 
When the release follows a formal inspection, reference the inspection issue in
the message, for example `First inspected version (#57)`.
The inspection is then visible in the revision table.
A tag without a message is a lightweight tag and is not included in the
revision table.
 
### 8.5 Build and publish
 
For the release PDF, start a pipeline manually on `main` under
**Build → Pipelines → Run pipeline** after the annotated document tag has been
created.
Verify that `main` still points to the tagged release commit before starting
it.
If it has moved, coordinate the release commit with the Technical Writer before
building.
Tag pipelines are excluded by the project workflow; the docs job fetches tags
and builds from the pipeline commit.
Inspect the PDF and its revision table in the successful docs job artifacts
before publishing it in Teams under `General/Files/Output`.

# Automatic checks

The following checks describe the documentation process target.
Issue #9 implements the PDF build; formatting and link checks below are not implemented by that job:

| Check | Tool | Purpose |
|---|---|---|
| Formatting | markdownlint | Consistent Markdown |
| Build | pandoc | The document can be built into a PDF |

The PDF is built on documentation changes in branch and merge request pipelines and can be downloaded as an
artifact.
The docs job runs independently of the Python checks using `needs: []`.
It also runs for changes to its build script or CI configuration and manually started branch pipelines.
Only folders containing `docs/<name>/00-index.md` qualify; if none exist, the job fails with an explanatory message.
The reviewer can therefore choose to read either the diff or the
finished document, without having to build anything themselves.

# Version numbering

| Version | Meaning |
|---|---|
| 0.x | Draft before the first formal inspection |
| 1.0 | First version that has undergone formal inspection |
| 1.x → 1.(x+1) | Content change approved via merge request |
| 1.x → 2.0 | Extensive rework; requires a new formal inspection |

Tags are annotated and named `<lowercase document_id>-v<version>`.
For example, `SYSSPEC` maps to `sysspec-v1.2`, `ARCH` to `arch-v0.3`, and `TESTPLAN` to `testplan-v1.0`.
Only matching annotated tags are included, ordered by the committer date of the tagged commit.
The columns contain the version suffix, that date (`YYYY-MM-DD`), tagger name, and first line of the annotation.
Lightweight tags and tags for other documents are excluded.

Place an empty `::: revision-table` block, closed by `:::`, where the revision table should appear.
The build replaces the entire block with a table generated from the fetched tags.
With no matching annotated tags, the table contains only its header.
See [the build instructions](../../scripts/README.md#documentation-pdfs) for supported input and local usage.

# Defined exceptions

A process that no one has the energy to follow is worse than a simpler
process that is followed. The following deviations are therefore
permitted, but must always be visible in the history.

**Trivial changes.** Typos, formatting, and broken links are labeled
`type::minor` and require no preceding issue. A merge request is still
required, since main is protected, but the review may consist of a quick
approval without a content review.

**Urgent changes.** If a document must be corrected ahead of a same-day
customer meeting, it may be merged with a simplified review. An issue for
retrospective review is then created immediately and must be handled
within a week. The deviation shall be stated in the merge request.

Undocumented deviations, on the other hand, constitute a process breach and
shall be raised at the weekly meeting.

# Known limitations

The routines represent a deliberate choice, and the drawbacks should be
known to everyone:

**No real-time editing.** Unlike Overleaf and Google Docs, several people
cannot write in the same document at the same time with visible cursors.
Parallel work, however, works well, provided that the structural rule of
one file per chapter and the writing rule of one sentence per line are
followed. If genuine co-writing is needed during a single work session, VS
Code Live Share is used, after which the result is committed in the usual
way.

**Tables are awkward.** Wide tables become hard to read in the source
code. If the requirement lists grow large, they should be moved to YAML or
CSV files and the tables generated at build time.

**Limited layout control.** Exact page breaks and figure placement are
harder than in LaTeX. For internal working documents this has no
significance. If an elaborate layout is required for a customer document,
only the style template in Pandoc is changed, while the source text
remains the same.

**Dependence on the GitLab instance.** Mandatory approvals of merge
requests are a paid feature in GitLab. If the company's instance lacks
this, the requirement cannot be enforced technically, and instead becomes a
rule that is followed up manually by the technical writer.

# Evaluation

All documents describing routines and guidelines must be subject 
to regular evaluation and any changes made to these documents must be 
documented. Continuous evaluation and improvement of working methods is an 
explicit requirement at the higher grade level, and a documented 
adjustment is evidence that it has taken place. 

# Changes to this document

This document is version-controlled according to the routines it
describes. Changes are proposed via an issue, decided by the company at the
weekly meeting, and introduced via a merge request. The technical writer is
the document owner.

## Initial pipeline verification

The testing guide has a `docs/testing/00-index.md` entry point and builds as `public/testing.pdf`.
This allows pipeline verification before other document folders are prepared or release tags exist.
The docs job also builds a separate fictional document with two temporary annotated tags.
Its PDF and expected tag values are stored under `reports/docs-smoke/` in the job artifacts.
These tags exist only in the test repository and are never pushed.
Additional folders join the PDF build by adding `00-index.md` with the metadata described above.
