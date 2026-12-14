import { expect, test } from "@playwright/test";
import {
  HEADINGS, cell, cellStates, chooseResolution, expectGrid, grid, openAdmin, openEditor, rowMajor, rules,
  saveButton, saveStatus,
} from "../admin-helpers.js";

// The Forbidden zone editor (#272, FR-103) with GET and PUT
// /cameras/{id}/rules/forbidden_zone (ADR 0016 section 4, #315). Clicking a
// cell toggles it; a Forbidden Cell carries a mark besides colour.
const { columns } = rules.default_resolution;
const toggle = (page, position, cols = columns) => cell(page, "forbidden_zone", position, cols).getByRole("button").click();

async function openForbiddenZone(page, saved = {}) {
  const state = await openAdmin(page, saved);
  await openEditor(page, "forbidden_zone");
  await expect(page.getByRole("heading", { name: HEADINGS.forbidden_zone, exact: true })).toBeVisible();
  return state;
}

test("42-179 forbidden_zone_editor_has_the_still_and_its_own_grid @issue-272", async ({ page }) => {
  await openForbiddenZone(page);
  await expect(page.getByRole("img", { name: /Camera 1 still|Camera image placeholder/ })).toBeVisible();
  await expect(grid(page, "forbidden_zone")).toBeVisible();
  await expect(grid(page, "wrong_direction")).toHaveCount(0);
  // rule-based only: no Statistical choice
  const statistical = page.getByRole("radio", { name: "Statistical", exact: true });
  if (await statistical.count()) await expect(statistical).toBeDisabled();
});

test("42-180 cells_toggle_with_a_mark_besides_colour @issue-272", async ({ page }) => {
  await openForbiddenZone(page);
  await expectGrid(page, "forbidden_zone", rules.default_resolution);
  for (const position of rules.forbidden_cells) await toggle(page, position);
  await expect.poll(() => cellStates(page, "forbidden_zone", columns)).toEqual({ forbidden: rowMajor(rules.forbidden_cells) });
  for (const position of rules.forbidden_cells) {
    const marked = cell(page, "forbidden_zone", position, columns);
    // a cross as text or an icon, not only a colour
    await expect.poll(() => marked.evaluate((el) => el.textContent.trim() !== "" || !!el.querySelector("svg, img"))).toBe(true);
  }
  await toggle(page, rules.forbidden_cells[1]);
  await expect.poll(() => cellStates(page, "forbidden_zone", columns)).toEqual({
    forbidden: rowMajor([rules.forbidden_cells[0], rules.forbidden_cells[2]]),
  });
});

test("42-181 forbidden_zone_resolution_is_independent @issue-272", async ({ page }) => {
  const state = await openForbiddenZone(page);
  const finer = { rows: 12, columns: 16 };
  await chooseResolution(page, finer);
  await expectGrid(page, "forbidden_zone", finer);
  await cell(page, "forbidden_zone", rules.forbidden_cells[0], finer.columns).getByRole("button").click();
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  await openEditor(page, "wrong_direction");
  await expectGrid(page, "wrong_direction", rules.default_resolution);
  await openEditor(page, "forbidden_zone");
  await expectGrid(page, "forbidden_zone", finer);
  // only the Forbidden zone was saved
  expect(state.puts.map((put) => put.type)).toEqual(["forbidden_zone"]);
});

test("42-182 save_sends_only_the_forbidden_zone @issue-272", async ({ page }) => {
  const state = await openForbiddenZone(page);
  for (const position of rules.forbidden_cells) await toggle(page, position);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0]).toMatchObject({ type: "forbidden_zone", camera: rules.camera_id });
  expect(Object.keys(state.puts[0].body).sort()).toEqual(["forbidden_cells", "grid_resolution"]);
  expect(state.puts[0].body.grid_resolution).toEqual(rules.default_resolution);
  expect(rowMajor(state.puts[0].body.forbidden_cells)).toEqual(rowMajor(rules.forbidden_cells));

  // an empty selection saves a disabled rule
  for (const position of rules.forbidden_cells) await toggle(page, position);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(2);
  expect(state.puts[1].body).toEqual({ grid_resolution: rules.default_resolution, forbidden_cells: [] });
  expect(state.puts.every((put) => put.type === "forbidden_zone")).toBe(true);
});

test("42-183 reopening_shows_the_saved_forbidden_zone @issue-272", async ({ page }) => {
  const saved = rules.saved.forbidden_zone;
  const state = await openForbiddenZone(page, { forbidden_zone: saved });
  await expectGrid(page, "forbidden_zone", saved.grid_resolution);
  await expect.poll(() => cellStates(page, "forbidden_zone", saved.grid_resolution.columns)).toEqual({
    forbidden: rowMajor(saved.forbidden_cells),
  });
  expect(state.gets).toContainEqual(expect.objectContaining({ type: "forbidden_zone", camera: rules.camera_id }));
  expect(state.puts).toEqual([]);
});

test("42-184 a_rejected_save_shows_the_api_message @issue-272", async ({ page }) => {
  const state = await openForbiddenZone(page);
  for (const position of rules.forbidden_cells) await toggle(page, position);
  state.answer.forbidden_zone = { status: 422, body: rules.errors.forbidden_zone };
  await saveButton(page).click();
  await expect(saveStatus(page)).toContainText(`Rule not saved: ${rules.errors.forbidden_zone.errors[0].message}`);
  await expect.poll(() => cellStates(page, "forbidden_zone", columns)).toEqual({ forbidden: rowMajor(rules.forbidden_cells) });
});
