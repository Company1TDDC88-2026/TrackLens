# Nightly: quality measurements

Report-only measurements on `main`, run by the nightly pipeline (`scripts/nightly.yml`).
They record values with the `nightly_metric` fixture instead of asserting targets,
so they never gate a merge. Each folder is one suite and one matrix entry.
They run only with `--run-nightly`.

`nightly_metric(name, value, unit=, target=, met=, requirement=, goal=)` records
one measurement; `met=None` means it is shown for trend only. Optional arguments
for the status page (#1073):

- `group`: the row title shared by one requirement's measurements, e.g.
  "Clip latency".
- `what`: one or two sentences on what the value shows (up to 400 characters).
- `why`: for measurements without a target, why it is measured. The (i) button
  then shows "What it shows" and "Why it is measured".

The fixture also records the test's W-T ID (`wt`) from its name. Only
measurements whose `requirement` names an NFR are shown on the status page,
and those in a "Detection quality · …" or "Statistical quality · …" group
(#1199), whose names must start with their detector.
The (i) button in a row's header shows the NFR's statement from the system
specification (#1191); it is not recorded by `nightly_metric`.

## Stress

The `stress` suite (#1195) shows how far each load dimension scales and which
check gives way first; NFR-004 has no capacity target, so every value has
`met=None`. Each dimension has its own row group, "Stress · <dimension>",
with only the ramp's limit (#1302). Each name starts with the dimension, e.g.
"Cameras: highest level held", because the report's history keeps a night's
values by suite and name only:

- "<dimension>: highest level held": the highest level whose step broke
  nothing. Empty when even the base level broke.
- "<dimension>: first level broken": the level that broke. Its explanation
  names what broke it (dropped updates, notification latency, clip latency,
  schedule lag, or replay failed). Missing when every level held.
- "<dimension>: first level not run (time budget)": the job ran short of time.

Each ramp is adaptive (#1304). It first checks its base level (1x, 1 camera,
0.2 tracks/s, 1 fps, 1 user) in a 30 s step; if that breaks, the ramp stops,
and if its replay fails, the test fails. It then tests at most 3 levels, 90 s
each, one unit apart (1, or 0.1 for tracks per second; `UNIT` in
`tests/ci/stress.py`), next to the limit of earlier nights:

- After a night that broke, it starts one unit below the median first level
  broken of the last 3 nights that had one (the lower of two), and goes up
  until a level breaks. Broke at 8 cameras: 7, 8, 9.
- If the start level breaks, it steps down one unit at a time until a level
  holds, never down to the base level.
- After a night that held every level it tested, it starts one unit below that
  night's highest level held, so the window climbs until it finds the limit.

The earlier nights come from the nightly report's history as the status page
last published it: the stress job reads the last successful
`deploy-status-pages` job's `restore-summary.json` through the GitLab API, as
the status publication does (`DEPLOY_STATUS_READ_TOKEN`, or the job token).
Without a usable night (the first run, no publication, the API or token not
available as on a branch run, an invalid report, or no result for the
dimension) the ramp goes up through the fixed levels in `DIMENSIONS` as before.
The job log and each value's explanation name the levels' source, for
example "Fixed levels: no usable previous night (no status page published
yet)." The levels differ from night to night, but "highest level held" stays
comparable.

A drop in a highest level held after a commit is the signal to look at. Each
step's measurements (dropped updates, notification and clip latency p95 and
max, schedule lag) are in `deploy-metrics.json` and its logs beside it, in the
job's artifacts under `reports/stress/<dimension>-<level>/`. They are not in
the nightly report, which allows 300 measurements in all (#1307). A suite
that would take a night over that limit is left out of the report and shown as
"Too many measurements"; the other suites are still published.

Two limits of what is measured:

- Notification time is when a simulated UI user's poll of `GET /events/feed`
  first answers the event, and clip time when its clip can be fetched: what
  the API delivers, without the browser's drawing.
- Replay speed shortens every duration and raises every rate together. Above
  speed 1, Man down's lying time shrinks too, so fewer frame events may fire;
  the break rule does not count detector events.

## Detection

The `detection` suite (#1197) shows how well the rule and frame detectors
find what they should. Each detector runs offline over temporary folders
(`detection/runner.py`): frames through the frame rules runtime's `step()`,
completed tracks through the records follower and the Wrong way watcher.
There is no database and no staging. Statistical detectors on completed
tracks are measured by the `statistical` suite.

- **Scenarios** (W-T 49-QA-28): the labelled scenarios of the team's tests,
  listed in `tests/data/expected_results/nightly/detection-scenarios.json`
  with their input, expected events and detectors. Each runs from start to
  end; cases that restart, save a rule or prune frames between frames are
  left out. Every value except false alarms and misses should stay at its
  best: a drop means a commit changed what a detector finds.
- **Synthetic site** (W-T 49-QA-29): the seeded site (#1196), seed 1, as
  one stream: a normal day, then a day with every anomaly type once an hour
  at size 2.0. The rules are saved at the site's true thresholds
  (`distributions.json`): Long dwell at the p98 duration in whole seconds,
  High speed for people at the p98 speed, the forbidden rows, and Man down
  and Gathering at their defaults. Overcrowding and Gathering learn from
  the normal day. Every event of the normal day is a false alarm; with
  thresholds at p98, about 2 % of people (more for Long dwell, whose limit
  is rounded) are expected to be above them. Wrong-way walkers are not
  scored: at size 2.0 they still walk the walkway's way, which the
  cell-based Wrong way rule cannot see.

An event matches an expected one when `camera_id`, `object_track_id`,
`event_type` and `detector` are equal (`detection/scoring.py`). Gathering
and Overcrowding events match on camera, type and detector, with the event
time inside the labelled window widened by 5 s on each side. Each expected
and each found event is used once at most.

Each detector has its own row group, "Detection quality · <event type>
(<detector>)", with hits, false alarms, misses, precision (hits over
published events) and recall (hits over expected events) per source. Each
name starts with the detector, e.g. "long_dwell (rule), Synthetic site,
anomaly day: recall", because the report's history keeps a night's values by
suite and name only (#1199). Every value has `met=None`: no
requirement sets a detection rate. An empty precision or recall means there
was nothing to divide by. W-T 49-QA-30–32 check the matching and counting.

## Statistical quality

The `statistical` suite (#1198) shows how often each statistical detector
raises a false alarm on normal data and, when the rate is wrong, whether the
cause is the baseline, the code, or the data and settings. It reuses the
detection suite's `runner.py`, `scoring.py` and site helpers. The seeded site
(#1196) draws every person from known laws, so the true thresholds can be
calculated (`statistical/truth.py`). Every detector keeps its default
settings and percentile. No live or committed baseline is used.

Each seed is 8 normal days: days 1–7 train in temporary folders, and day 8
is held out.

- **A, learning:** the thresholds learned from days 1–7 against the
  calculated ones, as the largest relative difference over the hours with
  enough samples (Wrong way: over the direction bins, and the flagged bins
  must be the same). More than 5 % off points at the baseline-building code.
  A count threshold (Overcrowding, Camera obstruction, Gathering) can only be
  whole numbers, so instead it must be one the hour's samples could give by
  chance: the calculated threshold at both ends of the 99 % binomial interval
  of the percentile rank, with the 1 % split over the 24 hours.
- **B, true baseline:** day 8 is scored against baselines written from the
  true laws. Wrong way, Long dwell and High speed get baseline files.
  Overcrowding, Camera obstruction and Gathering get the adapter's state file,
  the one a restart restores from. A count outside the 99 % binomial interval
  around the designed rate points at the scoring code.
- **C, end to end:** day 8 is scored against the baselines learned in A, with
  B's rule. If only C fails, the cause is the data or settings, such as too
  few samples an hour or `n_min`, not code.
- **Recall:** day 8 of three more 8-day runs, with every injectable type at
  sizes 1.5, 2.0 and 3.0, is scored against the learned baselines.

The units B and C count in:

- Wrong way: Human tracks moving at least `d_min`. Its designed rate is the
  true share of the bins under `alpha`, about 0.
- Long dwell: Human tracks with two or more positions. Designed rate 2 %.
- High speed: Human tracks with a sustained speed sample. Designed rate 5 %.
- Overcrowding: ready 10 s intervals, counting the high ones, because an
  event needs two high intervals in a row.
- Camera obstruction: ready healthy 60 s windows, counting the empty ones,
  because an episode needs three in a row.
- Gathering: confirmed groups of at least `n_min_group` people.
- Sudden scatter: its events on the held-out day, with no designed rate.

### Running the suite

`SEED=1 python -m pytest tests/python/nightly/statistical --run-nightly` runs
one seed in about 90 min locally (over 120 min on the CI runner) and needs about 5 GB of temporary space. Without
`SEED`, it runs seed 1. A comma list, such as `SEED=1,2`, runs several seeds.
W-T 49-QA-35 writes each seed's values to
`reports/nightly/statistical-seed-<seed>.json`. W-T 49-QA-36 pools every seed
file in that folder into the report. Delete old seed files first, or they are
pooled too.

In CI, `nightly-statistical` runs seeds 1, 2 and 3 as a matrix, with a
120 min timeout each, and `nightly-statistical-pool` then records the rows.
The seed files are in the jobs' artifacts.

A seed runs in phases: generate, train frame detectors, train detectors on
tracks, then the parts A, C, B and recall at each size (#1308). Each phase
prints `statistical seed <n>: <phase> <s> s` when it ends (CI runs pytest with
`-s`, so the job log shows it live) and adds its seconds to the seed file
under `"seconds"`. The seed file is written at the start and after every
phase. Its `"missing"` lists each part with no values yet and why:

- `not run`: the job stopped before the part finished, such as a timeout.
- `time budget`: the part did not start, because less time was left than the
  longest part so far took. `STATISTICAL_BUDGET_S` sets the budget (6000 s in
  CI, no limit by default), counted from the start of 49-QA-35.

49-QA-36 pools the parts each seed has. A check no seed measured is recorded
as not measured. Every row's explanation ends with "Missing: …", naming each
seed in `SEED` without a file and each missing part. The pool job sets
`SEED=1,2,3` for that. A seed file from before #1308 has no `"missing"` and is
pooled as complete.

### Reading the report

Each detector has a row group, "Statistical quality · <detector>". Each name
starts with the detector, because the report's history keeps a night's
values by suite and name only. The rows are:

- "A: learned vs calculated": the worst seed, in %.
- "B: false alarms, true baseline" and "C: false alarms, learned baseline":
  the counts summed over the seeds. The target holds the designed count, the
  units and the 99 % interval.
- "recall at size <size>": hits over injected anomalies, summed over the
  seeds.
- "likely cause": the cause from A, B and C over the seeds, in the target.
  Its explanation lists the cause per seed.

The cause is "baseline-building code" when A fails, "scoring code" when B
fails, "data or settings" when only C fails, and otherwise "none". A check
that isn't available counts as passed. Every value has `met=None`.

The interval assumes independent units. Overcrowding intervals and
Camera obstruction windows follow each other, because people stay in view
longer than one interval, so their counts vary more than the interval allows.

### Rows that are left out

- **Sudden scatter:** no A or B. Its samples (scatter speeds) have no law
  the site sets, so only C and the cause are recorded.
- **Sudden scatter and Camera obstruction:** no recall. The
  generator can't inject them.
- **Gathering on tracks:** not measured. Gathering runs on frames only since
  #1214.

### Expected readings, not faults

- **Wrong way recall about 0.** Wrong-way walkers at sizes 1.5 to 3.0 head
  17–35° off the walkway, inside the normal 45° direction bin.
- **Gathering A or B can point at code when the data is the cause.**
  Gathering may count strangers who stand near each other as one group, so
  the sizes it sees are larger than the walking groups' law (1 + Poisson)
  that its true baseline is written from.
- **Gathering A not available.** A night where no hour reaches
  `n_min_baseline` groups shows Gathering A as not available.
- **Check B depends on internal formats.** It writes the adapters' internal
  state formats, so it breaks if an owner changes them.
