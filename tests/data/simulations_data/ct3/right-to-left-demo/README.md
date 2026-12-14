# Camera 1 and 2 direction demonstration (#200)

Entirely fictional schema-version-1 `track_completed` records. No real camera
data, person attributes or video are used. This is a controlled demonstration
reference, not measured normal traffic at a deployment site.
CT3 agreed on 4 November 2026 to use synthetic data for the demonstration.

## Scenario

- Training: 100 distinct Human tracks in UTC storage hour `2026-11-04T08`.
  99 go right to left with small upward/downward variation; one goes left to right.
- Evaluation: two new tracks in hour `2026-11-04T09`, one in each direction.
  This later file also seals the training hour; no follower state is invented.
- Image x grows to the right. The left-going training tracks cover bins 3
  and 4 (`k=8`), on either side of the 180-degree boundary. Horizontal
  right-to-left evaluation has heading 180, bin 4; left-to-right has heading 0,
  bin 0.
- The independently specified expected counts are `[1, 0, 0, 49, 50, 0, 0, 0]`.
  At `alpha=0.02`, the horizontal right-to-left probe has bin probability 0.50
  and is not flagged; a new left-to-right track has probability 0.01 and is flagged.
  Two left-to-right training tracks out of 100 would reach 0.02 and would not
  be flagged: the detector compares strictly below alpha.
- Paths cover 0.6 normalized image units, above `d_min=0.1`. Boxes and times
  vary between tracks; all paths have five points and valid image coordinates.
- Training and evaluation IDs are distinct. Replaying training tracks does not
  generate events because the run excludes the manifest's training IDs.

`settings/1.json` retains the defaults in `config/defaults/statistics.json`,
except `dwell_enabled=false` because this demonstration supplies no Long dwell
baseline. It uses `k=8`, `alpha=0.02`, `d_min=0.1` and `n_min=50`. 100 samples
allow one rare-direction example at 1%, below the 2% threshold, while keeping
the existing minimum-sample guard. This is not a statistical accuracy claim.

Regenerate with:

```sh
python tests/data/simulations_data/ct3/right-to-left-demo/generate.py
```

The generator reads only the checked-in defaults and writes three fictional
files per camera. By default it generates cameras 1 and 2. `--cameras 2`
regenerates only camera 2; `--output <folder>` selects another output directory.
The Python function `generate(output, camera_id=1)` keeps the original camera 1
default. Two runs give identical bytes. Independent expectations are
in `tests/data/expected_results/ct3/right-to-left-demo.json`.

## Build and run on Linux

From the repository root, with the package installed in the active environment:

```sh
export CAMERA_CONFIG="$PWD/config/camera_1.json"
export DETECTOR_CONFIG_DIR="$PWD/tests/data/simulations_data/ct3/right-to-left-demo/settings"
export RULES_DIR="$PWD/data/demo-right-to-left/rules"
export BASELINE_DIR="$PWD/data/demo-right-to-left/baselines"
mkdir -p "$BASELINE_DIR/1"
python -m company1.statistics.run baseline \
  --records tests/data/simulations_data/ct3/right-to-left-demo/records \
  --camera 1 --from 2026-11-04T08 --to 2026-11-04T09 \
  --dataset camera-1-right-to-left-demo-v1 \
  --out "$BASELINE_DIR/1/direction.json"
python -m company1.statistics.run run \
  --records tests/data/simulations_data/ct3/right-to-left-demo/records \
  --out data/demo-right-to-left/derived --once
```

Use a fresh `BASELINE_DIR` and output folder for this first check. Expected:
`N=100`, and exactly one line in
`data/demo-right-to-left/derived/micro_event/wrong_direction.statistical.jsonl`
for track `00000000-0000-4000-b200-000000000102`, with probability 0.01.
A repeat run leaves that line unchanged and adds no duplicate.

The settings file is a simulation fixture. For an actual camera installation,
save the chosen settings through Admin/API and check the baseline against the
saved direction parameters. Keep demo output separate from other baseline
histories and event stores. Connecting output to the loader/API is #201.

For live passages, keep the camera view aligned with the demo: x decreasing
means right to left. The normal training bins cover headings `[135, 225)`;
other unseen direction bins also have low probability and can be flagged. It does
not implement a semantic rule that only left-to-right movement is forbidden,
or automatically learn from a new live track.

## Build and run both cameras

The scenario above applies independently to each camera: 100 training tracks,
counts `[1, 0, 0, 49, 50, 0, 0, 0]`, and one flagged reverse passage. Both
camera folders are versioned. Track UUIDs repeat across the fictional cameras;
record IDs, baseline IDs and event IDs include the camera and remain distinct.
This shared synthetic distribution does not establish the normal direction
in either real camera view. Check alignment before using it for live passages.

With the Linux environment above, from the repository root:

```sh
FIXTURE="$PWD/tests/data/simulations_data/ct3/right-to-left-demo"
DEMO="$PWD/data/demo-direction-two-cameras"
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
    --from 2026-11-04T08 --to 2026-11-04T09 \
    --dataset "camera-$camera-right-to-left-demo-v1" \
    --out "$BASELINE_DIR/$camera/direction.json"
done
python -m company1.statistics.run run \
  --records "$FIXTURE/records" --out "$DEMO/derived" --once
```

Use a fresh demo directory initially. Each baseline has its own adjacent
`direction.manifest.json`, camera ID and dataset ID. Expect exactly two
Wrong direction events, one per camera, each with probability 0.01. Repeating
the run preserves both events without duplicates. Long dwell is off in this
isolated scenario. See the deployment guide's
[combined two-camera setup](../../../../../docs/deployment/README.md#demo-baselines-for-both-cameras)
to enable both detectors together.
