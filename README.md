# TrackLens

TrackLens finds events in the **metadata** of Axis cameras: the tracks and
frames the camera's own analytics send. The video itself never enters the
pipeline; it is only kept in a short rolling buffer to cut a clip of each
event. The events are Wrong way, Forbidden zone, Long dwell, Man down
and Tailgating. Each comes from a rule that an admin saves or from a
statistical detector that compares a track with a baseline learned from past
tracks. Operators see the events, with a clip and an image, in the operator UI.

The requirements are in the
[system specification](docs/system-specification/00-index.md).

## Parts

```text
Axis camera --WSS--> Capture
                       ├─ tracks --> raw store --> Records ─┐
                       └─ frames --> frame buffer ──────────┤
                                                            ↓
                                                        Detectors --> event files
                                                                       ↓
                                                     PostgreSQL <-- Loader
                                                         ↓
Axis camera --RTSP--> Video buffer --> Clip service --> Query API --> UI
```

| Part | Command or folder | What it does |
|---|---|---|
| Capture | `python -m company1.ingestion.capture` | Receives each camera's metadata over WebSocket. Tracks go to the raw store `RAW_DIR`, frames to `FRAMES_DIR`. |
| Records | `python -m company1.ingestion.records` | Normalises the raw store into one record per completed track in `RECORDS_DIR`. |
| Detectors | `python -m company1.derivation.watch` | Rule detector (Wrong way) on each completed track. |
| | `python -m company1.derivation.frame_rules` | Forbidden zone, manual Long dwell, Man down and the team frame adapters (such as Tailgating), from frames. |
| | `python -m company1.statistics.run run` | Statistical detectors (Wrong way, Long dwell, High speed) against each camera's baselines. |
| | `python -m company1.video.blocked_view` | Blocked camera view, from one live-buffer sample per enabled camera every 2 seconds. |
| Loader | `python -m company1.store.load` | Loads the detectors' event files (`DERIVED_DIR/micro_event/`) into PostgreSQL. |
| Video | `python -m company1.video.buffer`, `python -m company1.video.clips` | Keeps the last 10 minutes of each camera's video and cuts each event's clip and image. |
| API | `python -m company1.api.app` | The Query API: events, clips, camera health, and saving rules and statistics settings. |
| UI | [`src/frontend/`](src/frontend/README.md) | The operator UI (Vite + React): Home, Events, Timeline and Admin. |

Every setting comes from the environment; [`.env.example`](.env.example)
lists them with their defaults.

## Quick start with Docker

One command starts the whole system on one computer: PostgreSQL, the
database migrations, every process in the table above, and the operator UI.
You need Docker with Compose v2 (`docker compose version`). The computer must
reach each camera on port 443 (metadata over WebSocket) and port 554 (RTSP
video).

1. Get the code and copy the settings:

   ```sh
   git clone <repository URL> tracklens
   cd tracklens
   cp .env.example .env
   ```

2. In `.env`, set `AXIS_USER` and `AXIS_PASSWORD`, the account that every
   camera uses. Put the password in single quotes if it contains `$`.

