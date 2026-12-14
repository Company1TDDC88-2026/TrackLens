# UI mocks

`events.json` contains fictional event, clip and track identifiers for the Level 2
notification/pending/playback/retention tests. `video.json` specifies an FFmpeg
test pattern generated into ignored `reports/ui/mock.mp4` during setup. No camera
video is included. Health/feed/history/detail/clip responses are supplied by
`tests/frontend/helpers.js`; the same synthetic media is sufficient for each
clip because these checks verify selection and playback, not physical alignment.

`navigation.json` supplies the narrow viewport used by W-T 41-150.
The Admin navigation tests use the issue-approved `#/admin` entry point.

`coverage.json` supplies clip-service statuses for 4.999 seconds and exactly
5 seconds of pre-event coverage relative to `events.json` first event. The
developer selected the five-second GitLab requirement for #62; the local
ten-second requirement remains unchanged. These fixtures test UI labeling,
not the clip service classification or actual footage duration.

## CT4 #161, #162 and #163 page fixtures

`page-events.json` contains a fixed browser date and fictional events with distinct
cameras, track IDs and clip paths. Filenames differ from event IDs. Provider
statuses are consumed without deciding the coverage threshold. The Timeline
mock supplies unfiltered history and avoids unresolved interval endpoints.
Shared fixture helpers live in `tests/frontend/helpers.js`; playback must advance
and unexpected runtime errors fail. Existing issue tags and W-T IDs are preserved.
Select this package with `npm run test:ui --prefix tests/frontend -- --grep '@issue-161'`.
Select Events coverage with `npm run test:ui --prefix tests/frontend -- --grep '@issue-162'`.
Select Timeline coverage with `npm run test:ui --prefix tests/frontend -- --grep '@issue-163'`.

## CT4 grid rendering and selection fixtures

`grid.json` supplies integer `camera_id`, image dimensions, rectangular grid
resolutions and zero-based selection cases. Its initial 3×4 resolution and its
3×4/4×3/6×8 options are rendering inputs, not agreed production options/defaults.
Swapped row/column counts must produce different geometries. Rows grow downwards
from the top, columns rightwards from the left, and both start at zero, matching
`docs/design/01-data-model.md` (Forbidden movement rule) and
`docs/design/02-data-model-statistics.md` section 2.

`fictional-camera.jpg` is a 640×360 FFmpeg test pattern, not a camera recording.
The shared snapshot route fulfils it as raw `image/jpeg` bytes with CORS enabled. The
URL is the Query API's still, `/cameras/{id}/snapshot` (#173, AD-15), centralised
in `cameraSnapshotUrl()` in `tests/frontend/helpers.js`.
Requests to a camera or any origin outside the UI and this API mock are hard
failures. Fixture setup separately decodes the mocked JPEG so broken image bytes
cannot become an accepted missing-feature failure.

`tests/frontend/grid-harness.html` renders the real existing Admin component
with `cameraId`, `imageSrc`, `imageAlt`, `gridResolution`, `gridResolutions` and
`onSelectionChange` inputs. This is a rendering seam, not a production config API.
The callback is observed by the harness; its `source_cells`/`destination_cells`
arrays must contain only `{row, column}` objects, without duplicates, normalized
coordinates, or simultaneous A/B membership. Array order is not prescribed.
This verifies the local selection output; camera selection, actual snapshot
production, saving and persistence remain outside this rendering check.

Equal-sized rows × columns cover the entire rectangular image without cropping
or padding. Non-adjacent cells are independently editable in mutually exclusive
A/start (green), B/end (red) and clear modes. Applying a mode replaces the old
assignment. Browser locators use a `Direction grid` grid, `gridcell` cells with
`data-state="A"`, `"B"` or `"unselected"`, a `Grid resolution` combobox whose
fixture values are encoded as `rowsxcolumns`, and radio modes `A (start)`,
`B (end)` and `Clear`. These names/attributes document the rendering seam for
the implementing developer; they are not new business requirements. Tests do
not decide what happens to selected cells after a resolution change.

