# 0014. Statistics settings in one file per camera, with a version per detector

**Status:** Accepted, 2026-10-12; decision 5 extended the same day, so that no record waits for a rebuild; the file's place and keys changed on 2026-11-08
**Deciders:** Prithvi Raj A (Architect), on the proposal in CT3's sprint 2
notes of 12 October 2026
**Requirements:** FR-019, FR-048, FR-063, FR-086 to FR-096, FR-102, FR-116, FR-119, FR-120

## Context

The statistical detector reads `k`, `alpha`, `d_min` and `n_min` from a file
given to its commands with `--config`. The run reads that file once, at start,
and stamps its fingerprint on every event as `config_version` (ADR 0013). It
refuses a baseline whose manifest carries another `config_version` (data
model 02, section 2.8).

Sprint 2 adds three things. CT3 builds a second statistical detector, Long
dwell, with settings of its own (US-004). An operator is to change the
settings of each camera from the UI (US-015). And Axis asked on
9 October 2026 for settings per camera and event type and for a threshold
that can be changed while the system runs.

One fingerprint over every key cannot carry this. A changed Long dwell
setting would give every later direction event a new `config_version` and a
new id, although nothing about direction changed. Any save from the UI would
also stop the run, because the baseline's manifest would no longer match.

## Decision

1. **One file per camera.** A camera's statistics settings are the file
   `<DETECTOR_CONFIG_DIR>/<camera_id>.json`, with flat keys: `timezone`, `k`,
   `alpha`, `d_min`, `n_min`, `direction_enabled`, `dwell_enabled`,
   `dwell_percentile`, `dwell_neighbour_hours`, `learning_enabled`,
   `learning_window_days`, `learning_update_minutes` and
   `learning_settling_minutes`. It replaces the file given with `--config`.
   It is separate from the forbidden movement rule files of ADR 0010, so a
   save of one never touches the other.

   *Changed on 2026-11-08 (update below): the file is now
   `<RULES_DIR>/<namespace>/<camera_id>/statistics.json`, without
   `learning_settling_minutes`.*
2. **Written only through the Query API.**
   `PUT /cameras/{camera_id}/statistics` takes the complete settings and the
   file version the UI loaded. It validates first and writes nothing on an
   error: 422 for an invalid value, 409 for a stale file version, 404 for an
   unknown camera. It then writes a temporary file, syncs it and replaces the
   saved file in one step. The rule store replaces its file the same way, but
   without the sync (ADR 0010, `ct2/config.py`).
   `GET /cameras/{camera_id}/statistics` returns the saved settings, the
   versions below, and the defaults, ranges and sensitivity levels.
3. **One `config_version` per detector.** Each statistical detector has its
   own version, computed with the recipe of ADR 0013 over that detector's
   keys:

   | Detector | Keys in its version |
   |---|---|
   | Direction | `k`, `alpha`, `d_min`, `n_min` (unchanged from ADR 0013) |
   | Long dwell | `dwell_percentile`, `dwell_neighbour_hours`, `n_min`, `timezone` |

   An event carries the version of the detector that produced it.

   The values are normalized as in ADR 0013 before hashing, and the same
   canonical JSON is hashed. `dwell_neighbour_hours` and `n_min` become
   integers, and `dwell_percentile` a finite float. `timezone` is the IANA
   name as it is saved, for example `Europe/Stockholm`, and is hashed as that
   string. Two names for the same zone therefore give two versions. The save
   rejects a name that is not a known time zone (422).
4. **A file version for saving only.** The content hash of the whole saved
   file is the file version. It is used only to reject a save that was made
   from an outdated copy (409), and is never stamped on an event.
5. **The baseline check follows what a baseline depends on.** The run
   compares a direction baseline's manifest with the settings on `k` and
   `d_min` only. When either changes, the direction baseline is rebuilt
   before scoring with the new settings. While that rebuild runs, records are
   scored with the previous settings and baseline, so no record waits for it
   (ADR 0015, decision 3). A change of any other setting keeps the baseline.
6. **Settings take effect without a restart.** The run checks the camera's
   file on each poll. A completed track received after a save is scored with
   the new settings, and a track received before it with the previous ones.
   The change happens at a record, not at a clock time: the new settings
   apply from the first record the run reads after it has seen the saved
   file, and the run stores that record's position with the settings
   (ADR 0015). After a change of `k` or `d_min` they apply from the first
   record read after the direction baseline has been rebuilt (decision 5).
7. **Defaults are data.** `config/detector_defaults.json` holds the default,
   the allowed range and the recommended range of each setting, and the table
   of sensitivity levels. No default is written in source. The sensitivity
   levels are not stored with a camera: the GET works them out from the saved
   numbers.

   *Changed on 2026-11-08 (update below): the file is now
   `config/defaults/statistics.json`.*

The loader and the fingerprint stay in `company1.config` (ADR 0013). The
settings store and its save go in `company1.detector`, called by the route as
`save_rule` calls the rule store.

## Consequences

- ADR 0013 stays in force. The direction version uses the same recipe over the
  same four keys, so no existing direction event id changes and existing
  manifests stay valid. This record extends the recipe to a second detector,
  which is the explicit decision ADR 0013 asks for.
- A changed Long dwell setting changes the version, and with it the id, of
  later Long dwell events only. A changed direction setting does the same for
  direction events only.
- The camera's time zone is part of the Long dwell version, because the hour
  of day that a track is compared with depends on it (data model 02,
  section 2.9).
