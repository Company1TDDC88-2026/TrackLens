# GitLab Issue Creation Guidelines

## Purpose

To ensure consistency, traceability, quality assurance, and efficient project management, all issues must be created according to these guidelines.

Every issue must be traceable to:

1. **A responsible team**
2. **A requirement or defined outcome**
3. **A unique issue number within that requirement**

This ensures that developers can immediately identify **which requirement an issue belongs to and which team is responsible for that requirement**.

A good issue should clearly describe:

* What needs to be done
* Why it needs to be done
* Which requirement or outcome it supports
* Which team is responsible for the requirement
* Which quality attribute it improves
* How success will be measured
* Any dependencies or related work

---

# Issue Naming Convention

## Mandatory Naming Format

Every issue **must** follow this naming convention:

```text
<RESPONSIBLE-TEAM>-<REQUIREMENT-ID>-<ISSUE-NUMBER>-<SHORT-DESCRIPTION>
```

### Example

If:

* Requirement = `FR001`
* Responsible team = `CT1`
* Four issues are created for that requirement

The issues must be named:

```text
CT1-FR001-01-blabla1
CT1-FR001-02-blabla2
CT1-FR001-03-blabla3
CT1-FR001-04-blabla4
```

The issue number is sequential **within the requirement**.

### Another example

For requirement `FR002`, owned by team `CT2`:

```text
CT2-FR002-01-create-login-page
CT2-FR002-02-implement-login-validation
CT2-FR002-03-add-login-tests
```

The numbering starts again at `01` for a different requirement.

---

# Mandatory Traceability Rule

**No issue may be created without identifying the requirement/outcome it supports and the team responsible for that requirement, whenever the work is requirement-driven.**

The issue must clearly identify:

```text
Responsible Team: CT1
Requirement ID: FR001
```

The information must also be reflected in the issue title:

```text
CT1-FR001-01-short-description
```

This creates a direct relationship between:

```text
Responsible Team → Requirement → Issue
```

For example:

```text
CT1 → FR001 → CT1-FR001-01
                 CT1-FR001-02
                 CT1-FR001-03
                 CT1-FR001-04
```

This allows a developer to quickly determine which issues belong to their team's requirements.

---

# Rules for AI Issue Creation

When AI creates an issue, the AI **must** follow these rules:

1. Identify the responsible team.
2. Identify the requirement ID or outcome.
3. Check whether the requirement already has issues.
4. Determine the next available sequential issue number.
5. Generate the issue title using:

```text
<RESPONSIBLE-TEAM>-<REQUIREMENT-ID>-<ISSUE-NUMBER>-<SHORT-DESCRIPTION>
```

6. Include the responsible team and requirement ID in the issue body.
7. Ensure the issue is traceable to the relevant requirement or outcome.
8. Do not create a generic issue when a requirement can be identified.
9. Do not invent a requirement ID or responsible team.
10. If the responsible team or requirement cannot be determined, **ask for clarification before creating the issue**.
11. Resolve every open point with the developer before creating the issue, and write the answer as a decision (e.g. "One event per passage"). An issue must not contain open questions, "TBD" or alternatives to choose from. If no one can decide yet, **do not create the issue**; tell the developer who has to decide.

### Important

AI must **never silently omit the responsible team or requirement from the issue title** when this information is available.

AI must also **not reset the issue number** if issues already exist for the same requirement.

For example, if the following issues already exist:

```text
CT1-FR001-01-login-page
CT1-FR001-02-login-validation
CT1-FR001-03-login-tests
```

the next issue must be:

```text
CT1-FR001-04-...
```

It must not be:

```text
CT1-FR001-01-...
```

---

# Navigating to the Issue Board

1. Open the GitLab project.
2. Select **Plan** in the left sidebar.
3. Select **Issue Boards**.
4. Navigate to the appropriate board.
5. Create a new issue using **New Issue**.

All planned work should be represented by an issue.

---

# Before Creating an Issue

Before creating an issue:

1. Check for duplicates.
2. Verify that the task is not already covered by an existing issue.
3. Identify the responsible team.
4. Identify the requirement or outcome.
5. Check existing issue numbers for the requirement.
6. Ensure the issue contributes to a requirement, outcome, bug fix, feature, technical improvement, or documentation need.
7. Collect enough context so another team member can understand the task.

---

# Requirement Traceability

**Every requirement-driven issue must be connected as much as possible to a requirement or outcome.**

The requirement should be referenced by copying or linking the requirements document, or by describing the requirement clearly in the issue.

Examples:

* Requirement ID
* User Story
* Customer Request
* Feature Specification
* Project Outcome
* Requirements Document Link

At minimum, provide:

```text
Responsible Team: <TEAM-ID>
Requirement ID: <REQUIREMENT-ID>
```

Example:

```text
Responsible Team: CT1
Requirement ID: FR001
```

---

# Quality Assurance Traceability

Every issue should also contribute to a quality attribute whenever possible.

Examples:

* Reliability
* Maintainability
* Security
* Performance
* Usability
* Availability
* Testability
* Scalability
* Compatibility

Issue creators should briefly explain how the task contributes to one or more quality attributes.

Example:

```text
Quality Attribute: Security

This issue adds server-side validation to prevent unauthorized access attempts.
```

Example:

