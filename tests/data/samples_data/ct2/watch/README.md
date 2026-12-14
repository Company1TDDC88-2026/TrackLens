# Live watcher records (#172)

`cases.json` contains fictional camera configuration, a saved 3×3 A-to-B rule,
three valid schema-v1 completed records and their raw messages, the current
host-bearing raw byte-offset checkpoint, and an ingestion checkpoint fixture.
The tracks are A→B, B→A, and a later-arriving A→B track with older scene times.
Record IDs follow the schema-v1 normaliser hash convention. No credentials,
video or real camera recording is included.

The tests write these records into temporary append-only hourly files and use
real `read_records`, `ConfigurationStore`, and configured detection. Spies
observe processing and delegate to those implementations. CLI invocations reload
the watcher, retaining only filesystem progress, then restore its imports after
each test. `RECORDS_DIR` selects input; `RAW_DIR` points at an unavailable archive.
The follower accounting check also reuses the fictional CT1 missing-path input.

W-T 41-244–245 cover the Level 2 boundary. They do not verify physical-camera
capture, ten-minute NFR-004 capacity, rejection health reporting, event storage,
API delivery or UI notification. Old hostless checkpoints already produce the
new-output/replay instruction; 41-252 targets the current host-bearing format.
Schema v1 is the selected version; a v2 folder verifies isolation without
prescribing a new CLI flag. Persisted watcher state format is unspecified.
