# Vehicle exit and entry events (#864)

These fictional frame.v1 streams cover US-035 cases 1, 2, 3, 4, 8 and 13,
FR-261 (#802), FR-262 (#803) and FR-271 (#812). The checked-in system
specification does not contain these requirements yet; the authoritative
sources are those requirement issues and the decisions in #864.

`scenarios.json` groups the cases and records each configuration override,
frame count, description, earliest permitted event evidence and positive
control. `frames.jsonl` contains raw camera messages tagged with their scenario.
Expected event projections are in
`tests/data/expected_results/ct3/vehicle-exit-entry-864/events.json`.
All raw frames, including each negative's control, are normalised through the
existing normaliser before the adapter is looked up.

The public contract is `create().process(normalised_frame, flat_configuration)`.
Configuration is the expected #861 flat defaults, named per-case overrides and
a synthetic 16-character version. A real store, configuration loading, private
track state and dispatcher wiring are not needed. These tests depend on #862's
class latches/person endings and #863's next-to/stopped predicates. Only the
core person event fields are compared, plus `attributes.vehicle_track_id` and
`attributes.distance` where they are needed for the nearest-vehicle oracle.
The full #865 event identity/schema, #866 edge/duplicate rules and #867 second
entry path are outside this scope.

- A car has a stationary history of at least three seconds before a person
  starts. A qualifying exit uses the first person time and box even when the
  person has moved far away by confirmation. Entry tracks start far away and
  end near, with different earlier/last near boxes. Both TrackEnded and a gap
  longer than two seconds must use the last observation, not the end frame.
- The pass-by person starts outside, traverses the next-to rectangle with
  several observations, and ends outside. A moving car without any person
  covers case 3. Every no-event scenario runs a separate qualifying positive
  control with a fresh detector in the same parameter invocation.
- Actual person durations 0.999999, 1 and 1.000001 seconds straddle the
  inclusive default minimum. The explicit end arrives after the final person
  observation and must not increase track length. Configured minimums 0.5 and
  2 seconds distinguish the setting from a hard-coded one-second check.
- First/last geometry and vehicle stopped state are frozen at the person
  anchor. Moving-then-stopped and stopped-then-moving vehicles distinguish
  anchor state from confirmation or timeout state. Corresponding nearest
  scenarios move the selected car only after that anchor while another car
  stays stopped, so later state must not change the selected vehicle/distance.
- Nearest candidates are listed in both orders. Closer moving cars and closer
  cars with a too-small next-to rectangle are excluded before selecting the
  nearest qualifier. Additional pairs make centre Euclidean distance choose
  a different car from box-edge distance or Manhattan distance. Distances are
  recorded independently in the expected data and compared with a small
  floating-point tolerance.

All confidence scores are 0.9, boxes remain away from image edges, and input
frame gaps stay below the normal two-second person gap tolerance. Square
images avoid inventing an aspect-ratio convention for event distance. No
ties, rectangle-border equality, partly observed stopped windows, host-clock
timing, earliest possible confirmation frame, or camera-reset behavior is
asserted. An event may be emitted on a later supplied frame after its required
duration/end evidence, but not before that evidence exists.
