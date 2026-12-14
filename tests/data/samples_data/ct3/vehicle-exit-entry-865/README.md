# Vehicle exit/entry output and reset fixtures (#865)

All cameras, UUIDs and metadata are fictional. Each square image is 1024 by
1024, so the centre-to-centre diagonal distance has no aspect-ratio ambiguity.
Every raw `frame.v1` message in `frames.jsonl` is normalised before the adapter
is located. `scenarios.json` records phase lengths and named overrides.

`payload-exit` and `payload-entry` cover case 17. The person's first and last
boxes differ, and publication time differs from observation time. Expected
events in `tests/data/expected_results/ct3/vehicle-exit-entry-865/events.json`
contain the required payload fields. Tests derive schema version from the
matching normalised frame, version from the supplied configuration and event
ID with the shared `company1.store.event_id.event_id` function. Distance allows
one micro image unit for representations that round the Euclidean result.

`defaults/base/vehicle_exit_entry.json` follows #861's shared defaults format.
`reordered` changes outer and inner key order plus whitespace only;
`changed-value` changes one default; `changed-metadata` changes one allowed
bound while keeping every default unchanged. The full object is hashed using
`json.dumps(defaults, sort_keys=True).encode()`, then SHA-256's first 16 hex
characters, as #865 D3 specifies. These are test files, independent of whether
#861's shipped defaults file is present on main yet.

Case 14 uses explicit `reset(1, cause)` for all three public causes. The
`backward` phases step back in frame time; other phases move forward. Only
`config_version` changes camera 1's supplied version after reset. The
nonzero synthetic process versions also expose a hard-coded event version.

- `reset-vehicles`: stopped vehicles must be forgotten before an absent-car
  person appears. No-reset controls can still use the remembered car.
- `reset-pending-exit`: the pending person starts beside the car. The car is
  observed afresh for over two seconds before that person ID appears far away
  for 1.5 s. The 10 s gap override keeps the control candidate active; a reset
  must remove it even after the vehicle has re-established its stopped state.
- `reset-pending-entry`: the person started far away and last appeared near.
  The car is observed afresh for over two seconds after reset before the
  person ends. The gap override of 10 s keeps that person active in the
  no-reset control, isolating cleared person state from cleared vehicle state.
- `reset-camera-scope`: both cameras use the same track IDs. Resetting camera
  1 preserves camera 2's stopped vehicle and active person.
- `reset-exit-history` and `reset-entry-history`: reset clears observations but
  retains emitted history as D5 requires. Each suffix would emit on a fresh
  detector. The history oracles also depend on #866's repeat prevention;
  checkpoint/restart persistence is outside these tests.

Every no-event reset suffix has an independently normalised, fresh-detector
positive control. These output oracles also depend on #862, #863 and #864.