```text
Quality Attribute: Maintainability

This issue refactors duplicated code to make future changes easier.
```

This helps the project understand not only what is being built, but why it improves the overall quality of the product.

---

# Required Issue Template

Copy the following template when creating a new issue (or it should already be a template applied automatically).

```text
## Summary

Brief description of the task.

## Responsible Team

Team responsible for the requirement:

<TEAM-ID>

## Background

Why is this task needed?

## Requirement / Outcome

Requirement ID:

<REQUIREMENT-ID>

Requirement description, user story, customer request, or project outcome.

Requirement / specification link:

<LINK>

## Quality Attribute

Primary quality attribute:

- Reliability
- Maintainability
- Security
- Performance
- Usability
- Availability
- Testability
- Scalability
- Compatibility
- Other: __________

Explanation of how this issue supports that quality attribute:

## Acceptance Criteria

Each criterion is concrete and testable (values, inputs, outputs).

- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3

## Additional Information

Links, documents, screenshots, diagrams, notes.
No open questions: decide them before creating the issue.

## Dependencies

Related Issues:

Related Merge Requests:

Blocked By:

## Definition of Done

- [ ] Code completed
- [ ] Tests completed
- [ ] Documentation updated if needed
- [ ] Code reviewed
- [ ] Acceptance criteria satisfied
```

---

# Editing Issue Metadata

After creating the issue, update the metadata.

## Labels

Apply all relevant labels.

Examples:

* feature
* bug
* testing
* documentation
* backend
* frontend
* configuration
* high-priority
* low-priority

Where appropriate, labels may also be used to identify the responsible team.

However, **labels do not replace the mandatory team and requirement information in the issue title and description.**

---

## Weight

Suggested estimation:

* `1` = Very Small
* `2` = Small
* `3` = Medium
* `5` = Large
* `8` = Very Large

---

## Health Status

### On Track

Work progressing as expected.

### Needs Attention

Minor blockers or risks.

### At Risk

Major blockers or deadline concerns.

---

# Assignee Rules

**Do not assign issues to someone else unless you have specifically been asked to do so by a project lead, configuration manager, supervisor, or course management.**

The responsible **team** and the issue **assignee** are two different concepts.

The responsible team identifies ownership of the requirement.

The assignee identifies the individual currently working on the issue.

You may:

* Leave the issue unassigned.
* Assign the issue to yourself when you start working on it.

Do not assign work to other team members on your own initiative.

---

# Exceptions

Not all issues are necessarily associated with a functional requirement.

For issues such as:

* General bugs
* Infrastructure work
* Technical improvements
* Documentation
* Maintenance
* Project administration

the issue should still identify the most relevant **outcome, feature, project area, or responsible team**.

If no requirement exists, do not invent one.

Instead, clearly state why the issue exists and what project outcome it supports.

Example:

```text
Responsible Team: CT1
Requirement / Outcome: Technical maintenance
```

The standard naming convention should still be used where a suitable requirement or project identifier exists.

If neither a responsible team nor a suitable identifier can be determined, clarification should be requested before creating the issue.

---

# Definition of a Good Issue

A good issue:

* Has a clear and descriptive title
* Uses the required naming convention
* Identifies the responsible team
* Identifies the requirement or outcome
* Has a unique sequential issue number within the requirement
* Explains the purpose of the task
* References the requirement or outcome
* References a quality attribute where applicable
* Includes acceptance criteria
* Has appropriate labels
* Has a reasonable weight estimate
* Has an updated health status
* Links related work
* Contains enough information for another team member to complete the task

---

# Quick Validation Checklist

Before creating an issue, verify:

```text
[ ] Responsible team identified
[ ] Requirement/outcome identified
[ ] Existing issues for the requirement checked
[ ] Correct sequential issue number determined
[ ] Title follows <TEAM>-<REQUIREMENT>-<NUMBER>-<DESCRIPTION>
[ ] Requirement traceability included
[ ] Quality attribute identified where applicable
[ ] Acceptance criteria included
[ ] No open questions, every decision written as a statement
[ ] Dependencies checked
[ ] Appropriate labels applied
[ ] Weight assigned
[ ] Health status updated
[ ] Assignee follows the assignee rules
```

---

# Example: Complete Issue Set

Suppose requirement `FR001` is owned by `CT1`.

The work is divided into four issues.

The correct issue titles are:

```text
CT1-FR001-01-create-user-interface
CT1-FR001-02-implement-backend-logic
CT1-FR001-03-add-validation
CT1-FR001-04-add-automated-tests
```

All four issues can therefore be immediately identified as:

```text
Team: CT1
Requirement: FR001
```

A developer can quickly understand that all four issues contribute to the same requirement, while the sequential number identifies the individual piece of work.

---

# Core Rule

> **Every requirement-driven issue must be traceable to its responsible team and requirement. The issue title must use the format `<RESPONSIBLE-TEAM>-<REQUIREMENT-ID>-<ISSUE-NUMBER>-<SHORT-DESCRIPTION>`.**

Example:

```text
CT1-FR001-01-blabla1
CT1-FR001-02-blabla2
CT1-FR001-03-blabla3
CT1-FR001-04-blabla4
```

**The purpose is simple: a developer should be able to look at an issue and immediately understand which team owns the requirement, which requirement the issue supports, and which specific piece of work the issue represents.**
