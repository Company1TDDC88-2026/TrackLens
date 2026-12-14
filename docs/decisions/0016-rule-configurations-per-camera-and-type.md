# 0016. Rule configurations in one file per camera and rule type

**Status:** Accepted, 2026-10-14; one store, a version check for saves, one defaults file per type and own types for new events added on 2026-11-08; one validation function for the API and the store, and `DEFAULTS_DIR`, added on 2026-11-09; files named after their type, and the proximity and tailgating configurations, added on 2026-11-10
**Deciders:** Leo Fong (CT2), Prithvi Raj A (Architect)
**Extends:** ADR 0010
**Requirements:** FR-024, FR-033, FR-068, FR-093, FR-103, FR-105 to FR-109, FR-111 to FR-114, FR-117 to FR-119, FR-122 to FR-135, FR-177, FR-181, FR-182

## Context

ADR 0010 stores one forbidden movement rule per camera in
`<RULES_DIR>/<namespace>/<camera_id>.json`, and that rule is always a Wrong
way rule. Sprint 2 adds two rule types: Forbidden zone (US-009) and manual
Long dwell (US-011). Each type is saved, restored and deleted on its own, and
saving one replaces only the previous configuration of that type (FR-105,
FR-107, FR-108). Saving empty cells disables a grid rule (FR-105). The
Architecture Notebook (draft 0.6, open decisions 1 and 4) leaves the storage
and the two new rule detectors for CT2 to propose.

This record also settles the API, the events and the detector calls that the
CT2 tests depend on (#279 to #287).

## Decision

### 1. Storage

One file per camera and rule type:

    <RULES_DIR>/<namespace>/<camera_id>/wrong_direction.json
    <RULES_DIR>/<namespace>/<camera_id>/forbidden_zone.json
    <RULES_DIR>/<namespace>/<camera_id>/long_dwell.json

The type names are the `event_type` names of the events the rules produce.
A save writes a temporary file and renames it over the old one, as in
ADR 0010. Saving one type never touches another type's file.

*Extended on 2026-11-08 (update below): the folder also holds the camera's
`statistics.json`, and every save syncs the temporary file first.*

Each file carries its own `version`: the first 16 hex characters of the
SHA-256 of the file's other fields, as JSON with sorted keys (the recipe of
ADR 0010). Events carry it as `config_version` and in their id, so saving one
type never changes another type's event ids.

```json
{"version": "1cb954c3bdf4f95b", "camera_id": 1,
 "grid_resolution": {"rows": 3, "columns": 4},
 "source_cells": [{"row": 0, "column": 0}],
 "destination_cells": [{"row": 2, "column": 3}]}
```

```json
{"version": "…", "camera_id": 1,
 "grid_resolution": {"rows": 6, "columns": 8},
 "forbidden_cells": [{"row": 5, "column": 0}, {"row": 5, "column": 1}]}
```

```json
{"version": "…", "camera_id": 1, "max_seconds": 300}
```

### 2. Enabled, disabled and deleted

| State | Stored as | Rule runs |
|---|---|---|
| Enabled | The file, with cells (both A and B for Wrong way), or with `max_seconds` | Yes |
| Disabled (FR-105) | The file, with empty cell lists; the grid resolution is kept so the editor reopens with it | No |
| Deleted (FR-108) | No file | No |

Long dwell has no disabled state: it is enabled while its file exists.
The watcher no longer saves a default Wrong way rule when a camera has none.
A camera without a rule is a valid state, and a default would bring a deleted
rule back on every restart (FR-107).

### 3. Validation

A save is checked before anything is written. An invalid save is rejected
with 422 and the saved configuration is kept (FR-106).

- **Wrong way:** rejected when exactly one of `source_cells` and
  `destination_cells` is empty, or when a cell is in both lists. A cell is A,
  B or unselected (FR-024), as the Admin page enforces today.
- **Forbidden zone:** `forbidden_cells` may be empty.
- **Long dwell:** `max_seconds` must be an integer from 1 to 600. The
  minutes and seconds of FR-106 are checked in the UI; the API sees only
  `max_seconds` (60 × minutes + seconds, FR-105).