W-T 41-219–220 carry strict expected failures while #106 is missing;
W-T 41-221–223 carry strict expected failures while #107 is missing.
Run this package without expectations using:

```sh
TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-106|@issue-107'
```

Fixture setup and runtime/network errors remain hard failures. Unexpected passes
also fail until the developer removes the corresponding expectations. The shared
setup is in `tests/frontend/grid-helpers.js`; rendering assertions are in
`tests/frontend/level2/grid-rendering.spec.js` and selection assertions are in
`tests/frontend/level2/grid-selection.spec.js`.

## CT4 camera still in Admin

`camera-still.json` drives W-T 42-139–143
(`tests/frontend/level2/camera-still.spec.js`), which open the app's own
`#/admin` rather than the grid harness. It names the camera, the image
(the same `fictional-camera.jpg`) and the Query API's 404 (no still taken yet)
and 503 (stale video) answers to the snapshot routes, in the shape `app.py`
returns them. For 42-142 it also holds the app's agreed resolution presets and
default, the A and B cells to mark and the narrow viewport. Unlike `grid.json`,
these are the production presets. `placeholder_alt` names the image Admin
falls back to when the still cannot be loaded (42-140, 42-143).

## CT4 Events page and camera status (#294, #268, #265, #266, #267, #329, #325)

`event-filters.json`, `event-review.json`, `event-detail.json` and
`camera-health.json` drive W-T 42-144–167. All events, tracks and cameras are
fictional. Times are UTC, the browser time zone of the test run. The
Long dwell events follow ADR 0016 section 5 (manual, `detector: rule`) and
data model 02 section 2.9 (statistical, with an `anomaly` block). Events with
`image_path` get `fictional-camera.jpg` from the mocked `/clips/*.jpg`.
`camera-health.json` holds `GET /health/cameras` entries in the shape of #324,
with `all_ok` as the default of `mockApi`.

## CT4 Admin rule editors (#295, #272, #273, #274)

`admin-rules.json` drives W-T 42-174–194. It holds fictional saved Wrong way,
Forbidden zone and Long dwell configurations for camera 1 in the ADR 0016
shape, the cells the tests mark, valid and invalid Long dwell inputs, the
600-second warning of ADR 0016 section 4 and the error answers. The rule
routes are mocked in `tests/frontend/admin-helpers.js`; the still falls back
to the placeholder because `mockApi` has no snapshot.

## CT4 statistical settings (#269, #270, #271)

`statistics.json` drives W-T 42-195–206. It holds fictional `GET` and `PUT
/cameras/{id}/statistics` answers in the shape of CT3's draft MR !188 (#292),
with level values, rates and ranges that differ on purpose from
`config/defaults/statistics.json`, so values written into UI code fail.

## CT4 rule notifications and camera choice (#275, #347)

`rule-notifications.json` holds fictional rule events for W-T 42-207–210, two
of them from the same track. W-T 42-211–215 use the camera 2 rule in
`admin-rules.json` and the cameras of `camera-health.json`.

## CT5 Man down events (#516)

