import { expect, test } from "@playwright/test";
import { fixture, cells, installGridFixture } from "../grid-helpers.js";

installGridFixture();

const cell = (page, position) => cells(page).nth(position.row * fixture.initial_resolution.columns + position.column);

async function setMode(page, mode) {
  await page.getByRole("radio", { name: mode, exact: true }).check();
  await expect(page.getByRole("radio", { name: mode, exact: true })).toBeChecked();
}

async function expectCellState(locator, state) {
  await expect(locator).toHaveAttribute("data-state", state);
}

async function expectSelection(page, sources, destinations) {
  const sorted = (positions) => [...positions].sort((a, b) => a.row - b.row || a.column - b.column);
  await expect.poll(async () => {
    const selection = await page.evaluate(() => window.gridSelection);
    if (!selection || !Array.isArray(selection.source_cells) || !Array.isArray(selection.destination_cells)) return selection;
    // Keep full cell objects: coordinates, extra fields and duplicates must not replace indices.
    return { source_cells: sorted(selection.source_cells), destination_cells: sorted(selection.destination_cells) };
  }).toEqual({ source_cells: sorted(sources), destination_cells: sorted(destinations) });
}

test("41-221 source_cells_emit_zero_based_indices_and_clear_independently @issue-107", async ({ page }) => {
  await expect(cells(page)).toHaveCount(fixture.initial_resolution.rows * fixture.initial_resolution.columns);
  const retainedDestination = fixture.destination_cells[0];
  await setMode(page, "B (end)");
  await cell(page, retainedDestination).click();
  await setMode(page, "A (start)");
  for (const position of fixture.source_cells) {
    await cell(page, position).click();
    await expectCellState(cell(page, position), "A");
  }
  await expectSelection(page, fixture.source_cells, [retainedDestination]);
  await setMode(page, "Clear");
  await cell(page, fixture.source_cells[0]).click();
  await expectCellState(cell(page, fixture.source_cells[0]), "unselected");
  await expectCellState(cell(page, fixture.source_cells[1]), "A");
  await expectCellState(cell(page, fixture.untouched_cell), "unselected");
  await expectCellState(cell(page, retainedDestination), "B");
  await expectSelection(page, fixture.source_cells.slice(1), [retainedDestination]);
});


test("41-222 destination_cells_emit_zero_based_indices_and_clear_independently @issue-107", async ({ page }) => {
  await expect(cells(page)).toHaveCount(fixture.initial_resolution.rows * fixture.initial_resolution.columns);
  const retainedSource = fixture.source_cells[0];
  await setMode(page, "A (start)");
  await cell(page, retainedSource).click();
  await setMode(page, "B (end)");
  for (const position of fixture.destination_cells) {
    await cell(page, position).click();
    await expectCellState(cell(page, position), "B");
  }
  await expectSelection(page, [retainedSource], fixture.destination_cells);
  await setMode(page, "Clear");
  await cell(page, fixture.destination_cells[0]).click();
  await expectCellState(cell(page, fixture.destination_cells[0]), "unselected");
  await expectCellState(cell(page, fixture.destination_cells[1]), "B");
  await expectCellState(cell(page, retainedSource), "A");
  await expectSelection(page, [retainedSource], fixture.destination_cells.slice(1));
});


test("41-223 cell_modes_replace_assignments_and_render_green_red @issue-107", async ({ page }) => {
  await expect(cells(page)).toHaveCount(fixture.initial_resolution.rows * fixture.initial_resolution.columns);
  const selected = cell(page, fixture.replacement_cell);
  await setMode(page, "A (start)");
  await selected.click();
  await expectCellState(selected, "A");
  await expectSelection(page, [fixture.replacement_cell], []);
  const green = await selected.evaluate((el) => getComputedStyle(el).backgroundColor);
  await setMode(page, "B (end)");
  await selected.click();
  await expectCellState(selected, "B");
  await expectSelection(page, [], [fixture.replacement_cell]);
  const red = await selected.evaluate((el) => getComputedStyle(el).backgroundColor);
  for (const [color, channel] of [[green, 1], [red, 0]]) {
    const rgba = color.match(/[\d.]+/g).map(Number);
    expect(rgba[channel]).toBeGreaterThan(rgba[channel === 0 ? 1 : 0]);
    expect(rgba[channel]).toBeGreaterThan(rgba[2]);
    expect(rgba[3] ?? 1).toBeGreaterThan(0);
  }
  await setMode(page, "A (start)");
  await selected.click();
  await expectCellState(selected, "A");
  await expectSelection(page, [fixture.replacement_cell], []);
  await expect(selected).toHaveCSS("background-color", green);
  await setMode(page, "Clear");
  await selected.click();
  await expectCellState(selected, "unselected");
  await expectSelection(page, [], []);
  await expect(selected).not.toHaveCSS("background-color", green);
  await expect(selected).not.toHaveCSS("background-color", red);
});
