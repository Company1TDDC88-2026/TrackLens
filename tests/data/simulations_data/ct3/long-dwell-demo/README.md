# Camera 1 and 2 Long dwell demonstration (#418)

Entirely fictional schema-version-1 `track_completed` records. No real camera
data, person attributes or video are used. This is a controlled demonstration
reference for statistical Long dwell, not measured normal traffic at a
deployment site. It sits beside the direction demo in
[`../right-to-left-demo/`](../right-to-left-demo/README.md) (#200).

## Scenario

The feature is the time in camera view, `end_time - start_time` of a completed
track, scored against the stays of the same local hour and its neighbours
(data model 02, section 2.9).

- **Training**: local day 2026-11-02 in `Europe/Stockholm` (CET, UTC+1).
  Every local hour holds 100 Human tracks lasting exactly 1.00, 1.05, ..., 5.95 s,
  one every 30 s. That is 2,400 tracks in the UTC storage hours `2026-11-01T23`
  to `2026-11-02T22`, so the build range is `[2026-11-01T23, 2026-11-02T23)`.
  Track ids are `00000000-0000-4000-b418-000000000001` to `...002400`.
- **Evaluation**: six new tracks (`...-a418-000000000001` to `...006`).
  - `2026-11-03T13.jsonl`: 3.5, 5.85 and 10 s stays starting at local 14:10, 14:20
    and 14:30 (hours pooled 13, 14, 15).
  - `2026-11-03T23.jsonl`: the same three stays starting at local 00:10, 00:20 and
    00:30 on 2026-11-04 (hours pooled 23, 0, 1).
  - These later files seal every training hour, and the run excludes the
    manifest's training record ids.
- **Live**: `live/` holds three more stays (`...007` to `...009`). The automated
  live-settings tests append them, one by one, to the latest file
  `2026-11-03T23.jsonl`:

  | File | Local start | Stay |
  | --- | --- | --- |
  | `stay-5_85s.jsonl` | 00:40 | 5.85 s |
  | `stay-10s-while-off.jsonl` | 00:45 | 10 s |
  | `stay-10s-after-on.jsonl` | 00:50 | 10 s |

- Every track has three positions and valid normalized boxes, and the person
  stands nearly still. Record ids are derived as the normaliser does (ADR 0009).

Because every hour has the same durations, the pool for any local start hour
holds 300 stays (also at midnight) with median 3.475 s, and no all-day
fallback is needed (`n_min=50`). Ranks count ties as half:

| Stay | Rank | Event at 0.98 | Event at 0.95 |
| --- | --- | --- | --- |
| 3.5 s | 151.5 / 300 = 0.505 | no | no |
| 5.85 s | 292.5 / 300 = 0.975 | no | yes |
| 10 s | 300 / 300 = 1.0 | yes | yes |

The 10 s stay is a statistical comparison with this synthetic baseline, not a
fixed 10-second rule. This distribution is chosen for the demo; it is not a
claim that real traffic is the same at every hour.

`settings/1.json` keeps the defaults in `config/defaults/statistics.json`
(`dwell_enabled=true`, `dwell_percentile=0.98`, `dwell_neighbour_hours=1`,
`n_min=50`, `learning_enabled=false`, `timezone=Europe/Stockholm`) except
`direction_enabled=false`, because this demo has no direction baseline. The
direction parameters are unchanged, so the combined installation with #200
needs only `direction_enabled=true` (see the deployment guide).

Regenerate with:

```sh
python tests/data/simulations_data/ct3/long-dwell-demo/generate.py
```

The generator reads only the checked-in defaults. By default it writes cameras
1 and 2; `--cameras 2` selects only camera 2 and `--output <folder>` selects
another output directory. It replaces the selected camera's generated files
without removing another camera's files. `generate(output, camera_id=1)` keeps
the original Python function's camera 1 default. Two runs give identical bytes. Independent
expectations are in `tests/data/expected_results/ct3/long-dwell-demo.json`;
tests 45-33 to 45-42 check them.

## Build and run on Linux or WSL

Prerequisites: Python 3.12 with `venv` (on Ubuntu/WSL, `sudo apt install
python3.12 python3.12-venv`) and a clone of the repository. Then, from the
repository root:

```sh
python3.12 -m venv .venv && . .venv/bin/activate
python -m pip install -e '.[capture,test]'
```

Use absolute paths. The demo writes only under `data/demo-long-dwell/`, which Git
ignores, and copies the settings there so that a later save never changes this
fixture:

```sh
FIXTURE="$PWD/tests/data/simulations_data/ct3/long-dwell-demo"
DEMO="$PWD/data/demo-long-dwell"
export CAMERA_CONFIG="$PWD/config/camera_1.json"
export DETECTOR_CONFIG_DIR="$DEMO/statistics"
export RULES_DIR="$DEMO/rules"
export BASELINE_DIR="$DEMO/baselines"
test -f "$FIXTURE/generate.py" && test -f "$CAMERA_CONFIG" && echo "paths ok"
python -c "import company1; print(company1.__file__)"   # the environment is active
mkdir -p "$DETECTOR_CONFIG_DIR" "$BASELINE_DIR/1"
cp "$FIXTURE/settings/1.json" "$DETECTOR_CONFIG_DIR/1.json"
python -m company1.statistics.run baseline \
  --records "$FIXTURE/records" --camera 1 \
  --from 2026-11-01T23 --to 2026-11-02T23 \
  --dataset camera-1-long-dwell-demo-v1 \
  --out "$BASELINE_DIR/1/track_duration_s.hourly.json" \
  --event-type long_dwell
```

Use a fresh `data/demo-long-dwell/` for the first check. The command writes
`track_duration_s.hourly.json` and `track_duration_s.hourly.manifest.json`, and
prints the baseline id. Validate the pair with the run's own checks:

```sh
python - "$BASELINE_DIR/1/track_duration_s.hourly.json" \
  "$DETECTOR_CONFIG_DIR/1.json" <<'PY'
import sys
from company1.statistics.settings import load_statistics_settings
from company1.statistics.baseline import checked_dwell_baseline, checked_manifest

path, settings = sys.argv[1:]
config = load_statistics_settings(settings)
baseline, training_ids = checked_dwell_baseline(path, 1, config)
manifest = checked_manifest(path)
print(f"baseline={baseline.id} N={baseline.n} timezone={baseline.timezone}")
print(f"per hour={sorted(set(baseline.counts))} training records={len(training_ids)}")
print(f"dataset={manifest['dataset_id']} hours={manifest['hours'][0]}..{manifest['hours'][-1]}")
PY
```

Expected: `N=2400`, `per hour=[100]`, `timezone=Europe/Stockholm`, 2,400
training records, dataset `camera-1-long-dwell-demo-v1`, hours `2026-11-01T23`
to `2026-11-02T22`. The id is a checksum of the content; the build on
5 November 2026 gave `9dd25461fc65de93`. Rebuilding from the same files in another
clean folder gives the same baseline and manifest bytes.

Replay the evaluation stays:

```sh
python -m company1.statistics.run run \
  --records "$FIXTURE/records" --out "$DEMO/derived" --once
python - "$DEMO/derived/micro_event/long_dwell.statistical.jsonl" <<'PY'
import json, sys
for line in open(sys.argv[1]):
    event = json.loads(line)
    anomaly = event["anomaly"]
    print(event["object_track_id"], anomaly["value"], anomaly["percentile_rank"],
          anomaly["baseline_sample_count"], anomaly["hours_pooled"],
          anomaly["fallback_applied"], anomaly["baseline_id"])
    print("  ", anomaly["reason"])
PY
```

Expected: exactly two lines in `micro_event/long_dwell.statistical.jsonl`, for
`00000000-0000-4000-a418-000000000003` (14:30) and `...006` (00:30), each 10 s,
rank 1.0, 300 samples, hours `[13, 14, 15]` and `[23, 0, 1]`, and no fallback.
The reason reads, for example, "Stayed 10 s from 14:30. 100% of the 300 stays
between 13:00 and 16:00 were shorter; a typical stay is 3.5 s."
`wrong_direction.statistical.jsonl` stays empty. A repeat run leaves the file
unchanged and adds no duplicate.

The generated baseline, manifest and history can be reused for later demos.
Build again only after you change the records or the time zone (a different
time zone needs a rebuilt baseline). No startup script is needed.

To install the pair for the real process, or together with the #200 direction
baseline, and for the camera/UI checklist, see
[the deployment guide](../../../../../docs/deployment/README.md#camera-1-long-dwell-demo-418).

## Build and run both cameras

Both cameras have the same independent synthetic scenario: 2,400 training
stays, 100 per local hour, and two flagged 10 s evaluation stays each at 0.98.
Their records live in `records/1/` and `records/2/`, with settings in
`settings/1.json` and `settings/2.json`. Camera 1's existing live probes stay
in `live/`; camera 2's are in `live/2/`. Track UUIDs repeat across cameras,
while record, baseline and event identities remain camera-specific.

With the Linux environment above, from the repository root:

```sh
FIXTURE="$PWD/tests/data/simulations_data/ct3/long-dwell-demo"
DEMO="$PWD/data/demo-dwell-two-cameras"
export CAMERA_CONFIG="$PWD/config/camera_1.json,$PWD/config/camera_2.json"
export DETECTOR_CONFIG_DIR="$DEMO/statistics"
export RULES_DIR="$DEMO/rules"
export BASELINE_DIR="$DEMO/baselines"
mkdir -p "$DETECTOR_CONFIG_DIR"
for camera in 1 2; do
  mkdir -p "$BASELINE_DIR/$camera"
  cp "$FIXTURE/settings/$camera.json" "$DETECTOR_CONFIG_DIR/$camera.json"
  python -m company1.statistics.run baseline \
    --records "$FIXTURE/records" --camera "$camera" \
    --from 2026-11-01T23 --to 2026-11-02T23 \
    --dataset "camera-$camera-long-dwell-demo-v1" \
    --out "$BASELINE_DIR/$camera/track_duration_s.hourly.json" \
    --event-type long_dwell
done
python -m company1.statistics.run run \
  --records "$FIXTURE/records" --out "$DEMO/derived" --once
```

Use a fresh demo directory initially. Expect four Long dwell events, two per
camera, all with duration 10 s, rank 1.0 and 300 compared samples. Direction
is off in this isolated scenario. A repeat run adds no duplicates.
The adjacent manifests must identify the corresponding camera and 2,400
training records. Copying camera 1's pair into camera 2's directory is invalid.
For both detectors together, follow the
[combined two-camera setup](../../../../../docs/deployment/README.md#demo-baselines-for-both-cameras).
