import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  TYPES, answerDiscard, cellStates, choose, discardDialog, discardMessage, openAdmin, openEditor, pill, rowMajor, rules, saveButton,
} from "../admin-helpers.js";

// Rule status on Admin (#664). Since #697 each Event radio has its rule's
// saved state as its description, instead of one "Selected rule status" in
// the heading with Open editor, so every test reads the state from the list
// (stateOf(page, type)).

const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/enabled-rules.json"), "utf8"));
const bagHandover = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/bag-handover.json"), "utf8"));
const saved = { ...rules.saved, tailgating: data.tailgating, man_down: data.man_down, bag_handover: bagHandover.saved };
const stateOf = (page, type) => pill(page, TYPES[type]);
const expectState = (page, type, text) => expect(stateOf(page, type), type).toHaveAccessibleDescription(text);
const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });
const panel = (page) => page.getByRole("region", { name: "Rule editor", exact: true });
const field = (page, name) => page.getByRole("spinbutton", { name, exact: true });

function deferred() {
  let release;
  const promise = new Promise((resolve) => { release = resolve; });
  return { promise, release };
}

async function reopen(page) {
  await page.getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
}

async function edit(page, type) {
  await openEditor(page, type);
  if (type === "wrong_direction" || type === "forbidden_zone") {
    await page.getByRole("button", { name: "Clear grid", exact: true }).click();
    await page.getByRole("alertdialog").getByRole("button", { name: "Clear grid", exact: true }).click();
  } else if (type === "long_dwell") {
    await field(page, "Minutes").fill(data.edit.minutes);
    await field(page, "Seconds").fill(data.edit.seconds);
  } else {
    await page.getByRole("checkbox", { name: "Enabled", exact: true }).uncheck();
    if (type === "man_down") await field(page, "Lying confirmation duration").fill(data.edit.lying_confirmation_duration);
  }
}

