import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  answerDiscard, cellStates, choose, discardDialog, discardMessage, openAdmin, openEditor, rowMajor, rules, saveButton,
  saveStatus, unsavedLine,
} from "../admin-helpers.js";

// Tailgating as a passage from source cells (A) to destination cells (B)
// (#855, FR-132; ADR 0016 and ADR 0019, updates of 2026-11-16). The editor
// marks cells as Wrong way does: a "Mark cells as" group with A (start),
// B (end) and Clear, and the cells' data-state A or B. The body of
// PUT /cameras/{id}/rules/tailgating is #850's six fields with the loaded
// version (ADR 0016, FR-117). The delta fields are FR-133: these tests
// only check that the saved deltas are sent back unchanged.
const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/tailgating-passage.json"), "utf8"));
const saved = fixture.camera_1;
const { columns } = saved.grid_resolution;
const { new_a: newA, new_b: newB } = fixture.edits;

const grid = (page) => page.getByRole("grid", { name: "Tailgating grid", exact: true });
const cell = (page, { row, column }, width = columns) => grid(page).getByRole("gridcell").nth(row * width + column);
const legend = (page) => page.getByRole("group", { name: "Mark cells as" });
const enabled = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });
const states = (page, width = columns) => cellStates(page, "tailgating", width);
const savedStates = { A: rowMajor(saved.source_cells), B: rowMajor(saved.destination_cells) };

async function openTailgating(page, savedRules = { tailgating: saved }) {
  const state = await openAdmin(page, savedRules);
  await openEditor(page, "tailgating");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  return state;
}

// mark (A (start), B (end)) or clear (Clear) one cell
async function mark(page, mode, position, width = columns) {
  await legend(page).getByRole("radio", { name: mode, exact: true }).check();
  await cell(page, position, width).getByRole("button").click();
}

const background = (locator) => locator.evaluate((element) => getComputedStyle(element).backgroundColor);

test("47-CT2-67 a_and_b_are_selected_separately_with_a_legend @issue-855", async ({ page }) => {
  await openTailgating(page);

  for (const mode of ["A (start)", "B (end)", "Clear"]) {
    await expect(legend(page).getByRole("radio", { name: mode, exact: true })).toBeVisible();
  }
  await expect.poll(() => states(page)).toEqual(savedStates);
  const colours = [
    await background(cell(page, saved.source_cells[0])),
    await background(cell(page, saved.destination_cells[0])),
    await background(cell(page, newA)),
  ];
  expect(new Set(colours).size).toBe(3);

  await mark(page, "A (start)", newA);
  await mark(page, "B (end)", newB);
  await expect.poll(() => states(page)).toEqual({
    A: rowMajor([...saved.source_cells, newA]), B: rowMajor([...saved.destination_cells, newB]),
  });
  await expect(cell(page, newA).getByRole("button")).toHaveAccessibleName(/A \(start\)/);
  await expect(cell(page, newB).getByRole("button")).toHaveAccessibleName(/B \(end\)/);

  await mark(page, "Clear", newA);
  await mark(page, "Clear", newB);
  await expect.poll(() => states(page)).toEqual(savedStates);
});

test("47-CT2-68 the_enabled_control_is_kept @issue-855", async ({ page }) => {
  await openTailgating(page);

  await expect(enabled(page)).toBeChecked();
  await enabled(page).uncheck();
  await expect.poll(() => states(page)).toEqual(savedStates);
  await mark(page, "A (start)", newA);
  await mark(page, "B (end)", newB);
  await expect(enabled(page)).not.toBeChecked();
  await enabled(page).check();
  await expect.poll(() => states(page)).toEqual({
    A: rowMajor([...saved.source_cells, newA]), B: rowMajor([...saved.destination_cells, newB]),
  });
});

test("47-CT2-69 save_sends_the_six_values_and_the_version_and_shows_a_409 @issue-855", async ({ page }) => {
  const state = await openTailgating(page);
  await mark(page, "A (start)", newA);
  await mark(page, "B (end)", newB);
  await enabled(page).uncheck();

  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toEqual([{
    type: "tailgating",
    camera: saved.camera_id,
    body: {
      version: saved.version,
      grid_resolution: saved.grid_resolution,
      source_cells: rowMajor([...saved.source_cells, newA]),
      destination_cells: rowMajor([...saved.destination_cells, newB]),
      min_delta: saved.min_delta,
      max_delta: saved.max_delta,
      enabled: false,
    },
  }]);

  // saved elsewhere meanwhile: 409, shown as for the other rules, edits kept
  await mark(page, "Clear", newB);
  state.answer.tailgating = { status: 409, body: fixture.conflict };
  await saveButton(page).click();
  await expect(page.getByRole("status").filter({ hasText: /changed elsewhere/ })).toBeVisible();
  await expect(page.getByText("Rule saved.", { exact: true })).toHaveCount(0);
  await expect.poll(() => states(page)).toEqual({
    A: rowMajor([...saved.source_cells, newA]), B: rowMajor(saved.destination_cells),
  });
});

