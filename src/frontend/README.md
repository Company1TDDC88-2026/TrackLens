# Frontend

The operator user interface: Vite + React, plain JavaScript. It shows
wrong-way, potential tailgating (with the passage interval, #857) and
statistical proximity (#645) notifications, a timeline and clip playback, reading from the Query API. The
system no longer detects statistical proximity (#1292); events already published are still shown. The
Admin page shows a camera still with a selectable grid (#106) on which the
user marks start (A) and end (B) cells (#107) and saves the rule.

## Run locally

Needs Node.js and a running Query API (see AGENTS.md §7 for the backend setup).

    cd src/frontend
    npm ci
    npm run dev

The UI runs on http://localhost:5173, the origin the API allows by default
(`CORS_ORIGINS`). The API address comes from `VITE_API_URL` and defaults to
`http://127.0.0.1:8000`:

    VITE_API_URL=http://127.0.0.1:8000 npm run dev

`npm run build` writes a production build to `dist/` (not committed). The
container image builds it with an empty `VITE_API_URL`, and the Query API
serves it from `UI_DIR`, so the UI calls the API on its own origin (see
docs/deployment/README.md).

## Testing prototype for QAT

From this branch, set up the lab stack as described in the
[root README](../../README.md), with the normal loader running and the API
and loader pointed at the same event store. From the repository root, apply
the new migration and start or restart the Query API with the flag:

```sh
.venv/bin/alembic upgrade head
TESTING_PAGE_ENABLED=1 .venv/bin/python -m company1.api.app
```

In a separate terminal, start the Vite UI as above and open
`http://localhost:5173/#/testing`. A served build can use the same route
on the API's origin. The API flag defaults to off.

1. Open **Testing** and select **Start test**. Refreshing the page or opening
   it in another browser connected to the same API recovers the active run.
2. Run the test across the cameras. Once everyone has left the camera view,
   wait about one minute before pressing **End test**.
3. Expand the run under **Completed tests** to see the detections in the
   order they reached the store. Each row shows its event time, camera,
   source and method. The count is read from the store when the page loads
   and when the run is reopened. Deleting a detection in Events removes it
   from the run's visible count, list and subsequent export.
4. Select **Download CSV** inside the open run to save `test-<ID>.csv`.
   An empty run stays listed and exports only the header.
5. To remove a completed run, expand it, select **Delete test**, and confirm
   the run ID in the dialog. The run and its CSV download are permanently
   removed. Detections and clips remain in Events, and any CSV already
   downloaded stays on your device.

## How the UI fits together

```text
src/
  main.jsx                  Starts React and loads the stylesheet
  App.jsx                   Owns event data and assembles the current page
  components/Navbar.jsx     Renders the navigation and unread event count
  components/Info.jsx       The (i) button and its explanation, shared by Admin and the statistical settings
  hooks/useNavigation.js    Defines page addresses and follows URL changes
  pages/Home.jsx            Latest event and recent history
  pages/Events.jsx          Event list and selected-event details
  pages/Timeline.jsx        Events along a time axis
  pages/Testing.jsx         Shared QA sessions and per-run CSV downloads
  pages/Admin.jsx           Event and detector choice; camera still and the grid editors (Wrong way, Forbidden zone, Tailgating), their saving and deleting
  pages/admin/shared.jsx    The event, detector and resolution lists, the (i) texts and the shared status helpers
  pages/admin/useGridRule.js  The grid editors' rule hook and cell conversions
  pages/admin/CellGrid.jsx  The selectable grid over the camera still
  pages/admin/ConfirmDialog.jsx  The modal question before a destructive action
  pages/admin/LongDwell.jsx  Long dwell's rule hook and editor
  pages/admin/Tailgating.jsx  Tailgating's rule hook, event state and settings (A and B cells, Enabled)
  pages/admin/ManDown.jsx   Man down's rule hook and settings
  pages/admin/DwellChart.jsx  The Long dwell baseline chart in the statistical settings
  pages/admin/DirectionChart.jsx  The Wrong way baseline chart in the statistical settings
  pages/admin/Compass.jsx   The flagged directions as arrows over the still on Wrong way / Statistical
  pages/admin/distribution.jsx  The baseline charts' shared request, preview and loading text
  pages/StatisticsSettings.jsx  A camera's statistical settings (levels and advanced values)
  camera-placeholder.svg    Shown instead of the camera still while there is none
  Clip.jsx                  Shared clip player, thumbnail and status label
  api.js                    Existing API, formatting and interaction helpers
  style.css                 Shared styles, including the responsive navbar
```

A React **component** is a function that describes a piece of the interface.
`Navbar` receives `activePage` and `unseen` as **props** (inputs) from `App`.
It displays the available pages and the event badge.

`useNavigation` is a **hook**: a function that combines React state and effects
into reusable behavior. It reads the address on startup and listens for
`hashchange`, including browser Back and Forward. A normal link to `#/admin`
therefore opens Admin and survives a reload. The hook passes the available page names and addresses to the navbar. Timeline keeps its existing `?range=` parameter.

`App` stays mounted while the page changes, so its event collection and feed
continue running. The selected page is rendered inside the same `<main>`.
Admin does not wait for the Query API: its shell is usable while the API is
offline, although the header's status still reports the connection error.

The header's status (#837, FR-049) has one entry per camera from
`GET /health/cameras`, "Camera 1 · delivering" or "Camera 1 · not delivering",
after "Database offline" or "Camera status offline" when those checks fail.
With the API unreachable it shows only "Camera status unknown: API offline".
Pressing any entry opens the System status panel with each part's reason;
Esc or a click outside the panel and the entries closes it.

## Building the Admin editor

1. Start with `src/pages/Admin.jsx`. Run `npm run dev` and open
   `http://localhost:5173/#/admin` to see changes as you edit.
2. The grid (#106) lies over the whole image as rows × columns equal cells,
   row 0 at the top and column 0 at the left, the way the detector maps
   tracks (`docs/design/01-data-model.md`). Admin takes `cameraId`,
   `imageSrc`, `imageAlt`, `gridResolution` and `gridResolutions` as props;
   the grid tests render it through `tests/frontend/grid-harness.html` with
   those props. In the app the image is the camera's saved still,
   `GET /cameras/{id}/snapshot` (AD-15). "Take new still" sends
   `POST /cameras/{id}/snapshot` (`postImage` in `src/api.js`), only when
   clicked, and shows the JPEG it answers with, or the API's reason in a
   message. The A/B selection stays. If the still cannot be loaded (none
   taken yet, or the API offline), `camera-placeholder.svg` takes its place
   with the grid over it, so cells can still be marked. The resolution presets
   are 6×8 (the default), 12×16 and 24×32 (#106). Each cell is a CSS size
   container, so its A/B letter shrinks with the cell and cannot stretch a
   dense grid.
3. Cell selection (#107): the `A (start)`, `B (end)` and `Clear` modes apply
   to the clicked cell, so a cell is A, B or unselected, never both. Each
   `gridcell` carries `data-state` and a button for keyboard use. The optional
   `onSelectionChange` prop receives `{source_cells, destination_cells}` as
   zero-based `{row, column}` lists, the shape of a saved rule; the grid tests
   use it, the app does not pass it yet. Changing the resolution clears the
   selection until FR-029–031 decide otherwise. Keep editor-specific
   components and draft state inside the Admin feature. `App` and `Navbar` do
   not need to know which grid cells are selected.
4. Save rule sends the current resolution and the selection to
   `PUT /cameras/{id}/rules/wrong_direction` (`put` in `src/api.js`, ADR 0016
   section 4, #386) and shows the confirmation or the API's error. No A and no
   B cells save a disabled rule; only A or only B is rejected with a 422, whose
   messages are shown and the selection kept. The contract is in
   `docs/design/01-data-model.md` ("Saving through the Query API"). Any edit
   clears the confirmation.
   Tailgating (#855, FR-132) uses the same grid: A marks where a passage
   starts and B where it ends, with the same colours, letters and Mark cells
   as group, and an Enabled checkbox (FR-134). Save rule sends
   `grid_resolution`, `source_cells`, `destination_cells`, `min_delta`,
   `max_delta`, `enabled` and the loaded `version` to
   `PUT /cameras/{id}/rules/tailgating` (#850), and is off until A and B each
   have a cell and both intervals are valid. Minimum and Maximum time between
   passages (s) (#856, FR-133) edit `min_delta` and `max_delta`, with the
   labels and help texts of `config/defaults/tailgating.json`; a value outside
   0 <= minimum <= maximum <= 60 is marked at its field (`aria-invalid`, the
   message in its description) as it is typed, and Save rule is off. A
   409 (saved elsewhere meanwhile) shows as Rule not saved and keeps the edits.
   In the app (`<Admin loadSavedRule />`), opening Admin first reads the
   camera's saved rule, `GET /cameras/{id}/rules/wrong_direction` (ADR 0016),
   and shows its resolution and A/B cells for editing (FR-027, #295). The grid
   appears once the read is answered. Nothing saved (404) opens the default
   grid with no cells. Only the API's explicit `rule_not_found` response
   means no saved rule; other 404s are read failures. Any other failure shows
   an alert and disables Save rule, so an empty draft cannot replace the saved
   rule. The grid harness
   leaves `loadSavedRule` off, since it allows no request but the still. Agree
   further API contracts with the responsible teams before adding requests.
   The Event choice is a list in the editor panel, as many compact columns
   as fit (three on a laptop, one at 600 px or less), where each row shows the
   event and its saved rule-based state for
   the selected camera (#697, FR-115): **Loading…**, **Enabled**,
   **Disabled**, **Not configured**, **Default (not saved)** for Man down's
   defaults, **Enabled, no area** for Tailgating without both A and B cells, or **Not
   loaded** for a read failure or incomplete Tailgating settings. Each radio
   is named by its event only; the state is its description. Each event
   supplies its state from its own module in `pages/admin/`. The heading
   holds only the camera title and selector. There are no Saved rules / New
   rule tabs or overview table, and full settings remain in the editors.
   States come from the existing GET and successful PUT/DELETE responses,
   independently of unsaved edits. Failed writes keep the last backend state.
   This describes configuration, not worker health. Camera changes retain the
   existing confirmation and ignore late responses from another camera. The
   rule-based state stays while Statistical is selected; statistical editors
   remain independent of whether a rule-based configuration exists.
   **Clear all rules** in the heading (#671, FR-108) asks first, naming the
   camera and the five rule types, then sends `DELETE
   /cameras/{id}/rules/{type}` for all five, even if one fails. Each editor
   then shows nothing saved; Man down shows its defaults, read again. The
   status names each type that was not cleared, with the API's message, and
   that type keeps its saved values. The statistical settings are left
   alone. The button is off while any of the
   five rules loads, saves or deletes.
5. Layout: as in the configuration design draft, the camera (still, grid,
   Take new still) is on the left and a settings panel on the right; on a
   narrow screen the panel goes below. Each editor's actions (Save rule or
   Save settings, Delete rule, Clear grid) and status are the last row of the
   panel, so Save and the image keep their place between editors (#668).
   Side by side (above 900 px), Admin fills the window and only the settings
   panel scrolls, so the page, the heading and the camera stay still;
   stacked, the page scrolls. The
   heading is compact (camera name and choice on one line), so a short editor
   fits on a laptop screen.
   Choices are radios styled
   as pills, so they stay radios for the keyboard and the tests.
   Event and detector (#269): Admin first offers the event (Wrong way, Long
   dwell) and then Rule-based or Statistical. The choice only selects which
   settings are edited; both detectors keep running. Forbidden zone (#272) and
   the Long dwell limit (#273) join the choice when their editors are built.
   The Wrong way editor stays mounted while another choice is shown, so its
   edits are kept.
6. Statistical settings (`src/pages/StatisticsSettings.jsx`, #269) read
   `GET /cameras/{id}/statistics` (ADR 0014) when opened and show the saved
   direction and Long dwell levels, with "Custom" and its value when the
   saved threshold matches no level, and the editable values under Advanced
   settings. Levels, labels, rates and ranges come only from the response's
   `levels` and `parameters`. Advanced settings shows every entry of
   `parameters` by its `label`, with an (i) that opens its `help` (#510,
   FR-120), the same button as Admin's other (i) texts
   (`src/components/Info.jsx`); the key only names the input. Read-only
   settings (`k`, `timezone`) show their value, and the learning settings are
   editable as `editable` says. A 404 says the
   camera is unknown. The levels and values can be changed (#270): a level
   fills only its own detector's threshold (`alpha` or `dwell_percentile`),
   and a typed threshold that matches no level shows that detector as
   "Custom" with the value. Each numeric field shows its allowed and
   recommended range from `parameters`. Save settings (#271) sends one
   `PUT /cameras/{id}/statistics` with every loaded key of `statistics`, both
   levels (`custom` for a typed threshold) and the `file_version` the
   settings were loaded with, never together with a rule save. A 200 shows
   the saved direction and Long dwell versions and every warning; a 422 marks
   each rejected field (`aria-invalid`, the message in its description) and
   keeps the typed value; a 409 offers "Reload saved settings", which reads
   them again; a 404 says the camera is unknown. The 422 is read both as
   CT1's `{"errors": [{field, message}]}` and as `{"detail": [{loc, msg}]}`
   until the error format is agreed.
   Long dwell / Statistical also charts its baseline above Save settings
   (`src/pages/admin/DwellChart.jsx`, #676): an hour selector that starts at
   the current hour in the camera's `timezone`, and
   `GET /cameras/{id}/baselines/dwell/distribution` drawn as a hand-written
   SVG histogram with a dashed cut-off line, named by the sentence that
   explains it. While the typed `dwell_percentile` differs from the saved
   one, the chart asks with it and shows "Preview, not saved"; each request
   waits 300 ms after the last change. Loading, a missing baseline and errors
   are text, never an empty chart.
   Wrong way / Statistical charts its baseline the same way
   (`src/pages/admin/DirectionChart.jsx`, #677):
   `GET /cameras/{id}/baselines/direction/distribution` drawn as a
   histogram, one bar per bin as high as its `count`, with a dashed line at
   `alpha * n` labelled with the alpha percentage. Headings are 0° right and 90° up as in `derivation/geometry.py`:
   the axis shows an arrow (→ ↑ …) at each multiple of 45°. The chart hands
   its flagged bins (preview or saved) up through `onFlagged` to Admin, with
   the settings' `k`, and the overlay on the camera still
   (`src/pages/admin/Compass.jsx`, decoration only, #1162) draws each run of
   neighbouring flagged bins as faint red arrows repeating over the whole
   image at the run's middle heading (270°–90° flagged: arrows pointing
   right), since a heading is a direction, not a place. A small dial in the
   bottom-right corner shows all k bins, the flagged ones hatched red, with
   "Red arrows: moving this way anywhere in the image is flagged" or "No
   direction is flagged" below it. Bins are named by degree range
   and, on multiples of 45°, by image direction ("0°–45°, right to
   up-right"); flagged bars are hatched in the alert colour and listed in the
   "Flagged: …" sentence that names the chart. The typed `alpha` previews it
   as above.
   Wrong way, Long dwell and High speed label the count y-axis Tracks;
   Gathering labels it Groups (#1177). Integer ticks start at zero and share the bars’ linear
   scale, including single-sample, all-zero and inactive distributions. These
   are baseline samples, not detected events. `src/pages/admin/CountAxis.jsx`
   supplies the scale and axis; thresholds and flags still come from the API.
   High speed shows the selected hour's sample count and active/inactive
   status beside its histogram, with no separate hourly table.
   The request, preview and loading text are shared in
   `src/pages/admin/distribution.jsx`.
   An Admin link does not provide
   authentication or authorization.

For another page, add its address and label to `PAGES`, create its component
under `pages/`, and render it in `App`. The navbar reads the links from `PAGES`.

## Shared visual style

The interface uses the Lovable prototype as a visual reference, implemented
with the existing React components and plain CSS. Header and content share a
centered width (`--page`). Above 900 px the brand, navigation and status share
one row, and a status too long to fit ends in "…" (the full text is in its
tooltip and the System status dialog); at 900 px and below the navigation
moves to a second row. A thin yellow underline on the header's bottom border
marks the active page, and each page starts directly under the header. White
content surfaces sit on a very light gray background.
Sora headings, Manrope UI text and IBM Plex Mono metadata are loaded from
Google Fonts; system fonts are the fallback when unavailable. No prototype
routing, data layer or application dependencies are imported. This is not
certification against an official Axis design system.

The variables at the top of `src/style.css` are the shared design choices:
`--bg` and `--surface` for white surfaces, `--surface-2` for subtle gray,
`--text` and `--muted` for readable text, `--yellow` for highlights and
`--down` for errors. `--yellow-text` is a darker tone for text inside yellow
status labels; bright yellow text is hard to read on white. Keyboard focus
uses a dark outline. Existing healthy-status labels retain a dark green.

Use these variables when building the editor so new controls match the rest
of the UI. Keep Admin-specific layout rules scoped to its classes; shared
navbar, button and status styles stay in the common stylesheet.

## Verification

From the repository root, using the prerequisites in
[`tests/README.md`](../../tests/README.md#browser-checks):

```sh
npm run test:ui --prefix tests/frontend
npm run build --prefix src/frontend
```

W-T 41-200–203 cover Admin offline/reload, navigation history, keyboard use on
a narrow screen, and opening a notification received while in Admin.
W-T 41-204 checks the light theme and at least 4.5:1 text contrast for selected
navigation, Admin labels, offline status, pending video and the primary button.
The #121 Events cleanup fix is preserved after the move to `pages/Events.jsx`.
W-T 41-26 verifies navigation/session retention without an expected failure.
The main-provided W-T 41-146–151 navigation tests are active for #142.