async function deleteRule(page) {
  await page.getByRole("button", { name: "Delete rule", exact: true }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete rule", exact: true }).click();
}

// Since #1110 (FR-363) the list also has Vehicle exit and entry, and since
// #1146 (FR-260) Overcrowding, and since #1143 (FR-325) Sudden scatter, and
// since #1166 (FR-205) Camera obstruction.
// Since #1181 (FR-294) also Dead Zone: thirteen events.
// #1286 adds Blocked camera view as the fourteenth event.
test("event_list_shows_every_rule_state_with_all_event_choices_and_no_tabs @issue-664 @issue-697", async ({ page }, testInfo) => {
  const state = await openAdmin(page, saved);
  const choices = page.getByRole("group", { name: "Event", exact: true });
  await expect(choices.getByRole("radio")).toHaveCount(14);
  await expect(page.getByRole("tablist")).toHaveCount(0);
  await expect(page.getByRole("table")).toHaveCount(0);
  for (const type of Object.keys(TYPES)) await expect(stateOf(page, type)).toHaveAccessibleDescription("Enabled");
  await expect.poll(() => state.gets.length).toBe(14);
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
  await openEditor(page, "wrong_direction");
  await page.screenshot({ path: testInfo.outputPath("event-states-desktop.png"), fullPage: true });
});

test("empty_grids_and_saved_enabled_flags_show_disabled @issue-664 @issue-697", async ({ page }) => {
  await openAdmin(page, {
    ...saved,
    wrong_direction: { ...saved.wrong_direction, source_cells: data.empty_selections.source_cells, destination_cells: data.empty_selections.destination_cells },
    forbidden_zone: { ...saved.forbidden_zone, forbidden_cells: data.empty_selections.forbidden_cells },
    tailgating: { ...saved.tailgating, enabled: false, source_cells: data.empty_selections.source_cells, destination_cells: data.empty_selections.destination_cells },
    man_down: { ...saved.man_down, enabled: false },
  });
  for (const type of ["wrong_direction", "forbidden_zone", "tailgating", "man_down"]) await expectState(page, type, "Disabled");
});

test("enabled_tailgating_without_cells_reports_no_area @issue-664 @issue-697", async ({ page }) => {
  await openAdmin(page, { ...saved, tailgating: { ...saved.tailgating, source_cells: data.empty_selections.source_cells } });
  await expectState(page, "tailgating", "Enabled, no area");
});

test("incomplete_tailgating_is_a_read_error_and_keeps_editor_usable @issue-664 @issue-697", async ({ page }) => {
  const state = await openAdmin(page, { ...saved, tailgating: data.incomplete_tailgating });
  await openEditor(page, "tailgating");
  await expectState(page, "tailgating", "Not loaded");
  await expect.poll(() => cellStates(page, "tailgating", rules.default_resolution.columns)).toEqual({});
  expect(state.errors).toEqual([]);
});

for (const enabled of [false, true]) {
  test(`missing_rules_and_man_down_defaults_are_distinct (${enabled}) @issue-664 @issue-697`, async ({ page }) => {
    await openAdmin(page, { man_down: { ...data.man_down_defaults, enabled } });
    for (const type of Object.keys(TYPES).filter((type) => type !== "man_down")) await expectState(page, type, "Not configured");
    await expectState(page, "man_down", "Default (not saved)");
    await openEditor(page, "man_down");
    await saveButton(page).click();
    await expectState(page, "man_down", enabled ? "Enabled" : "Disabled");
  });
}

// The full matrix lives in fast/components/rules.test.jsx. Retain a
// browser error for each editor, spanning distinct API and transport failures.
const browserErrors = {
  wrong_direction: { read: 3, write: 2 },
  forbidden_zone: { read: 2, write: 0 },
  long_dwell: { read: 0, write: 0 },
  tailgating: { read: 1, write: 1 },
  man_down: { read: 4, write: 0 },
  bag_handover: { read: 3, write: 0 },
};

for (const type of Object.keys(TYPES)) {
  test(`loading_and_explicit_missing_rule_remain_distinct (${type}) @issue-664 @issue-697`, async ({ page }) => {
    const state = await openAdmin(page);
    const read = deferred();
    state.hold[type] = read.promise;
    await page.reload();
    await expectState(page, type, "Loading…");
    read.release();
    await expectState(page, type, "Not configured");
  });

  {
    const index = browserErrors[type].read;
    const failure = data.read_errors[index];
    test(`read_failures_are_not_disabled_or_missing (${type}, ${index}) @issue-664 @issue-697`, async ({ page }) => {
      const state = await openAdmin(page, saved);
      state.answer[type] = failure;
      await page.reload();
      await expectState(page, type, "Not loaded");
    });
  }

  test(`drafts_stay_separate_and_successful_save_updates_status (${type}) @issue-664 @issue-697`, async ({ page }) => {
    const state = await openAdmin(page, saved);
    await edit(page, type);
    await expectState(page, type, "Enabled");
    await expect(panel(page)).toContainText("Unsaved changes");
    const write = deferred();
    state.hold[type] = write.promise;
    await saveButton(page).click();
    await expect.poll(() => state.puts.length).toBe(1);
    await expectState(page, type, "Enabled");
    write.release();
    await expectState(page, type, data.after_save[type].status);
    await expect(panel(page)).not.toContainText("Unsaved changes");
    await reopen(page);
    await expectState(page, type, data.after_save[type].status);
    expect(state.errors).toEqual([]);
  });

  {
    const index = browserErrors[type].write;
    const failure = data.write_errors[index];
    test(`failed_save_retains_backend_status_and_draft (${type}, ${index}) @issue-664 @issue-697`, async ({ page }) => {
      const state = await openAdmin(page, saved);
      await edit(page, type);
      state.answer[type] = failure;
      await saveButton(page).click();
      await expect(page.getByText(/Rule not saved:|Configuration rejected\./).last()).toBeVisible();
      await expectState(page, type, "Enabled");
      await expect(panel(page)).toContainText("Unsaved changes");
      expect(state.saved[type]).toEqual(saved[type]);
    });
  }
}

for (const type of ["wrong_direction", "forbidden_zone", "long_dwell"]) {
  test(`successful_delete_changes_its_status_and_survives_reopen (${type}) @issue-664 @issue-697`, async ({ page }) => {
    const state = await openAdmin(page, saved);
    await openEditor(page, type);
    await deleteRule(page);
    await expectState(page, type, "Not configured");
    for (const other of Object.keys(TYPES).filter((other) => other !== type)) {
      await expectState(page, other, "Enabled");
      expect(state.saved[other]).toEqual(saved[other]);
    }
    await reopen(page);
    await expectState(page, type, "Not configured");
    expect(state.deletes).toEqual([{ type, camera: rules.camera_id }]);
  });

  test(`failed_delete_retains_backend_status (${type}) @issue-664 @issue-697`, async ({ page }) => {
    const state = await openAdmin(page, saved);
    await openEditor(page, type);
    state.answer[type] = data.write_errors[1];
    await deleteRule(page);
    await expect(page.getByText(/^Rule not deleted:/)).toBeVisible();
    await expectState(page, type, "Enabled");
    expect(state.saved[type]).toEqual(saved[type]);
  });
}

test("camera_switch_keeps_confirmation_and_ignores_out_of_order_reads @issue-664 @issue-697", async ({ page }) => {
  const state = await openAdmin(page, { ...saved, "2:wrong_direction": rules.camera_2.wrong_direction });
  await edit(page, "wrong_direction");
  await camera(page).selectOption("2");
  await page.getByRole("alertdialog").getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Camera 1", exact: true })).toBeVisible();
  await expectState(page, "wrong_direction", "Enabled");
  await expect.poll(() => cellStates(page, "wrong_direction", saved.wrong_direction.grid_resolution.columns)).toEqual({});
  await camera(page).selectOption("2");
  await page.getByRole("alertdialog").getByRole("button", { name: "Switch camera", exact: true }).click();
  const other = rules.camera_2.wrong_direction;
  const cells = { A: rowMajor(other.source_cells), B: rowMajor(other.destination_cells) };
  await expect.poll(() => cellStates(page, "wrong_direction", other.grid_resolution.columns)).toEqual(cells);
  const read = deferred();
  state.hold.wrong_direction = read.promise;
  await camera(page).selectOption("1");
  await expectState(page, "wrong_direction", "Loading…");
  await camera(page).selectOption("2");
  await expectState(page, "wrong_direction", "Enabled");
  const late = page.waitForResponse((response) => response.url().endsWith("/cameras/1/rules/wrong_direction"));
  read.release();
  await (await late).finished();
  await page.evaluate(() => new Promise(requestAnimationFrame));
  await expect(page.getByRole("heading", { name: "Camera 2", exact: true })).toBeVisible();
  await expect.poll(() => cellStates(page, "wrong_direction", other.grid_resolution.columns)).toEqual(cells);
});

for (const type of Object.keys(TYPES)) {
  test(`late_save_cannot_replace_new_camera_status (${type}) @issue-664 @issue-697`, async ({ page }) => {
    const state = await openAdmin(page, saved);
    await edit(page, type);
    const write = deferred();
    state.hold[type] = write.promise;
    await saveButton(page).click();
    await expect.poll(() => state.puts.length).toBe(1);
    await camera(page).selectOption("2");
    await page.getByRole("alertdialog").getByRole("button", { name: "Switch camera", exact: true }).click();
    await expectState(page, type, "Not configured");
    const late = page.waitForResponse((response) => response.url().endsWith(`/cameras/1/rules/${type}`));
    write.release();
    await (await late).finished();
    await page.evaluate(() => new Promise(requestAnimationFrame));
    await expect(page.getByRole("heading", { name: "Camera 2", exact: true })).toBeVisible();
    await expectState(page, type, "Not configured");
  });
}

// Since #673 an edit made during the save stays unsaved until it is saved
// or discarded; Discard shows what the save stored.
test("successful_save_updates_status_and_a_later_edit_stays_unsaved_until_discarded @issue-664 @issue-697 @issue-673", async ({ page }) => {
  const state = await openAdmin(page, saved);
  await edit(page, "man_down");
  const write = deferred();
  state.hold.man_down = write.promise;
  await saveButton(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  await page.getByRole("checkbox", { name: "Enabled", exact: true }).check();
  write.release();
  await expectState(page, "man_down", "Disabled");
  await expect(page.getByRole("checkbox", { name: "Enabled", exact: true })).toBeChecked();
  await expect(panel(page)).toContainText("Unsaved changes");
  await choose(page, "Wrong way");
  await answerDiscard(page, "Discard");
  await openEditor(page, "man_down");
  await expect(page.getByRole("checkbox", { name: "Enabled", exact: true })).not.toBeChecked();
  await expect(field(page, "Lying confirmation duration")).toHaveValue(data.edit.lying_confirmation_duration);
  await expect(panel(page)).not.toContainText("Unsaved changes");
  await expectState(page, "man_down", "Disabled");
  expect(state.puts).toHaveLength(1);
});

// Since #673 no draft is kept: each switch away from an unsaved editor asks,
// and Discard shows the saved rule when the editor opens again.
test("switching_events_asks_and_discard_shows_the_saved_rules_without_writes @issue-664 @issue-697 @issue-673", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved.wrong_direction });
  await edit(page, "wrong_direction");
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Rule-based"));
  await answerDiscard(page, "Discard");
  await field(page, "Minutes").fill(data.edit.minutes);
  await field(page, "Seconds").fill(data.edit.seconds);
  await choose(page, "Wrong way");
  await expect(discardDialog(page)).toContainText(discardMessage("Long dwell", "Rule-based"));
  await answerDiscard(page, "Discard");
  const rule = saved.wrong_direction;
  await expect.poll(() => cellStates(page, "wrong_direction", rule.grid_resolution.columns)).toEqual({
    A: rowMajor(rule.source_cells), B: rowMajor(rule.destination_cells),
  });
  await expectState(page, "wrong_direction", "Enabled");
  await expectState(page, "long_dwell", "Not configured");
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toHaveCount(0);
  await expect(field(page, "Minutes")).toHaveValue("");
  await expect(field(page, "Seconds")).toHaveValue("");
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});