test("47-CT2-70 save_is_off_until_a_and_b_each_have_a_cell @issue-855", async ({ page }) => {
  const state = await openTailgating(page);
  await expect(saveButton(page)).toBeEnabled();

  for (const position of saved.source_cells) await mark(page, "Clear", position);
  await expect.poll(() => states(page)).toEqual({ B: savedStates.B });
  await expect(saveButton(page)).toBeDisabled();
  await mark(page, "A (start)", newA);
  await expect(saveButton(page)).toBeEnabled();

  for (const position of saved.destination_cells) await mark(page, "Clear", position);
  await expect.poll(() => states(page)).toEqual({ A: [newA] });
  await expect(saveButton(page)).toBeDisabled();
  await mark(page, "B (end)", newB);
  await expect(saveButton(page)).toBeEnabled();
  expect(state.puts).toEqual([]);
});

// a camera without a valid configuration, also a sprint 3 file (FR-285),
// answers 404 rule_not_found: an empty, editable grid and no error
test("47-CT2-71 a_404_opens_with_no_cells @issue-855", async ({ page }) => {
  const state = await openTailgating(page, {});
  const { default_resolution: empty } = rules;

  await expect.poll(() => state.gets.filter((get) => get.type === "tailgating").length).toBeGreaterThan(0);
  await expect(grid(page).getByRole("gridcell")).toHaveCount(empty.rows * empty.columns);
  await expect.poll(() => states(page, empty.columns)).toEqual({});
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(saveButton(page)).toBeDisabled();
  await mark(page, "A (start)", newA, empty.columns);
  await mark(page, "B (end)", newB, empty.columns);
  await expect.poll(() => states(page, empty.columns)).toEqual({ A: [newA], B: [newB] });
});

for (const [mode, position] of [["A (start)", newA], ["B (end)", newB]]) {
  test(`47-CT2-72 a_and_b_changes_are_listed_as_unsaved @issue-855 (${mode})`, async ({ page }) => {
    const state = await openTailgating(page);
    await expect(unsavedLine(page)).toHaveCount(0);

    await mark(page, mode, position);
    await expect(unsavedLine(page)).toBeVisible();
    await choose(page, "Wrong way");
    await expect(discardDialog(page)).toContainText(discardMessage("Tailgating", "Rule-based"));
    await answerDiscard(page, "Cancel");
    await expect(unsavedLine(page)).toBeVisible();
    await expect.poll(() => states(page)).not.toEqual(savedStates);

    await choose(page, "Wrong way");
    await answerDiscard(page, "Discard");
    await openEditor(page, "tailgating");
    await expect(discardDialog(page)).toHaveCount(0);
    await expect(unsavedLine(page)).toHaveCount(0);
    await expect.poll(() => states(page)).toEqual(savedStates);
    expect(state.puts).toEqual([]);
  });
}

// The minimum and maximum passage intervals (#856, FR-133), replacing the
// sprint 3 distance field. Labels and help texts come from
// config/defaults/tailgating.json; the limits are 0 <= min_delta <=
// max_delta <= 60 s (decided 2026-11-17). The help may be a hint next to
// the field or behind its (i) (decided for these tests 2026-11-18). An error
// is shown at the field (aria-invalid with the message in its description)
// and nothing is saved: Save is disabled, or a click sends no PUT.
const defaults = JSON.parse(fs.readFileSync(path.join(root, "config/defaults/tailgating.json"), "utf8"));
const { intervals } = fixture;
const FIELDS = ["min_delta", "max_delta"];
const field = (page, name) => page.getByRole("spinbutton", { name: defaults[name].label, exact: true });

async function openIntervals(page, savedRules = { tailgating: saved }) {
  const state = await openAdmin(page, savedRules);
  await openEditor(page, "tailgating");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  return state;
}

// the text of the elements that describe a field
const description = (input) => input.evaluate((el) => (el.getAttribute("aria-describedby") ?? "").split(" ")
  .map((id) => document.getElementById(id)?.textContent ?? "").join(" "));

async function expectHelp(page, name) {
  const { label, help } = defaults[name];
  const input = field(page, name);
  const nearby = `${await description(input)} ${await input.evaluate((el) => el.parentElement?.textContent ?? "")}`;
  if (nearby.includes(help)) return;
  const info = page.getByRole("button", { name: `About ${label}`, exact: true });
  await expect(info, `${label}: the help text next to the field or behind its (i)`).toHaveCount(1);
  await info.click();
  await expect(page.getByRole("region", { name: `About ${label}`, exact: true })).toContainText(help);
}