Grids of the two grid rules are independent and may cover the same part of
the image (FR-105).

*Extended on 2026-11-09 (update below): one function makes these checks, and
both the API and the store call it.*

### 4. Query API

| Route | Result |
|---|---|
| `PUT /cameras/{camera_id}/rules/{type}` | Saves the configuration of that type and returns it with its `version` and `warnings` |
| `GET /cameras/{camera_id}/rules/{type}` | Returns the saved configuration of that type |
| `DELETE /cameras/{camera_id}/rules/{type}` | Deletes the configuration of that type |

`type` is `wrong_direction`, `forbidden_zone` or `long_dwell`. The body of a
PUT is the file of section 1 without `version` and `camera_id`.

`warnings` is a list of strings, the same form as the statistics save
(ADR 0014), so the UI handles both saves the same way. It is empty except for
a Long dwell save of exactly 600 seconds (FR-068):

```json
{"version": "…", "camera_id": 1, "max_seconds": 600,
 "warnings": ["The camera splits tracks after 10 minutes, so this limit may never be exceeded."]}
```

The 10-minute split is the same on every camera, so the limit of 600 is
fixed.

The error format is one for the whole API, and CT1 decides it at the freeze:
`{"detail": ...}` as today, or `{"errors": [...]}` as in the statistics
routes. CT1 also confirms these status codes, proposed here: a GET of a type
with no saved configuration gives 404, a DELETE gives 204 also when nothing
was saved, and an unknown `type` gives 404.

All three routes answer 404 for a camera that is not in `CAMERA_CONFIG`, like
the snapshot and statistics routes (Architecture Notebook, AD-19). Today
`PUT /cameras/{camera_id}/rule` saves a rule for any camera id.

The old `PUT /cameras/{camera_id}/rule` is removed in the same release as
CT4's new editors (FR-103), because the Admin page calls it until then.

### 5. Events

Each rule type publishes its events in its own snapshot file (data model 01,
section 9.4) with `detector` `rule`, `anomaly` null and `zone_id` null:
`wrong_direction.rule.jsonl`, `forbidden_zone.rule.jsonl` and
`long_dwell.rule.jsonl`. `event_time` is written as
`YYYY-MM-DDThh:mm:ss.ffffffZ`, the form the shared id helper requires
(data model 01, section 9.3). Only `Human` tracks are evaluated (FR-109).

