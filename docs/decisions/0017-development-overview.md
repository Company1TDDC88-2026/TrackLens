# 0017. Development overview from CI evidence

**Status:** Accepted, 2026-11-02
**Deciders:** Johan Hultgren, Prithvi Raj Ashokkumar (Architect)
**Requirements:** None; development tooling, outside the product

## Context

Developers need a shared view of test progress, expected failures and staging.
The existing pytest/Playwright jobs already produce reports, while the operator
application is unavailable during failed deployments. Expected failures are
part of the team's test-first workflow and need to remain separate from skips,
unexpected failures and unexpected passes.

## Decision

Generate a separate static overview from the pipeline's own artifacts. Export
pytest outcomes through an optional hook and normalize them with existing
Playwright JSON into `summary.json`, initially `schemaVersion: 1`. Use only the
Python standard library in the builder and plain HTML/CSS/JavaScript in the
page, with no runtime dependency on TrackLens, database migrations or browser
API credentials. Embed the same JSON for offline artifact viewing.

Record a fixed allowlist of job metadata in job artifacts; optionally enrich it
with GitLab's API. Publication runs after earlier pipeline stages even when a
test fails. Keep issue-specific `--runxfail` reruns out of aggregate counts.
Treat missing evidence as unknown. Show disabled levels and partial reports.

Offer GitLab Pages publication as an opt-in after availability/private access
are confirmed. Serialize publishing and refuse a stale pipeline using an API
freshness check. Publish only the default branch, preserving MR artifacts.

Delivery evidence uses the same schema and execution boundary:
versioned capability/system/planning definitions and explicit sprint
scope remain separate from observed tests, deployment history and staging checks.
Retained Pages artifacts hold validated dated history under the publication lock;
health-only schedules preserve the original test observation instead of creating
an empty report. Read-only authenticated probes are bracketed by selected runtime
identity checks. They export allowlisted evidence with a one-hour lifetime and
never expose credentials or response bodies. The browser re-evaluates expiry
offline; it does not query the application. See the
[operating guide](../deployment/deploy-status.md) for owner configuration,
retention bounds and fail-closed recovery.

## Consequences

The page survives application deployment failures and needs no separate service.
New metrics can extend the report adapter. Snapshot age is visible; current
health is timestamped and can become stale; final pipeline status requires its
source system. Pages/API
permissions need project-owner configuration. Job cancellation can leave an
older snapshot. Sprint scope is an explicit issue list with a complete baseline committed to Git;
removed/skipped/unreported tests are separate from passing tests. Old baselines
remain in Git history. A count of test cases cannot establish product completion.
