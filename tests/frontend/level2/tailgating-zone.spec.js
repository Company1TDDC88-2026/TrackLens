import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  HEADINGS, TYPES, answerDiscard, cellStates, choose, chooseResolution, discardDialog, discardMessage, markWrongWay, openAdmin,
  openEditor, pill, rowMajor, rules, saveButton, saveStatus,
} from "../admin-helpers.js";

const fixture = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/tailgating-zone.json"),
  "utf8",
));

const grid = (page) => page.getByRole("grid", { name: "Tailgating grid", exact: true });
const cells = (page) => grid(page).getByRole("gridcell");
const enabled = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });
const resolution = (page) => page.getByRole("combobox", { name: "Grid resolution", exact: true });
const resolutionValue = ({ rows, columns }) => `${rows}x${columns}`;
// openAdmin serves no still, so Admin shows the placeholder (as in forbidden-zone.spec.js)
const image = (page, { image_alt }) => page.getByRole("img", { name: new RegExp(`^(${image_alt}|Camera image placeholder)$`) });
const cell = (page, position, columns) => cells(page).nth(position.row * columns + position.column);

async function openTailgating(page, saved = {}) {
  await openAdmin(page, saved);
  await openEditor(page, "tailgating");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
}

// Since #855 the cells are source (A) and destination (B) cells, marked as
// for Wrong way; a click marks with the chosen mode, A (start) by default.
// expected: {A, B} as cellStates gives them; empty lists are left out
async function expectCells(page, expected, columns) {
  const sorted = Object.fromEntries(Object.entries(expected).filter(([, list]) => list.length)
    .map(([state, list]) => [state, rowMajor(list)]));
  await expect.poll(() => cellStates(page, "tailgating", columns)).toEqual(sorted);
}
const passage = (rule, a = []) => ({ A: [...rule.source_cells, ...a], B: rule.destination_cells });

test("46-70_tailgating_editor_renders_supplied_state @issue-513", async ({ page }) => {
  const state = fixture.camera_1;
  await openTailgating(page, { tailgating: state });

  await expect(image(page, state)).toBeVisible();
  await expect(resolution(page)).toHaveValue(resolutionValue(state.grid_resolution));
  await expect(cells(page)).toHaveCount(state.grid_resolution.rows * state.grid_resolution.columns);
  await expectCells(page, passage(state), state.grid_resolution.columns);
  await expect(enabled(page)).toBeChecked();
});

test("46-71_selecting_and_deselecting_tailgating_cells_updates_the_zone @issue-513", async ({ page }) => {
  const state = fixture.camera_1;
  await openTailgating(page, { tailgating: { ...state, source_cells: [], destination_cells: [] } });

  const selected = cell(page, fixture.new_cell, state.grid_resolution.columns);
  await selected.getByRole("button").click();
  await expectCells(page, { A: [fixture.new_cell] }, state.grid_resolution.columns);
  await expect(selected.getByRole("button")).toHaveAccessibleName(/A \(start\)/);
  await page.getByRole("radio", { name: "Clear", exact: true }).check();
  await selected.getByRole("button").click();
  await expectCells(page, {}, state.grid_resolution.columns);
  await expect(selected.getByRole("button")).toHaveAccessibleName(/unselected/i);
});

test("46-72_enabled_toggle_preserves_tailgating_cells_and_cell_edits_preserve_enabled @issue-513", async ({ page }) => {
  const state = fixture.camera_1;
  await openTailgating(page, { tailgating: state });

  await enabled(page).uncheck();
  await expect(enabled(page)).not.toBeChecked();
  await expectCells(page, passage(state), state.grid_resolution.columns);
  await cell(page, fixture.new_cell, state.grid_resolution.columns).getByRole("button").click();
  await expectCells(page, passage(state, [fixture.new_cell]), state.grid_resolution.columns);
  await expect(enabled(page)).not.toBeChecked();
  await enabled(page).check();
  await expect(enabled(page)).toBeChecked();
  await expectCells(page, passage(state, [fixture.new_cell]), state.grid_resolution.columns);
});

test("46-73_tailgating_state_is_isolated_between_cameras @issue-513", async ({ page }) => {
  await openTailgating(page, {
    tailgating: fixture.camera_1,
    [`2:tailgating`]: fixture.camera_2,
  });

  await expect(image(page, fixture.camera_1)).toBeVisible();
  await expect(resolution(page)).toHaveValue(resolutionValue(fixture.camera_1.grid_resolution));
  await expectCells(page, passage(fixture.camera_1), fixture.camera_1.grid_resolution.columns);
  await expect(enabled(page)).toBeChecked();

  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await expect(image(page, fixture.camera_2)).toBeVisible();
  await expect(resolution(page)).toHaveValue(resolutionValue(fixture.camera_2.grid_resolution));
  await expectCells(page, passage(fixture.camera_2), fixture.camera_2.grid_resolution.columns);
  await expect(enabled(page)).not.toBeChecked();
});