| Type | Events per track | `event_time` and `bounding_box` |
|---|---|---|
| Wrong way | One per A-to-B passage (unchanged) | The first position in B of the passage |
| Forbidden zone | At most one, at the first entry (FR-111) | The first position whose box centre is in a Forbidden Cell; for a track that starts in the zone, its first position |
| Long dwell | At most one per frame track, at the first person observation past `max_seconds` (FR-112, #640) | The triggering observation’s `frame_time` and box |

A manual Long dwell event carries `attributes.duration_s` (elapsed frame time
since the first person observation after the last restart, in seconds) and `attributes.limit_s` (`max_seconds`)
(FR-113). Example:

```json
{"event_id": "<from company1.store.event_id>", "camera_id": 1,
 "object_track_id": "7c2e9d44-1b6f-4a0e-9d3c-5e8f2a1b0c47",
 "event_type": "long_dwell", "detector": "rule", "anomaly": null,
 "schema_version": 1, "event_time": "2026-10-14T10:05:00.000000Z",
 "bounding_box": {"left": 0.41, "top": 0.38, "right": 0.52, "bottom": 0.71},
 "class_type": "Human", "zone_id": null,
 "attributes": {"duration_s": 412.5, "limit_s": 300},
 "config_version": "<version of long_dwell.json>"}
```

A Forbidden zone event has the same fields with `event_type`
`forbidden_zone` and empty `attributes`. A Wrong way event is unchanged.

Rules never suppress each other: a track can produce events of all three
types (FR-113).

### 6. Published events are kept

A published rule event is never withdrawn. Deleting, disabling or changing a
rule affects only tracks received afterwards (FR-109). The watcher keeps the
lines it has published in each snapshot file and adds new ones; it never
rebuilds a file from the current rule alone, so the loader withdraws nothing
(data model 01, section 9.5). This is the principle of ADR 0015 for the
statistical run.

### 7. Detectors and dispatcher

Updated by #640, FR-109/FR-111/FR-112/FR-113 (11 November 2026):
`evaluate_track(record, store)` dispatches completed Human tracks only to
`detect_configured_wrong_way(record, configuration)`. Tailgating's pairing
window remains on completed tracks (ADR 0019).
*Changed on 2026-11-30 (update below): Tailgating moves to the frame rules
process.*

`python -m company1.derivation.frame_rules` runs Forbidden zone and manual
Long dwell in one process beside capture, using `read_frames` (ADR 0018).
Each rule has independent per-camera state and cursor. Each check reads its
saved configuration; a new version applies to the next frame and clears
that rule's camera state. Missing configurations disable detection, as do
empty Forbidden Cells. A track counts from its first Human observation;
subsequent observations count even without a class. State resets require a
new Human observation.

Forbidden zone fires on the first qualifying observation inside a selected
cell, including a track starting inside. Long dwell fires at the first
observation strictly beyond `max_seconds` since its first person observation.
It restarts elapsed time after an observation gap greater than the backend
`max_gap_seconds` (default 2, never saved per camera). Missing frames and a
backwards camera clock clear camera state. Events use the triggering frame's
time, box and schema version, and the saved rule's version. Long dwell keeps
`duration_s` and `limit_s`; Forbidden zone keeps empty attributes.

Each rule recovers already-published camera/frame-track identities from its
snapshot, suppressing a second event even across resets and process restarts.
Both rules can publish for the same track. The deleted completed-track
Forbidden zone and Long dwell modules have no remaining production callers.

The store keeps one interface for all types: `save(camera_id, type,
configuration)`, `get(camera_id, type)` and `delete(camera_id, type)`.

## Consequences

- A save, a disable or a delete of one type leaves the other types' files,
  versions and event ids unchanged.
- The Wrong way file keeps the fields of ADR 0010, and its version uses the
  same recipe.
- FR-033, which rejects a save with no A or no B, contradicts FR-105 and
  FR-106, and has to be retired by the requirements owner. It is still open
  on GitLab.
- A camera has no rule until one is saved through Admin, also for a demo.
- A replay applies the rules saved now, not the ones in force when the tracks
  arrived, because old rule versions are not kept.
- The cutover in data model 01, section 9.8, cannot rebuild old rule events,
  since the old rules are gone, so it clears them instead. A store that holds
  events from the real camera is backed up first, as section 9.8 says.
- Old `<camera_id>.json` files are not carried over. They are removed in the
  cutover, and the rules are saved again through Admin.
- Wrong way counts passages because a new passage needs a return to A, which
  box jitter does not produce. Forbidden zone counts tracks because re-entries
  cannot be told from a box centre jittering across a cell border, and
  FR-114 asks for a notification for every rule event (#275).
- A and B cells that share a border can still give several Wrong way events
  when a person stands on that border.
- A person flagged by both Long dwell detectors gets independent events:
  statistical Long dwell uses the completed track's `end_time` (data model 02,
  section 2.9); manual Long dwell uses the first frame observation beyond the
  saved limit (#640). Their track ids come from their respective inputs.
- Frame-based rules can request event images and clips while a person is still
  in view, using the event's own time and box. Missing or expired video can
  still make media partly or wholly unavailable (Architecture Notebook, AD-01).

## Alternatives considered

- **One file per camera with all three types.** Rejected: a save of one type
  would read and rewrite the others, one version over the file would change
  every type's event ids, and two saves at once could overwrite each other.
- **A PostgreSQL table.** Rejected for the reasons in ADR 0010.
- **One Forbidden zone event per entry.** Rejected: FR-111 defines the
  violation per track, and box jitter along the zone edge would give many
  events for one walk past it.
- **Keep old rule versions to replay with the rules in force at the time.**
  Not needed for sprint 2; it would need a history of every saved rule.

## Update 2026-10-16

CT1 decided the points that section 4 left to it (#315). The status codes are
the ones proposed there. The rule routes per type answer 422 with
`{"errors": [...]}` and other errors with `{"error": "<code>", ...}`, like the
statistics routes. The routes built before keep `{"detail": ...}`, and so does
`PUT /cameras/{camera_id}/rule` until it is removed (data model 01,
section 8).

A database archive of old rule versions (#341) is not part of sprint 2
(Architecture Notebook, open decision 18).

## Update 2026-11-02

Admin saves Wrong way through `/cameras/{camera_id}/rules/wrong_direction`
(#386, merged in !236). The old `PUT /cameras/{camera_id}/rule` is removed in
#387 and cannot save configurations. Deploy the migrated Admin before the API
removal, or deploy both together. The per-type files and their validation,
including disabled grid rules, are unchanged.

## Update 2026-11-08

CT3's sprint 3 decisions of 8 November 2026, confirmed by the architect. CT3
builds them in sprint 3.

**One store for a camera's configuration** (FR-093). One `ConfigurationStore`
saves all four files in a camera's folder:

    <RULES_DIR>/<namespace>/<camera_id>/wrong_direction.json
    <RULES_DIR>/<namespace>/<camera_id>/forbidden_zone.json
    <RULES_DIR>/<namespace>/<camera_id>/long_dwell.json
    <RULES_DIR>/<namespace>/<camera_id>/statistics.json

`statistics.json` holds the camera's statistics settings (ADR 0014, update of
2026-11-08). It is not a rule. The watcher and the rule routes name the three
rule types, so they never read it, and `/cameras/{camera_id}/rules/statistics`
answers 404 `unknown_rule_type`.

The store keeps the interface of section 7, with `statistics` as a fourth
type:

    get(camera_id, type)
    save(camera_id, type, values, expected_version=None)
    delete(camera_id, type)

`save` returns the new version, or raises `VersionConflict(current_version)`.
Every save writes a temporary file, syncs it and replaces the saved file in
one step, and removes the temporary file on a failure, as the statistics save
does (ADR 0014, decision 2). One lock in the store covers the version check
and the write. One lock is enough, because only the Query API writes these
files and it runs as one process; the watcher and the statistical run only
read them. Validation stays in the API (section 3), and the store no longer
repeats it. The versions are unchanged: a rule file keeps its `version`
(section 1), and the statistics file its `file_version` and a version per
detector (ADR 0014).

*One sentence replaced on 2026-11-09 (update below): "Validation stays in the
API (section 3), and the store no longer repeats it." The store checks a save
again, with the same function as the API. The rest of this paragraph holds.*

**A version check for rule saves** (FR-117). The body of
`PUT /cameras/{camera_id}/rules/{type}` may carry `version`, the version the
client loaded:

| `version` in the body | Result |
|---|---|
| Left out | Saved without a check, as before, so Admin keeps working until it sends the version |
| The saved version | Saved |
| `null` | Saved when nothing of that type is saved, otherwise 409 |
| Any other value | 409 |

A 409 is `{"error": "version_conflict", "current_version": "..."}`, with
`current_version` null when nothing is saved, for example after a delete. The
saved file is unchanged. The key is `current_version` because a rule's version
is `version`; the statistics answer keeps `current_file_version`.

**One defaults file per type** (FR-118). Each configuration type has its own
defaults file in `config/defaults/`: `wrong_direction.json`,
`forbidden_zone.json`, `long_dwell.json` and `statistics.json`, which is
`config/detector_defaults.json` renamed. The limits of section 3 move there,
and the API reads them from there. `config/defaults/long_dwell.json` holds:

```json
{"max_seconds": {"allowed": {"min": 1, "max": 600}, "warning_at": 600}}
```

The maximum and `warning_at` stay at 600. The camera splits tracks after
10 minutes (section 4), so a higher limit could never be exceeded. A team that
adds a type adds its own file, so no two teams edit one shared file. A missing
defaults file stops the API at start. It never means a save without limits.

**New event types get their own configuration type.** A new event type, such
as `man_down`, `tailgating` or `proximity` (data model 01, section 4.2), gets
its own file in the camera's folder, `<type>.json`, and its own defaults file
`config/defaults/<type>.json`, saved through the same store. It is never a key
in `statistics.json`, which keeps the statistical Wrong way and Long dwell
settings only. One file belongs to one detector: a rule and a statistical
detector never share a file. Each type states what a missing file means. The
three rules here answer 404 and have no rule; Man down returns its defaults
(FR-181), as statistics does. A new rule type uses
`/cameras/{camera_id}/rules/{type}` with the version check above (FR-117).

CT3 proposed both in its follow-up of 8 November 2026, and the architect
confirmed them.

*The new event types' part extended on 2026-11-10 (update below): every file
is named after its type, and `man_down`, `tailgating` and `proximity` use the
per-type route.*

CT3 also renames `company1.ct2` to `company1.rules` and
`company1.derivation.wrong_way` to `company1.derivation.geometry`, with no
change of behaviour.

## Update 2026-11-09

The architect and CT3 decided on 9 November 2026 (#523, !321) to check a save
in both the API and the store, with checks written once. This replaces the
sentence of the update of 2026-11-08 that kept validation in the API only.

**One validation function** (FR-106, FR-118). `checked_rule` in
`company1.rules.config` makes the checks of section 3 with the limits of the
type's defaults file. It returns the rule, or reports every wrong field with
its name and a message. The API calls it and answers 422 with those errors in
the format it uses today, `{"errors": [{"field": ..., "message": ...}]}` (data
model 01, section 8), so Admin keeps marking the wrong fields. Today's
`checked_rule` stops at the first wrong field with one `ValueError`; #577
changes that. The store calls it again before it writes, so a direct
caller, such as a test or a script, cannot save an invalid rule either. The
API's Pydantic models check only the shape of the body. Because the checks
are written once, the API and the store always agree. CT3 builds it in #577,
after #524, with no change of behaviour.

**The folder of the defaults files** (FR-118). `DEFAULTS_DIR` names the folder
that holds `<type>.json`, and is `config/defaults` when it is not set. A
relative path is read from the process's working directory: `/app` in the
image, where the image copies `config/`. There is no fallback to the source
tree, and a missing file still stops the API at start
(`docs/deployment/README.md`).

## Update 2026-11-10

Decided by the architect with CT2 and CT3 on 10 November 2026, for tailgating
(FR-122 to FR-126) and statistical proximity (FR-127 to FR-131, FR-182). How
the two detectors pair tracks is ADR 0019.

**A configuration file is named after its type.** Every configuration type
has one file, `<RULES_DIR>/<namespace>/<camera_id>/<type>.json`, and one
defaults file, `config/defaults/<type>.json`, whichever detector reads it. A
statistical type is not named `<type>.statistical.json`: that naming, from
CT3's cleanup notes of 8 November, is replaced. The event files keep their
names (data model 01, section 9.4).

**Every type except statistics uses the per-type route.**
`/cameras/{camera_id}/rules/{type}` serves `man_down`, `tailgating` and
`proximity` as well as the three rules, with the same GET, PUT and DELETE,
the version check and the 409 of the update of 2026-11-08, although
proximity is statistical. The path names the configuration, not the kind of
detector; the events' `detector` field says that. `statistics.json` keeps
its own route, `/cameras/{camera_id}/statistics` (ADR 0014).

**What a GET answers depends on what a missing file means for the type.**

| Types | Missing file means | GET with nothing saved | GET of a saved file |
|---|---|---|---|
| `wrong_direction`, `forbidden_zone`, `long_dwell`, `tailgating` | No rule, no detection | 404 `rule_not_found` | The file, without `saved` |
| `man_down`, `proximity` | The defaults | 200 with the defaults, `"saved": false` and `"version": null` | The file with `"saved": true` |

The answers of the three existing rules do not change. CT2 (#588) and CT4
build the 200 with the defaults once, in the per-type routes, for both types.

**Proximity's configuration** (FR-130, FR-135):

    <RULES_DIR>/<namespace>/<camera_id>/proximity.json

- `percentile` is FR-130's threshold, a share from 0 to 1. A pair is flagged
  when its rank is at or below it (ADR 0019, decision 8).
- `n_min` and `timezone` serve proximity's baselines, with the same defaults
  as in `statistics.json`: 50 and Europe/Stockholm. Proximity never reads
  `statistics.json`, because one file belongs to one detector (update of
  2026-11-08).
- CT2 sets the defaults and allowed ranges in `config/defaults/proximity.json`.
  The architect suggests a default `percentile` of 0.02, allowed above 0 and
  below 1, and recommended at most 0.2, as for `alpha`. Without this file the
  API does not start.
- A camera without a saved file uses the defaults, as Man down and statistics
  do: the GET answers 200 with them and `"saved": false`, not 404 (table
  above).
- The statistical run keeps every version of `proximity.json` it has used,
  with the record it began at, as for the statistics settings (ADR 0015,
  decision 2; ADR 0019, decision 6).
- CT2 builds the type's registration, defaults file and save, because FR-130's
  "user-configured anomaly threshold" is CT2's. CT5's editor (FR-135) calls
  the route.

**Tailgating's configuration** (FR-122, FR-123, FR-132 to FR-134) is
`<RULES_DIR>/<namespace>/<camera_id>/tailgating.json`, on
`/cameras/{camera_id}/rules/tailgating`. CT2 names its keys for the zone's
cells, the grid resolution, the maximum distance and `enabled` in
`config/defaults/tailgating.json`. A missing file means no tailgating rule,
as for the other rules: no detection, and the GET answers 404 (table above),
because a zone has no sensible default.

**Validation covers every type.** `checked_rule` (update of 2026-11-09)
checks every type saved through the per-type route. A team that adds a type
adds its checks there, such as Man down's lying threshold below its upright
threshold (FR-177), and writes no validator of its own.

**Labels and help texts** are required only for the statistics settings
(FR-119). Other types may add them to their defaults file. Where the UI shows
a help text is CT5's choice.

**Proximity baselines** are built by the existing baseline command with
`--event-type proximity` (FR-182). They are not listed in
`GET /cameras/{camera_id}/baselines` this sprint. An entry with
`"feature": "proximity"` can be added later without changing the answer's
shape.

## Update 2026-11-12

Recorded on 16 November 2026 (#723). #640 (merged on 12 November 2026, after
the requirements of 11 November) moved Forbidden zone and manual Long dwell
from completed tracks to frames (FR-109, FR-111 to FR-113, ADR 0018), and
edited this record in place:

- the Long dwell row of the event table: one event per frame track, at the
  first person observation past `max_seconds`, with that observation's
  `frame_time` and box;
- `attributes.duration_s`: the elapsed frame time since the first person
  observation, no longer `end_time` − `start_time`;
- the dispatcher, marked "Updated by #640": the watcher evaluates only Wrong
  way on single completed tracks, and `company1.derivation.frame_rules` runs
  the two frame rules;
- the consequence on event times: manual Long dwell uses the first frame
  observation beyond the saved limit.

Long dwell's `max_gap_seconds`, 2 s by default, is a backend setting in its
defaults file and is never saved per camera.

## Update 2026-11-16

Decided by the architect on 16 November 2026, on the draft sprint 4
requirements of CT2, CT3, CT4 and CT5. The update of 2026-11-10 still holds:
one file per type, named after the type, on `/cameras/{camera_id}/rules/{type}`.

**New types:**

| Type | Saved file | Notes |
|---|---|---|
| `high_speed` (CT5) | `high_speed.json` | One file for the rule and the statistical detector, with their settings per object class (draft FR-193, FR-194, FR-209) |
| `camera_obstruction` (CT5) | `camera_obstruction.json` | Draft FR-205, FR-206, FR-209 |
| `gathering` (CT4) | `gathering.json` | As agreed with CT4 on 15 November 2026. Served by `/cameras/{camera_id}/rules/gathering`, not inside `/cameras/{camera_id}/statistics`, and without a saved file the GET answers the defaults with `"saved": false`, as for proximity |
| `overcrowding` (CT2) | None | A defaults file only in sprint 4: the percentile is fixed at 95 and the minimum at 30 samples per camera and local hour, with no operator controls (CT2, 16 November 2026) |
| `vehicle_exit_entry` (CT3) | None | A defaults file only, see below |

*Changed on 2026-11-23 (update below): `vehicle_exit_entry` also saves
`enabled` per camera.*
*Changed on 2026-11-25 (update below): `overcrowding` also saves `enabled`
per camera.*

- **A type without operator settings** has only
  `config/defaults/<type>.json`. It is checked by `checked_rule` when the
  detector starts. Its `config_version` is computed from that file as ADR 0010
  computes a rule's `version`: the first 16 hex characters of the SHA-256 of
  its content as JSON with sorted keys. A changed defaults file therefore
  gives new event ids. Vehicle exit and entry (CT3's draft, its requirement
  14; FR numbers follow its review) and Overcrowding are such types.
- **What a missing file means.** Each team says in its defaults file which row
  of the table in the update of 2026-11-10 its type follows. A type that
  cannot detect without a value that has no sensible default, such as a speed
  limit, follows the rules' row: no detection, and the GET answers 404.
  `high_speed` follows the rules' row for both of its detectors, because they
  share one file: without a saved `high_speed.json`, neither the rule nor the
  statistical detector runs on that camera.
- **Labels and help texts.** CT5's draft FR-195 and FR-207 ask for help texts,
  and they go in the defaults files.

**Tailgating's keys change** (draft FR-122): source cells (A), destination
cells (B), `min_delta` and `max_delta` in seconds, the grid resolution and
`enabled`. The maximum distance goes. A file saved before the change no longer
passes `checked_rule`. CT2 decided on 16 November 2026 that tailgating then
counts as unconfigured for that camera, and is not detected there, until the
operator saves a valid configuration with A, B and both time limits. How tailgating pairs tracks is ADR 0019, update of
2026-11-16.

## Update 2026-11-16, requirements on GitLab

Recorded for #828. The update of 2026-11-16 above cites drafts. On GitLab:

- **High speed and Camera obstruction:** FR-208 to FR-211, with
  `high_speed.json` holding both detectors and their per-class settings
  (FR-209).
- **Gathering:** its route in FR-239 and FR-241, its file in FR-240, and the
  409 on a stale save in FR-282.
- **Vehicle exit and entry:** CT3's "requirement 14" is FR-274, and the check
  of its defaults file FR-280.
- **Old tailgating files:** FR-285 makes a configuration without A, B,
  `min_delta` or `max_delta` count as unconfigured until it is saved again.

## Update 2026-11-23

Agreed with the architect for FR-363 (#1108, #1110). `vehicle_exit_entry`
gets a saved file, `vehicle_exit_entry.json`, on
`/cameras/{camera_id}/rules/vehicle_exit_entry`. It holds only the camera's
`enabled`. Without the file the camera is off: the defaults file's
`enabled` entry is false, and the GET answers it with `"saved": false`.
The ten thresholds stay a defaults file only and are still not
configurable. `config_version` stays the defaults file's hash.

**Bag handover gets the same switch** (FR-364), agreed with CT3 on
23 November 2026. `bag_handover.json`, on
`/cameras/{camera_id}/rules/bag_handover`, holds only the camera's
`enabled`, and without the file the camera is off. The other settings stay
in `config/defaults/bag_handover.json` (FR-344), and `config_version` stays
that file's hash. This replaces the "defaults file only" of ADR 0021's
update of 2026-11-19. CT3 builds it.

**Switching a camera,** for both types. While a camera is off, the detector
returns no configuration, and the frame rules process reads past that
camera's frames without processing them. Each switch, in either direction,
resets the camera's state, as a new configuration version does (FR-275,
FR-345). Frames that arrived while the camera was off are never processed.
Since `config_version` comes from the defaults file, switching never changes
an event id.

**Learning switches.** Decided by the architect on 20 November 2026.
`learning_enabled` in `statistics.json` stays one switch for a camera's
direction and dwell baselines (FR-069, FR-075). A detector that learns and
gets a learning switch of its own keeps it in its own file. For example, #1014
adds one `learning_enabled` to `gathering.json` for both of Gathering's
baselines. The detector's `enabled` then switches its events, not its
learning, as `direction_enabled` and `dwell_enabled` already do.

## Update 2026-11-25

Discussed with the architect for #1146 (FR-260, US-034), who confirms it in
the MR. `overcrowding` gets a saved file, `overcrowding.json`, on
`/cameras/{camera_id}/rules/overcrowding`. It holds only the camera's
`enabled`, checked by `checked_overcrowding_switch` in `rules/config.py`;
`checked_rule("overcrowding")` still checks the detector settings of the
defaults file. Without the file the camera's events are **on**, as before,
and the GET answers `{"version": null, "camera_id": <id>, "enabled": true,
"saved": false}`. The detector settings (FR-252 to FR-257) stay a defaults
file only and are not configurable.

**Events only, unlike the switches above.** The adapter's configuration
keeps the defaults and their version whether events are on or off, so a
switch resets nothing, and the frame rules process keeps reading and
processing the camera's frames: every frame is counted, evaluated and
learned. While events are off, the events the detector decides are dropped
and never published, also not after switching on; an event decided then
still counts as active (FR-259). Events already pending publication are
published as before.

**The defaults file is unchanged.** `config_version` is the hash of
`config/defaults/overcrowding.json`, so a change to it, even to its
`description`, would change every Overcrowding event id. The default "on"
is therefore in the code, and the file's `description`, which says that
Overcrowding has no saved file, route or UI, is left as it is.

## Update 2026-11-26

For #1181 (FR-294, US-036); the architect confirms it in the MR.
`dead_zone` gets a saved file, `dead_zone.json`, on
`/cameras/{camera_id}/rules/dead_zone`. It holds only the camera's
`enabled`, checked as Overcrowding's (`checked_overcrowding_switch`). Without
the file the camera's events are **off**: the defaults file's new `enabled`
entry is false, and the GET answers `{"version": null, "camera_id": <id>,
"enabled": false, "saved": false}`. The detector settings (FR-296) stay a
defaults file only and are not configurable.

**Events only, as Overcrowding's.** The adapter's configuration keeps the
detector settings and their version whether events are on or off, so a
switch resets neither the baseline (FR-289) nor the visit state (FR-291,
FR-293), and every frame is still processed. Events decided while they are
off are dropped and never published; events already pending are published
as before.

**The version leaves `enabled` out.** Unlike Overcrowding, the default
"off" is in the defaults file. `config_version` is the hash of
`config/defaults/dead_zone.json` without its `enabled` entry, so adding the
entry changes neither `config_version` nor any Dead Zone event id.

## Update 2026-11-30

Decided by the architect on 30 November 2026 with CT2 (Ture Franzén) and the
product manager (Lilly Eriksson): Tailgating moves to frames (ADR 0021,
update of 2026-11-30). Its saved file, route, keys and checks stay as they
are, and so does FR-285's rule for files without A, B and both limits. The
frame rules process reads the saved configuration for each frame, as for
Forbidden zone and manual Long dwell (decision 7): a new version applies from
the next frame and clears the camera's Tailgating state. The watcher then
evaluates only Wrong way. How tailgating finds and pairs passages is ADR 0021,
update of 2026-11-30, instead of ADR 0019.
