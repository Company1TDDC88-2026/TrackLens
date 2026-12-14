import { expect, test } from "@playwright/test";
import {
  answerDiscard, cellStates, choose, markWrongWay, openAdmin, openEditor, rules, rowMajor, saveButton, saveStatus,
} from "../admin-helpers.js";

const resolution = rules.saved.wrong_direction.grid_resolution;
const savedWrongWay = rules.saved.wrong_direction;
const savedForbiddenZone = rules.saved.forbidden_zone;

function clearGridButton(page) {
  return page.getByRole("button", { name: "Clear grid", exact: true });
}

async function confirmClear(page) {
  await clearGridButton(page).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog).toBeVisible();
  return dialog;
}

test("45-51 clear_grid_is_shown_only_for_rule_based_grid_editors @issue-425", async ({ page }) => {
  await openAdmin(page, { wrong_direction: savedWrongWay });
  await expect(clearGridButton(page)).toBeVisible();

  await openEditor(page, "forbidden_zone");
  await expect(clearGridButton(page)).toBeVisible();

  await openEditor(page, "long_dwell");
  await expect(clearGridButton(page)).toHaveCount(0);

  await openEditor(page, "wrong_direction", "statistical");
  await expect(clearGridButton(page)).toHaveCount(0);
});

test("45-52 clear_grid_is_disabled_without_marked_cells_and_enabled_after_marking @issue-425", async ({ page }) => {
  await openAdmin(page);
  const button = clearGridButton(page);
  await expect(button).toBeDisabled();

  await markWrongWay(page, "A (start)", rules.wrong_way_cells.a, rules.default_resolution.columns);
  await expect(button).toBeEnabled();
});

test("45-53 clear_grid_confirmation_has_the_required_text_and_focus @issue-425", async ({ page }) => {
  await openAdmin(page, { wrong_direction: savedWrongWay });
  const dialog = await confirmClear(page);

  await expect(dialog.getByRole("heading", { name: "Clear grid?", exact: true })).toBeVisible();
  await expect(dialog).toHaveText(
    /All marked cells in the Wrong way grid are cleared\. The saved rule stays until you save\./,
  );
  await expect(dialog.getByRole("button", { name: "Cancel", exact: true })).toBeFocused();
  await expect(dialog.getByRole("button", { name: "Clear grid", exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "Cancel", exact: true }).click();
});

test("45-54 cancelling_or_escaping_clear_grid_keeps_the_editor_and_sends_no_request @issue-425", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: savedWrongWay });
  await page.getByRole("radio", { name: "B (end)", exact: true }).check();
  const before = await cellStates(page, "wrong_direction", resolution.columns);

  const dialog = await confirmClear(page);
  await expect(page.getByRole("radio", { name: "B (end)", exact: true })).toBeChecked();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => cellStates(page, "wrong_direction", resolution.columns)).toEqual(before);
  await expect(page.getByRole("combobox", { name: "Grid resolution" })).toHaveValue("12x16");
  expect(state.puts).toEqual([]);
});

// Since #673 the cleared Wrong way is unsaved, so choosing Forbidden zone
// asks first; Discard leaves the Forbidden zone's saved cells as they were.
test("45-55 confirming_clear_grid_clears_only_the_shown_grid @issue-425 @issue-673", async ({ page }) => {
  const state = await openAdmin(page, {
    wrong_direction: savedWrongWay,
    forbidden_zone: savedForbiddenZone,
  });
  const forbiddenBefore = { forbidden: rowMajor(savedForbiddenZone.forbidden_cells) };

  const dialog = await confirmClear(page);
  await dialog.getByRole("button", { name: "Clear grid", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => cellStates(page, "wrong_direction", resolution.columns)).toEqual({});
  await choose(page, "Forbidden zone");
  await answerDiscard(page, "Discard");
  await expect.poll(() => cellStates(page, "forbidden_zone", resolution.columns)).toEqual(forbiddenBefore);
  await expect(page.getByRole("combobox", { name: "Grid resolution" })).toHaveValue("12x16");
  expect(state.puts).toEqual([]);
});

test("45-56 clearing_marks_unsaved_changes_and_save_sends_the_empty_rule @issue-425", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: savedWrongWay });
  const dialog = await confirmClear(page);
  await dialog.getByRole("button", { name: "Clear grid", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => cellStates(page, "wrong_direction", resolution.columns)).toEqual({});
  expect(state.puts).toEqual([]);

  const camera = page.getByRole("combobox", { name: "Camera", exact: true });
  await camera.selectOption("2");
  const switchDialog = page.getByRole("alertdialog");
  await expect(switchDialog).toBeVisible();
  await switchDialog.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Camera 1", exact: true })).toBeVisible();

  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0].body).toEqual({
    grid_resolution: resolution,
    source_cells: [],
    destination_cells: [],
  });
});
