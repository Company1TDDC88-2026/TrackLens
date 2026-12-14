import { expect, test } from "@playwright/test";
import { publish, samples } from "../helpers.js";
import {
  HEADINGS, cell, cellStates, deleteButton, expectGrid, markWrongWay, openAdmin, openEditor, rowMajor, rules,
  saveButton, saveStatus,
} from "../admin-helpers.js";

// Deleting a saved rule from the Admin editors (#410, FR-108) through
// DELETE /cameras/{id}/rules/{type} (ADR 0016 sections 2, 4 and 6). Decided in
// the tester session: the failure reason is checked as text after
// "Rule not deleted: ", not as an exact message.
const TYPES = ["wrong_direction", "forbidden_zone", "long_dwell"];
const other = rules.camera_2;
const minutes = (page) => page.getByRole("spinbutton", { name: "Minutes", exact: true });
const seconds = (page) => page.getByRole("spinbutton", { name: "Seconds", exact: true });
const dialog = (page) => page.getByRole("alertdialog", { name: "Delete rule?", exact: true });
const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

async function show(page, type) {
  await openEditor(page, type);
  await expect(page.getByRole("heading", { name: HEADINGS[type], exact: true })).toBeVisible();
}

async function open(page, type, saved = rules.saved) {
  const state = await openAdmin(page, saved);
  await show(page, type);
  return state;
}

// leave Admin and come back, so the editors read the saved rules again
async function reopen(page) {
  await page.getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
}

// the shown editor holds rule, or is empty when rule is undefined
async function expectShown(page, type, rule) {
  if (type === "long_dwell") {
    await expect(minutes(page)).toHaveValue(rule ? String(Math.floor(rule.max_seconds / 60)) : "");
    await expect(seconds(page)).toHaveValue(rule ? String(rule.max_seconds % 60) : "");
    return;
  }
  const resolution = rule?.grid_resolution ?? rules.default_resolution;
  await expectGrid(page, type, resolution);
  const expected = !rule ? {} : type === "forbidden_zone"
    ? { forbidden: rowMajor(rule.forbidden_cells) }
    : { A: rowMajor(rule.source_cells), B: rowMajor(rule.destination_cells) };
  await expect.poll(() => cellStates(page, type, resolution.columns)).toEqual(expected);
}

// an unsaved edit in the shown editor
async function edit(page, type, columns = rules.default_resolution.columns) {
  if (type === "long_dwell") await minutes(page).fill(rules.long_dwell.valid.minutes);
  else if (type === "forbidden_zone") await cell(page, type, rules.wrong_way_edit.add_a, columns).getByRole("button").click();
  else await markWrongWay(page, "A (start)", rules.wrong_way_edit.add_a, columns);
}

async function confirmDelete(page) {
  await deleteButton(page).click();
  await expect(dialog(page)).toBeVisible();
  await dialog(page).getByRole("button", { name: /delete/i }).click();
  await expect(dialog(page)).toHaveCount(0);
}

function deferred() {
  let release;
  const promise = new Promise((resolve) => {
    release = resolve;
  });
  return { promise, release };
}

for (const type of TYPES) {
  test(`45-23 delete_button_is_next_to_save_in_each_rule_editor @issue-410 (${type})`, async ({ page }) => {
    await open(page, type);
    await expectShown(page, type, rules.saved[type]);
    await expect(deleteButton(page)).toBeVisible();
    await expect(deleteButton(page)).toBeEnabled();
    // next to Save rule: in the same group of actions
    await expect(saveButton(page).locator("xpath=..").getByRole("button", { name: "Delete rule", exact: true }))
      .toBeVisible();
  });
}

test("45-23 delete_button_is_next_to_save_in_each_rule_editor @issue-410 (statistical)", async ({ page }) => {
  await open(page, "wrong_direction");
  await expect(deleteButton(page)).toBeVisible();
  for (const type of ["wrong_direction", "long_dwell"]) {
    await openEditor(page, type, "statistical");
    await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();
    await expect(deleteButton(page)).toHaveCount(0);
  }
});

