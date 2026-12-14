# Statistical memory component scenario (#1244)

`generate.py` derives fictional payloads from the existing CT3 fixtures. It
adds synthetic padding and distinct record/event IDs; it contains no camera
recording or production data. Generated files belong in temporary directories,
not git. Parameters and regression allocation budgets are in `scenario.json`.

From the repository root, with the installed project environment:

```sh
.venv/bin/python tests/data/simulations_data/ct3/memory/profile.py /tmp/tracklens-1244-profile
```

The parent starts a fresh process for each event count. Each child generates
its inputs before measuring and records:

- event-file startup retained and peak Python allocations;
- additional peak allocation while atomically republishing the same bytes;
- peak allocation before the records reader yields its first record;
- direction/dwell rebuild peak and sample counts;
- a restored-history metadata case for all three active event types, including
  High speed episode suppression with distinct track IDs;
- process maximum RSS, elapsed component time and production-source hashes.

Each event count has its own JSON file in the supplied output directory. RSS
is normalized to bytes on macOS and Linux. It is the process lifetime maximum,
including fixture generation/imports and diagnostic bookkeeping, and is not
equivalent to container memory. Python allocations use `tracemalloc`. Compare
components individually; their peaks occur at different times and must not be
added as a runtime peak.

The 10,000-event history is 29,950,000 bytes. Event payloads alternate between
cameras 1 and 2. The record-reader and rebuild measurements use camera 1 and
the existing seven-day learning configuration, with all generated records in
one storage hour. These are isolated component cases: they do not simulate
seven populated days, concurrent rebuilds, full operator notification latency
or the required 72-hour staging observation.

For the before measurement, run this same harness and fixtures with
`PYTHONPATH` pointing to an export of `src/main/python` from baseline commit
`e2bf8361`. Use separate output directories and retain the source hashes with
the results. The deployment guide records the before/after comparison.

The regression tests cover reader allocation, snapshot-copy allocation,
collectibility and reloading of historical baseline contexts, streamed learning,
batched loading, late invalid snapshots, and replacement between loader passes.
Record-ID tests cover two-file retention, old flat-list migration, restart
duplicates after a settings change, and an actual follower checkpoint failure
over an hour boundary. The last case confirms repeats land in the current or
next records file under the normal input/clock contract.

Per the architect's 1 December decision, published event IDs/order maps and High
speed episodes remain as they are; their bytes per event are measured instead
of claiming constant lifetime memory. `per-event.json` records incremental
publisher bytes per event, additional bytes per High speed event, collection
breakdowns, and explicitly unknown staging rates/forecast. The metadata case
loads JSON history before the event files, so independently loaded history
keys/positions are counted. The object-size breakdown attributes shared objects
once; its diagnostic visited set runs outside the traced measurement.

No index is implemented under #1244 or before 10 December 2026. The deployment
guide contains the follow-up proposal, growth formula and operational evidence
still needed for the 72-hour observation. A short quiet interval is not a
zero-growth guarantee. Staging's real event rate and post-change container
peak must be collected before claiming how many days remain under 448Mi.
