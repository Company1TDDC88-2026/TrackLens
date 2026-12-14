# Vehicle proximity and memory fixtures (#863)

These fictional frame.v1 streams cover US-035 cases 5, 6 and 12 and
FR-266, FR-267 and FR-268. `cases.json` lists each input stream, camera,
flat configuration overrides, description and corresponding positive control.
Expected component results are in
`tests/data/expected_results/ct3/vehicle-exit-entry-863/components.json`.
The preserved integration tests use `events.json` in the same directory.
The authoritative requirements are GitLab issues #807, #808 and #809 and
the agreed behavior in #863; the checked-in system specification does not
contain these vehicle-exit/entry requirements yet.

Tests use the existing `create()` and `process(frame, configuration)` adapter.
The existing normaliser supplies the complete normalised frame shape.
The settings are the expected #861 flat defaults with a synthetic 16-character
version, then each case's named overrides. Loading real defaults and testing
`configuration(camera_id, store)` belongs to #861.

## Component inspection contract (#863)

W-T 47-CT3-123–137 in
`tests/python/level1/ct3/test_ct3_vehicle_exit_entry_proximity.py` verify
FR-266/267/268 without event generation. The minimal test contract extends
the existing #862 adapter and camera state:

- `create().next_to(person_box, vehicle_box, configuration)` returns a Python
  `bool`. Both boxes have the normaliser's `left`, `top`, `right`, `bottom`
  coordinates. The flat configuration supplies `next_to_margin`. This geometry
  check is independent of track duration, stopped state and event generation.
- After `process(frame, configuration)`, a remembered vehicle is in
  `rule.cameras[camera_id]["vehicles"][track_id]`, as in #862. Its existing
  `box` and `last_seen` fields remain the last actual observation (a box dict
  and timezone-aware `datetime`); the new `stopped` field is a Python `bool`.
- Empty frames advance memory using their `frame_time`. An unseen stopped
  vehicle keeps its last box, observation time and stopped flag while within
  `memory`; after that time the vehicle is absent from the vehicle map.
  For a missing vehicle last observed moving, either retaining `stopped=False`
  or discarding it is allowed. It must never become stopped just by waiting.
- Inputs to `next_to()` and `process()` are preserved. The component tests
  ignore the return value of `process()`; returning `[]` throughout is valid
  until #864 implements events. No history-storage layout is prescribed.

`components.json` records explicit expected geometry booleans and zero-based
observation indices into the original streams. Each state checkpoint names a
frame and the expected last vehicle observation (or `null` for a forgotten
vehicle), plus its stopped flag. These expectations do not read `events.json`
or calculate movement using the production implementation. Checks of stopped
state use fully observed movement windows. Negative cases retain their
matching positive controls. A no-op geometry or stopped calculation therefore
cannot satisfy the relevant component group.

The contract is a test interface for Ali's #863 implementation, not a completed
feature. These tests retain `issue(863)` and `xfail` until that implementation
lands. The developer removes their `xfail` markers on the #863 issue branch.

## Preserved event integration (#864)

W-T 47-CT3-40–54 now live in
`tests/python/level2/ct3/test_ct3_vehicle_exit_entry_proximity.py`, marked
`issue(864)` and `xfail` for #864. Their original test functions, event
assertions, positive controls, raw frames and expected events are preserved.
They use #864's exit rule: a Human starts beside a stopped vehicle and
continues for 1.5 seconds. This relies on #862's class latches and #863's
proximity, stopped state and memory. There are no person-track endings, so an
expected empty result means no exit and no entry. The complete #865 event
payload is not asserted. Activate these tests when implementing #864.

## Scenario design

All classes have score 0.9, boxes stay away from the configured image edges,
and frames continue through otherwise empty periods at gaps no greater than
1.5 seconds. Every vehicle has at least three seconds of actual observation
history before a person appears, or a full 2.5 seconds before it disappears.
The latter still spans the default two-second movement window. Person
observations are 0.5 seconds apart. This avoids short-track, missing-data and
edge filters changing the intended result.

- The standard vehicle box has width 0.25 and height 0.125, centred at
  (0.5, 0.5). Margin 0.5 gives the rectangle x=[0.25, 0.75],
  y=[0.375, 0.625]. Corners and all four sides are probed 0.0001 inside
  or outside. Side probes also distinguish a person's centre from box overlap.
  These corner and side cases set `next_to_margin` 0.5 in their own
  configuration (#1179), so they do not depend on the default.
  Halving width or height and changing the margin checks proportional scaling.
- Movement is monotonic. Default-limit probes straddle 0.02 image widths.
  The strict equality probe uses exactly representable binary fractions
  (displacement and limit both 0.03125) to avoid rounding ambiguity at 0.02.
  The same normalised vertical movement is interpreted using square, wide
  (2048x1024) and tall (1024x2048) images, so the limit is measured in image
  width units rather than height, vehicle width or raw normalised y units.
- Recent motion is inside the person's first-observation window even when the
  last two vehicle observations agree. Old motion is well outside the
  two-second window. Configured one- and four-second windows change the result.
  Exit qualification uses the vehicle state at the person's first observation
  as required by #864, even if a recent moving vehicle becomes stopped later.
- Case 6 and an earlier-stopped-then-moving variant reject vehicles moving at
  their last observation. Their stationary controls still qualify after
  disappearing. Another stream checks that the remembered box is the latest
  box after a car moves and then stops, rather than its old position.
- Case 12 compares 58 seconds unseen with 61 seconds unseen. The shorter
  interval stays below 60 seconds through the whole person confirmation.
  Memory overrides compare 10 and 60 seconds; repeated observations also
  show that age is measured from the latest observation rather than the first.

The source issues do not explicitly settle equality exactly on the rectangle
border or at the memory timeout, movement-path length versus displacement,
interpolation between observations, or a partly observed movement window.
These fixtures avoid those cases. Only the #863 component tests inspect the
minimal vehicle state above; the integration tests use public event output.
Neither group asserts the host clock, dispatcher resets, persistence or
nearest-vehicle selection.