- The Query API gets a third write route, after the rule save and the camera
  still. It still writes only configuration and never an event.
- There are two new settings in the environment, `DETECTOR_CONFIG_DIR` here
  and `BASELINE_DIR` in ADR 0015. In the deployment both are on the volume
  that the Query API and the run share (#200).
- Each statistical detector is switched on and off per camera with
  `direction_enabled` and `dwell_enabled`.
- A save for many cameras at once is one PUT per camera. Filtering and bulk
  updates across cameras, which Axis also asked for, are not covered and have
  no requirement yet.
- Until this is built, the run keeps reading the file given with `--config`
  once, at start.

## Alternatives considered

- **One version over the whole file.** Rejected: a Long dwell change would
  change direction event ids, and every save would fail the baseline check
  and stop the run.
- **Keep the file given at start and restart the run on a change.** Rejected:
  Axis asked for a threshold that changes while the system runs, and each
  restart rebuilt the event file with new ids (ADR 0015).
- **One settings file per detector.** Rejected: the UI saves a camera's
  statistics settings as one unit, and one file needs one check against
  outdated saves.

## Update 2026-10-14

**Built by #291.** Decisions 1, 3, 4 and 7 are built. The settings file and
its store are `company1.detector.StatisticsSettingsStore`, which checks every
value against `config/detector_defaults.json`, writes a temporary file, syncs
it and replaces the saved file. The two versions and the file version are in
`company1.config`. The run reads the camera's file once, at start, so a save
still needs a restart. The routes (decision 2) and the check on each poll
(decisions 5 and 6) are not built.

**Several cameras** (Architecture Notebook, AD-19, #322). Decided by the
architect for FR-048:

- An unknown camera is one that is not in `CAMERA_CONFIG`, as for the
  snapshot routes. Decision 2's 404 is given for that camera only.
- For a listed camera without a settings file, `GET` returns the defaults,
  and the first `PUT` creates the file.
- The run scores such a camera with the defaults, and stores them as the
  camera's first settings version (ADR 0015, decision 2).

This changes W-T 42-34 of #292, which expects 404 for a camera without a
settings file. CT3's tester updates it.

## Update 2026-11-02

**Built by #293.** Decisions 5 and 6 are built. The run checks the camera's
file on each poll. A change that leaves `k` and `d_min` alone applies from the
next record read. After a change of `k` or `d_min`, a background thread
rebuilds the direction baseline on the training records of the baseline in
use, and records keep being scored with the previous settings and baseline.
The rebuilt baseline is stored by id under
`<BASELINE_DIR>/<camera_id>/direction/`, and the new settings apply from the
first record read after it is ready (ADR 0015, decisions 2 and 3). A rebuild
interrupted by a stop resumes at the next start, with the previous settings in
use until it is ready. A save made while the run is stopped applies at start,
as before.

## Update 2026-11-08

CT3's sprint 3 decisions of 8 November 2026, confirmed by the architect. CT3
builds them in sprint 3.

**The file sits beside the rule files** (FR-096). A camera's statistics
settings move to

    <RULES_DIR>/<namespace>/<camera_id>/statistics.json

beside the three rule files of ADR 0016. Decision 1 still holds: every file is
saved on its own, so a save of one never touches another. `RULES_DIR` and the
namespace stay, so no rule file moves and no deployment variable is added. On
staging `RULES_DIR` is already on the volume `data`, so a saved setting
survives a restart of the pod.

**Saved files are read where they are.** When `statistics.json` is missing,
the store reads the old `<DETECTOR_CONFIG_DIR>/<camera_id>.json`, and the next
save writes the new place. There is no migration script. A camera with
neither file uses the defaults, as before (FR-116). The API and the run both
read through the store, so they see the same file. Once `statistics.json`
exists, a file in `DETECTOR_CONFIG_DIR` is ignored. The fallback, and with it
`DETECTOR_CONFIG_DIR`, is removed in the next sprint.

**One store** (FR-093). The synced write of decision 2 is now used for all
four files of a camera: one `ConfigurationStore` saves the statistics file and
the three rule files the same way, and replaces `StatisticsSettingsStore`
(ADR 0016, update of 2026-11-08). The 409 for an outdated `file_version` is
unchanged: `{"error": "version_conflict", "current_file_version": "..."}`.

**Twelve keys.** `learning_settling_minutes` leaves the settings, because
learning no longer has a settling delay (ADR 0015, update of 2026-11-08). A
saved file that still holds the key loads, the key is dropped, and the next
save writes the file without it. Any other unknown key is still rejected.

**The defaults file is renamed** (FR-118). `config/detector_defaults.json`
becomes `config/defaults/statistics.json`, one of the defaults files per type
of ADR 0016 (update of 2026-11-08). Decision 7 holds for the new name, and
the file keeps the statistical Wrong way and Long dwell settings only: a new
event type gets its own file.

**Labels and help texts** (FR-119, FR-120). Decision 7 now covers texts too:
each setting in `config/defaults/statistics.json` has a `label` and a `help`.
The GET returns them with each parameter, read-only ones included, and the
settings screen shows them instead of the key. `learning_enabled`,
`learning_window_days` and `learning_update_minutes` become editable on the
screen, so an admin can switch learning on (data model 02, section 2.9).

CT3 also moves the statistics code into `company1.statistics` and the rule
store to `company1.rules.config`, with no change of behaviour. The module
names in the last paragraph of the decision and in the update of 2026-10-14
are the names before that move.
