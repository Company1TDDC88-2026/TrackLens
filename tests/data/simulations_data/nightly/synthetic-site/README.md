# Synthetic site

Seeded, fictional metadata of people walking past fictional cameras, for the
nightly detection, statistics and stress tests (#1196). Normal behaviour is
drawn from fixed distributions with known parameters, and every injected
anomaly is labelled, so a detector's events can be scored against the truth.
No camera recording is read and nothing generated is committed.

```sh
python tests/data/simulations_data/nightly/synthetic-site/generate.py --out DIR \
    [--seed 1] [--cameras 1] [--people-per-min 6] [--days 1] [--frame-rate 10] \
    [--inject none | TYPE:SIZE,TYPE:SIZE,...]
```

| Option | Default | Effect |
|---|---|---|
| `--seed` | 1 | Any whole number. The same seed and options give byte-identical files. |
| `--cameras` | 1 | Cameras 1 to N, each with its own people. |
| `--people-per-min` | 6 | Mean arrivals per minute and camera (people, not groups). |
| `--days` | 1 | Length of the run from 2026-10-05 00:00 UTC. Fractions work: `0.1` is 2.4 h. |
| `--frame-rate` | 10 | Frames per second, and path points per second of each track. |
| `--inject` | `none` | Anomalies to add, e.g. `long_dwell:2.0,high_speed:1.5`. Each type once at most. |

Zero, negative, non-numeric and infinite values, an unknown or repeated
anomaly type, an anomaly that does not fit in the image or the run, and an
`--out` that is not empty exit with code 2 and a message.

## Output

| Path | Contents |
|---|---|
| `raw/<host>/com.axis.scene.object_track.v1/<YYYY-MM-DDTHH>.jsonl` | One `object_track` per person, in the raw store's layout (hour of arrival, 0.3 s after the track's end) |
| `frames/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl` | One `frame.v1` message per tick, empty frames included, in the frame buffer's 10 s files (arrival 0.1 s after `frame_time`) |
| `camera-<id>.json` | Camera config: host `synthetic-site-<id>.invalid`, both topics, image 1280 x 720 |
| `distributions.json` | The parameters below, the true thresholds they give, the walkway and the forbidden zone |
| `labels.json` | Every injected anomaly; `[]` with `--inject none` |

A track's `parts[0].object_track_id` is the id its frames use. Its path has
one point per frame, with the same times and boxes, and the frame after its
end carries a `TrackEnded` track event. Pass the `camera-<id>.json` files to
`CAMERA_CONFIG` as a comma-separated list, `raw/` as `RAW_DIR` and `frames/`
as `FRAMES_DIR`. The dates are in the past and the detectors time by
`frame_time`, so many days replay in seconds. Do not run frame capture on
`frames/`: it would prune the files by their names.

Size and time per camera-day (measured on a laptop): about 540 MB and 15 s at
10 Hz. Both grow with `--frame-rate`, `--people-per-min` and `--days`, and
memory stays below 100 MB.

## Normal behaviour

People arrive in groups as a Poisson process. A group has
`1 + Poisson(0.3)` people who walk one behind the other (0.06 apart) and share
one draw of each distribution except the box ratio:

| Quantity | Distribution | True threshold in `distributions.json` |
|---|---|---|
| Track duration (s) | log-normal, mu ln 10, sigma 0.5 | p98 |
| Walking speed (box heights per s, as `company1.derivation.high_speed` measures it) | normal 0.7, sd 0.1 | p98 |
| Heading deviation from the walkway (degrees; 0 = right) | normal 0, sd 5 | p98 of the absolute value |
| Sideways offset from the walkway's centre line (image heights) | normal 0, sd 0.03 | p98 of the absolute value |
| Box height / width in pixels (per person) | normal 2.5, sd 0.2 | p2 (man down is the low tail) |
| Group size | 1 + Poisson(0.3) | p98 |
| People in view | M/G/inf: the groups in view are Poisson | p98 |

Each person's box has area 0.01, so the ratio sets its height and width. A
person walks along the walkway (centre y 0.7, 0.8 long, shorter where the
image ends) at their speed, then stands still until their duration ends, so
the duration and the speed both keep their distribution. Track times are on
frame ticks, so a duration is rounded to the nearest frame.

The forbidden zone is the rows of a 10 x 10 grid above every normal box centre
at the 98th percentile: the offset band and the tilt of a p98 heading at the
end of a walk. With these parameters that is rows 0 to 4.

## Anomalies

`--inject` adds each listed type once per whole hour of the run, per camera,
at a seeded time in that type's seventh of the hour. The size is a multiple
of the true threshold. Everything not injected is a normal draw, and injected
walkers keep to the centre line and the walkway's heading unless their
anomaly moves them off it. Injection uses its own random stream, so the normal
people are the same with and without `--inject`.

| Type | Injected `value` |
|---|---|
| `wrong_way` | heading deviation = size x p98 (at most 180), to a seeded side |
| `long_dwell` | duration = size x p98 |
| `high_speed` | speed = size x p98 |
| `forbidden_zone` | offset towards the top of the image = size x p98 |
| `man_down` | 5 s upright, then 30 s lying with ratio = p2 / size |
| `gathering` | ceil(size x p98 group size) people standing 0.03 from one point for 60 s |
| `overcrowding` | ceil(size x p98 people in view) extra people standing 0.15 apart for 60 s (at most 15) |

Each entry of `labels.json` is
`{camera_id, type, size, value, track_ids, start, end}`: the injected tracks
and the time from the first one's start to the last one's end. It is written
from what was injected, never from detector settings or thresholds. Whether a
detector should fire at a given size depends on its own settings; that
comparison is the job of the nightly suites.

W-T 49-QA-5–9 (`tests/python/level1/verification/test_synthetic_site.py`)
check determinism, the formats, the distributions and the labels.
