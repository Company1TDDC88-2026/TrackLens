# 0010. Forbidden movement rules stored as JSON files

**Status:** Accepted, 2026-10-09; extended by ADR 0016 for the rule types of sprint 2
**Deciders:** Leo Fong (CT2), Prithvi Raj A (Architect)
**Requirements:** FR-025 to FR-028, FR-033

## Context

The configured wrong-way detector (CT2) needs one forbidden movement rule per
camera: a grid resolution, source cells (A) and destination cells (B). The user
saves a rule from the configuration UI; a save replaces the camera's previous
rule (FR-025), a rule without A or B cells is rejected (FR-033), and saved rules
must survive a restart (FR-026). The detector reads the rule for every
completed track and, like the rest of derivation, works from files on disk.

## Decision

`company1.ct2.config.ConfigurationStore` keeps each camera's rule in its own
JSON file, `<RULES_DIR>/<namespace>/<camera_id>.json`. A save writes a
temporary file and renames it over the old one, so a reader sees either the
old rule or the new one, never half of each.

A save also writes a `version`: the first 16 hex characters of the SHA-256 of
the rule's contents (camera id, grid resolution, source and destination cells,
as JSON with sorted keys). The detector copies it into each event's
`config_version` and its `event_id`.

## Consequences

- No database table, migration or running PostgreSQL needed to save or read a
  rule; the tests run without services.
- Restart persistence (FR-026) comes with the files, without extra code.
- One file per camera, so saving one camera never touches another.
- Deleting a rule (FR-028) removes the camera's file; nothing of it is kept.
- The rules live on one machine's disk. If the UI's backend and the detector
  ever run on different machines, they need a shared volume, or this decision
  has to be revisited.
- No history: a save overwrites the previous rule. An event's
  `config_version` still says which rule produced it, but the rule itself is
  gone once it is replaced.
- The version depends only on the rule's contents, so re-saving an unchanged
  rule keeps it and reprocessing gives the same event ids. Changing a rule
  gives a new version, so a track processed again after the change gets a new
  `event_id`. The loader only adds rows, so the old and new event can both end
  up in the event store. Teams that read `event_id` or `config_version` (CT1)
  should know this.

## Alternatives considered

- **A PostgreSQL table** next to `micro_event`. Fits a future API write path
  and multiple machines, but needs a migration, makes the detector depend on
  the database, and the CT2 tests do not start one.

## Update 2026-10-09

Accepted as built. Since the proposal:

- The Query API saves a rule through this store, with
  `PUT /cameras/{camera_id}/rule` (#183). The API and the watcher must
  therefore use the same `RULES_DIR`; on the cluster both are containers of
  one pod with one volume (ADR 0011).
- The watcher reads the rule for every completed track (#172). When a camera
  has no rule, it saves a default one at start.
- The store can read and delete a rule. The Query API has no route for either
  yet, so the Admin page cannot open or delete a saved rule (FR-027, FR-028).
- Events carry the rule's `version` as `config_version` and in their id
  (data model 01, section 9.3).

One limit to keep in mind: a file holds one rule for one camera, and that rule
is always a wrong-direction rule. Axis asked on 9 October 2026 for
configuration per camera and event type, with filtering and bulk updates
across cameras. That needs this decision to be extended or replaced, and it is
an open decision in the Architecture Notebook.
