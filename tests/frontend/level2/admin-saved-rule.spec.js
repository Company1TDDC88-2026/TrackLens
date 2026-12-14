import { expect, test } from "@playwright/test";
import {
  cellStates, expectGrid, markWrongWay, openAdmin, rowMajor, rules, saveButton, saveStatus,
} from "../admin-helpers.js";

// Reopening the saved Wrong way rule (#295, FR-027) through
// GET /cameras/{id}/rules/wrong_direction (ADR 0016; #206 folded into #315).
// Agreed for the tests: a 404 opens an empty editor at the default resolution
// without an error; a failed read shows an alert and disables Save rule.
// Saving goes to PUT /cameras/{id}/rules/wrong_direction (#386): empty A and B
// save a disabled rule (FR-105), and a 422 shows the API's message (FR-106).
const saved = rules.saved.wrong_direction;
const { columns } = saved.grid_resolution;

// leave Admin and come back, so the editor reads the saved rule again
async function reopen(page) {
  await page.getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
}

async function expectSavedRule(page, rule) {
  await expectGrid(page, "wrong_direction", rule.grid_resolution);
  await expect.poll(() => cellStates(page, "wrong_direction", rule.grid_resolution.columns)).toEqual({
    A: rowMajor(rule.source_cells),
    B: rowMajor(rule.destination_cells),
  });
}

test("42-174 admin_opens_the_saved_wrong_way_rule @issue-295", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  expect(state.gets).toContainEqual(expect.objectContaining({ type: "wrong_direction", camera: rules.camera_id }));
  // reading never writes
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("42-175 saved_cells_can_be_edited_and_saved @issue-295", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  await markWrongWay(page, "Clear", rules.wrong_way_edit.clear, columns);
  await markWrongWay(page, "A (start)", rules.wrong_way_edit.add_a, columns);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  const { body } = state.puts[0];
  expect(body.grid_resolution).toEqual(saved.grid_resolution);
  expect(rowMajor(body.source_cells)).toEqual(rowMajor([
    ...saved.source_cells.filter((c) => c.row !== rules.wrong_way_edit.clear.row || c.column !== rules.wrong_way_edit.clear.column),
    rules.wrong_way_edit.add_a,
  ]));
  expect(rowMajor(body.destination_cells)).toEqual(rowMajor(saved.destination_cells));
});

test("42-176 reopening_after_a_save_shows_the_saved_replacement @issue-295", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  await markWrongWay(page, "B (end)", rules.wrong_way_edit.add_a, columns);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  const replacement = state.saved.wrong_direction;
  const reads = state.gets.length;
  await page.getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
  await expectSavedRule(page, replacement);
  // shown from a new read, not only from the page's memory
  expect(state.gets.length).toBeGreaterThan(reads);
});

test("42-177 nothing_saved_opens_an_empty_editor @issue-295", async ({ page }) => {
  const state = await openAdmin(page, {});
  await expect.poll(() => state.gets.filter((g) => g.type === "wrong_direction").length).toBeGreaterThan(0);
  await expectGrid(page, "wrong_direction", rules.default_resolution);
  await expect.poll(() => cellStates(page, "wrong_direction", rules.default_resolution.columns)).toEqual({});
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(saveButton(page)).toBeEnabled();
});

for (const failure of ["error", "offline"]) {
  test(`42-178 a_failed_read_is_not_shown_as_the_saved_rule @issue-295 (${failure})`, async ({ page }) => {
    const answer = failure === "offline" ? "offline" : { status: 500, body: rules.errors.read_failure };
    const state = await openAdmin(page, {});
    // the first read happens on opening; answer the next one, after a reload
    state.answer.wrong_direction = answer;
    await page.reload();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(saveButton(page)).toBeDisabled();
    expect(state.gets.every((g) => g.camera === rules.camera_id)).toBe(true);
    expect(state.puts).toEqual([]);
  });
}

test("44-1 wrong_way_save_uses_the_new_route @issue-386", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  await markWrongWay(page, "B (end)", rules.wrong_way_edit.add_a, columns);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0]).toMatchObject({ type: "wrong_direction", camera: rules.camera_id });
  expect(Object.keys(state.puts[0].body).sort()).toEqual(["destination_cells", "grid_resolution", "source_cells"]);
  await reopen(page);
  await expectSavedRule(page, state.saved.wrong_direction);
});

test("44-2 empty_a_and_b_save_a_disabled_wrong_way_rule @issue-386", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  for (const position of [...saved.source_cells, ...saved.destination_cells]) {
    await markWrongWay(page, "Clear", position, columns);
  }
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0]).toMatchObject({ type: "wrong_direction", camera: rules.camera_id });
  expect(state.puts[0].body).toEqual({ grid_resolution: saved.grid_resolution, source_cells: [], destination_cells: [] });
  // the disabled rule reopens with its resolution and no cells
  await reopen(page);
  await expectGrid(page, "wrong_direction", saved.grid_resolution);
  await expect.poll(() => cellStates(page, "wrong_direction", columns)).toEqual({});
});

test("44-3 an_invalid_selection_shows_the_api_message_and_keeps_the_saved_rule @issue-386", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: saved });
  await expectSavedRule(page, saved);
  for (const position of saved.destination_cells) await markWrongWay(page, "Clear", position, columns);
  state.answer.wrong_direction = { status: 422, body: rules.errors.wrong_direction };
  await saveButton(page).click();
  await expect(saveStatus(page)).toContainText(`Rule not saved: ${rules.errors.wrong_direction.errors[0].message}`);
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0]).toMatchObject({ type: "wrong_direction", camera: rules.camera_id });
  expect(state.puts[0].body.destination_cells).toEqual([]);
  // the draft stays to be corrected, and the saved rule is kept
  await expect.poll(() => cellStates(page, "wrong_direction", columns)).toEqual({ A: rowMajor(saved.source_cells) });
  expect(state.saved.wrong_direction).toEqual(saved);
  await reopen(page);
  await expectSavedRule(page, saved);
});
