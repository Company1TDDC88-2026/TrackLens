# Tracklens Data Model: input and statistics

**Project:** Axis Communications, from metadata to knowledge
**Authors:** Gustav Kolerud, foundation team; Prithvi Raj A, Architect
**Status:** Draft v0.31, revised 6 December 2026: Statistical Tailgating (proximity) is removed (#1292). The run reads no proximity settings or baselines, `GET /baselines` has no proximity entry, the proximity distribution route answers 404, and older proximity ids, `window_from` and files are ignored. Draft v0.30, revised 27 November 2026: Sudden scatter readiness reads only the verified frame baseline copy, filtered by the saved minimum candidate size, and the remaining track-baseline readers are removed (#1222). Draft v0.29, revised 27 November 2026: Sudden scatter's completed-track producer, learning and rebuild are removed (#1221); sections 12.16 to 12.23 are historical, and the API track-baseline reader remains until #1222. Draft v0.28, revised 26 November 2026: section 12.8 holds a missing Human track at its last observed position and box until it ends or the camera resets (FR-377, #1217). Draft v0.27, revised 26 November 2026: Sudden scatter and Gathering move to frames (ADR 0021, updates of 2026-11-25 and 2026-11-26; #1173). Sudden scatter's parts in sections 1, 2.10 and 12.16 onward and Gathering's completed-track parts in sections 12.9, 12.10 and 12.13 are replaced by #1214; the frame baselines will learn every group of two or more (sections 12.11 and 12.12). Draft v0.26, revised 19 November 2026: Gathering builds canonical events on both paths and checkpoints pending track payloads before publication (#881, sections 12.8 to 12.14). Draft v0.25, revised 19 November 2026: the introduction and section 12.6 record what is built on that day. Draft v0.24, revised 19 November 2026: section 12.11 records the frame-based Gathering baseline, its committed state and its copy for readers (#877). Draft v0.23, revised 19 November 2026: section 12.10 uses `input="track"` for Gathering baselines and manifests, preserving `source` provenance (#876, #959). Draft v0.22, revised 18 November 2026: section 12.9 records how the track path of Gathering reconstructs completed tracks and judges their groups 720 s after the moment in record time (#875). Draft v0.21, revised 18 November 2026 to record Gathering live confirmation, its committed state and handoff (#874). Draft v0.20, revised 18 November 2026: section 12.7 records the Gathering group function shared by frames, completed tracks and both Gathering baselines (#873). Draft v0.19, revised 16 November 2026: section 12.6 records the runtime contract of ADR 0021 for restarts, window boundaries and baseline compatibility. Draft v0.18, revised 16 November 2026: section 12.6 records the sprint 4 decision on baselines learned from frames as agreed, not built (ADR 0021), open question 2 records CT1's answer R5 for frames, and the introduction records learning and the settings file's place as built (#723). Draft v0.17, revised 10 November 2026: section 12.2 records the mapping from the camera message to the frame record, with the names its rejections use, and section 12.5 that an empty frame has no `detections` key, that a missing `class` is left out, the shape of `track_events`, and the three copies of camera 1's frames found and deleted on 10 November 2026 (#597). Draft v0.16, revised 10 November 2026: section 12 records ADR 0018 as accepted, after the requirements owners decided R1 and R2 (#463, #465), and the shared reader `read_frames`; section 2.9 no longer says where the settings screen shows a help text, which is CT5's choice (#581). Draft v0.15, revised 9 November 2026: section 12 proposes the frame record for frame-based detectors, with facts about the frame data (ADR 0018). Draft v0.14, revised 8 November 2026: section 2.9 records CT3's sprint 3 decisions: learning from every scored track, the settings file beside the rule files, the defaults file's new name, and labels and help texts for the settings. Draft v0.13, revised 2 November 2026: section 2.9 records the detector switches per camera (#349). Draft v0.12, revised 2 November 2026: section 2.9 records that the run applies saved settings without a restart (#293). Draft v0.11, revised 16 October 2026: section 1 records that #205 is built, and section 2.9 the tests that pin the listed-camera defaults (#369). Draft v0.10 of 14 October 2026 recorded how the statistical run handles several cameras and what #291 built (#330).

This document is for the team that builds the statistics: track features,
baselines and anomaly scores. It covers:

- the records Ingestion hands to Derivation, which are your input
  (sections 3 to 5 and the example in section 7),
- facts about the camera data that your code must handle (section 6),
- what you build, what it must produce and its settings (sections 8 and 9),
- how it is tested (section 10) and what is still open (section 11).

It does not cover the event store, clips or the Query API. Those are in
`docs/design/01-data-model.md` (data model 01).

For the statistics team, this document replaces sections 3 (raw layer), 4.1
(`track_features`), 4.4 (`baseline`) and 4.5 (`anomaly_score`) of data
model 01. It builds on `ingestion-derivation-contract.md` draft 0.1.

What is built today: the record, the normaliser and the records files
(sections 1 and 3 to 5), the grid rule and the statistical wrong-way detector
with its baseline and run commands (section 2), and the statistical Long dwell
detector with its settings (section 2.9). The features, baselines and scores of
section 8 beyond direction and duration are not built. The learning of section
2.9 (#528 to #530) and the settings file's new place (#524) are built, and so
are the camera baseline status (section 2.10, #527) and the baseline
distribution (section 2.11, #675). Of section 12, the frame record, its
normaliser and reader (sections 12.1 to 12.5, #595 to #599) and Gathering's
groups and both its baselines (sections 12.7 to 12.11, #873 to #877) are
built; the baselines Overcrowding and Camera obstruction learn from frames
(section 12.6) are not.
High speed's baseline from completed tracks is built (#928) but has no
section here yet.

---

## 1. Scope

```mermaid
flowchart LR
    CAM["Axis camera"] --> CAP["Capture"]
    CAP --> RAW[("Raw store<br/>messages as received")]
    RAW -- "follows and replays" --> NORM["Normaliser"]
    NORM --> REC[("track_completed records<br/>sections 3 to 7")]
    NORM --> REJ[("Rejections")]
    REC --> RULES["Rule detectors<br/>wrong_direction today"]
    subgraph STATS["Statistics team, sections 8 and 9"]
        FEAT["Track features"]
        BB["Baseline builder"]
        BASE[("Baselines")]
        SCORE["Anomaly scorer"]
    end
    REC --> FEAT
    FEAT --> BB
    BB --> BASE
    BASE --> SCORE
    FEAT --> SCORE
    RULES --> STORE[("Event store<br/>and Query API")]
    SCORE -- "flagged tracks" --> STORE
```

- Input is the camera topic `com.axis.scene.object_track.v1`, one message per
  completed track.
- Output is one `track_completed` record per message, or one rejection.
- Derivation, including the statistics, reads only these records, never the
  raw store.
- Frame-based detectors, such as Man down, read the frame record of
  section 12 instead, from frames that never enter the raw store (ADR 0018).
- The raw store stays as the archive, so the normaliser can be re-run over old
  captures when this document changes.
- `frame.v1` and the static attribute topic are not covered. The next stories
  (`entered_zone`, `long_dwell`) do not need them, and capture no longer
  stores them (#318; SC-011; Architecture Notebook, AD-02).
- The normaliser is `company1.ingestion.normaliser`. It reads the raw store,
  not the connection, so it takes the camera's host from the raw-store path
  `<raw>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl`. The records follower
  `python -m company1.ingestion.records` runs it over the raw store and keeps
  following it (#125, see `docs/deployment/README.md`).
- The default completed-track input folder is
  `data/real/raw/<host>/com.axis.scene.object_track.v1/`. Capture selects file
  hours from the computer's UTC arrival time (#154); the normaliser applies
  the mapping in section 4 to the unchanged camera messages.

Records are moved from Ingestion to Derivation as append-only JSON Lines
files, which each consumer follows with its own cursor (ADR 0009, #125):

```
<RECORDS_DIR>/<camera_id>/track_completed/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
<RECORDS_DIR>/<camera_id>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
<RECORDS_DIR>/unknown/<host>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
```

CT1 keeps each camera's `track_completed` records indefinitely and does not
delete records files, satisfying FR-081's minimum of the configured learning
window plus one day.

Sudden scatter no longer reads or rebuilds from completed-track records
(#1221). FR-315 is withdrawn; FR-298 now describes frame input. Existing
records are kept under the unchanged FR-081 retention policy. Its frame
baseline and events are described in sections 12.25 to 12.27.

To connect, read through `company1.ingestion.records`, not the files directly:

```python
from company1.ingestion.records import is_sealed, read_records

for record, cursor in read_records(records_dir, camera_id=1, schema_version=1,
                                   cursor=saved_cursor):
    ...  # process, drop a record_id already seen, then save cursor
```

- A cursor is `(file name, records read from it)`. Keep your own, save it
  after processing, and pass it back to resume; `None` starts from the
  beginning. Resuming from an older cursor only gives repeats.
- `read_records` yields complete records only and raises `ValueError` if a
  file is shorter than its cursor.
- Built (#205, ADR 0009): a complete line that is not a valid record is
  logged with its file and line number and skipped, and it still counts in
  the cursor. A half-written last line still
  waits. A writer that finds its file's last line unfinished ends it with a
  newline before it appends, so such a fragment becomes one invalid line.
- Read exactly one schema version (section 5.3).
- Batch jobs, such as the baseline builder, read only hours for which
  `is_sealed(records_dir, camera_id, schema_version, "YYYY-MM-DDTHH", now)`
  is true. Because of the writer's clock rules, a track's records can sit in
  the next hour's file (ADR 0009, Consequences).

---

## 2. Conventions

- JSON, UTF-8, `snake_case` field names.
- Coordinates are normalised image space, 0 to 1, origin top-left.
  A box is `{left, top, right, bottom}`.
  Position means box centre; a shared helper computes it.
- CT2 grid mapping (`company1.derivation.grid.map_track_positions`) takes a
  completed record and the saved camera grid resolution (`rows`, `columns`).
  It returns `{row, column, t}` for each `payload.path` entry, preserving path
  order and timestamps. Cells use zero-based indices. Internal borders belong
  to the cell to the right or below; the outer coordinate 1 belongs to the
  last column or row. Mapping uses box centres and does not detect events.
- Headings are in degrees: 0 = right, 90 = up the image, 180 = left,
  270 = down. Image y grows downwards, so it is flipped when computing them.
- Timestamps are ISO 8601 UTC with microseconds, for example
  `2026-09-24T17:32:26.234426Z`.
- Scene times (`start_time`, `end_time`, `path[].t`) and `published_at` come
  from the camera's clock. The camera's own NTP is off, so capture sets the
  camera's clock from the capture computer at every start.
- Durations are in seconds and end in `_s`.
- Camera ids (`track_id`, `frame_track_ids`) are passed through unchanged.
- Ids we create are deterministic: the first 16 hex characters of a sha256.
  `schema_version` is part of every id, so ids never collide across versions.
- Any change to what the normaliser writes bumps `schema_version`: a new,
  removed or renamed field, a changed type, or a fix to how a field is
  derived. Within a version, the output for a given input and camera config
  never changes. A consumer reads exactly one version (ADR 0009).
- Consumers ignore fields they do not know, so adding a field never breaks them.

### CT2 configured wrong-way passages (#101)

`company1.derivation.configured_wrong_way.detect_configured_wrong_way`
consumes a valid completed record and a saved camera rule with
`grid_resolution`, `source_cells`, `destination_cells` and `version`.
Only `class_type: Human` is evaluated. Mapping reuses #100.

A source-cell visit arms detection. The first destination-cell entry at a
strictly later camera time emits one `wrong_direction` event and disarms it.
Another source visit is required before another destination entry can emit.
Thus A -> B -> X -> B emits once, while A -> B -> A -> B emits twice.
Staying in, or moving between, selected destination cells adds no event.
Track start/end positions do not affect matching (GitLab FR-003 #15 and
FR-032 #80).

Each event carries destination-entry `event_time` in six-decimal UTC Z format,
`bounding_box`, camera, track, class, `config_version`, input `schema_version`,
`detector: rule` and `anomaly: null`. Producer events contain no clip fields.
The saved grid rule has no area identifier; `zone_id` is null.

`attributes.heading_degrees` describes the whole track using the existing
`track_heading` helper, rounded to one decimal then modulo 360. If the
endpoint heading is undefined, the key is omitted, as permitted by Draft 6
section 8. Heading never affects passage detection. `deviation_degrees` is
not defined for the grid rule and is omitted.

Event ids come from the shared helper `company1.store.event_id.event_id`
(data model 01, section 9.3), with `detector` `rule`, the rule's `version` as
`config_version` and no `zone_id` or `baseline_id` (#158). The function
returns events without I/O. The watcher calls it for every record and publishes
the events in its snapshot file (#278; data model 01, section 9.4).

`evaluate_track(record, store)` selects the rule with
`store.get(record["camera_id"])` when called for a received track. No saved
rule gives no configured events. Neither input nor configuration is changed.

### 2.1 CT3 track heading (#94)

`company1.statistics.direction.track_heading(record)` takes a valid `track_completed`
record and returns the heading in degrees using the conventions above.
Only the box centres of the first and last path points determine the result.
The record is left unchanged; person selection belongs to the caller.

The agreed edge-case behaviour for #94 is to return `None` for a single-point
track or when the first and last box centres are identical, even if the track
moved between them. This represents an undefined endpoint direction.
Minimum-displacement filtering with `d_min` belongs to #95 (FR-015).

### 2.2 CT3 minimum displacement (#95)

`company1.statistics.direction.is_scored(record, config)` takes a valid `track_completed`
record and the camera's statistics settings (section 2.9).
It returns whether the straight-line distance between the first and last box
centres is at least `config.d_min`, in normalised image units. Intermediate
path points do not contribute to this distance. Exactly `d_min` is accepted;
a single-point track returns `False`.

The record is left unchanged; person selection belongs to the caller, as in
#94. Baseline building and statistical detection must both use this check
before counting or scoring a track. Those callers belong to their respective
issues and are not implemented by #95. The threshold is read from the detector
config, with no default value in source. Skipped-track logging is out of scope.

### 2.3 CT3 direction baseline (#96)

`company1.statistics.direction.build_baseline(records, camera_id, dataset_id, config)`
takes a dataset of valid `track_completed` records and the detector config.
It counts a record only when its `camera_id` is the given camera, its
`payload.class_type` is `Human` and `is_scored` (#95) accepts it. A repeated
`record_id` is counted once. Each counted track's heading (#94) goes to
direction bin `floor(heading / (360 / K)) mod K`, so bin i covers headings from
i · 360 / K up to, not including, (i + 1) · 360 / K. Whether bins should
instead be centred on i · 360 / K is not decided; this is the convention used
until the team decides.

The result is a `Baseline` with `camera_id`, `dataset_id`, `k`, `n` (the number
of counted tracks), `counts` (one per bin) and `built_at` (UTC). `save_baseline`
writes it as a JSON file, with `built_at` in ISO 8601, and `load_baseline`
reads it back unchanged. These are the fields FR-016 requires. #99 adds `id`
and the source record's `schema_version` (section 2.5). The per-class and
per-hour keys planned in section 8.3 and where real baseline files are kept
are not part of #96. The minimum size check (FR-017) is described below.

### 2.4 CT3 statistical wrong-way detection (#97, #98)

`company1.statistics.direction.detect_wrong_way(record, baseline, config)` takes one valid
`track_completed` record, the camera's baseline (#96) and the detector config,
and returns a list with one event or an empty list.

If the baseline holds fewer than `config.n_min` tracks, or none, it logs a
warning that the baseline for the camera is insufficient and returns no event
(FR-017). A baseline with exactly `n_min` tracks is enough. The warning is
logged on every call, so once per track while the baseline is too small.

Otherwise the record is selected exactly as `build_baseline` selects tracks:
the baseline's camera, `class_type` `Human` and `is_scored` (#95). A track that
is not selected gives no event. For a selected track, the bin probability is
`p_k = n_k / N`, with `n_k` the baseline count in the track's direction bin and
`N` the baseline's `n`, without smoothing. The track is an event when
`p_k < config.alpha`, strictly, as FR-004 states (#98).

The event is a `StatisticalWrongWayEvent` with `camera_id` and the explanation
fields described in section 2.5. `detect_wrong_way` itself writes nothing.
Section 2.7 maps its result to an event for the event store, and the run
command of section 2.8 publishes those events for the loader.

### 2.5 CT3 explanation data and baseline identity (#99)

Every statistical event carries the values used in its decision (FR-018):

| Field | Meaning |
|---|---|
| `camera_id` | The baseline's camera |
| `track_id` | The unchanged camera track id from `payload.track_id` |
| `heading` | Endpoint heading in degrees, in [0, 360) (#94) |
| `direction_bin` | Zero-based bin used to look up the baseline count |
| `bin_probability` | The exact `n_k / N` compared with alpha |
| `alpha` | The threshold from the detector config used for this decision |
| `baseline_id` | The `id` of the baseline used for this decision |

The detector returns these fields together in a frozen dataclass, without
rounding the heading or probability. The detector output uses `track_id`;
section 2.7 maps it to the store's `object_track_id`.

`Baseline.id` follows the deterministic-id convention in section 2: the first
16 hex characters of SHA-256 over UTF-8
`direction_baseline|<canonical JSON>`. The JSON contains `camera_id`,
`dataset_id`, `schema_version`, `k`, `n` and `counts`, with sorted keys, no
whitespace and unescaped Unicode (`json.dumps` with `sort_keys=True`,
`separators=(",", ":")`, `ensure_ascii=False`). `schema_version` is the source
record version supported by this consumer, currently 1 (section 3).

`built_at` is excluded: rebuilding the same dataset and histogram preserves
the id, while a different dataset id produces a different baseline id even
when its counts match. `save_baseline` persists `id` and `schema_version` along
with the existing baseline fields; `load_baseline` preserves them unchanged.
Baseline files created before these two fields were added must be rebuilt.

### 2.6 CT3 baseline from records files (#177)

`python -m company1.derivation.statistical baseline` builds a baseline from the
records files of ADR 0009, with `--records`, `--camera`, `--from`, `--to`,
`--dataset` and `--out`, all required. It reads the camera's saved statistics
settings (section 2.9), or the defaults for a camera without a saved file,
with `company1.statistics.baseline.saved_settings`, as the run does; the
`--config` option was removed in #525. `--from` and `--to` are
storage hours `YYYY-MM-DDTHH`, selected half-open as `[from, to)`. A storage
hour is the hour a record's file belongs to, not the track's time: a track that
ran at 07:59 and arrived at 08:00 is in hour 08.

The command reads schema version 1 with `read_records` and passes the selected
hours' records unchanged to `build_baseline` and `save_baseline` (sections 2.3
and 2.5), so selection, deduplication and binning are those of #96. It stops
with an error and writes nothing when the camera's `track_completed/v1` folder
is missing, when any selected hour is not sealed (`is_sealed`; every such hour
is named), or when no selected hour has a file. A sealed hour without a file is
a quiet hour with no records.

Next to the baseline it writes `<out stem>.manifest.json`:

| Field | Meaning |
|---|---|
| `camera_id`, `schema_version`, `dataset_id` | As in the baseline |
| `hours` | Every selected hour, quiet ones included |
| `record_ids` | Every training `record_id` once, in arrival order, including records the baseline did not count |
| `config_version` | First 16 hex characters of SHA-256 over the settings' `k`, `alpha`, `d_min` and `n_min` as canonical JSON (sorted keys, no whitespace, unescaped Unicode) |
| `baseline_sha256` | SHA-256 of the saved baseline file |

The manifest lets detection (#178) leave the training records out and check
that a baseline and its config belong together, without changing `Baseline`.
The command uses `company1.statistics.settings.config_version(config)`, shared under #176.
Before hashing, it normalizes `k` and `n_min` to integers and `alpha` and
`d_min` to finite floats, with either signed zero represented as `0.0`.
Reading the settings (`company1.statistics.settings.statistics_settings`, used
by the baseline command, the run and learning) and saving them
(`checked_settings`, section 2.9) use the same normalization helpers (#198,
#525), so the detector receives the values used for hashing. Fractional
counts, booleans, non-numeric values and non-finite values are rejected when
reading or saving, with an error naming the parameter.
Equivalent settings such as `d_min: 0` and `d_min: 0.0` therefore
produce the same fingerprint. ADR 0013 records the recipe, which CT1 and the
architect have agreed. All eight existing CT3 config fixtures retain
their fingerprints; manifests built with other numeric representations need
to be rebuilt. This does not change the baseline id in section 2.5.

### 2.7 CT3 producer contract (#176)

`company1.statistics.direction.statistical_events(records, baseline, config)` implements
the following mapping with CT1's shared helper
([!137](https://gitlab.liu.se/tddc88-2026/company1/-/merge_requests/137)).
CT1 has no objections to the CT3 contract and preserves `anomaly` unchanged
([CT1's #158 contract reply](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/158#note_660133)).
The loader and the API pass the event through (#158), and the run command of
section 2.8 publishes it (#178). CT4's display and label decisions remain open.

The function returns one event for each result of the existing
`detect_wrong_way`, preserving input order without changing records, baseline
or config. It performs no file or database I/O and does not change selection,
minimum sample size, edge-started bins or the strict `n_k / N < alpha` decision
in sections 2.3–2.5.

| Producer field | Mapping |
|---|---|
| `event_id` | CT1's shared helper from data model 01, section 9.3; no local replacement or fallback |
| `camera_id` | Input `camera_id` |
| `object_track_id` | Unchanged `payload.track_id` |
| `event_type`, `detector` | `wrong_direction`, `statistical` |
| `class_type` | `payload.class_type`, which detection selects as `Human` |
| `event_time` | `payload.end_time`, normalised to UTC with exactly six fractional digits and `Z` |
| `bounding_box` | A copy of the final `payload.path` entry's `box` |
| `zone_id` | null |
| `attributes.heading_degrees` | `round(heading, 1) % 360`; 359.96 becomes 0.0 |
| `schema_version` | Input record's `schema_version` |
| `config_version` | Shared `company1.statistics.settings.config_version(config)` from section 2.6 and ADR 0013 |
| `anomaly` | The exact decision values and explanation below |

The producer omits `clip`, `clip_status`, `clip_path` and `clip_start_time`.
CT1 owns clip state. The canonical id uses the exact formatted `event_time`,
this config fingerprint and the existing `Baseline.id` (section 2.5).
The producer calls `company1.store.event_id.event_id` with keyword arguments,
omits `zone_id` and supplies `baseline_id`. `event_time` is the formatted string,
never a `datetime`. The helper is imported when the producer is called;
there is no fallback.
Only `zone_id` and `baseline_id` may be omitted, null or empty; every other
argument is required. Data model 01, section 9.3, records this validation,
as specified in the
[architect's #158 decision](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/158#note_660175).

| `anomaly` field | Meaning |
|---|---|
| `feature_name` | `travel_direction_deg` |
| `value` | Unrounded endpoint heading used by the detector |
| `score_type` | `bin_probability` |
| `score` | Exact unsmoothed `n_k / N`, without display rounding |
| `threshold` | The config's `alpha`, without rounding |
| `percentile_rank` | null; direction wraps around |
| `baseline_id` | The scored baseline's existing `id` |
| `baseline_sample_count` | `N`, the baseline's `n` |
| `direction_bin` | The zero-based bin used in the decision |
| `bin_center_deg` | `(direction_bin + 0.5) * 360 / K` |
| `bin_count_in_baseline` | `n_k`, the raw count of that bin |
| `dominant_bin_center_deg` | `(dominant_bin + 0.5) * 360 / K` |
| `dominant_bin_share` | The dominant bin's raw count divided by `N` |
| `reason` | Nonempty neutral explanation quoting `n_k`, `N`, the same `p` and `alpha` |

The dominant bin has the largest raw count; ties select the lowest bin index.
For `K = 8`, bin centres are 22.5, 67.5, …, 337.5 degrees. No smoothing,
percentile, camera-relative interpretation or claim about suspicious behaviour
is added. The rounded attribute is for display; anomaly values retain the
precision used in the decision.

The agreed output (#192) is
`<derived>/micro_event/wrong_direction.statistical.jsonl`, with temporary file
`wrong_direction.statistical.jsonl.tmp` in the same folder, ignored by the loader.
Section 2.8 describes how it is published. No test yet takes the run's own
output through the loader and the API (data model 01, section 9.10), and
`docs/deployment/README.md` asks for a separate output folder until that is
checked.

### 2.8 CT3 statistical run (#178, #322)

`python -m company1.derivation.statistical run --records <records> --out <out>`
follows every camera listed in `CAMERA_CONFIG`, parsed by
`company1.config.load_cameras` (AD-19). `--once` catches up and exits. The run
has no `--camera` or `--baseline` option; the baseline command stays per camera.

Each camera reads its statistics settings file (section 2.9) on each poll
(#293). A listed camera without that file uses the defaults from
`config/defaults/statistics.json`, archived as its first settings version without
creating a settings file. A saved but incomplete settings file stops startup.

The current hand-built direction baseline is
`<BASELINE_DIR>/<camera_id>/direction.json`, with `direction.manifest.json`
beside it. Before each new record the run checks its manifest and SHA-256,
build parameters `k` and `d_min`, camera id, record schema version and bin
count. The bin count must be an integer, the counts array must contain exactly
that many nonnegative integer entries, and the nonnegative integer sample
count must equal their sum. The manifest's `config_version` identifies the build
settings. Older manifests without `parameters` resolve them from current or
archived settings whose direction version matches that fingerprint (ADR 0014).
Run such a
baseline once with its original settings before changing `alpha` or `n_min`.

A missing or insufficient baseline logs a warning with `camera_id`; a failed
manifest, checksum or compatibility check logs an error. That camera's records
are still consumed and its cursor advances, producing no new statistical
events. Other cameras keep scoring. A hand-built baseline becomes current at
the first new record read after it appears, and that position is stored.

Each camera follows its own records in arrival order through `read_records`,
sealed or not, skipping the active manifest's training ids and duplicate
record ids. An incomplete last line waits. The unchanged records go to
`statistical_events` (section 2.7).

Every camera's events share
`<out>/micro_event/wrong_direction.statistical.jsonl`. Each publish preserves
every earlier line's bytes and order, including events of cameras no longer
listed, and adds only new event ids. It writes a temporary file, syncs it,
replaces the snapshot and syncs the folder (data model 01, section 9.4).
A failure before replacement keeps the old snapshot; a failed folder sync
stops the run and reports uncertain durability.

`wrong_direction.statistical.state.json` stores a `cameras` object keyed by
camera id, with each camera's `(file name, complete lines read)` cursor,
and seen record ids. An older state's `window_from`, from the pairing window of
the removed Statistical Tailgating (#592, #1292), is ignored and left out when
the state is saved again. A newly listed camera starts at its first record. An old
single-camera state is migrated using `wrong_direction.statistical.camera.json`
(or the sole listed camera if the binding is absent). Ambiguous old state is
refused. The old binding is removed after the new state is saved.

Settings versions stay in
`<BASELINE_DIR>/<camera_id>/settings/<id>.json`; direction baselines and their
manifests stay in `direction/<baseline_id>.json`. `BASELINE_DIR` defaults to
`data/real/baselines`. Settings ids hash all saved settings; event
`config_version` hashes only the detector's parameters. Archived inputs record
their first record position and are never replaced.

Per-camera `history.json` stores settings/baseline transitions and its applied
cursor. The `proximity_id`, `proximity_baseline_id` and `proximity_event_order`
of an older history (#592) are ignored since #1292: they cause no new
transition, and `proximity_settings/` is left on disk unread. A null `baseline_id` records a period without a usable baseline, so
replay never scores those tracks later. Its `event_order` maps event ids to
their publication order across cameras, preserving interleaved arrivals during
replay. Order is assigned from actual snapshot append positions before history
is synced. A failed publish can leave provisional positions in history; a
retry reconciles the published prefix and reassigns new lines to their actual
append positions, including when a camera is temporarily removed and restored.
The run syncs history before publishing and the output state afterwards,
even when no event is produced. An older cursor uses original inputs and
cannot duplicate an event. An empty output folder with the same records and
`BASELINE_DIR` reproduces the same event bytes. Keep history when clearing
output for replay.

One `flock` on `wrong_direction.statistical.jsonl.lock` allows one run per
output folder; the folder is no longer bound to a camera. Neither the state
nor the lock ends in `.jsonl`, so the loader ignores them. With one listed
camera the event fields, ids and snapshot bytes stay the same.

Long dwell uses the same per-camera cursor/history and combined snapshot rules
(#297). Learning (section 2.9) reads no event files (ADR 0015, update of
2026-11-08).

### 2.9 CT3 statistical Long dwell, settings and learning (sprint 2)

Agreed on 12 October 2026. Long dwell (#297), applying a save without a
restart (#293) and the detector switches (#349) are built. The decisions are
ADR 0014 and ADR 0015, taken on the proposals in CT3's sprint 2 notes of that date. CT3's
requirements for this are on GitLab: FR-053 to FR-063 for Long dwell,
FR-086 to FR-096 and FR-102 for the settings, and FR-076 for keeping
published events. Their wording wins over this summary. CT3 deferred
learning to sprint 3 (CT3's interface notes of 12 October 2026). Its
requirements are FR-069, FR-070, FR-072 to FR-075, FR-077 to FR-079, FR-081
and FR-083 (US-014). The sprint 3 changes to the settings are FR-093, FR-096,
FR-116, FR-119 and FR-120.

**Feature.** `duration_s` is the track's `end_time` minus its `start_time`,
the time the object was in view. It is not `total_dwell_s`, the time standing
still (section 8.5). Only `Human` tracks with at least two path positions are
scored. A duration of 600 s or more is marked `truncated`, because the camera
ends a track after ten minutes and starts a new one with a new id (open
question 1). A stay longer than that reaches the detector as several tracks,
and each is scored on its own.

**Hour of day.** The camera's local hour of the track's `start_time`, in the
time zone of the camera's statistics settings (open question 8).

**Baseline.** For one camera: the durations of the scored tracks per hour of
day, with the camera id, the sample count per hour, the data period, the build
time and the baseline id. It is built with `statistical baseline --event-type
long_dwell` into `<BASELINE_DIR>/<camera_id>/track_duration_s.hourly.json`, with
a manifest beside it. The build time is the `end_time` of the latest track
used, so the same records and settings give the same bytes. It depends on the
camera's time zone, so after a change of `timezone` the run reports an error and
raises no Long dwell event for the camera until the baseline is rebuilt
(ADR 0014, decision 5).

**Score.** The percentile rank of the track's duration among the baseline
durations of its own hour and of `dwell_neighbour_hours` hours on each side,
with ties counted as half (open question 12). When those hours hold fewer than
`n_min` tracks, the camera's whole day is used instead and the event says so:
`fallback_applied` is true and `hours_pooled` lists all 24 hours.
When the whole day holds fewer than `n_min` tracks, no Long dwell event is
raised for the camera.

**Event.** A track whose rank is above `dwell_percentile` gives one event in
`long_dwell.statistical.jsonl` (data model 01, section 9.4). It has the shape
of the direction event of section 2.7. Its `score_type` is `percentile_rank`,
and it is raised when the score is above the threshold, where the direction
event is raised below it. The keys after `baseline_sample_count` are CT3's
additions.

`attributes.frame_track_ids` copies the completed track's frame-track IDs in
their original order so the store can link detections under FR-348. A missing
source field gives an empty list. The event ID stays the same when these IDs
are added.

The values are illustrative:

```json
{
  "event_id": "<from company1.store.event_id>",
  "camera_id": 1,
  "object_track_id": "7c2e9d44-1b6f-4a0e-9d3c-5e8f2a1b0c47",
  "event_type": "long_dwell",
  "detector": "statistical",
  "event_time": "2026-09-24T17:32:26.234426Z",
  "class_type": "Human",
  "bounding_box": {"left": 0.7644, "top": 0.7916, "right": 0.999, "bottom": 0.9983},
  "zone_id": null,
  "attributes": {
    "duration_s": 412.6,
    "frame_track_ids": ["a91d3e5f-6c2b-4d8e-b7a0-1f4c9e2d8b36"]
  },
  "anomaly": {
    "feature_name": "duration_s", "value": 412.6,
    "score_type": "percentile_rank", "score": 0.993, "threshold": 0.99, "percentile_rank": 0.993,
    "baseline_id": "<16 hex>", "baseline_sample_count": 640,
    "hours_pooled": [18, 19, 20], "fallback_applied": false,
    "typical_duration_s": 38.0, "truncated": false,
    "reason": "Stayed 412.6 s from 19:32. 99.3% of the 640 stays between 18:00 and 21:00 were shorter; a typical stay is 38 s."
  },
  "config_version": "<dwell version, 16 hex>",
  "schema_version": 1
}
```

**Settings.** One file per camera, saved through
`PUT /cameras/{camera_id}/statistics` (ADR 0014). The shared `ConfigurationStore` saves it at
`<RULES_DIR>/<namespace>/<camera_id>/statistics.json`, beside the camera's rule
files (FR-096, ADR 0014, update of 2026-11-08). Until the next sprint the
store still reads `<DETECTOR_CONFIG_DIR>/<camera_id>.json` when
`statistics.json` is missing, and the next
save writes only the new place, without rewriting the legacy file or running
a migration script. A legacy file counts as saved and its original bytes
supply `file_version`. `DETECTOR_CONFIG_DIR` remains set in deployment for
this fallback. The statistics routes, the baselines route and the statistical
run read through the shared store. The watcher already uses that store for
its rule types and never evaluates statistics as a rule.

Saving retains the existing `checked_settings` validation and serialization:
fields in `STATISTICS_FIELDS` order, `json.dumps(values, indent=2)` plus one
newline, encoded as UTF-8. No `camera_id` or `version` key is added.
`file_version` remains the first 16 hex characters of SHA-256 over the saved
bytes. Direction and dwell versions keep their existing normalized canonical
JSON fingerprints; moving the file changes neither algorithm. The store's
shared lock covers checking the expected file version and the synced replace.
A conflict keeps the file unchanged and returns the existing statistics API
409 with `current_file_version`.

The current file holds twelve keys:

```json
{
  "timezone": "Europe/Stockholm",
  "k": 8, "alpha": 0.05, "d_min": 0.10, "n_min": 50,
  "direction_enabled": true,
  "dwell_enabled": true, "dwell_percentile": 0.95, "dwell_neighbour_hours": 1,
  "learning_enabled": false, "learning_window_days": 7,
  "learning_update_minutes": 60
}
```

`learning_settling_minutes` was removed in #525 (ADR 0014, update of
2026-11-08). A saved file, a save or the run's settings history that still
holds it is read without it, and the next save writes the file without it.
Any other unknown key is still rejected.

`alpha` may be from 0.001 up to but not including 1, and `dwell_percentile`
above 0 up to 0.999. Outside the recommended range, `alpha` above 0.20 or
`dwell_percentile` below 0.80, a save succeeds with a warning. Each detector
has its own `config_version`: direction over `k`, `alpha`, `d_min` and
`n_min`, as in section 2.6, and Long dwell over `dwell_percentile`,
`dwell_neighbour_hours`, `n_min` and `timezone`. Defaults, ranges and the
sensitivity levels are in `config/defaults/statistics.json`. The file, its
store, the checks and the versions are built (#291), and so are the routes
(#292). From sprint 3 the defaults file is `config/defaults/statistics.json`,
one defaults file per type (ADR 0016, update of 2026-11-08).

An unknown camera is one that is not in `CAMERA_CONFIG`. For a listed camera
without a settings file, `GET` returns the defaults with `"saved": false` and
`"file_version": null`, and the first `PUT` sends `"file_version": null` and
creates the file (ADR 0014, #322). The routes follow CT3's interface to CT4
for sprint 2, in the shape agreed with CT4 on 15 October 2026: the settings
travel inside `statistics` both ways, `levels` is a list with each level's
label and rate, and `parameters` holds each shown parameter's default and
ranges. Errors follow CT1's decision of 16 October 2026 (data model 01,
section 8): a 422 is `{"errors": [...]}` with the `field`, the `value` sent, a
`message` and the field's allowed bounds for each invalid field, and a 404 or
409 is `{"error": "<code>", ...}`. The labels and rates are worked out from
`config/defaults/statistics.json`. The architect puts the agreed JSON into this
section in the merge request that freezes the interface. Of the warnings,
only those for a threshold outside its recommended range are built; the
warning that a threshold needs more baseline tracks than the camera's
baseline holds is not built, though #297 has fixed where the baselines are kept.
The tests of #292 (W-T 42-24 to 42-35 and 42-225) and their examples in
`tests/data/expected_results/ct3/statistics-api.json` pin these shapes (#374).

**Labels and help texts** (sprint 3, FR-119, FR-120). Each setting in
`config/defaults/statistics.json` gets a `label` and a `help`, and `parameters`
in the GET returns them for every parameter, the read-only `k` and `timezone`
included. The settings screen shows the label and the help instead of the
key; where it shows the help is CT5's choice (#510). `learning_enabled`,
`learning_window_days` and `learning_update_minutes` become editable
parameters, so learning can be switched on from the screen. The shown
detector's switch (`direction_enabled` or `dwell_enabled`, labelled Enable)
and `learning_enabled` (Enable learning, shared by both detectors) stand above
the sensitivity levels, not under Advanced settings (#1111). An entry of
`parameters` then reads:

```json
"learning_window_days": {"default": 7, "min": 1, "max": 7, "integer": true,
  "editable": true, "label": "Learning window (days)",
  "help": "How many days of tracks the baselines are built from"}
```

The help of `learning_enabled` names the trade-off of learning (below).
The learning window allows 1–7 days (#532), within the 8 days of retained
records (FR-081). Saving 8 days returns 422 for `learning_window_days`
and leaves the saved settings unchanged; saving 7 is accepted.

**Run.** The run checks the camera's settings on each poll, so a save applies
to the tracks received after it, without a restart. After a change of `k` or
`d_min` the direction baseline is rebuilt first, and records are scored with
the previous settings and baseline until it is ready (ADR 0014). The run
never changes or removes a line it has published, and continues from a saved
cursor after a restart (ADR 0015). A change of settings or baseline happens
at a record, not at a clock time: with each settings version and each
baseline the run stores
the position of the first record it applied it to, so a later run over the
same records makes each change at the same place. The run polls every 0.1 s
like the other processes, so a statistical event has the same latency budget
as a rule event (Architecture Notebook, AD-13). #293 built this. The rebuild
after a change of `k` or `d_min` uses the training records of the direction
baseline in use. Its result is stored by id under
`<BASELINE_DIR>/<camera_id>/direction/`, and the hand-built `direction.json`
is kept.

**Switches.** `direction_enabled` and `dwell_enabled` switch a detector off
and on for one camera, like any other setting: from the first record read
after the run has seen the saved file (FR-102). A detector that is off adds no
events for the camera and loads and checks no baseline, so a missing,
insufficient or broken baseline logs nothing for it. The run keeps reading the
camera's records and moves its cursor on, and a track read while the detector
was off never gets an event from it, also after it is switched on again.
Published lines stay unchanged. The switches are in neither `config_version`,
so switching off and on again keeps the version of later events. A change of
`k` or `d_min` saved while direction is off applies at once, without a
rebuild. If direction is then switched on and neither the hand-built nor a
rebuilt baseline fits the new values, the run logs that the baseline does not
fit and adds no direction events until a fitting baseline is in place or `k`
and `d_min` are saved back. #349 built this.

**Learning.** Agreed for sprint 3 (US-014). While `learning_enabled` is true,
the run rebuilds the camera's direction and dwell baselines every
`learning_update_minutes` of record time, the `end_time` of the tracks
received. The record that brings the record time to the next full interval
starts a rebuild. The rebuild does not hold up scoring: records received while
it runs are scored with the baselines in use, and the rebuilt baselines apply
from the first record read after the rebuild has finished. The run stores that
record's position with each baseline, so a run with the stored history changes
over at the same record. The notification budget of one second therefore also
holds during a rebuild (Architecture Notebook, AD-13). A rebuild uses every
scored track whose `end_time` lies in the last `learning_window_days`, whether
or not it produced an event (FR-070, ADR 0015, update of 2026-11-08). A scored
track is a completed `Human` track with at least two path positions. For the
direction baseline its first and last positions must also lie at least
`d_min` apart (section 2.2). The run reads no event files for learning and
waits for no settling delay. Each rebuild gets a new baseline id and a
manifest under `<BASELINE_DIR>/<camera_id>/`, and the earlier baselines stay.
A rebuild that holds fewer than `n_min` tracks keeps the previous baseline in
use.

Learning makes behaviour that repeats within the window normal, so it is no
longer flagged, a repeated threat included. Learning is therefore off by
default, and while it is off the camera's baselines do not change (FR-075).
An admin leaves it off for a camera whose baseline must stay fixed.

**Frozen snapshot for evaluations** (FR-077, #531). An evaluation scores
against a frozen, labelled snapshot, so a learning rebuild during it does not
change its results. `statistical snapshot --camera <id> --label <label>` keeps
each baseline the camera uses now by id under `<BASELINE_DIR>/<camera_id>/direction/`
or `dwell/`, and saves the snapshot:

```json
// <BASELINE_DIR>/<camera_id>/snapshots/<label>.json
{"label": "eval-2026-11-12", "camera_id": 1, "baseline_ids": ["<direction id>", "<dwell id>"]}
```

A label uses letters, digits, `.`, `_` and `-`, and is never saved twice. A
baseline kept by id is never replaced or deleted, so every baseline a snapshot
names stays available. `statistical run --records … --out <new folder>
--snapshot <label>` is the evaluation. Each camera with that snapshot is scored
only against its baselines, with the settings saved when the run starts. A
camera without the snapshot is skipped. The run is read-only under
`<BASELINE_DIR>`: it keeps no `history.json`, does not learn or rebuild,
so the live run and its learning are not affected. The
output folder records the label and refuses a run with another snapshot or
none. The snapshot freezes baselines, not settings: when `k` or `d_min` change
after the snapshot, its direction baseline no longer fits and is reported as
invalid.

### 2.10 Camera baseline status (#527, FR-083)

`GET /cameras/{camera_id}/baselines` only reads files on the data volume shared
with the statistical run. A camera not listed in `CAMERA_CONFIG` gets 404
`{"error": "unknown_camera", "camera_id": <id>}`. A listed camera without
baselines gets 200 with an empty `baselines` list.

The response contains `camera_id`, `learning_enabled`, `n_min` and `baselines`.
The settings come from the camera's saved statistics settings, or the defaults.
Baseline entries are ordered `direction`, then `dwell`; a disabled detector's
baseline can still be listed with `detector_enabled: false`.

| Entry field | Source |
|---|---|
| `feature` | `direction` or `dwell` |
| `detector_enabled` | Saved `direction_enabled` or `dwell_enabled`, or defaults |
| `baseline_id`, `n`, `built_at` | Baseline `id`, track count and build time; learned build time is record time |
| `source` | Manifest `source`, or `built` when absent |
| `active` | `n >= n_min` |
| `data_from`, `data_to` | UTC data period as described below; `null` when unknown |
| `counts_by_hour` | Dwell only: baseline `counts`, 24 counts by local start hour |

Under `<BASELINE_DIR>/<camera_id>/`, the route searches `history.json`'s
`changes` backwards independently for the latest entry containing
`baseline_id` and the latest containing `dwell_baseline_id`. Entries for other
versions, such as an older history's proximity ids (#592, ignored since #1292), do not replace those
baseline selections. The route reads
`direction/<baseline_id>.json` and `direction/<baseline_id>.manifest.json`,
and `dwell/<dwell_baseline_id>.json` and
`dwell/<dwell_baseline_id>.manifest.json`. A null id omits that feature.
If no entry contains a feature's key, it reads that feature's current files:
`direction.json` and `direction.manifest.json`, or
`track_duration_s.hourly.json` and `track_duration_s.hourly.manifest.json`.
An explicit null in the latest entry containing the key still omits the
feature, without falling back. The default `BASELINE_DIR` is
`data/real/baselines`.

Dwell periods come from baseline `period_start` and `period_end`. Learned
direction periods come from manifest `window_start` and `window_end`. Built
direction uses the manifest's storage `hours` as a half-open interval
`[data_from, data_to)`: the beginning of the first hour through the end of the
last hour. For example, hours `2026-10-01T08` through `2026-10-01T10` give
`08:00:00Z` through `11:00:00Z` on that date. All returned timestamps are UTC.

A missing baseline is omitted. An unreadable or invalid file is logged at
WARNING or higher with its filename, and the affected entry is omitted.
A missing manifest means source `built` and unknown direction period.
An unreadable history is logged and returns no baseline entries, since the
baselines currently in use cannot be determined. No files are created or changed.

**Proximity (#1104, removed in #1292).** The response has no `proximity`
entry. Proximity baselines saved under `<BASELINE_DIR>/<camera_id>/proximity/`
are left on disk and never read.

**Gathering (#887, #1214, #1216, FR-245, FR-287, FR-371).** The response lists at most
one Gathering entry, from the frame runtime's copy (section 12.11). Settings
are the camera's saved Gathering configuration or its defaults;
`statistics.json` is not read. No `gathering_path` or track entry is returned.

| Entry field | Source |
|---|---|
| `feature`, `input` | `gathering`; `frame` |
| `hour` | Current local hour in Gathering's configured `timezone` (0 to 23), also used by the Admin chart |
| `detector_enabled`, `learning_enabled` | Saved Gathering switches or their defaults |
| `baseline_id` | The frame copy's `baseline_id` |
| `n`, `n_min` | Count of groups of at least the saved `n_min_group` for `hour`, the sizes the detector scores with; configured `n_min_baseline` |
| `active` | `n` above 0 and at least `n_min` |
| `source`, `built_at` | `learned`; `null` |
| `data_from`, `data_to` | Start of oldest and end of newest retained local hour; `null` without buckets |
| `counts_by_hour` | 24 counts by local hour of every learned group, including those below `n_min_group` |

The copy is read through `read_frame_baseline_copy`; missing or unreadable
copies are omitted, with unreadable ones logged. GET never writes detector
state or baselines and never reads old track/check artifacts.

**Sudden scatter (#1222, FR-309, FR-326).** After
Gathering, the response lists one
`scatter_size` entry while the camera has a verified Sudden scatter frame
baseline copy and manifest (section 12.26). A
camera without one has no entry. Settings are the camera's saved
`sudden_scatter` configuration, or its defaults. Counts are judged
candidates with at least the saved `n_min_scatter` members, one sample each.
`active` false is the *Insufficient baseline*
of FR-309 for that camera and hour; the Admin Sudden scatter editor shows it
(FR-326).

| Entry field | Source |
|---|---|
| `feature`, `input` | `scatter_size`; `frame` |
| `detector_enabled` | Saved Sudden scatter `enabled`, or the default; it does not make a baseline sufficient |
| `baseline_id`, `source` | The baseline's `baseline_id`; `learned` |
| `timezone` | The baseline's `timezone`, the one its hours are counted in |
| `hour_of_day` | The current local hour in that `timezone` |
| `n` | The baseline's samples in `hour_of_day` |
| `n_min` | Sudden scatter `n_min_baseline` |
| `active` | `n` at least `n_min` |
| `counts_by_hour` | 24 local-hour counts from `value_counts`, filtered by candidate size at least saved `n_min_scatter` |

An unreadable baseline is logged and omitted.

**Dead Zone (#1077, FR-290).** After the other entries, the response lists
one `dead_zone` entry while the frame runtime's copy
`<BASELINE_DIR>/<camera_id>/dead_zone/baseline.json` exists (section 12.6).
A camera without that copy has no entry. Settings come from
`config/defaults/dead_zone.json`.

| Entry field | Source |
|---|---|
| `feature` | `dead_zone` |
| `baseline_id` | The copy's `baseline_id` |
| `source` | `learned` |
| `n` | Observed dates before the current local date for the current local hour, both in the copy's `timezone`; 0 for a new baseline |
| `n_min` | `min_observed_dates` |
| `active` | `n` at least `n_min` |

An unreadable copy is logged and omitted. The route never writes the copy.

**Camera obstruction (#1169, FR-201).** After Dead Zone, the response lists
one `activity_count` entry while the frame runtime's copy
`<BASELINE_DIR>/<camera_id>/camera_obstruction/baseline.json` exists (section
12.24), read on every request. A camera without that copy has no entry.

| Entry field | Source |
|---|---|
| `feature` | `activity_count` |
| `input` | `frame` |
| `baseline_id`, `timezone`, `window_seconds`, `input_readiness` | The copy's fields |
| `source` | `learned` |
| `hour_of_day` | The current local hour in the copy's `timezone` |
| `n`, `expected`, `readiness` | The copy's `sample_counts`, `expected` and `readiness` of that hour |
| `counts_by_hour` | The copy's `sample_counts`, 24 counts by local hour |

An unreadable copy is logged and omitted. The route never writes the copy.

**Overcrowding (#1229, FR-084, FR-256).** After Camera obstruction, the
response lists one `overcrowding` entry while the frame runtime's copy
`<BASELINE_DIR>/<camera_id>/overcrowding/baseline.json` exists (section 12.6,
Overcrowding). A camera without that copy has no entry. Settings come from
`config/defaults/overcrowding.json` (ADR 0016); `statistics.json` is not read.

| Entry field | Source |
|---|---|
| `feature` | `overcrowding` |
| `baseline_id`, `timezone` | The copy's fields |
| `source` | `learned` |
| `hour` | The current local hour in the copy's `timezone`, also the Admin chart's first hour |
| `n` | The copy's samples in `hour` |
| `n_min` | `min_samples` |
| `active` | `n` at least `n_min` |
| `counts_by_hour` | 24 sample counts by local hour |
| `built_at` | The copy's `updated_at`, the `frame_time` of the last sample, in UTC |

An unreadable copy is logged and omitted. The route never writes the copy.

### 2.11 Baseline distribution (#675, FR-097)

`GET /cameras/{camera_id}/baselines/{feature}/distribution` answers the
baseline in use as chart data, with what its detector flags under the saved
setting or a previewed one. `feature` is `dwell` or `direction`. The route
reads the same baseline file as section 2.10 and the camera's saved statistics
settings, or the defaults; it creates or changes no file.

| Parameter | Feature | Meaning |
|---|---|---|
| `hour` | `dwell`, required | Start hour 0–23 in the settings' `timezone` |
| `dwell_percentile` | `dwell`, optional | Preview value instead of the saved one |
| `alpha` | `direction`, optional | Preview value instead of the saved one |

A preview value is checked like `PUT /cameras/{id}/statistics` checks it.

Both answers have `baseline_id`, `n`, `n_min` and `active`, which is true when
`n` is above 0 and at least `n_min`. While `active` is false the detector
flags nothing, so the cut-off and every `flagged` are null; the bins are still
answered.

**`dwell`** also has `hour`, `hours_pooled`, `fallback_applied`,
`sample_count`, `typical_s`, `dwell_percentile`, `cutoff_s`,
`cutoff_inclusive` and `bins`.

- The pool is the one `score_dwell` ranks a stay starting at `hour` against
  (section 2.9): the start hour and its `dwell_neighbour_hours` on each side,
  or the whole day (`fallback_applied: true`) when they hold fewer than
  `n_min` stays. `sample_count` is its size and `typical_s` its median, null
  for an empty pool.
- `cutoff_s` is the smallest pooled stay `v` for which every stay longer than
  `v` is flagged: the share of pooled stays at or below `v` is above
  `dwell_percentile`. `cutoff_inclusive` is true when a stay of exactly `v` is
  flagged too under the half-tie rank. Both come from `dwell_cutoff` in
  `company1.statistics.dwell`, on the rank `score_dwell` uses.
- `bins` is a list of `{from_s, to_s, count}`: 20 bins of equal width from the
  smallest to the largest pooled stay, the largest counted in the last bin;
  one bin with `from_s` equal to `to_s` when every pooled stay is equal; none
  for an empty pool.

**`direction`** also has `k`, `alpha` and `bins`: one
`{index, from_deg, to_deg, count, share, flagged}` per bin of the baseline,
where bin `i` covers headings from `i·360/k` up to, not including,
`(i+1)·360/k`. `share` is `count / n` (0 when `n` is 0). `flagged` is
`flagged_bin` in `company1.statistics.direction`, which `detect_wrong_way`
uses: the share is below `alpha`.

| Status | Body |
|---|---|
| 404 | `{"error": "unknown_camera", "camera_id": <id>}`: not in `CAMERA_CONFIG` |
| 404 | `{"error": "unknown_feature", "feature": "<feature>"}` |
| 404 | `{"error": "baseline_not_found", "camera_id": <id>, "feature": "<feature>"}`: no readable baseline, logged when unreadable |
| 422 | `{"errors": [...]}`: an invalid preview value with the message `PUT /statistics` gives, or a missing or out-of-range `hour` |

**Proximity (#1104, removed in #1292).**
`GET /cameras/{camera_id}/baselines/proximity/distribution` answers 404
`unknown_feature`, as any feature without a distribution. No file is read.

**Gathering (#887, FR-184).**
`GET /cameras/{camera_id}/baselines/gathering/distribution` answers one input's
Gathering baseline (the same baseline as the status entry above) for a local
hour, from the camera's saved Gathering configuration or its defaults. It
creates or changes no file.

| Parameter | Meaning |
|---|---|
| `hour` | Required, local hour 0–23 in the configuration's `timezone` |
| `input` | Required, `frame` only |
| `gathering_percentile` | Optional preview value instead of the saved one, within the setting's `allowed` range |

The answer has `baseline_id`, `n` (the hour's groups of at least `n_min_group`), `n_min`
(`n_min_baseline`), `active` (`n` above 0 and at least `n_min`), `threshold`
and `bins`: one `{size, count, flagged}` per learned group size in the hour,
by size, including sizes below `n_min_group` (#1216). `threshold` is
`group_size_threshold` and `flagged` is `qualifies` of `score_group_size`
(section 12.12), the scoring the detector uses, against the hour's sizes of at
least `n_min_group`; a smaller size is never flagged. While `active` is false, `threshold` and every `flagged` are
null. Fixture: `tests/data/expected_results/ct4/gathering_readiness.json`.

| Status | Body |
|---|---|
| 404 | `{"error": "unknown_camera", "camera_id": <id>}` |
| 404 | `{"error": "baseline_not_found", "camera_id": <id>, "feature": "gathering", "input": "<input>"}`: no readable baseline of that input, logged when unreadable |
| 422 | `{"errors": [...]}`: a missing or out-of-range `hour`, a missing or unknown `input`, or a `gathering_percentile` outside its allowed range |

**High speed (#1102, FR-184, FR-189).**
`GET /cameras/{camera_id}/baselines/high_speed/distribution` is registered
before the generic distribution route and reads the newest `*.json` by
modification time under `<BASELINE_DIR>/<camera_id>/high_speed/`, excluding
`*.manifest.json`, as `GET /baselines` and the statistical run do.

| Feature | Parameters and answer |
|---|---|
| `high_speed` | Required `class` (`Human` or `Vehicle`) and `hour` (0–23 in the baseline's `timezone`); optional `percentile` preview, validated like `PUT /rules/high_speed`. The percentile is the saved class's value from `high_speed.json`, or the preview, never the baseline file's value. |

The answer has `baseline_id` (the file's id), `class`, `hour`, `n`, `n_min`,
`active`, `percentile`, `threshold` and `bins: [{from, to, count, flagged}]`.
Speeds are in `SPEED_UNIT` (box heights per second, `metric_version` 2,
#1246). `active` requires at
least the saved `n_min` samples and `high_speed_compatibility` for the class:
the same speed definition and timezone, the class's `t_speed`, and for
Vehicle the same vehicle classes. `threshold` comes from
`reuse_high_speed_baseline` with the saved or previewed percentile. Bins use
`duration_bins`' equal-width bins with `from_s`/`to_s` renamed to `from`/`to`.
“Strictly above” means the bin's `from` is above `threshold`; the bin holding
the threshold is not flagged but can contain flagged speeds, so Admin also
draws a threshold line. While inactive, the threshold and all flags are null
but bins remain. Rule settings never affect the chart. Invalid queries
answer 422 `{errors: [...]}`; a missing baseline answers 404
`baseline_not_found`. This route changes no files.
Admin hides a class's chart while its percentile is empty or unreadable,
so an earlier hour's bins and threshold cannot appear under a new hour.
Fixture for review: `tests/data/expected_results/ct1/high-speed-distribution.json`.

**Overcrowding (#1229, FR-184, FR-257).**
`GET /cameras/{camera_id}/baselines/overcrowding/distribution?hour=` is
registered before the generic distribution route and reads the same copy as
section 2.10. `hour` is required, 0–23 in the copy's `timezone`. Settings are
`config/defaults/overcrowding.json` only (ADR 0016): there is no preview
parameter, and other query parameters are ignored. No file is changed.

| Answer field | Meaning |
|---|---|
| `baseline_id`, `hour` | The copy's `baseline_id`; the selected local hour |
| `n`, `n_min`, `active` | The hour's samples; `min_samples`; enough samples, detection enabled and a compatible timezone (FR-256, #1257) |
| `percentile` | `percentile` of the defaults file |
| `threshold` | `threshold` of `company1.statistics.overcrowding`, the detector's nearest-rank percentile of the hour's samples |
| `bins` | One `{people, count, flagged}` per people count from 0 to the hour's largest, a count without samples included; `flagged` is `people` strictly above `threshold` (FR-257) |

While inactive, `threshold` and every `flagged` are null and the bins remain.
Invalid or missing `hour` answers 422 `{errors: [...]}` with field `hour`; a
missing copy answers 404 `baseline_not_found` with `camera_id` and
`feature: "overcrowding"`. An unreadable or malformed copy answers 503
`baseline_unavailable` (#1257). Unknown cameras use 404
`unknown_camera`. Fixture for review:
`tests/data/expected_results/ct2/overcrowding-baseline-chart.json`.

**Dead Zone (#1284, FR-184, FR-290, FR-291).**
`GET /cameras/{camera_id}/baselines/dead_zone/distribution` is registered
before the generic distribution route and reads the same copy as section 2.10
(`<BASELINE_DIR>/<camera_id>/dead_zone/baseline.json`, section 12.6). It has
no query parameters and no preview: settings are
`config/defaults/dead_zone.json` (FR-296). It changes no file and no detector
state.

| Answer field | Meaning |
|---|---|
| `camera_id`, `baseline_id`, `timezone` | The camera; the copy's `baseline_id` and `timezone` |
| `reference_date`, `current_hour` | Today (`YYYY-MM-DD`) and the current hour (0–23), both in the copy's `timezone` |
| `min_observed_dates`, `max_presence_share` | The defaults file's settings |
| `detector_enabled` | The camera's saved `dead_zone` rule, false without one; independent of readiness |
| `hours` | 24 entries, hour 0 to 23, each `{hour, observed_dates, presence_dates, presence_share, readiness, qualifies}` |

Each hour comes from `hour_readiness` of `company1.statistics.dead_zone`, the
rule the detector uses. `observed_dates` and `presence_dates` count the observed
date-hours of that local hour strictly before `reference_date`: today's,
unobserved and incomplete rows never count. `presence_share` is
`presence_dates / observed_dates`, or null without observed dates. `readiness`
is `missing` without observed dates (missing history, never 0 %),
`insufficient` below `min_observed_dates` and `ready` otherwise. `qualifies` is
true only for a ready hour whose share is at most `max_presence_share`
(inclusive, compared exactly: 1 of 20 qualifies at 5 %). A qualifying hour
only meets the baseline condition: an event still needs an eligible Human
sighting, `detector_enabled` and no active visit (FR-291).

An unknown camera answers 404 `unknown_camera`; a missing copy answers 404
`baseline_not_found`; an unreadable or malformed copy, or another camera's,
answers 503 `baseline_unavailable`, with `camera_id` and
`feature: "dead_zone"`. Fixture for review:
`tests/data/expected_results/ct2/dead-zone-chart.json`.

Admin shows the answer under Dead Zone's Enabled switch as a 24-hour bar chart
with the maximum share as a labelled line, and the same values in a table.

**Detector distributions (#1257, current draft FR-390/391).**
The following routes provide detector observations for a selected camera and
local hour; they do not count events or change learning or detection:

- `GET /cameras/{camera_id}/baselines/sudden_scatter/distribution?hour=10`
- `GET /cameras/{camera_id}/baselines/overcrowding/distribution?hour=10`
- `GET /cameras/{camera_id}/baselines/camera_obstruction/distribution?hour=10`

Each requires `hour` from 0 to 23 in the returned baseline `timezone`; there
is no hour pooling. All three return `camera_id`, `baseline_id`, `timezone`,
`hour`, `n` and `sample_count` (the selected sample total), `n_min`,
`detector_enabled`, `baseline_readiness`, `readiness`, `active`, the applicable
`settings`, and `condition`. Sample totals are the sum of the bin counts.
An existing baseline with no observations in that hour returns 200 with zero
samples and empty bins. An hour of genuine zero observations has populated
zero-value bins and a positive sample total.

`baseline_readiness` is `Ready` or `Insufficient baseline`, with
`Low expected activity` also possible for Camera obstruction. `readiness`
additionally reports `Disabled`, `Incompatible baseline` after a change of
sample definition that has not yet reached the publisher, or obstruction's
`Data unavailable`. `active` means the value condition is available for
evaluation under these settings. It does not assert that a candidate exists,
that confirmation has completed, or that an episode/repeat permits a new
event. While inactive, bin `flagged` fields and event cutoffs are null; bins
and baseline readiness remain available. No request writes settings.

**Sudden scatter.** An optional `n_min_scatter` previews the member-count
selection, validated with the saved setting's allowed bounds (currently
2–100). With no selection the saved value applies. Both size and speed
observations include only candidates with at least that many member tracks,
using the same hourly bucket selection as the detector. A size sample is the
number moving away, zero included. A speed sample is the learned value of
the n-th largest qualifying speed increase, rounded to 0.1 body heights per
second, or zero when too few members move away (FR-302). The API reads these
learned observations; it does not reconstruct candidates from frames.

`distributions.size` and `distributions.speed` each contain:

| Field | Meaning |
|---|---|
| `unit` | `tracks moving away` or `body heights per second` |
| `sample_count` | Selected candidates, independently counted for each distribution |
| `step` | 1 for size; 0.1 for speed |
| `bins` | One `{value, count, percentile_rank, flagged}` per observed value |
| `cutoff`, `cutoff_inclusive` | First eligible value on the detector's measurement grid, inclusive; null while inactive |

Bin flags, ranks and cutoffs call `score_candidate` and `score_speed`;
midrank equality qualifies. `condition` returns
`minimum_tracks_moving_away`, `percentile_rank_operator: ">="`,
`percentile_rank`, `combine: "any"` and `requires_no_repeat: true`.
Speed-bin flags and its cutoff assume the separate moving-away minimum is
satisfied; speed alone never removes that prerequisite. The size cutoff
includes the minimum. `settings` includes radius, speed floor, speed window,
learning window, timezone, percentile and minimum sample count. Baseline
compatibility compares the saved radius, speed window, speed floor and
timezone with the published sample definition.

**Sudden scatter Admin charts (#1258, current draft FR-391/394–399).**
The event's own settings view displays separate size and speed-increase
histograms from this route. The horizontal axes identify tracks moving away
and speed increase in body heights per second; the vertical axes count
baseline candidate samples with integer ticks starting at zero. They never
count detected events. Exact-value counts can also be expanded as text.
Striped bars and a labelled dashed boundary, with visible condition text,
use the API's flags and inclusive cutoffs without recomputing percentiles.

The hour selector starts at the current local hour in the baseline status
entry's timezone. An omitted status entry is not treated as evidence that no
baseline exists: the distribution is still requested, initially using the
saved timezone. A successful response supplies the actual baseline timezone
and its initial local hour; missing and unreadable copies are distinguished
by the distribution route's 404 and 503 responses. The view identifies the
camera, selected local hour, returned baseline timezone and baseline ID.
Each response belongs to its camera, hour, member minimum and saved settings
version; changing that
selection hides the previous chart immediately and discards late answers.
The existing minute-by-minute readiness refresh also reloads the chart, so
growing baselines can activate its value conditions without a manual reload.
Editing the member minimum previews both distributions through
`n_min_scatter`, without saving settings. Other draft changes are explicitly
labelled as pending: charts use saved detection settings until Save settings
succeeds, then reload for the selected hour. Invalid member selections hide
the old chart and make no distribution request.

Available samples remain visible with the API's inactive reason when
disabled, insufficient or incompatible, with no eligible bars or boundary.
Loading, No baseline data and Unable to load baseline are distinct messages.
An empty hour draws no histogram; a positive count at value zero draws a real
bar. Missing, malformed and failed responses never become zero observations.
Beside the distributions, text explains the separate moving-away minimum,
size OR speed percentile condition (equality included), measurement windows,
the requirement that the same group remain within its origin radius for at
least `t_window` before breaking up, moving-away qualifications and repeat
suppression. A qualifying value is explicitly not a complete event decision.
Existing readiness and rule
save/delete/reset handling remain in the event's editor.

The frame publisher's existing checksummed `frame.json` now includes
`speed_buckets` and `definition`, alongside the existing size `buckets` and
`value_counts`. These are copies of committed aggregates. A copy published
before these fields existed must be refreshed by the frame runtime before
this route can serve both distributions; missing fields are never read as
zero observations.

A checkpoint from before #1231 can still be exported and published with its
size observations intact. Its copy omits the unavailable `speed_buckets`,
so this route returns 503 rather than inventing speed samples. Publishing
does not block processing: the existing sample-definition reset replaces
the old `a_min` baseline on subsequent input, and the next committed copy
then contains both distributions.

**Overcrowding.** Existing `bins: [{people, count, flagged}]`, `threshold`
and `percentile` remain. `unit` is `people`. Samples are the first valid
frame in each fixed 10-second interval, counting qualifying distinct Human
track IDs (FR-252/253). A genuine empty sample counts as zero; an interval
without a valid sample contributes nothing. `condition` gives
`operator: ">"`, `value: threshold`, `consecutive_intervals: 2`,
`interval_seconds` and `requires_no_active_event: true`. The detector's
nearest-rank threshold is reused: equality is not high. Settings come from
defaults plus the saved camera enable switch; without a switch it is enabled.

**Overcrowding Admin chart (#1259, current draft FR-392/394–399).**
The existing Overcrowding view uses this route and the baseline-status entry;
there is no sensitivity editor or preview. It identifies the camera, selected
local hour and baseline timezone. Camera/hour changes hide previous data
immediately and discard late replies. Saving Enabled refreshes the applicable
conditions while retaining the selected hour; unsaved edits keep the saved
setting's chart and show that explanation.
The initial hour remains selected across clock-hour boundaries and unrelated
edits. The distribution response supplies the authoritative baseline timezone;
if it differs from the status entry, old bins stay hidden while the view selects
the current hour in that timezone and loads its distribution. Malformed bins,
including null entries, produce Unable to load baseline rather than remaining
in Loading.

The horizontal axis is People (count); the vertical axis is Intervals (baseline
samples), starting at zero with integer frequency ticks and the same scale as
the bars. Stripes, per-bin text and a labelled dashed boundary supplement colour.
Dense distributions use fewer horizontal ticks; exact sample counts are also
available as expandable text. Highlighting describes only the API's value
condition: a person count strictly greater than its historical 95th-percentile
threshold. Equality is not high. An event additionally requires two consecutive
10-second high observations while no event is active. Further events are
suppressed until a valid, baseline-ready observation is at or below its
applicable threshold; missing intervals do not end an active event.

Available samples remain visible with the API's inactive reason and no eligible
highlighting or boundary when detection is disabled, insufficient or incompatible.
The baseline keeps learning while events are off. Genuine zero-person samples
remain data; an empty hour or missing baseline says No baseline data. Loading
and Unable to load baseline are distinct text states, without a histogram.
Malformed or mismatched distribution responses are failures, never zero data.
When the status route omits a copy, the distribution route is still queried to
distinguish a missing copy from a retrieval failure; a readable response supplies
its actual timezone before selecting the current local hour.

**Camera obstruction.** `bins: [{tracks, count, flagged}]` contains only
complete healthy observation windows, including genuine zeros; missing,
partial and unhealthy windows contribute nothing (FR-197/198).
`unit` is `distinct tracks per window`. `window_seconds` is the published
baseline window duration and `input_readiness` is the publisher's input
state. The reader copy now includes `hours`, 24 arrays of `[tracks, count]`
pairs, without individual windows or frames.

`expected` is the lower nearest-rank percentile returned by
`ObstructionDetector.readiness`, or null below `n_min_baseline`.
`expected < a_min` gives `Low expected activity`; equality is sufficient.
Both sample sufficiency and the expected-activity minimum must hold.
`condition` gives `operator: "=="`, `value: 0` (null while inactive),
`consecutive_windows`, `requires_healthy_windows: true`,
`minimum_expected_activity` and `requires_no_active_event: true`.
The applicable settings include `lower_percentile`, `a_min`,
`n_min_baseline`, `window_seconds` and `k_windows`. A published timezone or
window duration different from the saved settings gives
`Incompatible baseline`; unavailable input never enables the condition.

**Camera obstruction Admin chart (#1260, current draft FR-393/394–399).**
The event-owned chart in `admin/CameraObstructionChart.jsx` uses that route
without changing detection or learning. Its horizontal axis is distinct tracks
per complete healthy window; its vertical axis counts baseline windows with
integer ticks starting at zero. A sample includes every distinct track ID
observed over the entire window, not people in one frame, completed tracks or
obstruction events. Genuine zero observations stay visible; missing, partial
and unhealthy windows are never zero observations.

The view identifies camera, local hour, baseline timezone and ID. The initial
hour is the current hour in the published baseline timezone. If baseline status
omits the copy, the distribution is still queried using the saved timezone;
a readable response supplies its actual timezone before showing its bins.
An omitted status entry means baseline status is unavailable; only the
distribution response establishes whether its baseline data is missing or
unreadable. A null `input_readiness` means metadata health is not yet known,
for example after a runtime window reset. The view labels that state Unknown
and keeps available samples visible without eligible highlighting.
Camera/hour changes immediately hide old data and discard late replies.
Successful saves and resets reload the chosen hour. Unsaved edits are labelled:
the chart continues to use the saved detector settings.

The API's zero-count flags appear as striped bars and an explicitly labelled
zero boundary only while detection is available. The lower-percentile expected
count and its `>= A_min` condition are shown as text, never as a range in which
all low counts qualify. Beside the histogram the view explains enabled
monitoring, healthy metadata, K consecutive complete zero-count windows,
N_activity and expected activity throughout confirmation, the W × K span,
broken confirmation sequences and active-event suppression. Inactive reasons
keep samples visible without eligible highlighting; neither an inactive state
nor a qualifying value proves physical obstruction. Loading, No baseline data
and Unable to load baseline are separate text states without invented samples.
Malformed or mismatched responses are failures. Exact sample counts are also
available as expandable text at desktop and mobile widths.

**Errors for these three routes.** Unknown cameras retain 404
`{"error":"unknown_camera","camera_id":...}`. Missing baseline copies use
404 `{"error":"baseline_not_found","camera_id":...,"feature":...}`.
Malformed/unreadable copies, missing required distribution fields,
checksum/manifest failures, missing defaults files and retrieval failures use 503
`{"error":"baseline_unavailable","camera_id":...,"feature":...}` and are
logged without exposing filesystem paths in the response. Invalid/missing
hours and invalid Scatter selections retain 422 `{errors: [...]}` with the
invalid field, value and message. A missing Scatter manifest is a retrieval
failure, not an empty or absent baseline. Other query parameters retain the
existing behavior of being ignored.

Contract fixtures: `tests/data/samples_data/ct1/detector-baseline-distributions.json`;
tests: `tests/python/level2/api/test_detector_baseline_distributions.py`.
The draft requirement status is unchanged; team-lead review of the sample
definitions and comparisons remains part of #1257's Definition of Done.

---

## 3. The record: `track_completed`, schema version 1

### 3.1 Envelope

| Field | Type | Meaning |
|---|---|---|
| `record_type` | string | `track_completed` |
| `schema_version` | integer | `1` |
| `record_id` | string | Deterministic, 16 hex characters, see below. The dedupe key. |
| `camera_id` | integer | From Ingestion's camera config, looked up by camera host |
| `published_at` | timestamp | When the camera sent the message (`params.timestamp`). Camera clock. |
| `source_topic` | string | `com.axis.scene.object_track.v1` |
| `raw_ref` | string, optional | `<file>:<line>`, the file's path inside the raw store, starting with the host, so a record can be traced to its input. Raw files are never renamed (ADR 0009). |
| `payload` | object | See 3.2 |

`record_id` is the first 16 hex characters of the sha256 of
`track_completed|<schema_version>|<camera_id>|<track_id>`. For example,
`track_completed|1|1|7c2e9d44-1b6f-4a0e-9d3c-5e8f2a1b0c47` gives
`3228c6d93f5fd498`.

### 3.2 Payload

| Field | Type | Meaning |
|---|---|---|
| `track_id` | uuid string | The camera's track id |
| `start_time` | timestamp | First observation |
| `end_time` | timestamp | Last observation |
| `duration_s` | number | As reported by the camera. Sometimes a whole number. |
| `class_type` | string or null | Highest-scoring class, or null when the camera gave none |
| `class_score` | number or null | Score of `class_type`, 0 to 1. Null when `class_type` is null. |
| `classes` | array | Every class the camera reported, see 3.3. Empty when none. |
| `path` | array | Observations in time order, see 3.4. At least one. |
| `frame_track_ids` | array of uuid string | The `frame.v1` detection ids of the same object. Empty when none. |

### 3.3 `classes[]`

| Field | Type | Meaning |
|---|---|---|
| `type` | string | `Human`, `Head`, ... as the camera names it. Not a closed list. |
| `score` | number | 0 to 1 |
| `attributes` | object | Every other key the camera sent, unchanged. Seen so far: `face_visible` on `Head`, a number from 0 to 1; `upper_clothing_colors` and `lower_clothing_colors` on `Human`, each a list of `{name, score}`; `carries_bag` on `Human`, only ever `true` (section 6). |

### 3.4 `path[]`

| Field | Type | Meaning |
|---|---|---|
| `t` | timestamp | Observation time |
| `box` | box | `{left, top, right, bottom}` |

---

## 4. Mapping from the camera message

| Record field | Rule |
|---|---|
| `camera_id` | Camera config, by the host the message came from. Unknown host: reject with `unknown_camera`. |
| `published_at` | `params.timestamp`, milliseconds widened to microseconds |
| `track_id` | `params.data.id` |
| `start_time`, `end_time` | `params.data.start_time`, `params.data.end_time` |
| `duration_s` | `params.data.duration` |
| `classes` | Each entry of `params.data.classes`: `type` and `score`, every other key into `attributes`. Missing or empty gives `[]`. |
| `class_type`, `class_score` | The entry with the highest `score`, first one on a tie. Null and null when `classes` is empty. |
| `path` | Each entry of `params.data.path`: `t` from `timestamp`, `box` from `bounding_box` |
| `frame_track_ids` | `params.data.parts[].object_track_id`. Missing or empty gives `[]`. |

Camera fields not listed here are dropped from the record and stay in the raw
store. If Derivation needs one, it is added here in a new schema version.

---

## 5. What Derivation can rely on

### 5.1 Every message is accounted for

Every message from a configured camera gives exactly one record or one
rejection. Nothing is dropped silently. This is how NFR-004 crosses the
boundary.

A rejection has these fields. Rejections never reach Derivation. They are
meant to be counted in health reporting, which nothing does yet.

| Field | Type | Meaning |
|---|---|---|
| `rejection_id` | string | First 16 hex characters of the sha256 of `rejection\|<schema_version>\|<host>\|<raw_ref>\|<sha256 of the raw line>`, the raw line without its trailing newline. Identical messages from another host or raw-store position each get their own id, so the count stays complete (ADR 0009). |
| `schema_version` | integer | `1` |
| `host` | string | The camera host, from the raw-store path |
| `camera_id` | integer or null | Null when the host has no camera config |
| `published_at` | timestamp or null | `params.timestamp` as in section 4, null when it cannot be read |
| `raw_ref` | string | `<file>:<line>` as in 3.1. Required, because `rejection_id` depends on it. |
| `reason` | string | Machine-readable, see below |
| `detail` | string | Human-readable |

| `reason` | When |
|---|---|
| `unparseable_json` | The line is not JSON, including lines capture stored under `<host>/_unparseable/` |
| `unknown_camera` | No camera config for the host |
| `missing_field:<name>` | A required camera field is missing or null, for example `missing_field:path` (also for an empty `path`) or `missing_field:path.bounding_box.left` |
| `wrong_type:<name>` | A camera field has the wrong type, or a timestamp does not parse or has no time zone (rules 1 and 2) |
| `time_order` | `start_time` is after `end_time` (rule 2) |
| `path_order` | `path` is not sorted, or does not start at `start_time` and end at `end_time` (rule 3) |
| `box_out_of_range` | A box breaks rule 4 |
| `score_out_of_range` | A class score is outside 0 to 1 (rule 5) |
| `duration_mismatch` | `duration` differs from `end_time - start_time` by more than 0.15 s (rule 6) |

### 5.2 Every record is valid

Derivation does not need to re-check these:

1. Every field in section 3 except `raw_ref` is present with the stated type.
2. All timestamps parse, and `start_time <= end_time`.
3. `path` is sorted by `t`, with `path[0].t == start_time` and
   `path[-1].t == end_time`.
4. Every box has `0 <= left <= right <= 1` and `0 <= top <= bottom <= 1`.
5. `class_score` is between 0 and 1 when `class_type` is not null.
6. `duration_s` is within 0.15 s of `end_time - start_time`.

All 105 recorded tracks satisfy all six rules as the camera sent them.
A violation therefore means something upstream changed.

### 5.3 Delivery

- **At least once.** The same `record_id` can arrive twice, for example after a
  restart or a replay. Derivation treats the second copy as a no-op.
- **Arrival order per camera.** Records arrive in the order Ingestion received
  them, not in `end_time` order. Derivation follows them with a cursor on
  arrival order, never on `end_time`.
- **Never edited.** A correction is a new schema version and a replay into a
  new version folder. Old and new records coexist until consumers move to the
  new version (ADR 0009).
- **Sealed hours.** After an hour is sealed, no more records go into its file,
  with one known exception. A message that reaches the follower more than
  10 minutes after its `published_at`, once the follower has caught up past
  that hour, still goes into the hour's file. That needs a camera clock more
  than 10 minutes behind, which NFR-003 rules out (#125).

---

## 6. Facts about the data

Measured on four recordings from the hallway camera (105 tracks, 24 to 25
September 2026). Three of them are in `data/real/raw/` and described in
`data/real/README.md`; the fourth is still to be added. Derivation must handle
all of these.

The recordings are not committed to this repository, where `data/` is ignored
by git. "In the repo" below means those three recordings.

**The recordings are tests, not a baseline.**
The three in the repo are staged tests of 4 to 10 minutes each: one person
walks one hallway back and forth. Together they cover three hours of the day
(12, 13 and 17 UTC) and hold 63 tracks, 24 of them Human. That is enough to
test code, not to build a baseline per camera, class and hour
(open question 13).

**Tracks arrive when they end, and late.**
The camera sends a track only after the object has left.

| Class | Median delay after `end_time` | Range seen |
|---|---|---|
| Head | 1.6 s | 0.9 to 17 s |
| Human | 20.6 s | 0.9 to 56 s |

Axis has accepted that events appear after the person has left the frame.
No fixed wait guarantees that everything has arrived; only the cursor does.

**Paths have gaps.**
Most steps between points are 0.1 s, but gaps of over a minute occur while the
object stands still. The longest seen is 319 s, and one 502 s track has only
303 points.
Time must be measured with `t`, never by counting points. Otherwise a long
stand-still looks like a few seconds.
Some tracks have a single point and a duration of 0, so they have no speed
and no heading.

**One person gives two tracks.**
A person produces a Head track and a Human track. The camera does not link
them: `frame_track_ids` holds `frame.v1` detection ids, not the other track's
id. Derivation filters on `class_type` (Human for now) to count each person
once.
One track can also carry more than one class: a 156 s track in the repo has
Human (score 0.36) and Head (0.07). Its `class_type` is Human.

**Some tracks have no class.**
32 of 105 tracks have `class_type: null`. They are mostly short tracks at the
edge of the frame. They are valid records; whether to skip them is
Derivation's decision (open question 9). In the repo, 13 of the 14 such
tracks are shorter than 1 s.

**Bags are an attribute, and only "yes" is reported.**
The camera tracks bags as attributes of person tracks, not as tracks of their
own. `carries_bag` appears on a Human class only when the camera reports a
bag. It has always been `true`; it has never been seen as `false`. A missing
`carries_bag` therefore means "not reported", not "no bag". In the repo, 3 of
the 24 Human tracks have it.

**Positions and speeds are in image units, not metres.**
Size and speed depend on the distance to the camera. In the repo, a person's
box is about 0.05 of the frame high far down the hallway and about 0.65 close
to the camera. The same walking speed therefore gives different image speeds
in different parts of the frame, and values cannot be compared between
cameras. That is why baselines are per camera.
In this hallway, walking away from the camera is about 135 degrees and walking
towards it about 310 degrees.

---

## 7. Example

A Human track with the path shortened to three points, the clothing colours
shortened to one each, and the ids replaced. The original is line 5 of
`192.168.0.95/com.axis.scene.object_track.v1/2026-09-24T17-hallway-3-away-3-toward.jsonl`
(the host folder is added when the recordings are moved, #154). This follows
`<host>/<topic>/<filename>` inside the raw store; here the host is
`192.168.0.95`. The migration preserves the filename and contents.

```json
{
  "record_type": "track_completed",
  "schema_version": 1,
  "record_id": "3228c6d93f5fd498",
  "camera_id": 1,
  "published_at": "2026-09-24T17:32:46.852000Z",
  "source_topic": "com.axis.scene.object_track.v1",
  "raw_ref": "192.168.0.95/com.axis.scene.object_track.v1/2026-09-24T17-hallway-3-away-3-toward.jsonl:5",
  "payload": {
    "track_id": "7c2e9d44-1b6f-4a0e-9d3c-5e8f2a1b0c47",
    "start_time": "2026-09-24T17:32:20.434411Z",
    "end_time": "2026-09-24T17:32:26.234426Z",
    "duration_s": 5.8,
    "class_type": "Human",
    "class_score": 0.7829,
    "classes": [
      {
        "type": "Human",
        "score": 0.7829,
        "attributes": {
          "upper_clothing_colors": [{"name": "white", "score": 0.3329}],
          "lower_clothing_colors": [{"name": "black", "score": 0.3812}]
        }
      }
    ],
    "path": [
      {"t": "2026-09-24T17:32:20.434411Z", "box": {"left": 0.4026, "top": 0.2766, "right": 0.4259, "bottom": 0.4579}},
      {"t": "2026-09-24T17:32:20.534412Z", "box": {"left": 0.405, "top": 0.2554, "right": 0.4396, "bottom": 0.5039}},
      {"t": "2026-09-24T17:32:26.234426Z", "box": {"left": 0.7644, "top": 0.7916, "right": 0.999, "bottom": 0.9983}}
    ],
    "frame_track_ids": ["a91d3e5f-6c2b-4d8e-b7a0-1f4c9e2d8b36"]
  }
}
```

---

## 8. What the statistics team builds

Axis's brief (`axis-ipum-2026.pdf`, part 2) asks for anomaly detection by
"comparing against learned baselines, built per camera, object class and hour
of day", with "histograms and percentile ranks over the features from part 1.
Statistics, not machine learning." That keeps the layer cheap and every score
explainable.

### 8.1 Rules for everything you produce

- No AI models, only computation and statistics (the brief; NFR-005 says the
  same for wrong-way events).
- Deterministic: the same records and the same config give the same features,
  baselines and scores, so a replay reproduces every result.
- Every derived row carries `config_version` and the `schema_version` of the
  records it was built from.
- A record can arrive twice (5.3). Processing the same `record_id` again
  changes nothing.
- Time is measured with `t`, never by counting points (section 6).
- Ids you create follow section 2: the first 16 hex characters of a sha256.

### 8.2 `track_features`

One set of values per `track_completed` record. Feeds both baselines and
scoring. The features are the brief's (part 1): duration, average and peak
speed, number of stops, total dwell time, heading changes, path irregularity,
start and end position. They are computed, not stored: there is no table for
them, and none is planned (open question 14). None of them is computed yet.
The one feature that is built, the endpoint heading (section 2.1), is not in
this list (section 8.5).

| Field | Type | Meaning |
|---|---|---|
| `camera_id` | integer | From the record. Key together with `object_track_id`. |
| `object_track_id` | uuid | `payload.track_id`, under the name the event store uses |
| `class_type` | string or null | `payload.class_type`. Null for tracks without a class (open question 9). |
| `start_time`, `end_time` | timestamp | `payload.start_time`, `payload.end_time` |
| `hour_of_day` | integer, 0 to 23 | Baseline key. The camera's local hour of `start_time` (open question 8, decided on 12 October 2026). |
| `duration_s` | number | `payload.duration_s` |
| `avg_speed` | number or null | Image units per second (section 6). Null for a single-point track. |
| `peak_speed` | number or null | Image units per second. Null for a single-point track. |
| `stop_count` | integer | Number of times the object stops |
| `total_dwell_s` | number | Total time standing still |
| `heading_changes` | integer | Number of changes of direction |
| `path_irregularity` | number or null | Path length over the straight-line distance from start to end. Null when start and end are the same point. |
| `start_position`, `end_position` | point | Box centre of `path[0]` and of `path[-1]`, normalised |
| `carries_bag` | boolean or null | `true` when a class has `attributes.carries_bag` set to `true`, otherwise null; never false (section 6) |
| `schema_version` | integer | Of the input record |
| `config_version` | string | Of the config used |

What counts as a stop or a change of direction, and with which thresholds, is
for the statistics team to propose (open question 10).

### 8.3 `baseline`

Not in the event store. Kept as files, loaded by the scorer.

| Field | Type | Meaning |
|---|---|---|
| `camera_id` | integer | Key |
| `class_type` | string | Key |
| `hour_of_day` | integer | Key |
| `feature_name` | string | Key, for example `total_dwell_s` |
| `bins` | array | Bucket edges |
| `counts` | array | Count per bucket |
| `sample_count` | integer | Total observations |
| `built_from` | time range | Which records produced it |
| `schema_version` | integer | Of the records it was built from |
| `config_version` | string | |

A minimum `sample_count` is required before any score is emitted against a
baseline. A percentile from four observations is meaningless.

Decided on 12 October 2026: `hour_of_day` is the camera's local hour of the
track's `start_time`, the minimum is `n_min`, and the dwell feature of
sprint 2 is `duration_s` (section 2.9, open questions 8, 10 and 12).

Planned: an admin page where an admin can "tune baselines and alert
sensitivity" for each camera. It was shown to Axis at the 1 October tollgate
and is not yet in the requirements list. Design baselines so that an admin can
adjust them per camera. On 9 October 2026 Axis asked for this again: settings
per camera and event type, and a threshold that can be changed while the
system runs (section 9). Both are decided for the statistical detectors: one
settings file per camera, saved from the UI and applied without a restart
(ADR 0014).

### 8.4 `anomaly_score`

Not a table (open question 14). A flagged track's values go into the `anomaly`
block of its event (section 8.6), and the scores of other tracks are not
stored. The fields below are what a percentile-based score has to carry, in
the event or in that block.

| Field | Type | Meaning |
|---|---|---|
| `camera_id` | integer | |
| `object_track_id` | uuid | |
| `feature_name` | string | |
| `value` | number | The measured value |
| `percentile_rank` | number | 0 to 1: where `value` falls in the baseline |
| `baseline_key` | string | Which baseline was used: camera, class, hour and feature |
| `baseline_sample_count` | integer | How many observations that baseline was built from |
| `schema_version` | integer | Of the input record |
| `config_version` | string | |

`baseline_key` and `baseline_sample_count` exist so every score is
explainable. The brief asks for statistics precisely so scores can be
justified.

### 8.5 The brief's outputs and the features they need

The brief names four typical outputs. Only the first is covered by 8.2.

| Output named in the brief | Needs | Covered by 8.2 |
|---|---|---|
| Unusually long dwell for this camera at this hour | `total_dwell_s` per track | Yes |
| Unusual direction of travel | The track's direction in degrees | No. Needs a direction feature, with bins that wrap around at 360 degrees. |
| Unusual time of day for this object class | Number of tracks per class and hour | No. A count over time, not a value per track. |
| Unusual object density | Number of objects present at the same time | No. A count over time, not a value per track. |

Counts are doubled if Head and Human tracks are added together (section 6).
Open question 11 covers these three.

Sprint 2 builds the first output on `duration_s`, the time in view, not on
`total_dwell_s` (section 2.9).

### 8.6 How a flagged track reaches the operator

A flagged track reaches the operator as an event (decided by the architect,
9 October 2026, open question 14):

1. The detector writes an event of its `event_type` with `detector`
   `statistical` and an `anomaly` block that holds the values used in the
   decision (section 2.7).
2. The run command publishes all such events as one snapshot file
   (section 2.8).
3. The loader stores them, and the Query API returns the `anomaly` block
   unchanged (data model 01, sections 8 and 9.2).

There is no `anomaly_score` table and nothing is joined. A track that is not
flagged leaves nothing in the event store. What the UI shows of the block is
for CT4 (data model 01, section 9.9).

Other statistical features take the same route: one event per flagged track,
with their own `feature_name` and `score_type` in the block. The direction
detector is the only one built.

---

## 9. Configuration

The run of section 2.8 (since #291) and the baseline command of section 2.6
(since #525) read the camera's statistics settings, from the file of section
2.9, or the defaults in `config/defaults/statistics.json` for a camera without
a saved file. Before #525 the baseline command read a detector config file of
`k`, `alpha`, `d_min` and `n_min`, given with `--config`. The repository holds such files
only as test data, in `tests/data/samples_data/ct3/config/`. Decided on
12 October 2026: the deployment keeps the settings under `DETECTOR_CONFIG_DIR`
and the baselines under `BASELINE_DIR`, on the volume the Query API shares
with the run. From sprint 3 the settings are under `RULES_DIR`, which is on
that volume already. This answers the first criterion of #200. #201, the run's
container, was closed without it, and CT3 hands over the run's configuration
in #314.

Every statistical event carries `config_version`, the fingerprint of those
four values (section 2.6, ADR 0013). It is computed from the values, so a
changed value always gives a new version, and with it a new id for every later
event (data model 01, section 9.3).

The camera config, `config/camera_1.json`, holds the camera id, host, channel
and the topics to capture. Its `version` (`cfg-v1`), zones and thresholds are
read by nothing since the zone detector was removed (#158).

Axis asked on 9 October 2026 for a threshold that can be changed while the
system runs, and for settings per camera and event type. Today the run reads
the camera's settings once, at start (section 2.8), and a changed `alpha`
gives every later event a new `config_version` and id. This was decided on
12 October 2026: settings are one file per camera, read on each poll, with a
version per detector (ADR 0014), and an event that is already published never
changes (ADR 0015). Section 2.9 has the details.

Proposed in data model 01 v0.1 for the percentile-based features of section 8,
not in any config and not tested:

```json
{
  "thresholds": {
    "stop_speed": 0.005,
    "sharp_turn_degrees": 60
  },
  "baselines": {
    "bin_count": 20,
    "min_sample_count": 50,
    "anomaly_percentile": 0.99
  }
}
```

A setting that changes a result has to change `config_version`. If these
settings are built, they therefore go into the detector config and into its
fingerprint, which means a change to ADR 0013. ADR 0014 does this for the
Long dwell settings with a version of their own, which leaves the fingerprint
of ADR 0013 as it is.

---

## 10. Tests

### 10.1 Normaliser

These become Level 2 checks in `scripts/test.yml`.

| Check | Asserts |
|---|---|
| Schema | Every record in the fixtures validates against a JSON Schema built from section 3. |
| Golden normalisation | An anonymised recording normalises to exactly the expected records and rejections, including tracks with no class. |
| Validity | The six rules in 5.2 hold for every golden record. |
| Rejections | A box outside 0 to 1 and an unknown camera each give one rejection with the right `reason` and no record. |
| Idempotence | Normalising the same input twice gives identical records. |

### 10.2 Statistics

| Check | Asserts |
|---|---|
| Determinism | Computing features, baselines and scores twice from the same records gives identical output. |
| Duplicates | Processing the same record twice changes nothing. |
| Edge cases | Features are correct, or null where 8.2 says so, for the recorded tracks below. |

Recorded tracks for the edge cases, in
`data/real/raw/<host>/com.axis.scene.object_track.v1/`:

| Case | File | Line |
|---|---|---|
| Ordinary walk (the example in section 7) | `2026-09-24T17-hallway-3-away-3-toward.jsonl` | 5 |
| No class, 0.1 s | `2026-09-24T17-hallway-3-away-3-toward.jsonl` | 2 |
| Single point, duration 0, no class | `2026-09-25T13-hallway-3-away-3-toward-latency-test.jsonl` | 11 |
| 156 s with a 65.8 s gap standing still, two classes, `carries_bag` | `2026-09-25T12-hallway-3-away-3-toward-with-video.jsonl` | 4 |
| Walk with `carries_bag` | `2026-09-25T13-hallway-3-away-3-toward-latency-test.jsonl` | 9 |

---

## 11. Open questions

### For Ingestion (foundation team)

1. ~~Does the camera cap `path` length on very long tracks? The longest seen,
   502 s, arrived whole.~~ Settled on 12 October 2026 from Axis's
   documentation: "If 10 minutes have passed, the track is ended prematurely
   to conserve memory and a new track is started with a new id"
   ([Track Consolidation, Limitations](https://developer.axis.com/analytics/axis-scene-metadata/reference/modules/track-consolidation/)).
   No track, and so no path, is longer than that. The documentation names no
   limit on the number of path points, and none has been seen. Section 2.9
   marks a duration of 600 s or more as truncated.
2. Should capture record when the computer received each message? NFR-001 is
   measured from receipt, and `published_at` is the camera's time, not ours.
   The same holds for frames (section 12): lines are stored unchanged, so
   FR-139's 1 s from receipt cannot be measured from the data. For frames,
   CT1 answered R5 on 13 November 2026 (#464): the 1 s is measured on the
   deployed system, from when it receives a frame to when the frame is written
   to its frame buffer, and the delay from the lab computer to the deployed
   system is FR-183's. The time of receipt of track messages is still open.
3. ~~When will Derivation need `frame.v1` or the static topic (for example
   `moving`, or faster events)? That would be a new record type, not a raw-store
   read.~~ Answered on 9 November 2026: Man down needs `frame.v1` in
   sprint 3. It gets the new record type `frame` (section 12), from a rolling
   buffer outside the raw store (ADR 0018). The static topic is not used.
4. ~~How records are moved (files or a table), as an ADR.~~ Settled by
   ADR 0009: append-only JSON Lines files per camera, kind and schema
   version, one per hour, followed with a cursor.
5. Which recording becomes the shared golden fixture, and who anonymises it.
6. ~~`raw_ref` breaks when a recording is renamed, and the repo renames finished
   recordings (`data/real/README.md`). The raw store also has no camera level
   yet, which several cameras will need.~~ Settled by ADR 0009: raw files are
   never renamed, and the raw store has a host folder,
   `<raw>/<host>/<topic>/<hour>.jsonl` (#154). Legacy recordings move into a
   verified host folder once, preserving filenames and contents. Raw files
   are never renamed afterwards, because `raw_ref` participates in rejection
   ids. Descriptions belong in documentation.
7. ~~Should records carry the normaliser's version? Without it, records from
   before and after a normaliser bug fix cannot be told apart unless the
   schema version changes.~~ Settled by ADR 0009: any change to the
   normaliser's output bumps `schema_version` (section 2).

### For the statistics team, to agree with the architect

8. ~~What `hour_of_day` means: the local hour or the UTC hour, of `start_time`
   or of `end_time`. All timestamps are UTC. Swedish time is UTC+2 until
   25 October 2026 and UTC+1 after, so a UTC-hour baseline shifts by one hour
   on that date. The brief's examples read as local clock times ("normal at
   2 PM and remarkable at 3 AM"); a local hour needs each camera's time zone in
   its config.~~

   Decided on 12 October 2026: the camera's local hour of the track's
   `start_time`. Local, because the brief's examples are clock times, and a
   UTC-hour baseline shifts by one hour on 25 October 2026. `start_time`,
   because CT3's sprint 2 requirements group a stay by the hour it began in
   (FR-053 and FR-059). This replaces the architect's position
   of 9 October 2026, which was `end_time`: the `event_time` of a statistical
   event stays the track's end, and with neighbouring hours pooled the choice
   changes few results. The time zone is the `timezone` key of the camera's
   statistics settings and is part of the Long dwell version (ADR 0014).
9. ~~Tracks with no class: skip them, or give them a baseline of their own?~~

   Decided: skip them. The architect's position of 9 October 2026, confirmed
   by CT3's sprint 2 notes of 12 October 2026 (FR-060). Both
   detectors already evaluate only `Human` tracks (sections 2 and 2.3), and
   13 of the 14 unclassified tracks in the repo are shorter than 1 s
   (section 6). They stay in the records, so this can be changed later
   without a new capture.
10. Exact definitions of a stop, dwell time and a change of direction, their
    thresholds, and how a gap in the path counts.

    Decided for dwell time on 12 October 2026: `duration_s`, the track's
    `end_time` minus its `start_time`, the same measure as CT2's manual Long
    dwell (section 2.9). A stop, a change of direction and how a gap counts
    stay open.
11. Features for direction of travel, time of day and object density (8.5).
12. ~~How `percentile_rank` is computed from the histogram, which tail is
    flagged for each feature, and the values of `min_sample_count` and
    `anomaly_percentile`.~~ Decided on 12 October 2026, on CT3's proposal: the
    rank is computed from the stored durations with ties counted as half; for
    duration the upper tail is flagged; the minimum sample count is `n_min`;
    and the threshold is the camera's `dwell_percentile` (section 2.9).
13. ~~Data for baselines: which recordings, how long and at which hours. Until
    such data exists, how scoring is tested.~~ Decided on 12 October 2026, on
    CT3's proposal: baselines for tests and for a first deployment are built
    from generated data. With learning switched on, the run then rebuilds them
    from the camera's own records (section 2.9).

### For the architect

14. ~~How a flagged score reaches the event store and the operator: as an event
    of its own type, or joined from `anomaly_score`. And whether features and
    scores of tracks that are not flagged are stored.~~ Decided by the
    architect, 9 October 2026. A flagged track becomes an event with
    `detector` `statistical` and an `anomaly` block; nothing is joined from an
    `anomaly_score` table (section 8.6). Features and scores of tracks that
    are not flagged are not stored. An evaluation recomputes them from the
    records, which gives the same values every time (section 8.1).

## 12. The frame record: `frame`, schema version 1

Proposed with ADR 0018 on 9 November 2026, for frame-based detectors such as
Man down (FR-139, FR-162), and accepted on 10 November 2026, after the
requirements owners decided R1 and R2 (#463, #465). CT1 builds
`normalise_frame` against synthetic frames (R3, #467).

### 12.1 Where frames come from

Capture writes each `com.axis.scene.frame.v1` message unchanged to
`<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl`, a new file about
every 10 s, named by its start time on the capture computer's UTC clock. A new
name is always later than the newest existing one (ADR 0018, decision 1). No frame is kept longer than the R2 limit (ADR 0018, decision 2).
Frames never enter the raw store.
A reader calls CT1's
`company1.ingestion.frame_buffer.read_frames(frames_dir, camera, cursor)`
(ADR 0018, decision 3). It yields `(kind, item, cursor)`: `kind` is `frame`
(a record, section 12.2), `rejection` (section 12.3, point 1) or `gap`, whose
`item` is the name of a frame file deleted before it was read to the end. A
cursor is `(file name, complete lines read)`; passing back the last one
resumes. It follows the camera's folder and passes each line,
with that camera's config, to
`company1.ingestion.normaliser.normalise_frame(line, camera, raw_ref)`, which
returns one frame record or one rejection (section 12.3). Detectors read
records, never the camera's format.

### 12.2 The record

One record per camera message, empty messages included.

The frame schema version remains `1` with the addition of `carries_bag`
(FR-334). ADR 0021 records this exception to section 2. Keeping the version
preserves existing frame record IDs and the event IDs derived from them.

| Field | Type | Meaning |
|---|---|---|
| `record_type` | string | `frame` |
| `schema_version` | integer | `1` |
| `record_id` | string | First 16 hex characters of the sha256 of `frame\|1\|<camera_id>\|<raw_ref>`. The dedupe key. It comes from the line's place in the buffer, not from `frame_time`, which can repeat after the camera's clock steps back. |
| `camera_id` | integer | From the config of the folder's camera |
| `frame_time` | timestamp | The frame's time, `params.data.timestamp`. Camera clock. |
| `published_at` | timestamp | When the camera sent the message, `params.timestamp`. Camera clock. |
| `raw_ref` | string | `<file>:<line>`, the file's path relative to `FRAMES_DIR`, starting with the camera folder, and the line counted from 1, for example `1/20261109T101500.123456Z.jsonl:3`. Required, because `record_id` depends on it. The file is deleted after the R2 limit. |
| `image` | object | `{"width", "height"}`, positive whole numbers, copied from the camera config (data model 01, section 5) |
| `detections` | array | See below. Empty when nothing is in view. |
| `ended_track_ids` | array of uuid string | The `object_track_id` of each `track_events` entry of type `TrackEnded`. Empty otherwise. |

Each entry of `detections`:

| Field | Type | Meaning |
|---|---|---|
| `object_track_id` | uuid string | The camera's id of the track this detection belongs to. A completed track lists it in `frame_track_ids` (section 3.2). |
| `class_type` | string or null | `class.type`, for example `Human` or `Head`. Null when the camera sent no class yet. |
| `class_score` | number or null | `class.score`, 0 to 1. Null when `class_type` is null. |
| `carries_bag` | boolean or null | The camera's bag observation from `class.carries_bag`. |
| `box` | box | `{left, top, right, bottom}`, 0 to 1, from `bounding_box` |

The class's other keys (clothing colours, `face_visible`) are
dropped: no frame requirement uses them, and the track record keeps them.

**Mapping from the camera message.** Names in parentheses are the `<name>` of
`missing_field:<name>` and `wrong_type:<name>` (section 5.1). As for tracks, a
field below `params.data` is named by its path from there, for example
`detections.class.score`, and `params.timestamp` is `timestamp`. The frame's
own `params.data.timestamp` is named `data.timestamp`, so the two can be told
apart.

| Record field | Rule |
|---|---|
| `camera_id`, `image` | The config of the folder's camera |
| `frame_time` | `params.data.timestamp` as the camera wrote it, like the track's `start_time`. Required, and it must parse and have a time zone (`data.timestamp`) |
| `published_at` | `params.timestamp`, milliseconds widened to microseconds, required (`timestamp`, as for tracks) |
| `detections` | One entry per item of `params.data.detections`. Missing, null or empty gives `[]`: the camera leaves the key out when nothing is in view (section 12.3, point 5). A value that is not a list, or an item that is not an object, is rejected (`detections`) |
| `object_track_id` | The item's `object_track_id`, required (`detections.object_track_id`) |
| `box` | The item's `bounding_box`, required (`detections.bounding_box`), with all four sides required (`detections.bounding_box.left` and so on). A box outside section 12.3, point 2, gives `box_out_of_range` |
| `class_type`, `class_score` | The item's `class.type` and `class.score`. A missing or null `class` gives null and null (section 12.3, point 3). A `class` that is not an object is rejected (`detections.class`), and so is one without `type` or `score` (`detections.class.type`, `detections.class.score`). A score outside 0 to 1 gives `score_out_of_range` (section 12.3, point 2) |
| `carries_bag` | The item's `class.carries_bag`. Reported `true` and `false` are preserved. A missing or null value or class gives `null`. Any other value is rejected (wrong_type:detections.class.carries_bag). |
| `ended_track_ids` | The `object_track_id` of each item of `params.data.track_events` whose `type` is `TrackEnded`. Missing, null or empty gives `[]`. Every item needs a `type` (`track_events.type`), and a `TrackEnded` item its `object_track_id` (`track_events.object_track_id`). Items of other types are ignored. A value that is not a list, or an item that is not an object, is rejected (`track_events`) |

Camera fields not listed here, such as `channel_id`, `params.instance` and the
other keys of `class`, are dropped from the record.

### 12.3 What a reader can rely on

1. Every line gives one record or one rejection. Rejections never reach a
   detector. A rejection has the fields of section 5.1, with `host` from the
   camera config and `raw_ref` inside `FRAMES_DIR`. `unknown_camera` does not
   occur, because the reader passes the folder's camera. Each reader writes
   its rejections to its log and counts them; as for tracks, nothing reads
   the count yet.
2. Every box has `0 <= left <= right <= 1` and `0 <= top <= bottom <= 1`, and
   `class_score` is between 0 and 1 when `class_type` is not null.
3. A missing or null `class` gives `class_type` and `class_score` null.
4. Records come in the order capture received the frames (FR-139). A reader
   never reorders them by `frame_time`. `frame_time` increases between clock
   resets. A step back, when capture sets the camera's clock at a start, is a
   continuity break (FR-169), like a gap; such frames are not rejected.
5. Empty frames are records with empty `detections`. They arrive every 2 s
   while the stream runs, so a reader can tell a quiet scene from a stopped
   stream.
6. Delivery is at least once. The same `record_id` twice is a no-op: it is
   the same line read again. Two frames with the same `frame_time` have
   different ids.
7. A camera config without `image` makes `normalise_frame` raise. That is a
   setup error, not bad data.

### 12.4 Height-to-width ratio

The box's width is a fraction of the image's width and its height a fraction
of the image's height. A detector that compares the two (FR-162) corrects for
the image's shape:

    ratio = (bottom - top) / (right - left) × image.height / image.width

On a 16:9 image without the correction every box looks 1.78 times taller than
it is: a person lying flat with a real ratio of 0.4 reads 0.71. Only the
image's aspect ratio matters; 2688 × 1512 and 1344 × 756 give the same
result.

The internal calculation is
`company1.derivation.man_down.observation(detection, image, frame_time)`
(#548, FR-162/168). The caller passes one normalised detection from
`detections`, the frame record's `image` and its `frame_time`. Image dimensions
are positive whole numbers supplied by the frame adapter; the calculation
does not infer an image size. Only the existing person class `Human` is used.

For a valid person box it returns a new dictionary with `object_track_id`,
`frame_time` (unchanged) and `ratio`. Missing or non-finite box coordinates,
non-positive box width or height, and other classes return `None`. With
`qualified=True` (#659), the class is not checked; the box rules still apply.
The state machine passes it for a track that is already a person (below). It does
not mutate inputs or keep track state. A rejected observation supplies no
timestamped evidence and cannot refresh a latest-valid-observation timestamp.
The caller controls whether detection is enabled; the state machine owns
posture confirmation, continuity and gap resets. This unit calculation does
not connect the detector to the production frame reader.

#### Man down confirmation state (#549)

`company1.derivation.man_down.ManDownDetector()` owns the unit-level,
in-memory state machine. `process(record, configuration)` consumes one frame
record of section 12.2 and returns a list of internal detections confirmed by
that frame. The caller supplies an already checked configuration with
`version`, `enabled`, `upright_ratio_threshold`, `lying_ratio_threshold`,
`upright_confirmation_duration`, `lying_confirmation_duration` and
`max_gap_seconds`. Durations and the maximum gap are seconds. This boundary
does not load defaults, read files, subscribe to frames or publish events.
The requirements are FR-163 to FR-167, FR-169 to FR-173, FR-176 and FR-180;
their current text is in the linked GitLab issues of #549.

State is separate for every camera and `object_track_id`:

| State | Observation and transition |
|---|---|
| No confirmed upright | `ratio >= upright_ratio_threshold` starts or continues an upright interval. At least `upright_confirmation_duration` seconds confirms upright and arms detection. |
| Armed | `ratio <= lying_ratio_threshold` starts or continues a lying interval. At least `lying_confirmation_duration` seconds emits one detection and disarms detection. |
| Disarmed after a detection | Lying cannot emit again. A new full upright interval arms detection again. |

A valid observation failing a pending condition discards that condition's
interval. A ratio between the thresholds satisfies neither condition.
Confirmed upright remains armed until a detection or a continuity reset;
discarding a pending interval alone does not clear it. Invalid boxes and
non-person detections supply no evidence and do not refresh the track's
latest-valid time. All durations use elapsed `frame_time`, with inclusive
confirmation thresholds, regardless of frame count or processing speed.

**Person qualification (#659, FR-162).** The camera can drop or change a
track's class while its id and box remain, for example when two people lie
down together. A track therefore counts as a person from its first valid
Human observation after a reset: only that observation creates its state.
Earlier non-Human frames are ignored and never count retroactively, and a
track never seen as Human cannot trigger Man down. Once qualified, every
valid box of the same camera and `object_track_id` updates posture, both
confirmation intervals and the latest-valid time, whether `class_type` is
Human, null or another class; a class change alone does not reset anything.
Invalid boxes still supply no evidence. Qualification is the track's state,
so every reset below clears it (ended track, gap above `max_gap_seconds`,
disabled, new version, backwards `frame_time`, a frame-buffer gap and the
runtime's rebuild from `since`), and the same id must be Human again. This
refines the per-observation exclusion of #548/#572 for qualified tracks only.
It is local to Man down: frame records keep the camera's class unchanged for
other consumers, and the event's `class_type` stays Human. Forbidden zone
and Long dwell use the same convention (#640).

Records are processed in received order. The shared reader supplies records
in file-and-line order (ADR 0018, decision 3); fixed-width file names increase
in capture order, independently of the camera clock. The detector keeps only
the latest accepted `raw_ref` position per camera, comparing its file name
and numeric line number separately. A position at or before that point is a
no-op, including a replay from an earlier file. Since the normaliser derives
`record_id` from the camera and `raw_ref`, this also drops repeated record
ids without retaining an ever-growing history. This boundary expects the
shared reader's order; it does not accept unseen records delivered out of
file-and-line order. A backwards `frame_time`
clears all tracks of that camera before the frame contributes new evidence.
Before evaluating each frame, tracks whose latest valid observation is more
than `max_gap_seconds` old are removed, including on empty frames. Equality
does not break continuity. After evaluating the detections, ids listed in
`ended_track_ids` are removed. `tracks(camera_id)` returns a snapshot of the
ids currently holding state. A returning removed track starts without
confirmed upright or pending intervals.

A changed configuration `version` clears that camera's track state before
the frame is evaluated; other cameras are unchanged. Disabled cameras emit
nothing and retain no track evidence. The latest accepted capture position
is kept across both configuration changes and clock resets. Duplicate tracking
uses one position per camera, regardless of how many frames were processed;
track evidence is bounded by the tracks with recent valid observations.

Each returned detection contains `camera_id`, `object_track_id`, `event_time`,
`bounding_box`, `ratio`, `config_version` and `schema_version`. The timestamp,
box, unrounded ratio and schema version come from the first observation of
the qualifying lying interval, although the detection is returned only when
the interval is confirmed. The box is copied so subsequent input changes
cannot alter the retained evidence. Event-envelope construction and
persistence belong to #552, and frame-reader/configuration integration to
#553. These unit tests do not verify those runtime boundaries.

### 12.5 Facts about the frame data

Measured on camera 1 (192.168.0.95), 7 to 11 October 2026. Those recordings
were deleted on 9 November 2026 (SC-011), after these facts were taken. The
delay, the size of an empty line and the separate Head and Human tracks were
measured on the files of 7 October, 14:00 and 19:00 UTC (995 messages,
6 tracks, none with both classes); the other facts on all of them.
Camera 2 (192.168.0.93) has never been recorded. Three remaining copies of
camera 1's frames, from 5 and 7 October, were found on a team member's laptop
on 10 November 2026. CT1 counted their structure for data model 02,
section 12.5, and deleted them the same day. Nothing from them is in the repo
or in test data. The facts added on 10 November 2026, that an empty message
has no `detections` key, that a missing `class` is left out, and the shape of
`track_events`, were checked on three files of 5 and 7 October
(768 messages).

- 10 messages a second while anything is in view, and an empty message every
  2.0 s otherwise. An empty message has no `detections` key at all, not an
  empty list.
- A busy line is about 1 KB (1,034 bytes on average on 7 October), and an
  empty one about 280 bytes. 600 s of busy frames is about 6 MB.
- `published_at` is 0.6 to 0.9 s after `frame_time`.
- Detections carry only `object_track_id`, `bounding_box` and `class`. The
  `class` key was missing in 10 of 1,829 detections, for example in the first
  frames of a track. The key is left out, never null. Head and Human are
  separate tracks.
- The only track event type is `TrackEnded` (28 times). Each entry of
  `params.data.track_events` is `{type, object_track_id}`, and the key is left
  out when there are none. A message can carry track events and no detections.
- `frame_time` stepped back 2.57 s once (7 October, 11:27), and
  `published_at` by the same amount: the camera's clock moved.
- Gaps of 28 s and 39 s occur in a running stream. Gaps of 405 s and 680 s
  were probably capture being stopped.
- Neither `frame.v1` nor the static topic gives the image's size. The video
  stream is 2688 × 1512 (16:9). A check at the lab confirms whether the boxes
  are fractions of that image before `image` is set.

### 12.6 Baselines learned from frames

Sprint 4 (ADR 0021), partly built: Gathering learns only from frames
(section 12.11, #877, #1214), and Overcrowding's
learning is built (below, #841); Camera obstruction's is not. Overcrowding (CT2) and Camera
obstruction (CT5) take a sample on a clock from what the camera sees now, and
learn their baselines from frames. Statistical High speed learns from
completed tracks, as the other track statistical detectors do.

- **What is kept.** Aggregates only, such as counts per value, never frames,
  copies of them, or samples with their times (SC-011, FR-140).
- **Keys.** The camera, the class where the detector has one, and the local
  hour of `frame_time` in the detector's `timezone` setting.
- **Where.** In the detector's state file under `DERIVED_DIR`, together with
  the frame position it includes, the detection state and the events not yet
  published, all replaced in one atomic write (ADR 0021, decision 7). A copy
  for readers goes under `<BASELINE_DIR>/<camera_id>/<type>/`. On staging both
  are on the `data` volume, never on the `frames` emptyDir.
- **Restart.** The detector restores its committed state and resumes after
  its committed cursor, publishing saved pending events first. It does not
  read frames again from the last reset. A reset clears detection state only.
- **Compatibility.** A change of `timezone`, or of how classes are grouped,
  starts a new baseline, like a change to what a sample is.
- **No rebuild.** The frames are gone after 600 s, and the learning of section
  2.9 does not apply. A lost baseline, or a change to what a sample is (the
  interval, the window length), starts again from empty with a new
  `baseline_id`. A change to the percentile or the minimum count reuses it.
- **Not ready.** Until a camera and hour have the minimum number of samples,
  the detector publishes no events for them and reports the baseline as not
  ready.
- **Gaps.** A window in which two frames are more than 5 s apart, counting
  the frames just before and after it, or in which the reader reports a gap
  or a rejected frame, is "no data". It counts neither in the baseline nor
  in detection. Windows close on `frame_time`, never on the computer's clock.

Each team adds its baseline's fields here in its code MR.

**Overcrowding (FR-255, #841).** `OvercrowdingDetector` in
`company1.statistics.overcrowding` learns each returned observation's count,
zero included, as one sample. Per camera the baseline holds:

| Field | Meaning |
|---|---|
| `baseline_id` | Random hex id, new when the baseline starts |
| `hours` | `{hour 0-23: {count: samples}}`, the local hour of `frame_time` in `timezone` |
| `learned` | The learned position: the number of the last interval learned (`interval_seconds` long). An observation at or before it, as after a reset, is not learned again |
| `updated_at` | The `frame_time` of the last sample |

A reset keeps all four. A new `interval_seconds` or `timezone` starts every
camera's baseline from empty with a new `baseline_id`; a new `percentile` or
`min_samples` keeps it. `baseline_copy(camera_id)` gives readers each hour's
samples: `baseline_id`, `camera_id`, `timezone`, `updated_at`, `sample_counts`
(24 numbers, one per hour) and `ready` (24 booleans, at least `min_samples`
samples, FR-256). Saving the baseline in the state file and writing the copy
belong to the adapter (#848, #847). The detector never reads the copy back.

The adapter writes the copy `<BASELINE_DIR>/<camera_id>/overcrowding/baseline.json`
from committed state only, as Dead Zone does, so a restart or a removed or
garbled copy changes no event (#1229). `GET /baselines` and the distribution
route read it (sections 2.10 and 2.11).

| Copy field | Meaning |
|---|---|
| `baseline_id`, `camera_id`, `timezone` | The baseline's id, its camera and the timezone of its hours |
| `updated_at` | The `frame_time` of the last sample |
| `hours` | `[[hour, [[people, samples], ...]], ...]`: per local hour, the samples per people count, as the exported state holds them |

Each observation has `ready` (FR-256, #842): true when its camera and hour
held at least `min_samples` samples before its own count was added. A
not-ready observation has `threshold` null and `high` false, so it gives no
event, and its count is still learned. It is not evaluated against a
threshold, so it sets the high intervals in a row to 0 and does not end an
active event (FR-259, #844, #845).

An event decided makes an Overcrowding event active for the camera (FR-259,
#845). While it is active no observation decides an event, however many high
intervals follow. A ready observation that is not high ends it; a missing
interval and a not-ready observation do not. After it ends, two new high
intervals in a row decide the next event. A reset and a new baseline clear
it, since a reset clears detection state only (ADR 0021, decision 7).

A ready observation also has `threshold` and `high` (FR-257, #843).
`threshold(histogram, percentile)` is the nearest-rank percentile of the
hour's samples before the observation is added: with the n samples sorted
ascending, the sample at rank `ceil(percentile * n / 100)`, counting from 1,
computed from the counts per value with integers. `high` is true if and only
if the count is strictly greater than the threshold. For example, 30 samples
0 to 29 give rank 29 and threshold 28, so 29 is high and 28 is not.

**Dead Zone (FR-289, #1076).** `DeadZoneDetector` in
`company1.statistics.dead_zone` keeps one aggregate per camera and local
date-hour of `frame_time` in `timezone`:

| Field | Meaning |
|---|---|
| `date`, `hour` | The local date (`YYYY-MM-DD`) and hour 0-23 of `frame_time` in `timezone` |
| `human` | The Human-presence flag: a track in a frame of the date-hour is Human under FR-253 (Human in the frame, or earlier in the same track), as Overcrowding counts it |
| `coverage` | The fixed 10 s intervals (on `frame_time`, from the Unix epoch in UTC, as Overcrowding) that closed with an occupancy sample (FR-252) and are available (FR-292), credited to the date-hour of the sample |
| `observed` | `null` while the date-hour is open; when the first frame of a later local date-hour arrives, true if `human`, or else if `coverage` is at least `min_coverage` times the expected intervals |

The expected intervals are those of the local date-hour: 360, or 720 for the
repeated hour of a daylight-saving change, whose two occurrences are one
date-hour. The skipped hour has no frames and so no date-hour. With
`min_coverage` 0.9, 324 of 360 (648 of 720) is observed and 323 (647) is not.
A date-hour completes on `frame_time`, never on the computer's clock. All
date-hours are kept, none aged out, and they hold no frames or sample times
(SC-011, FR-140).

**Unavailable intervals (FR-292, #1079).** An interval is unavailable when a
stretch of more than 5 s between two consecutive frames of the camera
touches it: inside it, from the last frame before it to its first frame, or
from its last frame to the first frame after it. Both the interval holding
the frame before the stretch and the one holding the frame after it are
unavailable, and the intervals between them have no occupancy sample. An
unavailable interval adds no coverage, even with a sample, and cannot rearm
(FR-293, #1080). Exactly 5.0 s keeps the interval. A frame the normaliser
rejects never reaches the detector, so it counts as no frame. A camera's
first frame, also after a restart, has no stretch before it. Example: frames
every 0.1 s and none from 18.0 s to 26.0 s make [10, 20) and [20, 30)
unavailable, not [0, 10) or [30, 40). A gap neither ends an active visit nor
clears a `human` flag set from valid frames, and the first eligible Human
sighting after it is evaluated at once (FR-291).

A camera's date-hours are its baseline, named by a `baseline_id` given at
its first frame (#1077, FR-290): the first 32 hex characters of the SHA-256
of the JSON `[camera_id, 10, timezone, <that frame's 10 s interval>]`, so the
same frames give the same id in every run (#1082). A new `timezone` starts every camera's
baseline again from empty with a new `baseline_id` (ADR 0021, runtime
contract 5); the other settings keep it. The adapter
`company1.derivation.frame_detectors.dead_zone` saves the baselines in its
state file and writes, from committed state only, a copy for readers to
`<BASELINE_DIR>/<camera_id>/dead_zone/baseline.json`: `camera_id`,
`baseline_id`, `timezone` and `date_hours` (the rows above). It never reads
the copy back. A camera and local hour are ready when their observed dates
before the local date reach `min_observed_dates`; until then Dead Zone
publishes no event for them (section 2.10). Admin's chart of the copy per
local hour is in section 2.11 (#1284).

**Dead Zone event (FR-291, #1078).** `process` returns the events a frame
triggers. While no visit is active for the camera, a frame in which a track
is Human under FR-253 for the first time on the camera gives one event,
`{"event_time": <the frame's frame_time>}`, however many such tracks it has,
if its camera and local hour are ready and the Human-presence share is at
most `max_presence_share`. The share is the observed dates before the local
date with `human` set divided by the observed dates before the local date,
compared exactly: 0/7 and 1/20 (0.05) give an event, 1/7 and 2/21 none.
Today's date-hour never counts, and neither does the health of the frame's
interval (FR-292). The event marks the visit active. A track seen as Human
in an earlier hour, for example one that continues into the hour, never
triggers. The event's other fields and its
publication are FR-294 (#1081); until then the adapter publishes none.

**Rearming (FR-293, #1080).** While a visit is active, no frame gives an
event, from new or from continuing Human tracks. The visit ends only when an
interval closes that is available (FR-292) and whose occupancy sample is
empty: no track in the sample frame qualifies as Human under FR-253, so a
frame with `detections: []` or only a Vehicle is empty. An interval without a
sample, or an unavailable one, does not rearm. The interval closes on the
first frame at or after its end, before that frame is evaluated. Example:
[10, 20) is healthy with an empty sample and the frame at 20.0 s shows a new
Human track: the visit ends and that frame gives a new event. Every sighting
before the close belongs to the visit, so a second person who enters during
it gives no event, then or after the rearm.

**Restart and camera reset (FR-293, #1082).** The adapter's
`export_state()` is the whole detector as JSON: `settings`, `baselines` (each
camera's `camera_id`, `baseline_id` and `date_hours`) and `cameras`, one entry
per camera with `visit` (whether a visit is active) and, when it has them,
`open` (the interval in progress: `[interval, [date, hour], available,
empty]`), `last` (the last `frame_time`), `current` (the open date-hour as
`[date, hour]`) and `people` (the tracks already seen, Human under FR-253,
sorted). CT1's runtime (#834) commits it with the cursor and pending events,
and `restore_state()` of it decides as a run that never stopped: a restart
during a visit gives no event until the visit rearms. `reset(camera_id,
cause)`, for any cause (new configuration version, backwards `frame_time` or
expired unread frames), clears only that camera's active visit and tracks
already seen. Its date-hours, `baseline_id`, interval in progress and open
date-hour, the pending events and the other cameras are kept, so a Human
track that continues after the reset alerts again in a ready Dead Zone hour.
A track that is absent but has not ended stays seen.

### 12.7 Gathering groups (#873)

Built (FR-218, FR-221). `company1.statistics.gathering` holds the one group
function that the frame adapter calls for detection and learning. Sudden
scatter also reuses it with its own eligible positions. It is pure: it keeps no state and changes none of
its inputs.

**`form_groups(positions, *, r_gather, n_min_group)`**

Gathering passes `n_min_group=2` to this shared geometry helper. Its saved
`n_min_group` applies only to scoring and episodes (#1215); Sudden scatter
continues to supply its own minimum.

- **Input.** The people present at one moment of one camera: each eligible
  source track id mapped to its bounding-box centre `(x, y)` in normalised
  image coordinates. The caller decides who is eligible (FR-219's retained
  Human classification), keeps one position per id and keeps cameras apart.
- **A group.** A maximal set of at least two distinct ids for Gathering that fits
  in a circle of radius `r_gather`, the boundary included. Maximal means no
  other id of the input can join while the set still fits. A set contained in
  a group is not returned; two groups may share members. Distinct ids at the
  same position count separately.
- **Common point.** The centre of the smallest circle enclosing the group's
  members.
- **Output.** A list of groups, each with `track_ids` (sorted as strings) and
  `common_point` `(x, y)`, sorted by `track_ids`. The same positions give the
  same groups in any order and from any source. `track_ids` name a candidate
  within its camera; the event id does not include them (ADR 0022).
- **Enumeration.** Every maximal set fits in a circle of radius `r_gather`
  centred on one of its points or with two of its points on the boundary.
  The function tests those circles, keeps the sets of at least
  `n_min_group` ids and drops sets contained in another. The cost is cubic
  in the number of people in the camera's view at that moment.
- **Tolerance.** Distances are compared with a tolerance of 1e-9, so a point
  on the boundary stays inside after floating-point rounding.

**`is_group_eligible(first_positions, *, common_point, r_gather)`** (FR-221)

`first_positions` maps each member of a candidate to its first eligible
position, kept by the caller per camera and source track id from its first
Human qualification. The answer is `False` when every member was already
within `r_gather` of the candidate's fixed common point, the boundary
included, and `True` otherwise. A lost or changed class on the same active id
does not replace a first position; a new id gets its own.

The confirmation over `t_confirm` around the fixed common point, and
continuation after an event (FR-234), belong to the callers.

| Example (`r_gather` 0.125, helper minimum 2) | Result |
|---|---|
| A, B, C, D at x 0.375, 0.4375, 0.5625, 0.625 (y 0.5) | One group ABCD, no contained subgroups |
| A, B, C, D at x 0.25, 0.375, 0.5, 0.625 (y 0.5) | ABC and BCD: each fits, ABCD needs 0.1875 |
| A, B, C at x 0.375, 0.5, 0.625 (y 0.5) | ABC with common point (0.5, 0.5); with `r_gather` 0.124, AB and BC |
| Three ids at (0.5, 0.5) | One group of three |
| First positions all within 0.125 of (0.5, 0.5), boundary included | Not eligible (FR-221) |
| One member first seen at (0.25, 0.5), centre (0.5, 0.5) | Eligible |

### 12.8 Gathering live confirmation (#874)

Built (FR-219, FR-220, first-position evidence for FR-221).
`company1.derivation.frame_detectors.gathering` registers as `gathering` in
the shared frame runtime, with the interface of #832. The runtime supplies
complete `read_frames` / `normalise_frame` records in capture order, including
all classes, empty detections and `ended_track_ids`. It owns frame I/O,
checkpointing and cursors. The adapter reads only the camera's saved
`gathering` configuration; absent or disabled settings disable that camera.

**Eligibility and geometry.** Each camera keeps a map from source track id
to its first valid Human observation's bounding-box centre. This map is also
the Human latch: later observations with a missing/null or changed class
remain eligible. Positions before Human qualification do not contribute
evidence. The adapter changes no shared frame classifications. Each camera
also keeps `held`: the last observed bounding-box centre and box of each
eligible id, updated once per id from the frame's first detection of it.
`form_groups` (section 12.7) receives every held id, so a track missing from
a frame or from an empty frame stays present at its last observed position,
in groups already forming and in new ones (FR-377, #1217). No id is held
before its first Human observation. An id in the frame's `ended_track_ids`
is absent from that frame on: its eligibility, first position and held
position are removed before grouping, so a group it belonged to changes
members and starts a new interval (FR-378). A reused id must qualify again.

**Confirmation.** Each maximal member set starts an interval with the common
point returned by `form_groups`. The adapter keeps that centre fixed and
uses `is_group_eligible` with the members' retained first positions. A changed
member set starts a new interval. If a member leaves the fixed radius, the
old interval ends and a new candidate may start at that frame. At the first
delivered frame with elapsed time greater than or equal to `t_confirm`, the
adapter calls `judge_group(group, configuration)` once for that interval. It
does not wait for completed tracks. Continued unchanged candidates retain a
`judged` flag, including across restart.

| Confirmed group field | Meaning |
| --- | --- |
| `camera_id` | The camera of every member |
| `moment` | Confirming frame time, UTC with six decimal places |
| `track_ids` | Sorted source frame-track ids at that moment |
| `size` | Number of distinct members at that moment |
| `common_point` | The fixed candidate centre, `[x, y]` |
| `bounding_box` | Union of those members' held boxes at the confirming frame |

`judge_group` scores the group
(section 12.12, #878), learns it into the frame baseline (section 12.11,
#877), decides it against
the adapter's episodes (section 12.14, #880) and returns an empty list.
`process` builds a canonical event for a group allowed to publish, using the
confirming frame's schema version and the configuration version actually used
(#881, data model 01, section 9.4). The shared runtime publishes its returned
events to `gathering_frames.statistical.jsonl`, with
`EVENT_FILE_BY_TYPE` mapping `gathering` to it. Confirmation alone does not
publish an event or claim baseline readiness.

**State and continuity.** `export_state()` returns an independent JSON mapping
with a `cameras` list. Each entry holds `camera_id`, configuration `version`,
`latest` frame time, the last `record_id`, `first_positions`, `held` (per id,
`point` and `box`) and active `groups`. A checkpoint without `held` restores
with none. Each group holds `track_ids`, `common_point`, `since` and `judged`.
No frames or detection histories are kept. `restore_state()` restores these
values without sharing mutable objects with the checkpoint. The runtime
commits them with the cursor; an ordinary restart preserves the latch,
evidence and progress and resumes after that cursor (ADR 0021).

`reset(camera_id, cause)` clears only that camera. Configuration-version
changes, disable/delete, backwards time and missing-buffer resets clear its
eligibility, held positions and intervals; a new version that only changes
`learning_enabled` keeps them (#1014). A stream gap greater than 5 seconds also clears
that camera, using ADR 0021's delivery-health boundary rather than a separate
classification timer. A rejected frame breaks pending confirmation and clears
the held positions without changing first-position evidence. Times come only
from delivered frames, never the wall clock. Repeated last record ids are
ignored. Other cameras remain unaffected.

### 12.9 Gathering groups from completed tracks (#875)

**Replaced by #1214 (ADR 0021, update of 2026-11-26).** Gathering learns
and detects only on frames. The completed-track detector, its baseline and
the baseline check are removed. Existing track baseline and check-history
files remain on disk and are no longer read. Previously published events
remain in their event file and in the event store. See sections 12.8,
12.11, 12.12 and 12.14 for the frame detector.

### 12.10 Gathering completed-track baselines (#876)

**Replaced by #1214 (ADR 0021, update of 2026-11-26).** Gathering learns
and detects only on frames. The completed-track detector, its baseline and
the baseline check are removed. Existing track baseline and check-history
files remain on disk and are no longer read. Previously published events
remain in their event file and in the event store. See sections 12.8,
12.11, 12.12 and 12.14 for the frame detector.

### 12.11 Gathering frame baselines (#877)

Built by #1215 (ADR 0021, update of 2026-11-26): the frame baseline learns
every confirmed group of two or more. Scoring and readiness count only groups
at or above the saved `n_min_group` (section 12.12).

Built (FR-222), using the architect's storage and window decisions of 17
November 2026 recorded in #877. The local system specification does not yet
contain FR-222; the issue and ADR 0021 define this slice. The live adapter of
section 12.8 learns; readers use its committed baseline copy.

**Samples and keys.** `judge_group` counts the size of each confirmed group
of at least two people once, in the bucket of the camera, local date and
local hour of the group's
`moment` in Gathering's `timezone`. A group is confirmed once per interval,
so later frames and a restart after the committed cursor never count it
again. A bucket holds only counts per group size: no track ids, positions or
times (SC-011). The baseline for an hour of day is the sum of its buckets.

**Window.** A bucket expires once its local hour ended more than
`learning_window_days` × 24 h before the latest `frame_time` read for the
camera; equality is kept. Both folds of a repeated DST hour share one bucket
and expire at its final end. Expiry uses frame time, never the computer's
clock. A shorter window drops the expired buckets at once; a longer one keeps
the buckets and collects more. Neither changes `baseline_id`, and discarded
data is never reconstructed.

**Identity.** A camera's first frame starts an empty baseline with a new
random `baseline_id`. A `timezone`, `r_gather` or `t_confirm` change starts
a new empty one (#885, #1215). Changes to `n_min_group`, `gathering_percentile`,
`n_min_baseline`, `learning_window_days`, `t_gap` or `enabled`, and every
ordinary reset (configuration version, backwards time, missing
buffer, frame gap, disable), keeps it. A lost checkpoint, or one without
`baselines`, starts empty with a new `baseline_id`; nothing is rebuilt from
the raw store or completed tracks.

**State.** `export_state()` adds a `baselines` list beside `cameras`. Each
entry holds `camera_id`, `baseline_id`, `timezone`, `group_definition`,
and `buckets`; a bucket
holds `date` (`YYYY-MM-DD`, local), `hour` (0 to 23, local) and `size_counts`
(group size as a string key, count). The runtime commits it with the frame
cursor and pending events in one write (#834). Only buckets inside the
window are kept, at most `learning_window_days` × 24 + 1 per camera.

**Copy for readers.** The adapter writes
`<BASELINE_DIR>/<camera_id>/gathering/frame.json` and then
`frame.manifest.json`, each replaced whole. It writes only a state already
committed: at each `export_state()` the previous export has been saved, or
the runtime has restored the committed one. A failed write is logged and
retried at the next step, without affecting learning or the checkpoint. The
adapter never restores from the copy; after a restart its first step rewrites
it from the checkpoint.

| `frame.json` field | Contract |
|---|---|
| `baseline_id`, `camera_id`, `timezone` | Identity, camera and local-hour time zone |
| `input` | `frame` |
| `sample_counts` | 24 counts indexed by local hour of day |
| `size_counts` | 24 maps from group size (string) to count |
| `buckets` | Retained buckets, sorted by `date` and `hour` |
| `group_definition` | Saved `r_gather`, `t_confirm` and `timezone`; sample compatibility, not UI drafts |

The manifest holds `schema_version` 1, `baseline_id`, `camera_id`,
`input="frame"`, `timezone` and `baseline_sha256` of `frame.json`.
`read_frame_baseline_copy(baseline_dir, camera_id)` returns both with their
paths, for the UI, and raises
`FileNotFoundError` when there is no copy. It verifies the checksum, baseline
identity, camera and timezone; a torn or inconsistent pair raises `ValueError`
and readers retry on their next request. On staging the checkpoint and the
copy are on the `data` volume, never on the `frames` emptyDir.

Older frame state files still load with their baseline identity and counts
intact. Their obsolete `comparison_required` and `started_at` fields are
ignored (#1214). A legacy `group_definition` may also hold `n_min_group`;
that key is ignored when checking compatibility. If the other sample settings
match, the identity and every bucket are retained. Such a baseline contains
no pairs from before this change. The copy keeps every learned size, including
2; readers apply the current minimum when selecting scoring data (#1215).

### 12.12 Gathering scoring (#878)

Built (FR-230 to FR-233), using #878's agreed decisions of 17 November 2026.
The local system specification does not yet contain these requirements; the
issue and ADR 0021 define this slice. Scoring decides only whether a group
qualifies. Episodes (section 12.14, #880) gate the canonical event construction and publication
of #881 (data model 01, section 9.4).

**Selection.** A judged group is scored against the baseline of its own
camera and local hour of day of its `moment`: the live adapter uses its
frame baseline (section 12.11), summed over the hour's retained buckets,
with the hour in that baseline's time zone. Only baseline sizes at or above
`n_min_group` enter the rank, sample count and readiness test. A smaller group
gets `below_minimum`, no rank and no event; it neither starts nor refreshes an
episode, but is still learned. An eligible group is scored before its size is
learned, so it never counts in its own score; it is
then learned once as before, including when it qualifies.

**Score.** `score_group_size(group_size, baseline_sizes, *,
gathering_percentile, n_min_group)` uses LongDwell's midrank:
`rank(x) = (count(size < x) + 0.5 * count(size == x)) / N`. A group
qualifies when `rank >= gathering_percentile`, the boundary included. The
`group_size_threshold` is the smallest integer `x >= n_min_group` whose rank
reaches `gathering_percentile`; #887 uses the same calculation.

**Gates.** `score_group` returns the decision below. A camera with
`enabled` false gets `disabled`; its learning policy is unchanged. A
baseline with fewer than `n_min_baseline` sizes for the hour, or none, gets
`insufficient_baseline` and a warning log naming the source, camera, hour
and counts; exactly `n_min_baseline` is sufficient. Otherwise `scored`.

| Decision field | Contract |
|---|---|
| `input` | `frame`: the baseline compared against |
| `baseline_id` | Frame `baseline_id`; null without a compatible baseline |
| `camera_id`, `hour` | Camera and local hour of day of the moment |
| `group_size`, `sample_count` | The group's size and the number of baseline sizes compared |
| `gathering_percentile`, `n_min_baseline` | The settings used |
| `status` | `scored`, `insufficient_baseline`, `below_minimum` or `disabled` |
| `percentile_rank`, `group_size_threshold` | Rank (0 to 1) and integer threshold; null unless `scored` |
| `qualifies` | True only when `scored` and the rank is at or above `gathering_percentile` |

The decision is kept in the judged group's `score` field: in the group that
the frame adapter's `judge_group` receives. Learning ignores the field.

### 12.13 Gathering baseline checks and publishing path (#879)

**Replaced by #1214 (ADR 0021, update of 2026-11-26).** Gathering learns
and detects only on frames. The completed-track detector, its baseline and
the baseline check are removed. Existing track baseline and check-history
files remain on disk and are no longer read. Previously published events
remain in their event file and in the event store. See sections 12.8,
12.11, 12.12 and 12.14 for the frame detector.

### 12.14 Gathering episodes (#880, #1214)

Built (FR-234). The frame detector keeps `GatheringEpisodes` in its committed
state. Each episode has `episode_id` (from camera, first judged moment and
sorted members), `camera_id`, a fixed `common_point`, `start`,
`last_group_moment` (POSIX seconds) and `reported`.

A group continues an episode of the same camera within `r_gather` of the
anchor and at most `t_gap` after its last moment, both inclusive (half a
microsecond tolerance for moments). Nearest anchor wins; ties use earliest
start then smallest episode id. Episodes never merge. Presence in a valid
frame refreshes the selected episode without confirmation or a new sample,
provided its size is at least `n_min_group`; smaller groups refresh nothing;
invalid frames and gaps refresh nothing. Older episodes expire by `t_gap`.

After scoring, `judge` sets `episode_id`, `continuation` and `publish`.
Publication requires a qualifying score and an episode not yet `reported`.
Only a publishing decision marks it reported, allowing an ordinary group
that later grows into an anomaly to publish once after confirmation.

The adapter exports `episodes` with its frame cursor and pending payloads.
Restart resumes from this checkpoint; pending events retain their original
payload. Resets keep episodes, which expire only by `t_gap`. A state without
episodes starts with none. Gathering writes only
`gathering_frames.statistical.jsonl` with `event_type: gathering`; existing
`gathering.statistical.jsonl` events are preserved and receive no new writes.

### 12.15 Gathering saved settings and baseline replacement (#885, #1214)

The frame runtime reads the shared saved camera configuration each step,
using it from the first frame of that step. Draft editor values never affect
the detector. Gathering is Human-only.

Changes to `r_gather`, `t_confirm` or `timezone` start a new
empty baseline. `n_min_group`, percentile and minimum count changes keep the
baseline and
use the new scoring/readiness settings. A window change keeps its identity
and expires buckets by frame time; discarded frames cannot be reconstructed.
Enable/disable and `t_gap` keep samples and episodes. A change solely to
`learning_enabled` keeps confirmations too; frozen baselines neither learn
nor expire. While learning is disabled, the API and editor lock `r_gather`,
`t_confirm`, `timezone` and `learning_window_days`; a save that enables
learning may also change them. `n_min_group` stays editable while frozen,
and saving it keeps the baseline identity and buckets. While learning is
enabled, shortening the window removes only expired buckets and lengthening
it keeps the retained data (#1014, #1215).

### 12.16 Sudden scatter completed-track input (#1128)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-298 and FR-299 are published on GitLab and are not yet in the local system
specification. Sudden scatter uses completed tracks only (ADR 0021, update
2026-11-24). Its input adapter is
`company1.statistics.sudden_scatter`:

- `overlapping_tracks(window, record, position)` calls the caller-owned
  `PairingWindow.add` and returns the held records that overlap the incoming
  record, excluding the incoming record itself. Only Human tracks from the
  same camera participate. A shared endpoint counts as overlap. The arriving
  Human track is then available for subsequent arrivals.
- The window retains ADR 0019's semantics: its anchor is the largest Human
  track `end_time` seen for that camera, tracks ending exactly 720 s before
  the anchor remain held, and older held tracks are removed. Record times
  determine retention, independent of wall-clock time and `published_at`.
  The caller restores the window from its saved earliest held position to
  its cursor with `refill`, without evaluating tracks during restoration.
- `track_position(record, moment)` returns the last recorded bounding-box
  centre in normalised image coordinates, holding it through internal path
  gaps. Presence includes the first and last path timestamps only; outside
  that interval it returns `None`, even when `start_time` or `end_time`
  spans a wider interval. An empty path has no position. Positions are not
  interpolated or extended beyond the last point.

### 12.17 Sudden scatter candidates (#1129)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-300, FR-304, FR-365 and FR-366 are read from their GitLab requirement
issues; they are not yet in the local system specification. The issue
authorises using FR-365 and FR-366's current draft wording.

`CandidateTracker.observe(camera_id, moment, positions)` consumes ordered
observations of distinct Human track IDs and normalised box centres for one
camera. It calls Gathering's `form_groups` with `r_origin` and
`n_min_scatter`, fixing each group's common point and member set at formation.
The candidate continues while the IDs within its fixed circle are exactly
its members. A joining or leaving member ends it, as does a member moving
outside that circle. A returning member set starts a new candidate; there
is no Gathering episode continuation by nearby common points.

An ended candidate is returned only if its last intact observation is at
least `t_window` after formation, equality included. Its `moment` is that
last intact observation, not formation or the observation that ended it.
The returned dictionary contains `camera_id`, UTC `moment`, fixed `origin`
and sorted `track_ids`. This is candidate evidence, not a scored event.

`ScatterTrackDetector.add(record, position)` reconstructs these observations
from completed Human tracks, separately per camera. It uses `PairingWindow`
for the end-time anchor and late-track accounting. At each path timestamp it
observes the inclusive endpoint positions, then removes tracks ending there.
Positions use the held boxes described in section 12.16. Out-of-order tracks
rebuild the unjudged timeline in timestamp order.

An eligible candidate is returned once when the camera's anchor reaches
`moment + 720 s`, equality included. `published_at`, wall-clock time and
other cameras cannot advance that boundary. The detector retains the input
from the formation of unjudged candidates so a long-standing group's origin
does not move when the judgement boundary advances. Older unnecessary tracks
are discarded after reconstruction. `oldest_position(camera_id)` gives the
earliest retained journal position; `refill(record, position)` rebuilds the
same state and judgement boundary without returning decisions after restart.
Tracks arriving after their moments were judged cannot revise those decisions,
consistent with ADR 0019's accepted late-track limitation.

Section 12.19 connects candidates to learning in the statistical run (#1131).
Scoring, event publication and live settings changes belong to subsequent
Sudden scatter issues. No frame path or video processing is added.

### 12.18 Sudden scatter speed and accelerating members (#1130)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-297, FR-301, FR-333 and FR-367 to FR-369 are read from their GitLab
requirement issues; they are not yet in the local system specification.
#1130 authorises the current draft wording of FR-367 to FR-369.

`track_speeds(record, moment, t_window, image)` is the shared measurement
for learning and detection. It returns `before`, `after` in image units per
second, and `after_duration` in seconds. Each original path segment is
measured by `derivation.high_speed.segment_speed`, including its image
aspect-ratio correction and fixed 5 s maximum gap. Its speed is multiplied
by only the time overlapping each window. A segment longer than 5 s adds
no distance, even if its clipped portion is shorter than 5 s.

The before window is `[t0 - t_window, t0]`; its distance is always divided
by `t_window`. The after window is `(t0, t0 + t_window]`; its distance is
divided by the track's time in view, ending at the earlier of its last path
point and the window end. Internal gaps remain in that duration. An empty
path or a track with no after duration has after speed and duration zero.

`accelerating_track_ids(candidate, tracks, configuration, image)` returns
sorted, distinct IDs of the candidate's Human members on its camera whose
after duration is at least 0.5 s and whose after speed minus before speed
is at least `a_min`. It also requires the final distance from the fixed
origin to be strictly greater than the distance at `t0`, using the held
positions from section 12.16 at `t0` and at the observed after-window end.
These distances use the same aspect correction as High speed. An outward
excursion that returns to the initial radius does not qualify. The 0.5 s
minimum is fixed, and no `t_sync` condition is applied.

Section 12.19 uses these measurements for candidate values and learning.
Scoring and runtime event publication belong to the later Scatter issues.

### 12.19 Sudden scatter hourly track baselines (#1131)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-302 and FR-305 are read from their published GitLab requirement issues,
linked by #1131; the local system specification does not yet contain them.
The completed-track path follows ADRs 0019 and 0021.

**Samples.** Before releasing a judged candidate's tracks,
`ScatterTrackDetector` calls `accelerating_track_ids` from section 12.18 and
returns that evidence with `scatter_size`, its distinct member count. Zero
is a sample. Learning receives every candidate, independently of event
enablement, readiness or later duplicate-event suppression. Overlapping
member sets, including ones with the same origin and moment, each contribute.
A judgement identity hashes the camera, UTC origin moment, fixed origin and
sorted member IDs; a retried judgement counts once. Conflicting values for
the same identity are rejected.

**Buckets and window.** `ScatterLearning` groups samples into 24 hour-of-day
arrays using the candidate's origin moment and the IANA `timezone` from
`sudden_scatter.json`, independently for each camera. Arrays retain moment
order. Counts are available per hour and for the entire baseline. As for
other track detectors, the learning window advances with the largest
completed Human track end for that camera, never the computer clock. A sample
remains while its local date/hour bucket's end is at least that anchor minus
`learning_window_days * 24 h`, with its moment no later than the anchor.
Both folds of a repeated DST hour share a bucket and expire at its final end.
An expired last sample activates an empty baseline, preserving the old file.

**Files.** Immutable artifacts live at
`<BASELINE_DIR>/<camera_id>/sudden_scatter/<baseline_id>.json` and the sibling
`<baseline_id>.manifest.json`. The baseline contains `schema_version=1`,
`input="track"`, camera, timezone, learning window, configuration, 24 `sizes`
arrays, 24 `sample_counts`, total `sample_count` and canonical `samples`
(judgement identity, camera, UTC moment and size). `baseline_id` is a content
hash. The manifest keeps its identity and SHA-256 checksum, those settings and
counts, the configuration identity, input-window bounds and records position.
`read_baseline(directory, camera)` resolves the latest committed artifact and
verifies its bytes against the history and manifest checksums.

**Runtime and recovery.** The existing live `statistics.run` creates one
`ScatterTrackRun` per camera using saved Scatter settings or defaults read at
startup, including while `enabled=false`. One record's complete batch of
judgements commits as one activation in
`<BASELINE_DIR>/<camera_id>/sudden_scatter_history.json`, after durable artifact
and manifest writes and before the shared cursor advances. On replay, an
already committed position is not learned again. The shared `window_from`
also includes Scatter's earliest retained position; refill reconstructs its
pending candidates without judging or learning. Snapshot evaluation leaves
Scatter learning untouched.

Image dimensions are required for Scatter's aspect-corrected measurements.
A legacy camera without dimensions or a saved Scatter configuration is
skipped with an informational log, allowing its other detectors to continue.
If Scatter settings have been saved, missing dimensions log an error. Cameras
with dimensions still learn using defaults when no Scatter file is saved.

Scoring is section 12.20, repeat suppression 12.21 and events 12.22. Live
settings activation and rebuilding are in section 12.23; baseline status
API/UI (#1137) remains separate work.

### 12.20 Sudden scatter scoring (#1132)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-306 to FR-308 and FR-310 are read from their published GitLab requirement
issues, linked by #1132.

`score_candidate(candidate, baselines, configuration)` decides whether a
judged candidate qualifies. `baselines` maps `(camera_id, local hour)` to
`{baseline_id, sizes}`. The hour is the local hour of the candidate's origin
moment in the configured `timezone`, so another camera's or hour's sizes are
never used. The sizes are read, never modified.

| Field | Meaning |
|---|---|
| `baseline_id`, `camera_id`, `hour` | The selected baseline; `baseline_id` is `null` when none matches |
| `scatter_size` | The candidate's accelerating member count (section 12.19) |
| `sample_count` | The number of sizes in the matching hour |
| `scatter_percentile`, `n_min_scatter`, `n_min_baseline` | The thresholds used |
| `status` | `scored`, `disabled`, or `insufficient_baseline` |
| `percentile_rank` | Long dwell's midrank, as for Gathering: (count below + 0.5 × count equal) / `sample_count`; `null` unless scored |
| `qualifies` | `scatter_size ≥ n_min_scatter` and `percentile_rank ≥ scatter_percentile` |

`enabled=false` gives `disabled`. Fewer than `n_min_baseline` sizes, or no
matching baseline, gives `insufficient_baseline` with a warning log. Neither
qualifies.

`ScatterTrackRun` reads the baseline committed before the record's position,
`read_baseline(directory, camera, before=position)`, once for that record's
batch of judged candidates. It attaches each decision as
`candidate["decision"]` before the batch is learned, so a candidate never
counts towards its own rank. A replay into a new output folder therefore
scores every candidate against the same baseline as the first run. Seeded
activations have no position and count as earlier.

### 12.21 Sudden scatter repeat suppression (#1133)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-311 and FR-316 are read from their published GitLab requirement issues.

`is_repeat(candidate, reported, configuration)` is true when a reported
scatter has the same camera, an origin within `r_origin` (plain distance,
as candidate formation) and a moment within `t_window` of the candidate.
Both limits are inside. Only reported scatters suppress: a candidate that
qualified but was itself suppressed, or that never qualified, does not.

`ScatterTrackRun` goes through a record's judged candidates in moment order.
A qualifying candidate that is not a repeat is marked `publish` and its camera,
moment and origin join the reported list, so a later candidate in the same
batch can repeat it. The list keeps the entries within `t_window` of the
newest judged moment. `statistics.run` saves it beside the camera's cursor
as `scatter_reported` in `micro_event/wrong_direction.statistical.state.json`
and restores it on start, before any record is judged.
`read_reported_origins(derived_dir, camera)` reads it back.

### 12.22 Sudden scatter events (#1134)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

`scatter_event(detection)` builds the canonical event from the judged
evidence, without looking up tracks, settings or baselines. The event is about
the group of members accelerating away (ADR 0022):

| Field | Value |
|---|---|
| `event_type`, `detector`, `class_type`, `zone_id` | `sudden_scatter`, `statistical`, `Human`, `null` |
| `camera_id`, `event_time` | The candidate's camera and origin moment (UTC, microseconds, `Z`) |
| `object_track_id` | The smallest ID among the members accelerating away; `related_track_id` is `null` |
| `attributes` | `track_ids`: the sorted accelerating member IDs; `origin`: the fixed origin point |
| `bounding_box` | Surrounds the accelerating members' boxes at the origin moment; other candidate members are not evidence |
| `anomaly` | `feature_name: "scatter_size"`, `value`, `threshold` (`scatter_percentile`), `percentile_rank`, `baseline_id`, `n` (the hour's sample count) |
| `schema_version`, `config_version` | The judging record's schema version; the saved configuration's `version` |
| `event_id` | `store.event_id` over the identity fields and `baseline_id` |

`statistics.run` publishes the events to
`micro_event/sudden_scatter.statistical.jsonl` through `EventFile`, so
published lines never change and a replay writes the same bytes. Under ADR 0015, the payloads commit as `scatter_pending` in the state
with `scatter_reported` and the cursor before the file is replaced. A restart
delivers them first, and an event already in the file is not appended again.
The existing loader and event API then serve them (#1138).

Delivery (FR-327, #1138) needs no Scatter-specific code. The loader stores the
events like any other. `GET /events/{id}`, `GET /events` and `GET /events/feed`
return them with `attributes` and `anomaly` unchanged. The UI's feed poll shows
them because they have `class_type: Human`. `object_track_id` only represents
the group: two scatters that share their smallest member stay two events, each
with its own `track_ids` (W-T 48-CT4-88). The record-time delay (720 s) is longer
than the default 600 s video buffer, so a Scatter event normally has
`clip.status: unavailable` and no `image_path`, and its evidence is still
complete (48-CT4-50).

### 12.23 Sudden scatter settings activation and rebuild (#1136)

*Replaced by sections 12.25 to 12.27. The completed-track implementation
was removed in #1221 (ADR 0021, update of 2026-11-25). The description
below is historical.*

FR-323, revised FR-324 and the versioned save contract FR-319 are read from
their published GitLab issues; the local system specification does not yet
contain them. Input remains completed tracks only (ADR 0021).

**Record boundary.** Before consuming each new record, `ScatterTrackRun`
observes the camera's saved `sudden_scatter.json`, or its defaults when no
file exists. The observed configuration applies to that record, without a
restart. Event switches and scoring thresholds reuse existing samples.
Learning continues while `enabled=false`.

**Settings history.** `<BASELINE_DIR>/<camera_id>/sudden_scatter_settings.json`
contains ordered `activations` and a `through` record position. Each activation
keeps the full `configuration`, its saved `configuration_version` (or a
content identity for defaults), and `applies_from` as file name and line count.
The observation is durable before processing begins, including when no
baseline sample exists yet. A retry of an observed record uses that version,
even if newer settings were saved after interruption. `read_history` exposes
these settings activations and the baseline checkpoint at each boundary.
The separate baseline history in section 12.19 retains every learning version.

**Rebuild.** A change to `r_origin`, `t_window`, `a_min`, `n_min_scatter` or
`timezone` reconstructs samples from that camera's records with the new
configuration. Learning-window changes also reconstruct from records so an
expanded window can recover retained input. The rebuild's exclusive `before`
position is the current record: later arrivals on disk are never visible.
The current record is processed once against the reconstructed pending
candidate context, then its judgements and rebuilt samples commit together
before the shared cursor. A timezone change reconstructs candidates and
rebuckets their origin moments in the new IANA timezone, including fractional
hour offsets; it does not shift existing hourly arrays. An empty rebuild also
activates, while previous immutable artifacts and manifests remain intact.

**Live run and recovery.** `--once` completes reconstruction synchronously.
The live run performs it in one worker for that camera, retaining that
camera's cursor and window while other cameras continue. Only completed
Scatter work advances its camera cursor and checkpoint.

After #1221, the statistical run ignores `scatter_pending` and the per-camera
`scatter_reported` fields in older cursors and drops them at its next checkpoint.
It never publishes those pending track events and never opens or rewrites
`sudden_scatter.statistical.jsonl`. Previously published lines and event-store
rows stay intact (ADR 0015). Existing track baseline files, manifests, history
and settings are left on disk; after #1222 no track-baseline reader remains.
API baseline status reads the frame copy only. `frame.json` and `frame.manifest.json` remain
owned by the frame adapter. Shared candidate, path-speed, scoring, suppression
and event-construction functions are retained for that adapter.

### 12.24 Camera obstruction hourly activity baselines (#1169)

FR-198 and FR-201. `ObstructionDetector` in
`company1.statistics.camera_obstruction` scores each window that #1164's
`ObstructionWindows` closes and then learns it, as Overcrowding does
(section 12.6), so a window never affects its own expected count.

**Learning.** Every complete healthy window, a zero included, adds one
sample to the baseline of its camera and the local hour of its start in the
`timezone` setting. A window at or before the learned position (the start of
the last window learned) is not learned again, so a retry cannot count a
frame twice. Unhealthy windows add nothing.

**Scoring.** Each closed window also holds `hour`, `samples` (of its camera
and hour before it is learned), `expected` and `readiness`. `expected` is the
nearest-rank lower percentile of those samples: the sample at rank
ceil(`lower_percentile` × n / 100) of the n sorted samples, with
`statistics.overcrowding.threshold`. `readiness` is `Insufficient baseline`
while n < `n_min_baseline` (with `expected` null), else `Low expected
activity` if `expected` < `a_min`, else `Ready`. Equality satisfies either gate.

**Enable and reset.** The frame adapter reads the camera's saved
`camera_obstruction.json` (#1170): `enabled`, `window_seconds`,
`lower_percentile`, `n_min_baseline`, `a_min`, `timezone` and
`baseline_reset`. Before the first save and while disabled, nothing is
learned. After enabling, the first sample is the first complete healthy
window that starts at or after the first frame received with the new
settings. Disabling pauses learning and keeps the baseline and its
`baseline_id`. A new `baseline_reset` value clears the camera's samples in
every hour with a new `baseline_id` and keeps `enabled`. A new
`window_seconds` or `timezone` starts an empty baseline. Other cameras are
never affected.

**State and copy.** The checkpoint `<DERIVED_DIR>/frame_detectors/camera_obstruction.json`
holds per camera `enabled`, the last `baseline_reset`, the open window, the
counts per value for each hour as pairs, `baseline_id` and the learned
position, never frames or timestamped samples. A restart restores it.
From committed state only, the adapter writes
`<BASELINE_DIR>/<camera_id>/camera_obstruction/baseline.json` and never reads
it back:

| Copy field | Meaning |
|---|---|
| `baseline_id` | SHA-256 (first 32 hex) of camera_id, `window_seconds`, `timezone` and the start of the baseline |
| `camera_id` | The camera |
| `feature` | `activity_count`, also the anomaly's feature name (#1165) |
| `timezone`, `window_seconds` | The settings the baseline was learned with |
| `input_readiness` | `Available` or `Data unavailable`, of the latest closed window |
| `sample_counts` | 24 sample counts by local hour |
| `expected` | 24 lower-percentile counts, null while Insufficient baseline |
| `readiness` | 24 readiness values |

**Episodes (FR-199, FR-202, FR-203, FR-210, #1165).** Each closed window is
decided after it is scored and before it is learned. It qualifies when it is
complete and healthy, has no track, its hour is `Ready` and the camera is
armed. `k_windows` qualifying windows in a row confirm one episode: the frame
that closes the K-th returns its event (01, section 9.4). Any other window
ends the pending streak, as does a runtime reset. While the episode is
active no window qualifies, whatever resets, restarts, disabling or settings
versions happen; only a complete healthy window with at least one track ends
it, without an event, and re-arms the camera. The first frame the adapter
receives with a new saved version arms the camera from that frame, or
disarms it while disabled: windows that start before it never count, the
pending streak is cleared and the active episode kept. A new W or timezone
then starts an empty baseline, while a percentile or minimum-count change
recalculates readiness from the same samples. The checkpoint holds per
camera the version and the episode: armed, the start to count from until a
window reaches it, the pending window starts and active. A checkpoint
without them (#1169) has no active episode and arms at its first frame.

### 12.25 Sudden scatter on frames (#1218)

Built (FR-297 to FR-302, FR-304, FR-333, FR-365 to FR-369; FR-303 is closed
and not applied). It replaces sections 12.16 to 12.18 (ADR 0021, update of
2026-11-25). `company1.derivation.frame_detectors.sudden_scatter` registers as
`sudden_scatter` in the shared frame runtime, with the event file
`sudden_scatter_frames.statistical.jsonl`. It runs for every camera, with the
camera's saved `sudden_scatter` settings or, without them, the defaults with
a version hashed from the defaults file. `enabled` does not stop it: Sudden
scatter learns while its events are disabled.

**Input (FR-298, FR-299).** A track counts from its first Human observation
on, with Gathering's Human latch (section 12.8): later observations with a
missing or changed class still count, and earlier ones do not. The adapter
keeps each counted track's actual detections as `{t, box}` (frame time and
bounding box). At a frame, a track is present at its detected position, or
held at its last detected position while it is missing, until a frame lists
it in `ended_track_ids`. A track detected in the frame that ends it is
present at that frame and then removed, as in section 12.17.

**Candidates (FR-300, FR-365, FR-366).** `CandidateTracker` (section 12.17)
observes the present positions at each frame, with `r_origin` and a minimum of
two members; `n_min_scatter` applies only to scoring. A candidate's origin
moment is the last frame at which exactly its members were within `r_origin`
of its origin. It counts only if intact at least `t_window` before that
moment, equality included. A repeated frame (`record_id`) is not a new
moment.

**Judgement (FR-304).** A counted candidate is judged once, at the first frame
whose time is at or after its origin moment plus `t_window`, after that
frame's detections are added. For each member, `path_speeds` (the
measurement of section 12.18, on the member's actual detections) gives
`before`, `after` and `after_duration` in body heights per second (FR-297,
#1231): each segment's High speed distance is divided by the mean height of
its two boxes, in image-width units, through
`derivation.high_speed.segment_speed_body_heights`. `is_moving_away` applies
FR-301 and FR-369 with that frame's `image`: the after speed minus the before
speed is at least `speed_floor`, and the member ends further from the origin
than at `t0`, as section 12.18 describes for `a_min`. Held positions add neither
distance nor time in view: the after window's time in view ends at the
member's last actual detection, or at the window's end if it is detected
after it. A track that splits gets a new ID that is never a member, and the
old ID is judged on its detections up to its end.

The judged candidate goes to `judge_candidate(candidate, configuration)`,
which scores and learns it in the frame baseline (section 12.26). It returns
canonical events for qualifying candidates that repeat no reported origin
(section 12.27).

| Field | Meaning |
|---|---|
| `camera_id` | The camera |
| `moment` | Origin moment, UTC with six decimals and `Z` |
| `origin` | `[x, y]`, the candidate's fixed common point |
| `track_ids` | Sorted members |
| `size` | Number of members |
| `accelerating_track_ids` | Members moving away |
| `value` | Size value: number of members moving away, zero included |
| `speed_value` | Speed value: the `n_min_scatter`-th largest speed increase among the members moving away, 0 with fewer (FR-302) |
| `speeds` | `{track_id: {before, after, after_duration}}`, body heights per second |

**State and retention.** Each camera's latest frame, held tracks with their
detections, open candidates and counted candidates waiting for judgement are
part of the committed adapter state and survive a restart. Each track keeps
its detections from `t_window` before the oldest open candidate's latest
intact frame or waiting candidate's origin moment (the current frame without
either), plus the last detection before that, which a movement crossing the
window start needs (FR-367). An ended track is dropped once no candidate
names it.

**Resets.** A reset of the camera by the runtime (buffer gap, backwards time,
new settings version) clears its state. So does a gap of more than 5 s
between valid frames, which is no data (ADR 0021, decision 5), as in Gathering.
A rejected frame ends the camera's open candidates without counting them,
so no candidate is intact across an invalid frame. Candidates waiting for
judgement and the tracks they need are kept.

### 12.26 Sudden scatter frame baseline (#1219)

Built (FR-305, FR-306, FR-308, FR-309, FR-324, FR-379, FR-380). It replaces
section 12.19 for frames (ADR 0021, updates of 2026-11-25 and 2026-11-26).
The frame baseline starts empty and is not rebuilt from records.

**Samples (FR-305).** `judge_candidate` (section 12.25) learns every judged
candidate, also while `enabled` is false. It adds one count at
`(size, value)` in the bucket of the local date and hour of the origin
moment, in the configured `timezone`, and one count at `(size, speed value)`
in the speed bucket of the same hour, the speed value rounded to the nearest
0.1 body heights per second (`SPEED_STEP`, fixed); values of 0 count. Counting every
candidate of two or more members per size and value lets `n_min_scatter`
change without losing what was learned.

The baseline is part of the adapter's committed state, with the frame
cursor. A restart from the committed state never counts a frame twice. A
candidate judged but not committed is judged again, with the same score,
and counted once.

| Field | Meaning |
|---|---|
| `baseline_id` | Random identifier, new when the baseline starts again |
| `timezone` | Time zone of the local dates and hours |
| `definition` | `r_origin`, `t_window` and `speed_floor` the samples were judged with |
| `learning_window_days` | The current learning window |
| `buckets` | Size values: `[{date, hour, counts}]`, `counts` as `{"<size>": {"<value>": n}}` |
| `speed_buckets` | Speed values, the same shape with the rounded speed as `"<value>"` |

**Score (FR-306, FR-308, FR-309).** Before the candidate counts, its size
value is ranked with `score_candidate` (section 12.20, with the value as
`scatter_size`) and its rounded speed value with `score_speed`, under the
same rules. Each rank is computed among the values of its own kind of
candidates of at least `n_min_scatter` members in the buckets of the
moment's local hour of day; both kinds hold the same number of samples.
Fewer than `n_min_baseline` such samples give `insufficient_baseline`. The
results are kept as `candidate["score"]` and `candidate["speed_score"]`
(`baseline_id`, `status`, `percentile_rank`, `sample_count`, `qualifies` and
the other fields of section 12.20) for the events of #1220. A candidate with
fewer than `n_min_scatter` members moving away is ranked the same way. It
never qualifies (FR-307).

**Settings (FR-324, FR-379, FR-380).** At every frame and judgement, a
different `r_origin`, `t_window`, `speed_floor` or `timezone` replaces the baseline
with an empty one with a new `baseline_id`. Other changes
(`n_min_scatter`, `scatter_percentile`, the sensitivity level,
`n_min_baseline`, `enabled`, `learning_window_days`) keep it. As for Gathering,
a bucket is kept while its local hour ended at most `learning_window_days`
before the latest frame time, equality kept. A shorter window removes only
the buckets outside it. Camera resets (section 12.25) keep the baseline. A
state saved before #1231 has `a_min` in its `definition`, so its baseline
starts again from empty.

**Copy for readers.** From committed state only, the adapter writes
`BASELINE_DIR/<camera_id>/sudden_scatter/frame.json` and
`frame.manifest.json`, as Gathering does. The copy holds `baseline_id`,
`camera_id`, `timezone`, `input` `"frame"`, `learning_window_days`,
`sample_counts[24]` (all sizes, per local hour of day), `value_counts[24]`
(`{size: {value: count}}`) and the buckets. The manifest holds
`schema_version`, `baseline_id`, `camera_id`, `input`, `timezone`,
`learning_window_days` and `baseline_sha256` of the copy.
`read_frame_baseline_copy(baseline_dir, camera_id)` rejects a torn pair. The
adapter never reads the copy back. The completed-track files in that folder
and beside it (section 12.19) are not written.

**Readiness for API and Admin (#1222, FR-309, FR-326).**
`GET /cameras/{camera_id}/baselines` reads this copy and its manifest through
`read_frame_baseline_copy`, never the completed-track baseline. It exposes
one `scatter_size` entry with `input: "frame"`. `counts_by_hour[24]` sums
only candidates whose size is at least the camera's saved `n_min_scatter`,
across all their values. `n` is that count in the current local hour in the
copy's `timezone`; `active` is `n >= n_min_baseline` from the saved settings.
A change to either minimum takes effect on the next status read without
rewriting the baseline. An absent copy gives no entry; a hash or identity
mismatch logs a warning and gives no entry. Admin shows that detection is
not yet active while the entry is absent or `active` is false.

The Sudden scatter event detail (FR-330) shows the origin, member count,
percentile rank, baseline ID and the full member frame-track IDs from
`attributes.track_ids`, together with the clip and image when available.

### 12.27 Sudden scatter frame events (#1220)

Built (FR-307, FR-310 to FR-314, FR-316, FR-327, FR-330). The frame adapter
reuses `score_candidate`, `score_speed`, `is_repeat` and `scatter_event`. Its
scores are taken before learning the candidate (section 12.26). Publication
requires an enabled camera, a ready camera/hour baseline, at least
`n_min_scatter` members moving away and the speed rank or the size rank at
least `scatter_percentile` (FR-307, #1231). Every judged candidate is learned, including
disabled, insufficient, below-threshold and repeated candidates.

Only a published origin suppresses a later candidate at the same camera,
within both `r_origin` and `t_window`, equality included. The adapter's
`reported` list holds `{camera_id, moment, origin}` and is committed and
restored with the candidates, baseline and frame cursor. Continuity and
configuration resets keep this history.

The canonical fields of section 12.22 apply, with frame track IDs and the
judging frame's `schema_version`. `object_track_id` is the smallest ID of
the members moving away, `related_track_id` is null and
`attributes.track_ids` holds those IDs sorted. `event_time` is the origin
moment, `attributes.origin` is its point and `bounding_box` surrounds those
members' last observed boxes at that moment. The anomaly (FR-313) is
`scatter_speed` with the rounded speed value and `unit` "body heights per
second" when the speed rank qualifies, else `scatter_size` with the number
of members moving away and `unit` "people". `triggered_by` is `speed`,
`size` or `speed_and_size`. It also carries the rank, threshold, baseline ID
and the pre-learning sample count of the named feature.

The runtime routes `event_type: sudden_scatter`, `detector: statistical` only
to `micro_event/sudden_scatter_frames.statistical.jsonl`. Its checkpoint,
`frame_detectors/sudden_scatter.json`, commits the exact pending payloads
before publication. A restart publishes them unchanged before processing
new frames, even if settings changed. Replaying an earlier checkpoint gives
the same event ID; publication and event-store insertion deduplicate it.

The existing loader accepts the file. The event API and notification feed
serve its evidence and media. A video buffer covering event time -5 s to
+5 s gives a ready clip. As for Gathering, the still uses the event's own
moment and group box, even if its representative member has a larger box at
another moment in a completed track. Test 48-CT4-150 replaces the obsolete
no-media test 48-CT4-50; 48-CT4-151 checks image selection.
