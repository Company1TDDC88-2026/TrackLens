import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin } from "../admin-helpers.js";

// The Admin layout stays the same across its seven views (#668, FR-103): one
// action row, the last row of the settings panel, holds the view's actions and
// status line; under the image "Take new still" is the only button. Save's
// left edge, the image and "Take new still" do not move between views, and
// the Event row, Detector row and settings heading keep their position. Only
// the row's horizontal position is fixed (decided in #668). Behaviour of the
// buttons is covered by the existing Admin specs.
const data = path.join(root, "tests/data/mocks_data/ui");
const read = (name) => JSON.parse(fs.readFileSync(path.join(data, name), "utf8"));
const layout = read("admin-layout.json");
const statistics = read("statistics.json");
const manDown = read("man-down.json");
const cors = { "access-control-allow-origin": "*" };
const tolerance = layout.tolerance_px;

// Saved settings for every view, so each one shows its Save button and no
// read failure.
async function open(page, viewport) {
  await page.setViewportSize(viewport);
  const state = await openAdmin(page, { man_down: manDown.camera_1 });
  // after openAdmin, so it answers before the general API mock
  await page.route(`http://127.0.0.1:8000/cameras/${statistics.camera_id}/statistics`, (route) => route.fulfill({
    status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(statistics.get),
  }));
  return state;
}

const save = (page) => page.getByRole("button", { name: /^Save (rule|settings)$/ });
const image = (page) => page.getByRole("img", { name: /^(Camera \d+ still|Camera image placeholder)$/ });
const still = (page) => page.getByRole("button", { name: "Take new still", exact: true });
const group = (page, name) => page.getByRole("group", { name, exact: true });

async function showView(page, view) {
  await page.getByRole("radio", { name: view.event, exact: true }).check();
  await page.getByRole("radio", { name: view.detector, exact: true }).check();
  await expect(page.getByRole("heading", { name: view.heading, exact: true })).toBeVisible();
  await expect(save(page)).toBeVisible();
}

const box = async (locator) => {
  const { x, y, width, height } = await locator.boundingBox();
  return { x, y, width, height };
};

function expectSame(boxes, keys, what) {
  const [first] = boxes;
  for (const { view, box: other } of boxes) {
    for (const key of keys) {
      expect(Math.abs(other[key] - first.box[key]), `${what} ${key} in ${view} vs ${first.view}`)
        .toBeLessThanOrEqual(tolerance);
    }
  }
}

const label = (view) => `${view.event} (${view.detector})`;

for (const [size, viewport] of Object.entries(layout.viewports)) {
  test(`46-474 one_action_row_is_the_last_row_of_the_settings_panel (${size}) @issue-668`, async ({ page }) => {
    const state = await open(page, viewport);
    for (const view of layout.views) {
      await showView(page, view);
      for (const action of view.actions) {
        await expect(page.getByRole("button", { name: action, exact: true }), `${action} in ${label(view)}`).toHaveCount(1);
      }
      const row = await save(page).evaluate((button, { actions }) => {
        const visible = (el) => el.checkVisibility(); // not inside closed <details>
        const named = (el) => el.textContent.trim();
        const event = [...document.querySelectorAll("fieldset")].find((f) => f.querySelector("legend")?.textContent.trim().startsWith("Event"));
        const camera = document.querySelector("img");
        // the settings panel: the largest container of the Event row without the camera image
        let panel = event;
        while (panel.parentElement && !panel.parentElement.contains(camera)) panel = panel.parentElement;
        // the action row: the smallest container of Save holding all the view's actions
        let row = button;
        const holds = (el) => actions.every((a) => [...el.querySelectorAll("button")].some((b) => named(b) === a));
        while (!holds(row) && row.parentElement) row = row.parentElement;
        const top = row.getBoundingClientRect().top;
        const below = [...panel.querySelectorAll("*")]
          .filter((el) => !row.contains(el) && !el.contains(row) && visible(el))
          .filter((el) => el.getBoundingClientRect().bottom > top + 1)
          .map((el) => `${el.tagName.toLowerCase()}: ${named(el).slice(0, 40)}`);
        return {
          inPanel: panel.contains(row),
          buttons: [...row.querySelectorAll("button")].filter(visible).map(named).sort(),
          status: row.querySelector("[role=status]") !== null,
          below,
        };
      }, { actions: view.actions });
      expect(row.inPanel, `action row of ${label(view)} is in the settings panel`).toBe(true);
      expect(row.buttons, `buttons in the action row of ${label(view)}`).toEqual([...view.actions].sort());
      if (view.status) expect(row.status, `status line in the action row of ${label(view)}`).toBe(true);
      expect(row.below, `panel content below the action row of ${label(view)}`).toEqual([]);
    }
    expect(state.errors).toEqual([]);
  });

  test(`46-475 take_new_still_is_the_only_button_under_the_image (${size}) @issue-668`, async ({ page }) => {
    const state = await open(page, viewport);
    for (const view of layout.views) {
      await showView(page, view);
      // the camera column: the largest container of the image without the Event row
      const buttons = await image(page).evaluate((camera) => {
        const event = [...document.querySelectorAll("fieldset")].find((f) => f.querySelector("legend")?.textContent.trim().startsWith("Event"));
        let stage = camera;
        while (stage.parentElement && !stage.parentElement.contains(event)) stage = stage.parentElement;
        return [...stage.querySelectorAll("button")]
          .filter((b) => !b.closest("[role=grid]") && b.checkVisibility())
          .map((b) => b.textContent.trim());
      });
      expect(buttons, `buttons under the image in ${label(view)}`).toEqual(["Take new still"]);
      expect((await box(still(page))).y).toBeGreaterThanOrEqual((await box(image(page))).y + (await box(image(page))).height);
    }
    expect(state.errors).toEqual([]);
  });

  test(`46-476 save_has_the_same_left_edge_in_all_views (${size}) @issue-668`, async ({ page }) => {
    const state = await open(page, viewport);
    const boxes = [];
    for (const view of layout.views) {
      await showView(page, view);
      boxes.push({ view: label(view), box: await box(save(page)) });
    }
    expectSame(boxes, ["x"], "Save");
    expect(state.errors).toEqual([]);
  });

  // Check fixed positions in the desktop layout.
  if (size !== "wide") continue;

  test(`46-477 take_new_still_and_camera_image_keep_position_and_size (${size}) @issue-668`, async ({ page }) => {
    const state = await open(page, viewport);
    const images = [];
    const buttons = [];
    for (const view of layout.views) {
      await showView(page, view);
      images.push({ view: label(view), box: await box(image(page)) });
      buttons.push({ view: label(view), box: await box(still(page)) });
    }
    expectSame(images, ["x", "y", "width", "height"], "camera image");
    expectSame(buttons, ["x", "y", "width", "height"], "Take new still");
    expect(state.errors).toEqual([]);
  });

  test(`46-478 event_row_detector_row_and_settings_heading_keep_position (${size}) @issue-668`, async ({ page }) => {
    const state = await open(page, viewport);
    const rows = { Event: [], Detector: [], heading: [] };
    for (const view of layout.views) {
      await showView(page, view);
      rows.Event.push({ view: label(view), box: await box(group(page, "Event")) });
      rows.Detector.push({ view: label(view), box: await box(group(page, "Detector")) });
      rows.heading.push({ view: label(view), box: await box(page.getByRole("heading", { name: view.heading, exact: true })) });
    }
    for (const [what, boxes] of Object.entries(rows)) expectSame(boxes, ["x", "y"], what);
    expect(state.errors).toEqual([]);
  });
}
