# Ten-minute hallway stream

Fictional single-camera metadata for the nightly `performance` suite (#661,
NFR-004). It is the team's stand-in for "the agreed single-camera test stream":
no camera recording is read, and the same files are written on every run.

```sh
python tests/data/simulations_data/nightly/ten-minute-hallway/generate.py --out DIR
```

writes:

| File | Contents |
|---|---|
| `stream.jsonl` | 120 `object_track` messages, the same JSON-RPC format as `samples_data/derivation/hallway-3-away-3-toward.jsonl` |
| `expected-events.json` | The 30 wrong-way events, in the format of `expected_results/replay/hallway-rule-events.json` |
| `camera-1.json` | The camera config: `samples_data/replay/camera.json` |

## Load options

The nightly stress test (#1195) raises one load dimension at a time (#1193):

```sh
python tests/data/simulations_data/nightly/ten-minute-hallway/generate.py --out DIR \
    --tracks-per-s 2 --cameras 4 --run-s 300
```

| Option | Default | Effect |
|---|---|---|
| `--tracks-per-s` | 0.2 | A track starts every `1 / tracks-per-s` s on every camera. Faster rates overlap tracks. |
| `--cameras` | 1 | One stream per camera. Camera 1 keeps `stream.jsonl` and host `hallway-camera.invalid`; camera N (2, 3, ...) gets `stream-N.jsonl`, `camera_id` N and host `hallway-camera-N.invalid`. Track ids carry the camera, so they are unique across cameras. |
| `--run-s` | 600 | Seconds of camera time: every track that arrives before `run-s` is written. |

Every camera gets a `camera-<id>.json` (the replay camera with its id and host);
pass them to `CAMERA_CONFIG` as a comma-separated list. `expected-events.json`
holds the events of every camera, camera by camera, each with its `camera_id`
and the version of the hallway rule saved under that camera. Every 4th track
per camera is still wrong way. Zero, negative, non-numeric and infinite values,
and a `--run-s` of 4.3 s or less (shorter than one track), exit with code 2 and
a message. With no options the stream and events are byte for byte the ones
the performance suite replays (W-T 49-QA-1); W-T 49-QA-2–4 check the options.

The files are not committed (about 0.6 MB at the defaults). The nightly suite and the Level 1
check (W-T 46-458, 46-459) generate them into a temporary directory.

## The stream

- 600 s of camera time on 2026-09-25 (the date `tests/ci/deploy.py` shifts).
- One Human track ends every 5 s and arrives 0.3 s later: 120 tracks, arriving
  over 595 s, so a 600 s replay at speed 1 supplies all of them.
- Each track lasts 4 s with a path point every 0.1 s and an upright box
  (0.12 x 0.30) that moves 0.02 per point between box centre x 0.10 and 0.90.
  Tracks use the three rows of the replay rule's grid in turn.
- Every 4th track (track 3, 7, 11, ...) walks left to right, from column 1 to
  column 3 of `samples_data/replay/hallway-rule.json`: 30 wrong-way events.
  The other 90 walk right to left and give no event.

## Expected events

The generator works out each event from the stream's own geometry, not from the
detector: the first path point whose box centre reaches column 3 after visiting
column 1, with that point's time and box. The event id uses the shared
`company1.store.event_id` helper, and `config_version` is the version the rule
store gives the saved hallway rule. W-T 46-459 checks that the watcher derives
exactly these events and no others.