test("46-74_resolution_change_confirmation_clears_or_preserves_tailgating_cells @issue-513", async ({ page }) => {
  const state = fixture.camera_1;
  await openTailgating(page, { tailgating: state });

  expect(await chooseResolution(page, fixture.resolutions[1], "dismiss")).toBe(true);
  await expect(resolution(page)).toHaveValue(resolutionValue(state.grid_resolution));
  await expectCells(page, passage(state), state.grid_resolution.columns);

  expect(await chooseResolution(page, fixture.resolutions[1], "accept")).toBe(true);
  await expect(resolution(page)).toHaveValue(resolutionValue(fixture.resolutions[1]));
  await expectCells(page, {}, fixture.resolutions[1].columns);
  await expect(enabled(page)).toBeChecked();
});

// #521: Tailgating in Admin's event selector, with its Rule-based (#513,
// #519) view; its Statistical view was removed with US-021 (#1292). Editor
// state is supplied through the same rule routes as those issues; nothing here
// fixes a backend payload.
const radio = (page, name) => pill(page, name);
async function select(page, name) {
  const type = Object.keys(TYPES).find((type) => TYPES[type] === name);
  if (type) await openEditor(page, type);
  else await radio(page, name).check();
}
const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });
const confirmation = (page) => page.getByRole("alertdialog")
  .or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
const OTHER_HEADINGS = [
  "Wrong way configuration", "Forbidden zone configuration", "Long dwell configuration",
  "Man down configuration", "Statistical settings",
];
const bothCameras = {
  tailgating: fixture.camera_1,
  [`2:tailgating`]: fixture.camera_2,
};

// as in man-down-form.spec.js: the camera-change confirmation of !331
async function chooseCamera(page, id, reply) {
  let asked = false;
  const native = async (dialog) => {
    asked = true;
    await (reply === "accept" ? dialog.accept() : dialog.dismiss());
  };
  page.once("dialog", native);
  await cameraChoice(page).selectOption(String(id));
  try {
    await confirmation(page).first().waitFor({ state: "visible", timeout: 1_500 });
  } catch {
    page.off("dialog", native);
    return asked;
  }
  const name = reply === "accept" ? /switch camera|confirm|continue/i : /cancel|keep|stay/i;
  await confirmation(page).first().getByRole("button", { name }).click();
  return true;
}

async function expectNoOtherEditor(page, ...headings) {
  for (const name of [...OTHER_HEADINGS, ...headings]) {
    await expect(page.getByRole("heading", { name, exact: true })).toHaveCount(0);
  }
}

