import { expect, test } from "@playwright/test";
import {
  answerDiscard, cell, cellStates, choose, chooseResolution, discardDialog, discardMessage, expectGrid, markWrongWay,
  openAdmin, openEditor, pill, rowMajor, rules,
} from "../admin-helpers.js";

// Confirmation before a grid resolution change clears the selected cells
// (#274, FR-104), in the Wrong way and the Forbidden zone editor. Without
// selected cells the new resolution applies directly.
const start = rules.default_resolution;
const finer = { rows: 12, columns: 16 };
const { a, b } = rules.wrong_way_cells;

async function selectWrongWay(page) {
  await markWrongWay(page, "A (start)", a, start.columns);
  await markWrongWay(page, "B (end)", b, start.columns);
  await expect.poll(() => cellStates(page, "wrong_direction", start.columns)).toEqual({ A: [a], B: [b] });
}

test("42-191 confirming_applies_the_resolution_and_clears_the_cells @issue-274", async ({ page }) => {
  await openAdmin(page);
  await selectWrongWay(page);
  expect(await chooseResolution(page, finer, "accept")).toBe(true);
  await expectGrid(page, "wrong_direction", finer);
  await expect.poll(() => cellStates(page, "wrong_direction", finer.columns)).toEqual({});
});

test("42-192 cancelling_keeps_the_resolution_and_the_cells @issue-274", async ({ page }) => {
  await openAdmin(page);
  await selectWrongWay(page);
  expect(await chooseResolution(page, finer, "dismiss")).toBe(true);
  await expectGrid(page, "wrong_direction", start);
  await expect.poll(() => cellStates(page, "wrong_direction", start.columns)).toEqual({ A: [a], B: [b] });
});

test("42-193 without_selected_cells_the_resolution_applies_directly @issue-274", async ({ page }) => {
  await openAdmin(page);
  expect(await chooseResolution(page, finer, "dismiss")).toBe(false);
  await expectGrid(page, "wrong_direction", finer);
});

// Since #673 the changed Forbidden zone is unsaved, so choosing Wrong way asks
// first; Discard leaves both editors on their saved rules.
test("42-194 forbidden_zone_asks_too_and_leaves_wrong_way_unchanged @issue-274 @issue-673", async ({ page }) => {
  const savedWrongWay = rules.saved.wrong_direction;
  const state = await openAdmin(page, { wrong_direction: savedWrongWay });
  await openEditor(page, "forbidden_zone");
  for (const position of rules.forbidden_cells) {
    await cell(page, "forbidden_zone", position, start.columns).getByRole("button").click();
  }
  expect(await chooseResolution(page, finer, "dismiss")).toBe(true);
  await expectGrid(page, "forbidden_zone", start);
  await expect.poll(() => cellStates(page, "forbidden_zone", start.columns)).toEqual({ forbidden: rowMajor(rules.forbidden_cells) });
  expect(await chooseResolution(page, finer, "accept")).toBe(true);
  await expectGrid(page, "forbidden_zone", finer);
  await expect.poll(() => cellStates(page, "forbidden_zone", finer.columns)).toEqual({});

  await choose(page, "Wrong way");
  await expect(discardDialog(page)).toContainText(discardMessage("Forbidden zone", "Rule-based"));
  await answerDiscard(page, "Discard");
  await expect(pill(page, "Wrong way")).toBeChecked();
  await expectGrid(page, "wrong_direction", savedWrongWay.grid_resolution);
  await expect.poll(() => cellStates(page, "wrong_direction", savedWrongWay.grid_resolution.columns)).toEqual({
    A: rowMajor(savedWrongWay.source_cells), B: rowMajor(savedWrongWay.destination_cells),
  });
  // nothing saved for the Forbidden zone: the default grid, no cells
  await choose(page, "Forbidden zone");
  await expect(discardDialog(page)).toHaveCount(0);
  await expectGrid(page, "forbidden_zone", start);
  await expect.poll(() => cellStates(page, "forbidden_zone", start.columns)).toEqual({});
  expect(state.puts).toEqual([]);
});
