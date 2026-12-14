# Introduction and approach to quality

The purpose of this QA plan is to define how we ensure quality in our development process and in our final delivery to Axis Communications.
It describes what quality means for us, how we measure it and how we make sure it is followed.

The QA plan works as an umbrella for our [Test Plan](../test-plan/01-test_plan.md).
The Test Plan describes how we test the product, and this plan describes how testing fits together with the rest of the quality work, like reviews, fault handling and traceability.
It also makes sure that testing, development and the collaboration between Product and Sales (P&S) and Research & Development (R&D) work together.

## Why this plan exists

We are almost 30 people in five teams, building one system for Axis.
Without a shared plan, every team would decide on its own what "good enough" means, how bugs are handled and when something is ready to be shown to Axis.
This plan gives everyone the same answer to those questions, so that quality does not depend on which team did the work.

Developers and testers use the plan to know which quality goals their work must meet, how faults are reported and what a review checks.
Team leads and project management use it to follow the quality of the product each sprint and to decide what is ready for Axis.
Supervisors can use it to see how we work with quality and how it is followed up.

The plan is a living document.
The QA Lead updates the QA status chapter at the end of every sprint, and new versions are released as described in the chapter Reviews and standards.

## Roles in the quality work

Quality is everyone's job, but some roles have a special part in it.
The table is a short version of the [roles and responsibilities](../roles-and-responsibilities/02-ps-roles.md) and the roles table in the Test Plan.

| Role | Part in the quality work |
|---|---|
| QA Lead | Plans and coordinates the quality work and makes sure, together with the Process Manager, that our processes are followed. Owns this plan and the end-to-end traceability process (that every requirement is built, tested and can be followed), takes part in the Test Plan, sets up fault management, decides if a bug is critical and tells management about problems. |
| Testers | Write the automated tests for each new issue before development starts (test-first), led by the QA Lead, and add every test to the test report. This was the rule through the feature sprints; sprint 5 adds no new events, so the work there is the live metrics tests. |
| Developers | Write the code so that the tests pass and fix the bugs they are given, and merge their own change once the pipeline is green (see Reviews and standards). |
| Analysts | Write the requirements that the tests are built from |
| Pipeline and Deployment Manager | Keeps the pipeline, the test harness and the deploy to staging working, and provides the tool support that the traceability process needs |
| Technical Writer | Sets the documentation standard and the process for document inspections |
| Configuration Manager | Makes sure we can always see what changed in a document, by whom, why and where each version is |
| Whole company | Each team tests its own events against the cameras and reports bugs, whatever the role, developers included. The company decides together whether a release is good enough for Axis and which parts to demonstrate. |
| Quality Team (from sprint 4) | The QA Lead, the three testers, the Product Manager and a developer as support. Core Team 1 joined when the deployment stage was set up. The team runs the Level 4 human test and decides the quality measures and the test routines for the final delivery to Axis, so that the last sprints are measured against the same targets in all teams. |
| Process Manager | Keeps the process tracker and evaluates the processes, as described in the Process Management Framework. The QA Lead is the process owner for the quality processes in this plan. |

## Related documents

| Document | What it contains |
|---|---|
| [Test Plan](../test-plan/01-test_plan.md) | Test levels, test case design, entry and exit criteria, test environments and test tools |
| [Test report](../test-report/01-test-report.md) | All automated tests with W-Team-T ID, issue, requirement and result |
| [System Specification](../system-specification/00-index.md) | The full specification: user stories, requirements, system constraints and interfaces. |
| [Functional and non-functional requirements](../system-specification/03-functional-and-non-functional-requirements.md) | What the system should do and the limits it must meet. Newer requirements are work items in GitLab, for example #58 (FR-018). |
| [Documentation routine](../guidelines/Routines-documentation-markdown-EN.md) | How we write, review, inspect and release documents |
| [Developer GitLab workflow](../guidelines/Developer_GitLab_Workflow.md) | Branches, merge requests and reviews |
| [Issue creation guidelines](../guidelines/GitLab_Issue_Creation_Guidelines.md) | How issues are named and linked to requirements and quality attributes |
| [Roles and responsibilities](../roles-and-responsibilities/02-ps-roles.md) | What the QA Lead, the testers and the other roles are responsible for |
| [Process Management Framework](../process-management-framework/00-index.md) | How processes are tracked, created, documented and evaluated. The quality processes in this plan are evaluated the way it describes. |
| [Development overview](https://company1-aada11.gitlab-pages.liu.se) | The page built by every pipeline on `main`: test results per level, expected failures per issue, open bugs and the staging deploy |
| [Axis scene metadata reference](https://developer.axis.com/analytics/axis-scene-metadata/reference/modules/fusion-tracker/#object-state) | The object classes and track states the camera can report. Requirements and test data use these names. |

## Tools

We use GitLab for all quality work.
Issues are used for requirements, tasks and bugs, the issue board shows where each issue is, merge requests are used for reviews, and the CI/CD pipeline runs our tests and builds the documents.
The test tools and how test results are reported are described in the chapter Testing strategy and the CI/CD pipeline.