for (const type of TYPES) {
  test(`45-24 delete_is_disabled_when_nothing_is_saved @issue-410 (${type})`, async ({ page }) => {
    const state = await open(page, type, {});
    await expect.poll(() => state.gets.filter((g) => g.type === type).length).toBeGreaterThan(0);
    await expectShown(page, type, undefined);
    await expect(deleteButton(page)).toBeDisabled();
    // an unsaved edit is not a saved configuration
    await edit(page, type);
    await expect(deleteButton(page)).toBeDisabled();
    expect(state.deletes).toEqual([]);
  });
}

for (const type of ["wrong_direction", "long_dwell"]) {
  test(`45-25 delete_is_disabled_while_loading_or_after_a_failed_read @issue-410 (${type}, loading)`, async ({ page }) => {
    const state = await open(page, type);
    await expect(deleteButton(page)).toBeEnabled();
    // the first read happens on opening; hold the next one, after a reload
    const read = deferred();
    state.hold[type] = read.promise;
    await page.reload();
    await page.getByRole("radio", { name: type === "wrong_direction" ? "Wrong way" : "Long dwell", exact: true }).check();
    await expect(deleteButton(page)).toBeDisabled();
    read.release();
    await expectShown(page, type, rules.saved[type]);
    await expect(deleteButton(page)).toBeEnabled();
  });

  for (const failure of ["error", "offline"]) {
    test(`45-25 delete_is_disabled_while_loading_or_after_a_failed_read @issue-410 (${type}, ${failure})`, async ({ page }) => {
      const state = await open(page, type);
      await expect(deleteButton(page)).toBeEnabled();
      state.answer[type] = failure === "offline" ? "offline" : { status: 500, body: rules.errors.read_failure };
      await page.reload();
      await show(page, type);
      await expect(page.getByRole("alert")).toBeVisible();
      await expect(deleteButton(page)).toBeDisabled();
      expect(state.deletes).toEqual([]);
    });
  }
}

for (const type of ["wrong_direction", "long_dwell"]) {
  test(`45-26 delete_is_disabled_while_a_save_or_delete_runs @issue-410 (${type}, save)`, async ({ page }) => {
    const state = await open(page, type);
    await expectShown(page, type, rules.saved[type]);
    await edit(page, type, rules.saved[type].grid_resolution?.columns);
    const write = deferred();
    state.hold[type] = write.promise;
    await saveButton(page).click();
    await expect.poll(() => state.puts.length).toBe(1);
    await expect(deleteButton(page)).toBeDisabled();
    write.release();
    await expect(saveStatus(page)).toHaveText("Rule saved.");
    await expect(deleteButton(page)).toBeEnabled();
    expect(state.deletes).toEqual([]);
  });

  test(`45-26 delete_is_disabled_while_a_save_or_delete_runs @issue-410 (${type}, delete)`, async ({ page }) => {
    const state = await open(page, type);
    await expectShown(page, type, rules.saved[type]);
    const write = deferred();
    state.hold[type] = write.promise;
    await confirmDelete(page);
    await expect.poll(() => state.deletes.length).toBe(1);
    await expect(deleteButton(page)).toBeDisabled();
    write.release();
    await expect(saveStatus(page)).toHaveText("Rule deleted.");
    expect(state.deletes).toHaveLength(1);
  });
}

for (const type of ["wrong_direction", "long_dwell"]) {
  for (const reply of ["Cancel", "Escape"]) {
    test(`45-27 cancel_or_escape_sends_no_request_and_keeps_the_editor @issue-410 (${type}, ${reply})`, async ({ page }) => {
      const state = await open(page, type);
      await expectShown(page, type, rules.saved[type]);
      const reads = state.gets.length;
      await deleteButton(page).click();
      await expect(dialog(page)).toBeVisible();
      // Cancel is focused first, so Enter keeps the rule
      await expect(dialog(page).getByRole("button", { name: "Cancel", exact: true })).toBeFocused();
      if (reply === "Cancel") await dialog(page).getByRole("button", { name: "Cancel", exact: true }).click();
      else await page.keyboard.press("Escape");
      await expect(dialog(page)).toHaveCount(0);
      await expectShown(page, type, rules.saved[type]);
      await expect(deleteButton(page)).toBeEnabled();
      expect(state.deletes).toEqual([]);
      expect(state.puts).toEqual([]);
      expect(state.gets).toHaveLength(reads);
      expect(state.saved).toEqual(rules.saved);
    });
  }
}