`man-down-events.json` drives W-T 46-361–369
(`tests/frontend/level2/man-down-events.spec.js`). The events are fictional and
follow the Query API shape of `tests/data/expected_results/ct4/events-api.json`
(producer fields verified by #552, storage and feed by #593), with
`event_type: "man_down"`. They include pending and ready media,
reviewed and unreviewed events, a Wrong way and a Man down event on the
same track, and Man down history that is stored but not in the initially loaded
collection. Clip and image paths differ from the event ids, so the UI must use
the supplied paths. W-T 46-365–366 carry expected failures while the
permanent Man down filter choice is missing; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-516'`.

## CT5 insufficient-baseline warning (#518)

`baseline-warning.json` drives W-T 46-371–377
(`tests/frontend/level2/statistics.spec.js`). Each fictional entry gives a
camera's `n_min` and, per detector, whether it is enabled and its baseline's
sample count (`null`: no baseline). The spec builds both `GET
/cameras/{id}/statistics` and `GET /cameras/{id}/baselines` (#527) from the
same entry, so the tests do not decide which route the UI reads `n_min` and the
enabled flags from. The tests find a warning as one element that names the
detector (`Statistical direction` or `Statistical Long dwell`), says
`not yet active` and holds `<count> more tracks`. This text documents the
rendering seam for the implementing developer; it is not a new requirement.
The tests carry expected failures while #518 is missing; run them without
expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-518'`.

## Browser cross-origin save (41-276)

`rule-save-camera.json` is the fictional camera config of `rule-save.json`'s
camera, because the rule routes answer 404 for a camera not in `CAMERA_CONFIG`
(#387).

## CT5 Man down info buttons (#517)

`man-down-info.json` drives W-T 46-385
(`tests/frontend/level2/man-down-form.spec.js`). It lists, per Man down
setting, case-insensitive patterns its (i) explanation must contain: the
unit and the effect of a higher or lower value (FR-153). Patterns, not full
sentences, because #517 allows the texts to be reworded after review.
W-T 46-380–386 carry expected failures until #517 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-517'`.

## CT1 Admin layout across editors (#668)

`admin-layout.json` drives W-T 46-474–478
(`tests/frontend/level2/admin-layout.spec.js`): the two viewports of #668
(1440 × 900 and 390 × 844), the seven Admin views with their heading and
existing action buttons, whether the view's action row shows a status line
before a save, and the pixel tolerance for "same position". The spec reuses
`statistics.json` and `man-down.json` as saved settings, so every view shows
its Save button and no read failure.
W-T 46-474–477, and 46-478 on the narrow viewport, carry expected failures
until #668 is implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-668'`.

## CT1 consistent Admin controls (#669)

`admin-controls.json` drives W-T 46-479–483
(`tests/frontend/level2/admin-controls.spec.js`): per Admin view, how many
selects, number inputs, text inputs and checkboxes it shows with Advanced
settings open (so the styling checks cannot pass on a missing control), its
action and toggle buttons by today's names, the 6 px radius, the 36 px height
of text-like inputs and the `input[name]` of one Advanced field. The border is
compared with the page's resolved `var(--line)`, and the focus ring with the
ring a keyboard-focused Event pill shows. Light theme only: the app has no
other, and #669 no longer asks for one. Since #672 each statistical view has
its own Advanced field and counts only its own detector's controls, so
46-480–482 also wait for #672. Saved settings reuse `statistics.json` and
`man-down.json`.
W-T 46-479–482 carry expected failures until #669 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-669'`.

## CT1 one name per event type and detector (#670)

The UI names `wrong_direction` "Wrong way" and the `rule` detector
"Rule-based" (FR-103). The tests and fixtures that check these texts were
renamed with #670: `HEADINGS` and `openAdmin` in `admin-helpers.js`, the grid
harness in `grid-helpers.js`, `expectEventDetails` in `helpers.js`, the
labels in `rule-notifications.json` and `man-down-events.json`, and the
Admin headings in `admin-layout.json` and `admin-controls.json`. The #670
expected-failure markers are removed; markers for other unfinished issues stay.
`event-names.spec.js` (W-T 46-484, 46-485) checks the names on Home,
Events, Timeline, the notifications and Admin, including accessible labels and
unchanged API identifiers. Run the focused acceptance tests with
`npx playwright test --project=mock level2/event-names.spec.js` from
`tests/frontend`. Admin's separate "Manual Long dwell" configuration summary
keeps its existing name and coverage in `enabled-rules.spec.js`.

## CT1 Clear all rules (#671)

`clear-all-rules.json` drives W-T 46-489–494
(`tests/frontend/level2/clear-all-rules.spec.js`): the camera, the five rule
types with the names the confirmation must show, the Man down defaults that
`GET /cameras/{id}/rules/man_down` answers once nothing is saved
(`config/defaults/man_down.json` without `max_gap_seconds`, `saved: false`),
the Man down field labels, and one fictional failed DELETE whose `detail` the
status must show. The saved rules reuse `admin-rules.json`,
`tailgating-zone.json`, `man-down.json` and `statistics.json`. The button is found by its name anywhere on Admin, so the
tests do not depend on the #664 overview; its refresh is #664's to test.
Run W-T 46-489–494 with
`npm run test:ui --prefix tests/frontend -- --grep '@issue-671'`.
The API side (46-486–488, `tests/python/level2/api/test_rule_routes.py`)
already works and has no expected failure.

## CT1 only the chosen statistical detector (#672)

`statistics-detectors.json` drives W-T 46-495–501
(`tests/frontend/level2/statistics.spec.js`): per statistical view (Wrong way:
direction, Long dwell: dwell) its event, sensitivity group, level and
threshold keys and the parameter keys only it shows; the shared keys; and one
fictional parameter the UI does not know, which the tests add to the
`statistics.json` or `statistics-fr120.json` answer. The older statistics
tests check each detector in its own view and the other through the PUT
body, so they hold before and after #672.
W-T 46-495–501 carry expected failures until #672 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-672'`.

## CT1 unsaved changes in Admin (#673)

W-T 46-502–509 and 47-CT1-71–77 (`tests/frontend/level2/camera-select.spec.js`)
reuse `admin-rules.json`, `enabled-rules.json` and `statistics.json` as the
saved settings, and
`unsaved-changes.json` holds the edits made to them and a failed statistics
save. Since the decision of 2026-11-16 no draft is kept: choosing another
event or detector with unsaved edits asks "Discard unsaved changes?"
(`discardDialog`, `answerDiscard` and `unsavedLine` in
`tests/frontend/admin-helpers.js`), and the pills get no marker, so `pill()`
matches the exact name. The leave-page warning is checked with
`page.close({ runBeforeUnload: true })` and a `beforeunload` dialog.
42-194, 46-358, 46-391 and two `enabled-rules.spec.js` tests are rewritten
for the same behaviour. 47-CT1-75 and 47-CT1-76 pass today.
The other #673 tests carry expected failures until #673 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-673'`.

## CT1 readable baseline status (#674)

`baseline-text.json` drives W-T 46-510–513
(`tests/frontend/level2/statistics.spec.js`): one fictional
`GET /cameras/{id}/baselines` answer with every field (`active`, `source`,
`data_from`, `data_to`, `counts_by_hour`), the browser time zone and locales
the tests use, and per detector the text the status must show ("Statistical
Wrong way: active. 120 tracks from 28 Oct 2026, 09:00 to 4 Nov 2026, 09:00,
learned from recent tracks on 4 Nov 2026, 09:49"). The dwell baseline has no
`data_from`, so its period is left out. 46-244 (#512) now expects #674's words
too.
W-T 46-510–513 carry expected failures until #674 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-674'`.

## CT1 baseline distributions (#675)

`baseline-distribution.json` holds fictional answers of
`GET /cameras/{id}/baselines/{feature}/distribution` for the UI charts
(#676, #677): Long dwell at hour 10 with the saved setting and a preview,
Wrong way with the saved alpha and a preview, a baseline below `n_min`, and
the 404 errors. They match the API test data in
`tests/data/samples_data/ct1/baseline-distribution/cases.json`, which drives
W-T 46-514–520 (`tests/python/level2/api/test_baseline_distribution.py`).

## CT1 Long dwell baseline chart (#676)

`long-dwell-chart.json` drives W-T 46-521–528
(`tests/frontend/level2/baseline-chart.spec.js`). It holds the texts the
chart must show for the answers in `baseline-distribution.json`: the cut-off
sentence (inclusive or not), the typical stay, the whole-day fallback, the
"Not active" texts, the preview label, the values typed quickly for the
300 ms limit, and the hour the selector starts at for `now` in
`baseline-distribution.json`. The settings answer is `statistics.json` with
`saved_statistics` on top. The tests check texts and requests, not pixels.
W-T 46-521–528 carry expected failures until #676 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-676'`.

## CT1 Wrong way rose chart (#677)

`wrong-way-chart.json` drives W-T 46-529–535
(`tests/frontend/level2/baseline-chart.spec.js`): the bin names for k = 8
(degree range and image directions) and k = 12 (degree range only), the parts
of the "Flagged:" sentence for the saved and the preview alpha, the rule with
alpha as a percentage, the "Not active" text, and the values typed quickly for
the 300 ms limit. `baseline-distribution.json` gained `direction.k12`.
W-T 46-529–535 carry expected failures until #677 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-677'`.

## CT1 one-row header and page frame (#698)

`page-frame.json` drives W-T 46-536–539
(`tests/frontend/level2/page-frame.spec.js`): the wide and narrow viewports,
the four pages with their unchanged titles, the 2 px tolerance for the header
row and the "TrackLens /" label pattern that no page may show. 46-537 (two
rows at 900 and 375 px) already passes and has no expected failure.
W-T 46-536, 46-538 and 46-539 carry expected failures until #698 is
implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-698'`.

## CT1 Home list and evidence side by side (#678)

`home-layout.json` drives W-T 46-540–543
(`tests/frontend/level2/home-layout.spec.js`): the widths where Home switches
between side by side (5/12 and 7/12) and stacked, the viewport where the whole
clip must be in view with the five ready events of `page-events.json`, and a
short viewport where the list scrolls past the sticky card. 46-543 (stacked up
to 1060 px) already passes and has no expected failure.
W-T 46-540–542 carry expected failures until #678 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-678'`.

## CT1 review state on Home (#679)

`home-review.json` drives W-T 46-544–547
(`tests/frontend/level2/home-review.spec.js`): two events of
`page-events.json`, the latest one reviewed, and the labels and name endings
the Events list uses. 41-210 and 41-213 pick a Home row by a name ending in
`Camera 2`, optionally followed by the review state, so they hold before and
after #679 (#683 changes them again).
W-T 46-544–547 carry expected failures until #679 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-679'`.

## CT1 selected event evidence on Home (#683)

`home-evidence.json` drives W-T 46-548–554
(`tests/frontend/level2/home-evidence.spec.js`): the events of
`page-events.json` that fill Home's five rows, the arrivals published while
Home is open, and the card's new title. 41-210 and 41-213 open a Home row in
Events through `openHomeRowInEvents` in `mock.spec.js`: the click opens
Events, or, once #683 selects the row on Home, "Open in Events" does. They
hold before and after #683.
W-T 46-548–554 carry expected failures until #683 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-683'`.

## CT1 one count line on Home (#680)

`home-counts.json` drives W-T 46-555–560
(`tests/frontend/level2/home-counts.spec.js`): fictional events built from
`page-events.json`'s `recent`, each with a time and `reviewed_at`, and the
exact line Home must show at the fixed `now`. `local_date` runs in
`Europe/Stockholm`, where 23:30 UTC is the next local day. 46-560 checks that
Timeline keeps its "Available" line and passes today.
W-T 46-555–559 carry expected failures until #680 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-680'`.

## CT1 camera status in the header (#837)

#681 (camera status on Home) was closed for #837, so its W-T 46-561–565 and
`home-camera-status.json` are removed. `header-camera-status.json` drives
W-T 47-CT1-81–95 (`tests/frontend/level2/camera-health.spec.js`, and 47-CT1-91
in `page-frame.spec.js`) with the `camera-health.json` answers: the entry and
panel texts, failing `/health` and `/health/cameras` answers, camera 2 with
stopped metadata and video beside delivering frames, four cameras for the
375 px layout, and the gaps between `/health/cameras` requests. 42-163–167
and 46-352 now find the cameras by their entries. The specs that only wait
for the header use `expectAllDelivering`, `apiOfflineStatus` and
`headerStatus` from `tests/frontend/helpers.js`, which accept the old status
pill too until #837 removes it. 47-CT1-90 and 47-CT1-92–94 pass today.
The other #837 tests carry expected failures until #837 is implemented; run
them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-837'`.

## CT1 detector, short ids and short times in Home rows (#682)

`home-rows.json` drives W-T 46-566–572
(`tests/frontend/level2/home-rows.spec.js`): fictional events with
36-character track ids (a rule-based and a statistical event of one walk, and
a tailgating pair), each with its expected short id and `when()` text at the
fixed `now`. The full time is computed in the browser with `fullTime`'s
options. 46-572 checks that the row names stay unchanged and passes today.
W-T 46-566–571 carry expected failures until #682 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-682'`.

## CT1 rule states in the Admin Event list (#697)

`event-states.json` drives W-T 46-592–598
(`tests/frontend/level2/event-states.spec.js`): the state texts each Event
radio has as its description, a camera 1 with one state per event (built from
`admin-rules.json` and `enabled-rules.json`), the reads that fail, camera 2's
states and the viewports for three and one columns. The #664 tests in
`enabled-rules.spec.js` read the state from the Event radios instead of the
"Selected rule status" region; the Open editor tests were removed with the
button. Run them with
`npm run test:ui --prefix tests/frontend -- --grep '@issue-697'`.

## CT1 detector for every event type (#905)

`event-detector.json` drives W-T 47-CT1-96–100 in `event-detector.spec.js`:
Wrong way events with each detector and one with `detector: null`, a Forbidden
zone event with a zone, and a statistical Long dwell event, all fictional.
`lines` and `names` are each row's expected muted line and the end of its
accessible name. 42-150, 42-152 and 46-367 are rewritten for #905. Run them
with `npm run test:ui --prefix tests/frontend -- --grep '@issue-905'`.

## CT2 passage Tailgating in Admin (#855)

`tailgating-passage.json` drives W-T 47-CT2-67–72
(`tests/frontend/level2/tailgating-passage.spec.js`): camera 1's saved passage
rule as GET and PUT `/cameras/{id}/rules/tailgating` answer it since #850
(`source_cells`, `destination_cells`, `min_delta`, `max_delta`, `enabled` and
`version`), one new A cell and one new B cell, and the 409 `version_conflict`
answer. A camera with nothing saved uses `admin-rules.json`'s
`default_resolution`. The tests carry expected failures until #855 is
implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-855'`.

Obsolete with #855 (the sprint 3 zone, ADR 0019, update of 2026-11-16):
`tests/frontend/level2/tailgating-zone.spec.js`, and the sprint 3 keys
`tailgating_cells`, `tailgating_cell` and `proximity_threshold` in
`tailgating-zone.json`, `enabled-rules.json` and `unsaved-changes.json`, which
`camera-select.spec.js`, `clear-all-rules.spec.js`, `enabled-rules.spec.js` and
`event-states.spec.js` also read. #855 removes or rewrites them.

## CT5 High speed events (#920)

`high-speed-events.json` drives W-T 47-CT5-60–67
(`tests/frontend/level2/high-speed-events.spec.js`). The events are fictional
and follow #901's event shape (`tests/python/level1/ct5/test_ct5_high_speed_events.py`)
with the Query API's `clip`, `image_path` and `reviewed_at`, and `loaded_at`, the
store's load time that #920 adds. They include rule and statistical events for
`Vehicle` and `Human`, two rule episodes of one frame track, a statistical
event of the same object's completed track, events of cameras 7 and 9, and
ready, pending, partial and unavailable media. The tests carry expected
failures until #920 is implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-920'`.

## CT5 High speed baseline readiness (#930)

`high-speed-readiness.json` drives W-T 47-CT5-108–111
(`tests/frontend/level2/high-speed-readiness.spec.js`): fictional
GET `/cameras/{id}/baselines` answers with the `high_speed` entry #930 adds
(per class 24 `sample_counts` and `active`, and the entry's `n_min`), the
GET `/cameras/{id}/statistics` answer and camera 1's saved High speed rule.
Camera 1 has a cross pattern around n_min 10, camera 2 another pattern, and
`empty` has no High speed entry. The view is reached through the High speed
event pill, which #919 adds. The tests carry expected failures until #930 is
implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-930'`.
## CT5 High speed settings editor (#919)

`high-speed-settings.json` drives W-T 47-CT5-114–128
(`tests/frontend/level2/high-speed-settings.spec.js`): the
GET `/cameras/{id}/rules/high_speed/parameters` answer #919 adds (labels,
help, defaults and ranges of `config/defaults/high_speed.json`, with help
texts that state the facts of
`tests/data/expected_results/ct5/high_speed_help_facts.json`), a variant with
changed labels and ranges, and camera 1's and camera 2's saved
`high_speed.json` as #917 serves it. The tests carry expected failures until
#919 is implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-919'`.
## CT5 High speed save feedback (#903)

`high-speed-save-feedback.json` drives W-T 47-CT5-129–138
(`tests/frontend/level2/high-speed-save-feedback.spec.js`): camera 1's saved
and current `high_speed.json`, edits per view, and the PUT answers of #917
(200 with the saved file, 422 with `<class>.<setting>` field errors, 500,
409 `version_conflict`). `parameters` copies the High speed editor's
GET `/cameras/{id}/rules/high_speed/parameters` answer
(`high-speed-settings.json`, #919). The tests carry expected failures until
#903 is implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-903'`.

## CT5 Blocked camera view events (#1289)

`blocked-view-events.json` drives W-T 49-CT5-88–98
(`tests/frontend/level2/blocked-view-events.spec.js`): fictional Blocked camera
view events without a track (FR-412) in every clip state, a Suspected camera
obstruction at the same moment and an event with a track. The tests carry
expected failures until #1289 is implemented.

## CT5 Camera obstruction editor (#1166)

`camera-obstruction-settings.json`, `camera-obstruction-readiness.json` and
`camera-obstruction-save-feedback.json` drive W-T 48-CT5-59–78
(`tests/frontend/level2/camera-obstruction-*.spec.js`, through
`tests/frontend/obstruction-helpers.js`): camera 1's and camera 2's fictional
saved `camera_obstruction.json` and the defaults with their parameters table
as #1170's GET would serve them, help facts, the `activity_count` entries of
GET `/cameras/{id}/baselines` (#1169) per readiness case and around Reset
baseline, and the PUT answers (200, 422 field errors, 500, 409
`version_conflict`). The tests carry expected failures until #1166 is
implemented; run them without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-1166'`.

## CT5 Blocked camera view editor (#1286)

`blocked-view-settings.json` drives W-T 49-CT5-32–39
(`tests/frontend/level2/blocked-view-settings.spec.js`, through
`tests/frontend/blocked-view-helpers.js`): camera 1's and camera 2's fictional
saved `blocked_view.json`, the defaults with their parameters table as #1286's
GET would serve them (disabled, 6 s, whole seconds 2 to 540, FR-403), the
durations the editor must never save and the 422 field error the mocked API
answers for them. Camera obstruction is mocked as in
`obstruction-helpers.js`, so the tests can check that the two editors save
apart. The tests carry expected failures until #1286 is implemented; run them
without expectations with
`TRACKLENS_RUN_TDD_FAILURES=1 npm run test:ui --prefix tests/frontend -- --grep '@issue-1286'`.

## CT5 Blocked camera view calibration (#1288)

`blocked-view-calibration.json` drives W-T 49-CT5-81–87
(`tests/frontend/level2/blocked-view-calibration.spec.js`): the fictional
calibration states and the answers to a request for a new reference. The
settings are those of `blocked-view-settings.json`.