test("46-387_tailgating_is_an_event_choice_by_mouse_and_keyboard @issue-521", async ({ page }) => {
  await openAdmin(page, {});

  for (const name of ["Wrong way", "Forbidden zone", "Long dwell", "Tailgating", "Man down"]) {
    await expect(radio(page, name)).toBeVisible();
  }
  await radio(page, "Tailgating").click();
  await expect(radio(page, "Tailgating")).toBeChecked();
  await expect(radio(page, "Rule-based")).toBeChecked();
  await expect(radio(page, "Statistical")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();

  await openEditor(page, "wrong_direction");
  await radio(page, "Rule-based").check();
  await radio(page, "Tailgating").focus();
  await page.keyboard.press("Space");
  await expect(radio(page, "Tailgating")).toBeChecked();
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
});

test("46-388_tailgating_rule_based_shows_zone_editor_for_selected_camera @issue-521", async ({ page }) => {
  await openAdmin(page, bothCameras);
  await openEditor(page, "tailgating");

  await expect(radio(page, "Rule-based")).toBeChecked();
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  await expect(grid(page)).toBeVisible();
  await expectCells(page, passage(fixture.camera_1), fixture.camera_1.grid_resolution.columns);
  await expect(enabled(page)).toBeChecked();
  await expectNoOtherEditor(page);

  await cameraChoice(page).selectOption("2");
  await expect(resolution(page)).toHaveValue(resolutionValue(fixture.camera_2.grid_resolution));
  await expectCells(page, passage(fixture.camera_2), fixture.camera_2.grid_resolution.columns);
  await expect(enabled(page)).not.toBeChecked();
});

test("46-390_selecting_events_and_detectors_sends_no_save_or_delete_and_toggles_nothing @issue-521", async ({ page }) => {
  const state = await openAdmin(page, bothCameras);
  const choices = [
    "Tailgating", "Rule-based", "Wrong way", "Long dwell", "Statistical",
    "Tailgating", "Rule-based", "Forbidden zone", "Man down", "Tailgating",
  ];

  for (const name of choices) await select(page, name);
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  await expect(enabled(page)).toBeChecked();
  await expectCells(page, passage(fixture.camera_1), fixture.camera_1.grid_resolution.columns);
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

// Since #673 no draft is kept: the Tailgating zone asks before a switch
// discards it.
test("46-391_the_tailgating_editor_asks_before_discarding_across_event_switches @issue-521 @issue-673", async ({ page }) => {
  const state = await openAdmin(page, { ...bothCameras, wrong_direction: rules.saved.wrong_direction });
  const wrongWay = rules.saved.wrong_direction;
  const wrongWayColumns = wrongWay.grid_resolution.columns;
  const saved = fixture.camera_1;
  const draftResolution = fixture.resolutions[1];
  await markWrongWay(page, "A (start)", rules.wrong_way_edit.add_a, wrongWayColumns);

  // Wrong way's edit is discarded on the way to Tailgating
  await choose(page, "Tailgating");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Rule-based"));
  await answerDiscard(page, "Discard");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  await chooseResolution(page, draftResolution, "accept");
  await cell(page, fixture.new_cell, draftResolution.columns).getByRole("button").click();

  // the zone asks before another event; Cancel keeps it, Discard leaves it
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Tailgating", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await expect(radio(page, "Tailgating")).toBeChecked();
  await expect(resolution(page)).toHaveValue(resolutionValue(draftResolution));
  await expectCells(page, { A: [fixture.new_cell] }, draftResolution.columns);
  await choose(page, "Long dwell");
  await answerDiscard(page, "Discard");
  await expect(page.getByRole("heading", { name: "Long dwell configuration", exact: true })).toBeVisible();
  await choose(page, "Tailgating");
  await expect(discardDialog(page)).toHaveCount(0);

  // every editor shows its saved settings again, without asking
  await expect(resolution(page)).toHaveValue(resolutionValue(saved.grid_resolution));
  await expectCells(page, passage(saved), saved.grid_resolution.columns);
  await expect(enabled(page)).toBeChecked();
  await openEditor(page, "wrong_direction");
  await expect(discardDialog(page)).toHaveCount(0);
  await expect.poll(() => cellStates(page, "wrong_direction", wrongWayColumns)).toEqual({
    A: rowMajor(wrongWay.source_cells), B: rowMajor(wrongWay.destination_cells),
  });
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

// Since #673 choosing another event with the unsaved zone asks; Cancel keeps
// the draft for the camera switch that follows.
test("46-392_camera_change_confirmation_keeps_or_replaces_rule_based_tailgating_draft @issue-521 @issue-673", async ({ page }) => {
  const state = await openAdmin(page, bothCameras);
  const { columns } = fixture.camera_1.grid_resolution;
  await openEditor(page, "tailgating");
  await cell(page, fixture.new_cell, columns).getByRole("button").click();
  await enabled(page).uncheck();

  expect(await chooseCamera(page, 2, "dismiss")).toBe(true);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 1");
  await expectCells(page, passage(fixture.camera_1, [fixture.new_cell]), columns);
  await expect(enabled(page)).not.toBeChecked();
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Tailgating", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await expect(radio(page, "Tailgating")).toBeChecked();
  await expectCells(page, passage(fixture.camera_1, [fixture.new_cell]), columns);

  expect(await chooseCamera(page, 2, "accept")).toBe(true);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 2");
  await expectCells(page, passage(fixture.camera_2), fixture.camera_2.grid_resolution.columns);
  await expect(enabled(page)).not.toBeChecked();
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

// ADR 0016: a 404 for tailgating is "no rule", a valid state, so the operator
// gets an empty, editable zone to create the first one. Values not supplied
// are an answer still on its way or one that failed (#636).
test("46-394_absent_tailgating_values_show_loading_or_unavailable_state_without_defaults @issue-521", async ({ page }) => {
  const state = await openAdmin(page, {
    [`2:tailgating`]: fixture.camera_2,
  });
  const loading = page.getByText(/loading/i).and(page.locator(":visible")).first();
  const unavailable = page.getByText(/unavailable|not available|not loaded/i).and(page.locator(":visible")).first();
  const { default_resolution: empty } = rules;

  // no saved rule (404): an empty, editable zone and no error
  await openEditor(page, "tailgating");
  await expect(resolution(page)).toHaveValue(resolutionValue(empty));
  await expect(cells(page)).toHaveCount(empty.rows * empty.columns);
  await expectCells(page, {}, empty.columns);
  await expect(enabled(page)).not.toBeChecked();
  await expect(enabled(page)).toBeEnabled();
  await expect(unavailable).toHaveCount(0);
  await expect(cell(page, fixture.new_cell, empty.columns).getByRole("button")).toBeEnabled();

  // the answer is on its way: loading, and no zone or values yet
  let release;
  state.hold.tailgating = new Promise((resolve) => { release = resolve; });
  await cameraChoice(page).selectOption("2");
  await expect(loading).toBeVisible();
  await expect(grid(page)).toHaveCount(0);
  await expect(enabled(page)).toHaveCount(0);
  release();
  await expect(enabled(page)).not.toBeChecked();
  await expect(resolution(page)).toHaveValue(resolutionValue(fixture.camera_2.grid_resolution));
  await expectCells(page, passage(fixture.camera_2), fixture.camera_2.grid_resolution.columns);

  // the answer failed: unavailable, and no made-up zone or values
  state.answer.tailgating = { status: 500, body: { error: "internal" } };
  await cameraChoice(page).selectOption("1");
  await expect(unavailable).toBeVisible();
  await expect(grid(page)).toHaveCount(0);
  await expect(enabled(page)).toHaveCount(0);
});

test("46-395_event_info_explains_tailgating @issue-521", async ({ page }) => {
  await openAdmin(page, {});

  await page.getByRole("button", { name: "About Event", exact: true }).click();
  const about = page.getByRole("region", { name: "About Event", exact: true });
  await expect(about).toContainText(/Tailgating/);
  await expect(about).toContainText(/from an A \(start\) cell to a B \(end\) cell and another person follows/);
  for (const name of ["Wrong way", "Forbidden zone", "Long dwell"]) await expect(about).toContainText(name);
});

test("46-396_existing_event_choices_still_open_their_editors @issue-521", async ({ page }) => {
  await openAdmin(page, bothCameras);
  await openEditor(page, "tailgating");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();

  const editors = [
    ["wrong_direction", "rule", HEADINGS.wrong_direction],
    ["forbidden_zone", "rule", HEADINGS.forbidden_zone],
    ["long_dwell", "rule", HEADINGS.long_dwell],
    ["long_dwell", "statistical", HEADINGS.statistical],
    ["wrong_direction", "statistical", HEADINGS.statistical],
  ];
  for (const [type, detector, heading] of editors) {
    await openEditor(page, type, detector);
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: /tailgating configuration/i })).toHaveCount(0);
  }
  await openEditor(page, "man_down");
  await expect(page.getByRole("heading", { name: "Man down configuration", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: /tailgating configuration/i })).toHaveCount(0);
});

// #638: Save rule sends the rule-based tailgating editor to PUT
// /cameras/{id}/rules/tailgating (FR-122, #536); since #855 the A and B cells
// with the loaded deltas and version (#850).
test("46-403_save_rule_sends_the_tailgating_configuration @issue-638", async ({ page }) => {
  const state = await openAdmin(page, { tailgating: fixture.camera_1 });
  const { grid_resolution } = fixture.camera_1;
  await openEditor(page, "tailgating");
  await cell(page, fixture.new_cell, grid_resolution.columns).getByRole("button").click();
  await enabled(page).uncheck();

  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  const { version, source_cells, destination_cells, min_delta, max_delta } = fixture.camera_1;
  expect(state.puts).toEqual([{
    type: "tailgating",
    camera: fixture.camera_1.camera_id,
    body: {
      version, grid_resolution, source_cells: rowMajor([...source_cells, fixture.new_cell]), destination_cells,
      min_delta, max_delta, enabled: false,
    },
  }]);
});

test("46-404_save_rule_shows_the_api_messages_when_the_save_is_rejected @issue-638", async ({ page }) => {
  const state = await openAdmin(page, bothCameras);
  await openEditor(page, "tailgating");
  await cell(page, fixture.new_cell, fixture.camera_1.grid_resolution.columns).getByRole("button").click();
  state.answer.tailgating = { status: 422, body: fixture.invalid_save };

  await saveButton(page).click();
  await expect(saveStatus(page)).toContainText(`Rule not saved: ${fixture.invalid_save.errors[0].message}`);
  // the edits are still unsaved, so changing camera asks first
  expect(await chooseCamera(page, 2, "dismiss")).toBe(true);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 1");
});

test("46-405_save_rule_is_off_while_saving @issue-638", async ({ page }) => {
  const state = await openAdmin(page, { tailgating: fixture.camera_1 });
  await openEditor(page, "tailgating");
  await expect(saveButton(page)).toBeEnabled();

  let release;
  state.hold.tailgating = new Promise((resolve) => { release = resolve; });
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Saving…");
  await expect(saveButton(page)).toBeDisabled();
  release();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
});

test("46-406_a_saved_tailgating_rule_changes_camera_without_asking @issue-638", async ({ page }) => {
  await openAdmin(page, bothCameras);
  await openEditor(page, "tailgating");
  await cell(page, fixture.new_cell, fixture.camera_1.grid_resolution.columns).getByRole("button").click();

  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(await chooseCamera(page, 2, "accept")).toBe(false);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 2");
  await expectCells(page, passage(fixture.camera_2), fixture.camera_2.grid_resolution.columns);
});
