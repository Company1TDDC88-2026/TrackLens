# 0007. Single loader per event store

**Status:** Accepted, 2026-09-25
**Deciders:** Prithvi Raj A (Architect)
**Requirements:** FR-005

## Context

The Query API's notification feed (`GET /events/feed?after=<cursor>`) pages on
`micro_event.seq`, an identity column that numbers rows as they are inserted.
It cannot page on `event_time`: a Human track arrives about 20 s after its Head
track but carries an earlier `event_time`, so a time cursor would skip it.

`seq` is a safe cursor only if rows become visible in `seq` order. Postgres
hands out `seq` at insert time but makes rows visible at commit. With two
writers, loader A can take `seq` 10, loader B take 11 and commit first, a poll
returns 11 and moves the cursor past 10, and when A commits, event 10 is never
delivered. Nothing fails; one notification is silently lost.

With one writer, transactions run one after another, so `seq` order and commit
order agree.

## Decision

Exactly one loader writes to an event store at a time.

This is enforced, not just documented. On start the loader takes a Postgres
advisory lock (`pg_try_advisory_lock`) on its connection and exits with an
error if another loader already holds it. The lock is tied to the connection,
so it is released when the loader exits or crashes and never needs manual
cleanup.

## Consequences

- Running a second loader by mistake, in a demo or a second terminal, fails
  loudly at start instead of losing notifications later.
- `load --once` is a loader too. It refuses to run while a following loader is
  up, which is correct because both would insert.
- One process carries all loading. At the MVP's rate (one camera, a few events
  a minute, one hourly file) that is far from a limit.
- Several cameras should still go through one loader reading several
  directories. If one loader ever becomes too slow, this decision has to be
  revisited, not worked around.

## Alternatives considered

- **Document the constraint only.** Rejected: the failure is silent and would
  only show up as a missing notification during a demo.
- **Page on commit order instead** (transaction ids or a commit-ordered outbox
  table). Removes the constraint, but adds a mechanism nothing needs yet.
- **Push notifications with LISTEN/NOTIFY.** Addresses delivery, not ordering,
  and the UI polls today.
