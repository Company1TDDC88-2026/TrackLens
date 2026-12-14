import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { TYPES, openAdmin, openEditor, rules } from "../admin-helpers.js";

// Rule states in the Admin Event list (#697, FR-115): every Event radio keeps
// its event name and has the saved rule-based state of the selected camera as
// its description (aria-describedby), shown as text. Three columns on a
// laptop, one at 600 px or less. The heading has no "Selected rule status" or
// Open editor. Only the selected marker changes between events. A row's box
// is the label around its radio.
const states = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-states.json"), "utf8"));
const enabledRules = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/enabled-rules.json"), "utf8"));
const text = (key) => states.states[key];

// camera 1: one state per event, as states.mixed names them
const mixed = {
  wrong_direction: rules.saved.wrong_direction,
  forbidden_zone: { ...rules.saved.forbidden_zone, forbidden_cells: [] },
  tailgating: { ...enabledRules.tailgating, source_cells: [] },
  man_down: enabledRules.man_down_defaults,
  "2:wrong_direction": rules.camera_2.wrong_direction,
};

const radio = (page, type) => page.getByRole("group", { name: "Event", exact: true })
  .getByRole("radio", { name: TYPES[type], exact: true });
// has is searched inside each label, so it names the radio alone
const row = (page, type) => page.getByRole("group", { name: "Event", exact: true })
  .locator("label", { has: page.getByRole("radio", { name: TYPES[type], exact: true }) });
const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

async function expectStates(page, expected) {
  for (const [type, key] of Object.entries(expected)) {
    await expect(radio(page, type), type).toHaveAccessibleDescription(text(key));
  }
}

async function rowBoxes(page) {
  const boxes = {};
  for (const type of Object.keys(TYPES)) boxes[type] = await row(page, type).boundingBox();
  return boxes;
}

const columns = (boxes) => new Set(boxes.map((box) => Math.round(box.x))).size;

test("46-592 every_event_row_shows_its_rule_state_as_its_description @issue-697", async ({ page }) => {
  await openAdmin(page, mixed);
  await expectStates(page, states.mixed);
  for (const [type, key] of Object.entries(states.mixed)) {
    // the description is text on the page, not colour alone
    const ids = (await radio(page, type).getAttribute("aria-describedby")).split(/\s+/);
    const shown = page.locator(ids.map((id) => `[id="${id}"]`).join(", "));
    await expect(shown.first(), type).toBeVisible();
    await expect(shown.first(), type).toHaveText(text(key));
  }
});

test("46-593 loading_and_not_loaded_are_shown_for_every_event @issue-697", async ({ page }) => {
  const state = await openAdmin(page, mixed);
  const held = {};
  for (const type of Object.keys(TYPES)) {
    held[type] = {};
    state.hold[type] = new Promise((resolve) => { held[type].release = resolve; });
  }
  await page.reload();
  await expectStates(page, Object.fromEntries(Object.keys(TYPES).map((type) => [type, "loading"])));
  for (const type of states.failing) state.answer[type] = states.read_error;
  for (const type of Object.keys(TYPES)) held[type].release();
  const failing = Object.fromEntries(states.failing.map((type) => [type, "not_loaded"]));
  await expectStates(page, { ...states.mixed, ...failing });
});

test("46-594 the_rule_based_state_stays_while_statistical_is_selected @issue-697", async ({ page }) => {
  await openAdmin(page, mixed);
  for (const type of states.statistical_views) {
    await openEditor(page, type, "statistical");
    await expectStates(page, states.mixed);
  }
});

test("46-595 the_states_follow_the_selected_camera @issue-697", async ({ page }) => {
  await openAdmin(page, mixed);
  await expectStates(page, states.mixed);
  await camera(page).selectOption("2");
  await expect(page.getByRole("heading", { name: "Camera 2", exact: true })).toBeVisible();
  await expectStates(page, states.camera_2);
  await camera(page).selectOption("1");
  await expect(page.getByRole("heading", { name: "Camera 1", exact: true })).toBeVisible();
  await expectStates(page, states.mixed);
});

test("46-596 the_heading_has_no_selected_rule_status_or_open_editor @issue-697", async ({ page }) => {
  await openAdmin(page, mixed);
  await expectStates(page, states.mixed);
  await expect(page.getByRole("region", { name: "Selected rule status", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /^Open .+ editor$/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Open editor", exact: true })).toHaveCount(0);
  await expect(camera(page)).toBeVisible();
});

test("46-597 the_list_has_three_columns_and_one_at_600_px_or_less @issue-697", async ({ page }) => {
  await page.setViewportSize(states.three_columns);
  await openAdmin(page, mixed);
  await expectStates(page, states.mixed);
  expect(columns(Object.values(await rowBoxes(page))), "columns when wide").toBe(3);
  for (const viewport of states.one_column) {
    await page.setViewportSize(viewport);
    const boxes = Object.values(await rowBoxes(page));
    expect(columns(boxes), `columns at ${viewport.width} px`).toBe(1);
    for (let i = 1; i < boxes.length; i++) expect(boxes[i].y, `row ${i} under row ${i - 1}`).toBeGreaterThan(boxes[i - 1].y);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
      `no sideways scroll at ${viewport.width} px`).toBe(true);
  }
});

test("46-598 only_the_selected_marker_changes_between_events @issue-697", async ({ page }) => {
  await openAdmin(page, mixed);
  await expectStates(page, states.mixed);
  const first = await rowBoxes(page);
  for (const type of Object.keys(TYPES)) {
    await openEditor(page, type);
    await expect(radio(page, type)).toBeChecked();
    const boxes = await rowBoxes(page);
    for (const other of Object.keys(TYPES)) {
      for (const side of ["x", "y", "width", "height"]) {
        expect(Math.abs(boxes[other][side] - first[other][side]), `${other} ${side} with ${type} selected`)
          .toBeLessThanOrEqual(1);
      }
    }
    await expectStates(page, states.mixed);
  }
});