for (const type of TYPES) {
  test(`45-28 confirming_deletes_only_the_shown_type @issue-410 (${type})`, async ({ page }) => {
    const state = await open(page, type);
    await expectShown(page, type, rules.saved[type]);
    const reads = state.gets.length;
    await confirmDelete(page);
    await expect(saveStatus(page)).toHaveText("Rule deleted.");
    expect(state.deletes).toEqual([{ type, camera: rules.camera_id }]);
    // no other rule request: no save and no new read
    expect(state.puts).toEqual([]);
    expect(state.gets).toHaveLength(reads);
    await expectShown(page, type, undefined);
    await expect(deleteButton(page)).toBeDisabled();
    const { [type]: deleted, ...others } = rules.saved;
    expect(state.saved).toEqual(others);
    expect(state.errors).toEqual([]);
  });
}

for (const type of TYPES) {
  test(`45-29 deleted_type_reopens_empty_and_the_others_keep_their_rules @issue-410 (${type})`, async ({ page }) => {
    const state = await open(page, type);
    await expectShown(page, type, rules.saved[type]);
    await confirmDelete(page);
    await expect(saveStatus(page)).toHaveText("Rule deleted.");
    const reads = state.gets.length;
    await reopen(page);
    await show(page, type);
    await expectShown(page, type, undefined);
    await expect(deleteButton(page)).toBeDisabled();
    // shown from a new read, not only from the page's memory
    expect(state.gets.length).toBeGreaterThan(reads);
    for (const kept of TYPES.filter((t) => t !== type)) {
      await show(page, kept);
      await expectShown(page, kept, rules.saved[kept]);
      await expect(deleteButton(page)).toBeEnabled();
    }
  });
}

for (const type of TYPES) {
  for (const failure of ["error", "offline"]) {
    test(`45-30 a_failed_delete_keeps_the_editor_and_the_saved_rule @issue-410 (${type}, ${failure})`, async ({ page }) => {
      const state = await open(page, type);
      await expectShown(page, type, rules.saved[type]);
      state.answer[type] = failure === "offline" ? "offline" : { status: 500, body: rules.errors.read_failure };
      await confirmDelete(page);
      await expect(saveStatus(page)).toHaveText(/^Rule not deleted: \S/);
      expect(state.deletes).toEqual([{ type, camera: rules.camera_id }]);
      await expectShown(page, type, rules.saved[type]);
      expect(state.saved).toEqual(rules.saved);
      await reopen(page);
      await show(page, type);
      await expectShown(page, type, rules.saved[type]);
    });
  }
}

test("45-31 published_events_stay_after_a_delete @issue-410", async ({ page }) => {
  const state = await open(page, "wrong_direction");
  const event = publish(state.api, samples.first);
  await expectShown(page, "wrong_direction", rules.saved.wrong_direction);
  await confirmDelete(page);
  await expect(saveStatus(page)).toHaveText("Rule deleted.");
  // ADR 0016 section 6: the UI does not withdraw or hide published events.
  // The new event may add a count to the link's name.
  await page.getByRole("link", { name: /^Events\b/ }).click();
  await expect(page.locator(`button[data-id="${event.event_id}"]`)).toBeVisible();
});

test("45-32 delete_on_camera_2_leaves_camera_1 @issue-410", async ({ page }) => {
  const state = await open(page, "wrong_direction", {
    ...rules.saved, [`${other.camera_id}:wrong_direction`]: other.wrong_direction,
  });
  await expectShown(page, "wrong_direction", rules.saved.wrong_direction);
  await cameraChoice(page).selectOption(String(other.camera_id));
  await expectShown(page, "wrong_direction", other.wrong_direction);
  await confirmDelete(page);
  await expect(saveStatus(page)).toHaveText("Rule deleted.");
  expect(state.deletes).toEqual([{ type: "wrong_direction", camera: other.camera_id }]);
  expect(state.saved).toEqual(rules.saved);
  await cameraChoice(page).selectOption(String(rules.camera_id));
  await expectShown(page, "wrong_direction", rules.saved.wrong_direction);
  await expect(deleteButton(page)).toBeEnabled();
});
