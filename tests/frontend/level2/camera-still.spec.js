import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { cameraSnapshotUrl, mockApi } from "../helpers.js";
import { chooseResolution } from "../admin-helpers.js";

const data = path.join(root, "tests/data/mocks_data/ui");
const scenario = JSON.parse(fs.readFileSync(path.join(data, "camera-still.json"), "utf8"));
const url = cameraSnapshotUrl(scenario.camera_id);
const cors = { "access-control-allow-origin": "*" };

// The app's own Admin, not the grid harness: by default the still must come
// from the Query API. answers maps a method to "image", "offline" or an error
// response.
async function openAdmin(page, answers) {
  const state = { requests: [], errors: [] };
  page.on("pageerror", (error) => state.errors.push(error.message));
  await mockApi(page);
  await page.route(url, (route) => {
    const method = route.request().method();
    state.requests.push(method);
    const answer = answers[method];
    if (answer === "offline") return route.abort("connectionrefused");
    if (answer === "image") {
      return route.fulfill({ contentType: "image/jpeg", path: path.join(data, scenario.image.filename), headers: cors });
    }
    return route.fulfill({ status: answer.status, contentType: "application/json", headers: cors,
      body: JSON.stringify(answer.body) });
  });
  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
  return state;
}

async function expectStillWithGrid(page) {
  const image = page.getByRole("img", { name: `Camera ${scenario.camera_id} still`, exact: true });
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((el) => ({
    complete: el.complete, width: el.naturalWidth, height: el.naturalHeight,
  }))).toEqual({ complete: true, width: scenario.image.width, height: scenario.image.height });
  await expect(page.getByRole("grid", { name: "Direction grid", exact: true })).toBeVisible();
  return image;
}

async function expectPlaceholderWithGrid(page) {
  const image = page.getByRole("img", { name: scenario.placeholder_alt, exact: true });
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((el) => el.complete && el.naturalWidth > 0)).toBeTruthy();
  await expect(page.getByRole("grid", { name: "Direction grid", exact: true })).toBeVisible();
  await expect(page.getByText("Camera image unavailable.", { exact: true })).toHaveCount(0);
  return image;
}

const posts = (state) => state.requests.filter((method) => method === "POST");

test("42-139 admin_shows_the_saved_still_from_the_query_api @issue-106", async ({ page }) => {
  const state = await openAdmin(page, { GET: "image" });
  const image = await expectStillWithGrid(page);
  await expect(image).toHaveAttribute("src", url);
  // Showing the page must not replace the saved still.
  expect(state.requests).toContain("GET");
  expect(posts(state)).toHaveLength(0);
  expect(state.errors).toEqual([]);
});

test("42-140 take_new_still_shows_the_returned_image @issue-106", async ({ page }) => {
  const state = await openAdmin(page, { GET: scenario.no_still, POST: "image" });
  await expectPlaceholderWithGrid(page);
  await page.getByRole("button", { name: "Take new still", exact: true }).click();
  // The GET still answers 404, so the image can only be the POST's answer.
  const image = await expectStillWithGrid(page);
  await expect(image).toHaveAttribute("src", /^blob:/);
  await expect(page.getByRole("img", { name: scenario.placeholder_alt, exact: true })).toHaveCount(0);
  expect(posts(state)).toHaveLength(1);
  expect(state.errors).toEqual([]);
});

test("42-141 failed_still_shows_the_api_message @issue-106", async ({ page }) => {
  const state = await openAdmin(page, { GET: "image", POST: scenario.stale_video });
  const image = await expectStillWithGrid(page);
  const button = page.getByRole("button", { name: "Take new still", exact: true });
  await button.click();
  await expect(page.getByText(`Still not taken: ${scenario.stale_video.body.detail}`, { exact: true })).toBeVisible();
  await expect(button).toBeEnabled();
  // The saved still and its grid stay.
  await expect(image).toHaveAttribute("src", url);
  await expectStillWithGrid(page);
  expect(posts(state)).toHaveLength(1);
  expect(state.errors).toEqual([]);
});

async function expectEvenCells(cells, image, { rows, columns }) {
  const imageBox = await image.boundingBox();
  const boxes = await cells.evaluateAll((elements) => elements.map((element) => {
    const { x, y, width, height } = element.getBoundingClientRect();
    return { x, y, width, height };
  }));
  expect(boxes).toHaveLength(rows * columns);
  boxes.forEach((box, index) => {
    expect(Math.abs(box.width - imageBox.width / columns)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.height - imageBox.height / rows)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.x - imageBox.x - (index % columns) * imageBox.width / columns)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.y - imageBox.y - Math.floor(index / columns) * imageBox.height / rows)).toBeLessThanOrEqual(1);
  });
}

test("42-142 admin_offers_the_agreed_grid_resolutions @issue-106", async ({ page }) => {
  const state = await openAdmin(page, { GET: "image" });
  const image = await expectStillWithGrid(page);
  const cells = page.getByRole("grid", { name: "Direction grid", exact: true }).getByRole("gridcell");
  // The component tests exercise all options and indices. The browser checks
  // the normal desktop layout and the densest grid on a narrow screen.
  await expectEvenCells(cells, image, scenario.default_resolution);
  await page.setViewportSize(scenario.narrow_viewport);
  const dense = scenario.resolutions.at(-1);
  await chooseResolution(page, dense, "accept");
  await expect(cells).toHaveCount(dense.rows * dense.columns);
  for (const [mode, position] of Object.entries(scenario.marked_cells)) {
    await page.getByRole("radio", { name: new RegExp(`^${mode} `) }).check();
    await cells.nth(position.row * dense.columns + position.column).getByRole("button").click();
  }
  await expectEvenCells(cells, image, dense);
  expect(state.errors).toEqual([]);
});

for (const [situation, answer] of [["no still taken", scenario.no_still], ["API offline", "offline"]]) {
  test(`42-143 admin_shows_the_placeholder_with_grid_without_a_still (${situation}) @issue-106`, async ({ page }) => {
    const state = await openAdmin(page, { GET: answer });
    await expectPlaceholderWithGrid(page);
    // The editor stays usable on the placeholder.
    const cell = page.getByRole("grid", { name: "Direction grid", exact: true }).getByRole("gridcell").first();
    await cell.getByRole("button").click();
    await expect(cell).toHaveAttribute("data-state", "A");
    expect(posts(state)).toHaveLength(0);
    expect(state.errors).toEqual([]);
  });
}