3. Point the camera configs at your cameras: set `host` in
   `config/camera_1.json` and `config/camera_2.json` (see [Cameras](#cameras)).
   With one camera, also set `CAMERA_CONFIG=config/camera_1.json` in `.env`.

4. Build and start everything:

   ```sh
   docker compose --profile app up -d --build
   ```

   The first build takes a few minutes. Then open <http://localhost:8000>.

5. Set up the detectors in Admin. A rule detector runs once its rule is saved;
   Man down runs once it is enabled. A statistical detector needs a baseline
   for each camera, built from records that capture has collected. Run
   [the baseline command](docs/deployment/README.md#statistical-baseline-177)
   inside the `statistical` container, where the records are in
   `/data/records` and the baselines in `/data/baselines`:

   ```sh
   docker compose --profile app exec statistical mkdir -p /data/baselines/1
   docker compose --profile app exec statistical python -m company1.statistics.run baseline \
     --records /data/records --camera 1 --from 2026-12-01T08 --to 2026-12-08T08 \
     --dataset first-week --out /data/baselines/1/direction.json
   ```

Everyday commands:

```sh
docker compose --profile app ps                # every service and its state
docker compose --profile app logs -f capture   # follow one service's log
docker compose --profile app up -d             # after changing .env
docker compose --profile app restart           # after changing a camera config
docker compose --profile app down              # stop; all data is kept
docker compose --profile app down -v           # stop and delete all data
```

The data is kept in Docker volumes: `data` (raw metadata, records, event
files, rules, baselines and clips), `pgdata` (the event store), and `video` and
`frames` (the rolling buffers). Plain `docker compose up -d` starts only
PostgreSQL, for development and the tests.
[Run everything with Docker Compose](docs/deployment/README.md#run-everything-with-docker-compose)
in the deployment guide has the details.

## Cameras

Each camera has a config file, and `CAMERA_CONFIG` lists the files, separated
by commas. [`config/camera_1.json`](config/camera_1.json) is an example:

| Field | What it is |
|---|---|
| `camera_id` | A number of your choice. Events, rules and baselines are kept per `camera_id`, so don't change it later. |
| `host` | The camera's IP address or host name. |
| `channel_id` | The video channel, 1 on a single-sensor camera. |
| `capture_topics` | `com.axis.scene.object_track.v1` (completed tracks, always needed), and `com.axis.scene.frame.v1` (frames, needed by the frame detectors such as Forbidden zone, Man down and Tailgating). |
| `image` | The width and height in pixels of the image the camera's metadata refers to. Without it, the frame detectors skip the camera. |
| `version`, `zones`, `thresholds` | Kept for compatibility. Nothing reads them; detection is set up per camera in Admin. |

Two cameras can't share a `camera_id` or a `host`, and all cameras use the
same account. The cameras send their scene metadata over WebSocket
([SC-005](docs/system-specification/04-system-constraints.md#sc-005)) and their
video over RTSP. When capture starts, it sets each camera's clock to this
computer's clock, because events are timed by the camera and video by the
computer ([ADR 0008](docs/decisions/0008-video-timed-by-host-clock.md)). The camera account must
therefore be allowed to change the camera's date and time, and this computer's
clock should be correct. [Several cameras](docs/deployment/README.md#several-cameras-317)
in the deployment guide has more.

## Known limitations

- **No login.** The UI and the API have no login, so anyone who reaches port
  8000 can change the rules. Docker Compose opens the port only to this
  computer (`127.0.0.1`). To open it to others, put it behind a proxy with a
  password, as the project's staging environment did.
- **Stored data grows.** Raw metadata, records, event files, events and clips
  are kept until someone deletes them. Only the rolling video buffer (10
  minutes) and the frame buffer are pruned. Watch the free disk space.
- **The Docker setup was not tested against a camera.** It was tested without
  one in December 2026, when the project no longer had camera access. The same
  processes ran against the project's two cameras directly on the lab
  computer, as in [Run without Docker](#run-without-docker-development).

## Run without Docker (development)

The lab computer ran everything that needs the cameras: capture, the video
buffer and the Query API, which reads both. Staging on the course cluster
never connected to a camera
([deployment](docs/deployment/README.md#deployment-to-the-course-cluster-186)).

You need Python 3.12, FFmpeg, Docker (for PostgreSQL) and Node.js. Run every
command from the repository root.

1. Install the package:

   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -e '.[capture,store,api]'
   ```

2. Copy the settings and fill in the camera account:

   ```sh
   cp .env.example .env    # then set AXIS_USER and AXIS_PASSWORD in .env
   ```

   `CAMERA_CONFIG` already lists both lab cameras
   ([several cameras](docs/deployment/README.md#several-cameras-317)).

3. Start the event store and create its tables:

   ```sh
   set -a; . ./.env; set +a
   docker compose up -d
   .venv/bin/alembic upgrade head
   ```

4. Start each process in its own terminal. Load the settings first in every
   terminal (`set -a; . ./.env; set +a`):

   ```sh
   .venv/bin/python -m company1.ingestion.capture
   .venv/bin/python -m company1.video.buffer
   .venv/bin/python -m company1.video.blocked_view
   .venv/bin/python -m company1.ingestion.records
   .venv/bin/python -m company1.derivation.watch
   .venv/bin/python -m company1.derivation.frame_rules
   .venv/bin/python -m company1.statistics.run run --records "$RECORDS_DIR" --out "$DERIVED_DIR"
   .venv/bin/python -m company1.store.load
   .venv/bin/python -m company1.video.clips
   .venv/bin/python -m company1.api.app
   ```

   Run one Blocked camera view process on the buffer host. It checks all cameras in `CAMERA_CONFIG` and restores its state from `DERIVED_DIR/blocked_view_state.json`. Use `--once` to check all cameras once and exit.

   The Query API answers on http://127.0.0.1:8000.

5. Start the operator UI and open http://localhost:5173:

   ```sh
   cd src/frontend
   npm ci
   npm run dev
   ```

6. Set up the detectors in Admin. A rule detector runs once its rule is saved;
   Man down runs once it is enabled. A statistical detector needs a baseline
   for each camera first: build it with
   [the baseline command](docs/deployment/README.md#statistical-baseline-177)
   from records that capture has already collected.

[The deployment guide](docs/deployment/README.md) has every process's options,
the storage layout, the baselines, the container image and staging.

## Documentation

| Document | What it holds |
|---|---|
| [System specification](docs/system-specification/00-index.md) | The requirements: purpose, user stories, functional and non-functional requirements, constraints and interfaces |
| [Deployment guide](docs/deployment/README.md) | How to run, configure, deploy and recover each part |
| [Architecture Notebook](docs/architecture/01-architecture-notebook.md) | The architecture and its decisions |
| [ADRs](docs/decisions/00-index.md) | One file per significant technical decision |
| [Data model 01](docs/design/01-data-model.md) | Messages, records, events, configuration files and the API |
| [Data model 02](docs/design/02-data-model-statistics.md) | The statistical detectors' data: settings, baselines and scores |
| [Test plan](docs/test-plan/00-index.md) and [test report](docs/test-report/01-test-report.md) | How the system is tested, and every test by W-T ID |
| [changelog.md](changelog.md) | What changed, per sprint |
| [AGENTS.md](AGENTS.md) | Rules for developers' AI agents |

## Repository structure

```text
src/main/python/company1/  Python package: capture, records, detectors, loader, API, video
src/frontend/              Operator UI (Vite + React)
config/                    Camera configs and the defaults of every configuration type
tests/                     Automated tests (per pipeline level) and test data
docs/                      Project documentation
deployment/                Kubernetes manifests for staging
scripts/                   Pipeline definitions and automation scripts
.gitlab/                   CODEOWNERS, issue and merge request templates
```

`.gitlab-ci.yml`, `.gitlab/`, `deployment/` and most of `scripts/` belong to
the project's GitLab CI and its Kubernetes staging environment on the course
cluster. They are not needed to run TrackLens. `AGENTS.md` and `CLAUDE.md`
hold the rules the developers gave their AI coding agents.

## Metadata capture and replay

Capture stores received metadata text under
`<RAW_DIR>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl`. The default root is
`data/real/raw`; `host` is exactly the selected camera config's `host`.
The hour is the computer's UTC arrival hour, independent of camera timestamps.
If the computer clock moves backwards, capture continues appending to the
latest file for that host/topic, also after restarting. Invalid JSON goes to
`<RAW_DIR>/<host>/_unparseable/<hour>.jsonl`; messages without a topic go to
`_other`. Payloads are unchanged. Raw files are never renamed or rewritten.

With the existing environment loaded and package installed:

```sh
.venv/bin/python -m company1.ingestion.capture
.venv/bin/python -m company1.ingestion.records
.venv/bin/python -m company1.derivation.watch
```

For an offline replay, use a separate output directory:

```sh
.venv/bin/python -m company1.ingestion.records --once
.venv/bin/python -m company1.derivation.watch --out data/real/replay --once
```

The records follower normalises the raw store into records, and the watcher
runs the camera's forbidden movement rule on those records, never on the raw
store (see [live watcher](docs/deployment/README.md#live-watcher-172)). See
[raw-store migration](docs/deployment/README.md#raw-store-layout-and-migration-154)
before using an older recording or checkpoint. Real recordings remain ignored
by git. [Replay verification](tests/README.md#replay)
describes the isolated smoke test and its limits.

## Adding a new event type

For teams adding a detector, such as tailgating or man down. It
follows [ADR 0016](docs/decisions/0016-rule-configurations-per-camera-and-type.md),
updates of 2026-11-08, 2026-11-09 and 2026-11-10, with
[ADR 0018](docs/decisions/0018-frames-through-a-rolling-buffer.md) for
detectors that read frames. Where this guide and an ADR differ, the ADR wins.
Code paths are under `src/main/python/company1/`.

### 1. Rule or statistical detector

| Kind | Decides with | Code goes in | Example |
|---|---|---|---|
| Rule | A limit or zone an admin saves | A module in `derivation/` | `derivation/frame_detectors/tailgating.py`, `derivation/man_down.py` |
| Statistical detector | A baseline learned from past tracks | `statistics/<type>.py` | `statistics/high_speed.py` |

If an event has both, they are two detectors. A rule detector that reads
frames can share a module and runtime with others, as Forbidden zone and
manual Long dwell do in `derivation/frame_rules.py` (section 4).

`rules/` holds configuration only, not detectors: the store and the checks in
`rules/config.py`, and `rules/man_down.py`, which gives Man down's checks to
older callers with its original field names (#550).

### 2. Register the configuration type

A type's name is the `event_type` of the events it produces
([data model 01, section 4.2](docs/design/01-data-model.md#42-micro_event)).
Every type, rule or statistical, has its own file in the camera's folder:

    <RULES_DIR>/<namespace>/<camera_id>/<type>.json

For example, `tailgating.json`, `high_speed.json` and `man_down.json`. A
statistical type is not named `<type>.statistical.json`; that naming from
8 November is replaced. A new type never adds keys to `statistics.json`,
which holds only the statistical Wrong way and Long dwell settings, and its
detector never reads `statistics.json`.

Adding a type takes three steps. Nothing else in the store changes.

1. **Add a defaults file**, `config/defaults/<type>.json`, with the type's
   defaults and allowed ranges. Copy the form of
   [`config/defaults/long_dwell.json`](config/defaults/long_dwell.json):

   ```json
   {"max_seconds": {"allowed": {"min": 1, "max": 600}, "warning_at": 600}}
   ```

   Read it with `load_defaults(type)` from `rules/config.py`, which looks in
   `DEFAULTS_DIR` (default `config/defaults`). Never hard-code a limit in the
   code (FR-118). Labels and help texts are required only for the statistics
   settings (FR-119); other types may add them.
2. **Add the type's checks to `checked_rule`** in `rules/config.py`. It is
   the one validation function: the API and the store both call it, so don't
   write a validator of your own. It takes the type, the configuration and
   the defaults, and returns the fields to save. When anything is wrong it
   raises `RuleErrors`, whose `errors` list every wrong field as
   `{"field": ..., "message": ...}`, and the API answers 422 with that list.
   Example: Man down's lying threshold must be below its upright threshold
   (FR-177).
3. **Register the type** in `CONFIGURATION_TYPES` in `rules/config.py`, as
   `partial(checked_rule, "<type>")`, like the types already there. Only
   `statistics` is checked by another function, `checked_settings`.

`ConfigurationStore` then saves the type like the others:

```python
from company1.rules.config import ConfigurationStore, VersionConflict

store = ConfigurationStore()
store.get(camera_id, "tailgating")  # the saved file, or None
store.save(camera_id, "tailgating", values)  # the new version, no check
store.save(camera_id, "tailgating", values, expected_version=loaded)  # checked
store.delete(camera_id, "tailgating")
```

`save` checks the values with `checked_rule`, then writes a temporary file,
syncs it and replaces the saved file, under one lock. It adds `version`, the
first 16 hex characters of the SHA-256 of the other fields, and `camera_id`.
`expected_version` works like the route's `version` (section 3):

- Left out: no check.
- `None`: saves only when nothing of that type is saved.
- A version string: saves only when it is the saved version.

Otherwise `save` raises `VersionConflict(current_version)` and the file is
unchanged. Don't pass `expected_version=None` to mean "no check".

**Say what a missing file means.** `get` returns `None` when nothing is saved.
Each type decides what that means, and its GET answers to match
(ADR 0016, update of 2026-11-10):

| Types | Missing file means | GET with nothing saved | GET of a saved file |
|---|---|---|---|
| `wrong_direction`, `forbidden_zone`, `long_dwell`, `tailgating` | No rule, no detection | 404 `rule_not_found` | The file, without `saved` |
| `man_down`, `bag_handover` | The defaults | 200 with the defaults, `"saved": false` and `"version": null` | The file with `"saved": true` |

A type that uses its defaults also detects with them. For a new type whose
missing file means its defaults:

- Add it to `DEFAULTS_WHEN_MISSING` in `api/app.py`. The GET then answers the
  defaults.
- Give its defaults file a `settings` object with a `default` for each key,
  as [`config/defaults/gathering.json`](config/defaults/gathering.json) does.
  The GET reads the defaults from there.

Man down is read through its own `man_down_configuration` in
`rules/config.py`, because its runtime also needs a backend value that is
never saved per camera.

### 3. Add the route

Every type except `statistics` uses the per-type route, rule or statistical,
with no new route code:

    PUT|GET|DELETE /cameras/{camera_id}/rules/{type}

So High speed's statistical settings are in
`/cameras/{camera_id}/rules/high_speed` beside its rule: the path names the configuration, not the kind of detector, and
the events' `detector` field says which kind it is.
`/cameras/{camera_id}/statistics` serves `statistics.json` only.

Add the type to `RULE_TYPES` in `api/app.py`. Its value is either a Pydantic
model that checks the shape of the body, as `WrongWay`, `ForbiddenZone`,
`LongDwell` and `Tailgating` do, or `None` when `checked_rule` checks the
whole body, as for `man_down` and `high_speed`. The values are always checked
by `checked_rule` (section 2). The API loads the defaults of every type in
`RULE_TYPES` at start, so a missing defaults file stops the API instead of
allowing a save without limits.

**Version check** (FR-117). The PUT body may carry `version`, the version the
client loaded:

- Left out: no check.
- `null`: "I expect nothing saved".
- A string: it must match the saved version.

A mismatch answers 409 `{"error": "version_conflict", "current_version":
...}` and leaves the file unchanged.

### 4. Publish the events

All events follow
[data model 01, section 9](docs/design/01-data-model.md#9-detection-events-from-ct2-and-ct3-158)
and [ADR 0016, section 5](docs/decisions/0016-rule-configurations-per-camera-and-type.md#5-events):

- `event_id` comes from `company1.store.event_id.event_id`. Never compute it
  another way, or reloads and clips break.
- `event_time` is written as `YYYY-MM-DDThh:mm:ss.ffffffZ`.
- `config_version` is the `version` of the type's saved file, so saving one
  type never changes another type's event ids.
- Only people are evaluated: `Human` tracks, or, for a detector that reads
  frames, a track from its first `Human` observation.

Events go to `<DERIVED_DIR>/micro_event/<event_type>.<detector>.jsonl`. The
loader only loads names that match `[a-z_]+\.(rule|statistical)\.jsonl` and
logs every other name as "not a detector file name". A published line is
never removed or changed (ADR 0015, ADR 0016 section 6).

**Rule:** a rule detector runs in one of three ways, depending on what it
reads. Each reads its saved configuration with `ConfigurationStore.get` when
it evaluates, so a new version applies to what it reads next.

| Reads | Runs in | Publishes with | Example |
|---|---|---|---|
| One completed track | The watcher (`derivation/watch.py`), through `evaluate_track` in `derivation/rules.py` | The watcher's `publish` | Wrong way, `derivation/configured_wrong_way.py` |
| Frames | A process of its own beside capture, reading the frame buffer with `read_frames` (`ingestion/frame_buffer.py`, ADR 0018) | The watcher's `publish` or `published_lines` | Man down, `derivation/man_down.py`; Forbidden zone and manual Long dwell, `derivation/frame_rules.py`; Tailgating, `derivation/frame_detectors/tailgating.py` |

`evaluate_track` runs only Wrong way today. Frames are deleted after 600 s,
so the events of a detector that reads frames can't be rebuilt by a replay.
Its event file is the only copy (ADR 0018, decision 6). Staging has no frame
buffer, so `frame_rules` runs only on the lab computer.

**Statistical detector:** the detector runs inside the statistical run
(`statistics/run.py`). Its baseline is built by the existing baseline command
(`statistics/baseline.py`) with `--event-type <type>`, for example
`--event-type high_speed`. Events go to
`<event_type>.statistical.jsonl`, beside `wrong_direction.statistical.jsonl`,
`long_dwell.statistical.jsonl` and `high_speed.statistical.jsonl`. The run
keeps every version of the type's configuration file it has used, with the
record it began at, as it does for the statistics settings (ADR 0015,
decision 2). CT3 reviews merge requests that change `run.py` or
the baseline command.

### 5. Tests to copy

| What you test | Copy from |
|---|---|
| Defaults file, synced save, missing defaults stops the API | `tests/python/level2/ct3/test_ct3_configuration_store.py` |
| Rule route: save, file, 422 | `tests/python/level2/ct2/test_ct2_tailgating_save.py`, `tests/python/level2/api/test_rule_save.py` |
| Rule route: readback, 404, 204 | `tests/python/level2/api/test_rule_routes.py` |
| Version check and 409 | `tests/python/level2/ct3/test_ct3_statistics_store_and_rule_versions.py` |
| Defaults when the file is missing (200 with `"saved": false`) | `tests/python/level2/api/test_overcrowding_rule.py` |
| Pure rule detector | `tests/python/level1/ct2/test_ct2_detection.py` |
| Event fields, ids and loader | `tests/python/level2/ct2/test_ct2_rule_events.py` |
| Watcher, per camera | `tests/python/level2/ct2/test_ct2_watch.py` |
| Detector that reads frames | `tests/python/level2/ct4/test_ct4_man_down_runtime.py`, `tests/python/level2/ct1/test_ct1_frame_rules.py`, `tests/python/level1/ct2/test_ct2_tailgating_frames.py` |
| Statistical run and its event file | `tests/python/level2/ct3/test_ct3_run.py` |

Put test input in `tests/data/`, in the folder that fits it (see
[AGENTS.md](AGENTS.md), section 7).

## License

TrackLens is released under the [MIT licence](LICENSE.md). [NOTICE](NOTICE.md)
lists the third-party software it uses and their licences.