async function enter(page, values) {
  for (const [name, value] of Object.entries(values)) await field(page, name).fill(value);
}

// an error message besides the help text
async function expectError(page, name) {
  const input = field(page, name);
  await expect(input).toHaveAttribute("aria-invalid", "true");
  await expect.poll(async () => (await description(input)).replace(defaults[name].help, "").trim()).not.toBe("");
}

async function expectSaveBlocked(page, state) {
  if (await saveButton(page).isEnabled()) await saveButton(page).click();
  await expect(page.getByText("Rule saved.", { exact: true })).toHaveCount(0);
  expect(state.puts).toEqual([]);
}

test("47-CT2-73 two_interval_fields_with_the_default_labels_and_help_and_no_distance @issue-856", async ({ page }) => {
  await openIntervals(page);

  for (const name of FIELDS) {
    await expect(field(page, name)).toBeVisible();
    await expectHelp(page, name);
  }
  await expect(page.getByRole("spinbutton", { name: "Maximum distance between people", exact: true })).toHaveCount(0);
  await expect(page.getByLabel(/distance/i)).toHaveCount(0);
});

for (const values of intervals.valid) {
  test(`47-CT2-74 a_valid_interval_is_saved @issue-856 (${values.min_delta} to ${values.max_delta} s)`, async ({ page }) => {
    const state = await openIntervals(page);
    await enter(page, values);
    for (const name of FIELDS) await expect(field(page, name)).not.toHaveAttribute("aria-invalid", "true");

    await saveButton(page).click();
    await expect(saveStatus(page)).toHaveText("Rule saved.");
    expect(state.puts).toEqual([{
      type: "tailgating",
      camera: saved.camera_id,
      body: {
        version: saved.version,
        grid_resolution: saved.grid_resolution,
        source_cells: rowMajor(saved.source_cells),
        destination_cells: rowMajor(saved.destination_cells),
        min_delta: Number(values.min_delta),
        max_delta: Number(values.max_delta),
        enabled: saved.enabled,
      },
    }]);
  });
}

test("47-CT2-75 minimum_above_maximum_shows_an_error_and_blocks_save @issue-856", async ({ page }) => {
  const state = await openIntervals(page);
  await enter(page, intervals.min_above_max);

  // either field may carry the message
  await expect.poll(async () => {
    const invalid = [];
    for (const name of FIELDS) if ((await field(page, name).getAttribute("aria-invalid")) === "true") invalid.push(name);
    return invalid;
  }).not.toEqual([]);
  for (const name of FIELDS) {
    if ((await field(page, name).getAttribute("aria-invalid")) === "true") await expectError(page, name);
    await expect(field(page, name)).toHaveValue(intervals.min_above_max[name]);
  }
  await expectSaveBlocked(page, state);
});

for (const { field: name, value } of intervals.out_of_range) {
  test(`47-CT2-76 a_value_outside_0_to_60_shows_an_error_and_blocks_save @issue-856 (${name} ${value})`, async ({ page }) => {
    const state = await openIntervals(page);
    await enter(page, { [name]: value });

    await expectError(page, name);
    await expect(field(page, name)).toHaveValue(value);
    await expectSaveBlocked(page, state);
  });
}

for (const name of FIELDS) {
  test(`47-CT2-77 saved_intervals_are_shown_and_changes_are_listed_as_unsaved @issue-856 (${name})`, async ({ page }) => {
    const state = await openIntervals(page);
    const expectSaved = async () => {
      for (const each of FIELDS) await expect(field(page, each)).toHaveValue(String(saved[each]));
    };
    await expectSaved();
    await expect(unsavedLine(page)).toHaveCount(0);

    await enter(page, { [name]: intervals.change[name] });
    await expect(unsavedLine(page)).toBeVisible();
    await choose(page, "Wrong way");
    await expect(discardDialog(page)).toContainText(discardMessage("Tailgating", "Rule-based"));
    await answerDiscard(page, "Cancel");
    await expect(unsavedLine(page)).toBeVisible();
    await expect(field(page, name)).toHaveValue(intervals.change[name]);

    await choose(page, "Wrong way");
    await answerDiscard(page, "Discard");
    await openEditor(page, "tailgating");
    await expect(discardDialog(page)).toHaveCount(0);
    await expect(unsavedLine(page)).toHaveCount(0);
    await expectSaved();
    expect(state.puts).toEqual([]);
  });
}
