# Legacy Sudden scatter files (#1221)

All IDs, cameras, settings, events and baseline samples are fictional.
`cursor.json` represents the retired statistical-run cursor, including pending
events and reported origins for a listed camera (7) and an unlisted one (99).
`events.jsonl` is an already published completed-track event. `baselines/`
contains its committed track baseline, matching SHA-256 manifest, history and
settings files. Removal tests copy these into temporary directories and check
that the run leaves the Scatter artifacts and published bytes unchanged,
ignores pending track events and still advances the other detectors' cursor.
The API can still read the track baseline until #1222.
