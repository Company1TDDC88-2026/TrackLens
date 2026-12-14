import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi } from "../helpers.js";

// Selecting and deleting events on the Events page (#1160, test issue #1163,
// SC-013): a "Select <event name>" checkbox before each row, outside the row's
// button; a "Select all" checkbox in a bar above the list for the listed
// events only (indeterminate when some are selected); "<n> selected" and a
// "Delete selected" button that replaces #1118's "Delete all events"; a
// confirmation inside the page with Delete and Cancel; one POST /events/delete
// {"event_ids": [...]}; "Deleted <n> events" from the response, or "Not
// deleted: <reason>" with the rows and the selection kept. The five filters
// sit on one row at 1280 px. Two events on camera 1, two on camera 2.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-select-delete.json"), "utf8"));
const deleteUrl = "http://127.0.0.1:8000/events/delete";
const cors = { "access-control-allow-origin": "*" };
const ALL = data.history.map((event) => event.event_id);
const OTHERS = ALL.filter((id) => !data.camera_1.includes(id));

async function openEvents(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(data.history);
  for (const event of state.history) state.current.set(event.event_id, event);
  const dialogs = [];
  page.on("dialog", (dialog) => { dialogs.push(dialog.message()); dialog.dismiss(); });
  await page.goto("/#/events");
  await expectAllDelivering(page);
  for (const id of ALL) await expect(row(page, id)).toBeVisible();
  return { state, dialogs };
}

const row = (page, id) => page.locator(`button[data-id='${id}']`);
const item = (page, id) => page.locator("li").filter({ has: row(page, id) });
const box = (page, id) => item(page, id).getByRole("checkbox");
const selectAll = (page) => page.getByRole("checkbox", { name: "Select all", exact: true });
const deleteSelected = (page) => page.getByRole("button", { name: "Delete selected", exact: true });
const confirmButton = (page) => page.getByRole("button", { name: "Delete", exact: true });
const cancelButton = (page) => page.getByRole("button", { name: "Cancel", exact: true });
const camera = (page) => page.getByLabel("Camera", { exact: true });
const mixed = (locator) => locator.evaluate((el) => el.indeterminate === true || el.getAttribute("aria-checked") === "mixed");

async function select(page, ...ids) {
  for (const id of ids) await box(page, id).check();
  await expect(page.getByText(`${ids.length} selected`, { exact: true })).toBeVisible();
}

// the pending POST /events/delete requests, answered by the test
async function holdDelete(page, state) {
  const pending = [];
  await page.route(deleteUrl, (route) => {
    if (route.request().method() === "POST") pending.push(route);
    else route.fallback();
  });
  const reply = async (index, status, body) => {
    await expect.poll(() => pending.length).toBe(index + 1);
    if (status === 200) {
      const gone = new Set(pending[index].request().postDataJSON().event_ids);
      state.history = state.history.filter((event) => !gone.has(event.event_id));
      for (const id of gone) state.current.delete(id);
    }
    await pending[index].fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  };
  return { pending, reply };
}

test("48-CT1-90 a_row_checkbox_selects_without_opening_the_details @issue-1160", async ({ page }) => {
  await openEvents(page);
  const [first, second] = data.history;

  // named after the event, before the row and outside its button
  await expect(box(page, first.event_id)).toHaveAccessibleName(
    new RegExp(`^Select ${data.labels[first.event_type]}, .*Camera ${first.camera_id}$`));
  await expect(row(page, first.event_id).getByRole("checkbox")).toHaveCount(0);
  await box(page, first.event_id).click();

  await expect(box(page, first.event_id)).toBeChecked();
  await expect(row(page, first.event_id)).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByText("1 selected", { exact: true })).toBeVisible();

  // clicking a row opens it and leaves the selection as it was
  await row(page, second.event_id).click();
  await expect(row(page, second.event_id)).toHaveAttribute("aria-expanded", "true");
  await expect(box(page, second.event_id)).not.toBeChecked();
  await expect(box(page, first.event_id)).toBeChecked();
  await expect(page.getByText("1 selected", { exact: true })).toBeVisible();
});

test("48-CT1-91 select_all_with_a_camera_filter_selects_only_the_listed_events @issue-1160", async ({ page }) => {
  await openEvents(page);

  await camera(page).selectOption("1");
  for (const id of OTHERS) await expect(row(page, id)).toHaveCount(0);
  await selectAll(page).check();

  for (const id of data.camera_1) await expect(box(page, id)).toBeChecked();
  await expect(page.getByText(`${data.camera_1.length} selected`, { exact: true })).toBeVisible();
  await expect(selectAll(page)).toBeChecked();

  await page.getByRole("button", { name: "Clear filters", exact: true }).click();
  for (const id of OTHERS) {
    await expect(row(page, id)).toBeVisible();
    await expect(box(page, id)).not.toBeChecked();
  }
  for (const id of data.camera_1) await expect(box(page, id)).toBeChecked();
  await expect.poll(() => mixed(selectAll(page))).toBe(true);

  // Select all again selects every listed event, and once more clears them
  await selectAll(page).click();
  for (const id of ALL) await expect(box(page, id)).toBeChecked();
  await selectAll(page).click();
  for (const id of ALL) await expect(box(page, id)).not.toBeChecked();
  await expect(deleteSelected(page)).toBeDisabled();
});

test("48-CT1-92 an_event_that_leaves_the_list_leaves_the_selection @issue-1160", async ({ page }) => {
  await openEvents(page);
  await select(page, data.camera_1[0], OTHERS[0]);

  await camera(page).selectOption("1");
  await expect(row(page, OTHERS[0])).toHaveCount(0);

  await expect(page.getByText("1 selected", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Clear filters", exact: true }).click();
  await expect(box(page, OTHERS[0])).not.toBeChecked();
  await expect(box(page, data.camera_1[0])).toBeChecked();
});

test("48-CT1-93 delete_selected_asks_in_the_page_and_cancel_keeps_the_selection @issue-1160", async ({ page }) => {
  const { state, dialogs } = await openEvents(page);
  const { pending } = await holdDelete(page, state);
  await expect(deleteSelected(page)).toBeDisabled();
  await select(page, ...data.camera_1);
  await expect(deleteSelected(page)).toBeEnabled();

  await deleteSelected(page).click();
  await expect(page.getByText(data.question, { exact: true })).toBeVisible();
  await expect(confirmButton(page)).toBeVisible();
  await cancelButton(page).click();

  await expect(page.getByText(data.question, { exact: true })).toHaveCount(0);
  for (const id of ALL) await expect(row(page, id)).toBeVisible();
  for (const id of data.camera_1) await expect(box(page, id)).toBeChecked();
  await expect(page.getByText(`${data.camera_1.length} selected`, { exact: true })).toBeVisible();
  expect(pending).toHaveLength(0);
  expect(dialogs).toEqual([]);
});

test("48-CT1-94 confirmed_delete_sends_one_request_and_removes_only_those_rows @issue-1160", async ({ page }) => {
  const { state, dialogs } = await openEvents(page);
  const { pending, reply } = await holdDelete(page, state);
  await select(page, ...data.camera_1);

  await deleteSelected(page).click();
  await confirmButton(page).click();
  await expect.poll(() => pending.length).toBe(1);
  expect([...pending[0].request().postDataJSON().event_ids].sort()).toEqual([...data.camera_1].sort());
  // still listed until the API has answered
  for (const id of data.camera_1) await expect(row(page, id)).toBeVisible();
  await reply(0, 200, { deleted: data.camera_1.length });

  await expect(page.getByText(`Deleted ${data.camera_1.length} events`, { exact: true })).toBeVisible();
  for (const id of data.camera_1) await expect(row(page, id)).toHaveCount(0);
  for (const id of OTHERS) {
    await expect(row(page, id)).toBeVisible();
    await expect(box(page, id)).not.toBeChecked();
  }
  await expect(deleteSelected(page)).toBeDisabled();
  expect(pending).toHaveLength(1);
  expect(dialogs).toEqual([]);
});

test("48-CT1-95 a_failed_delete_keeps_the_rows_and_the_selection @issue-1160", async ({ page }) => {
  const { state } = await openEvents(page);
  const { reply } = await holdDelete(page, state);
  await select(page, ...data.camera_1);

  for (const [index, [status, body]] of [[503, data.error], [500, { detail: "Internal Server Error" }]].entries()) {
    await deleteSelected(page).click();
    await confirmButton(page).click();
    await reply(index, status, body);

    await expect(page.getByText(/^Not deleted: ./)).toBeVisible();
    await expect(page.getByText(/^Deleted \d+ events$/)).toHaveCount(0);
    for (const id of ALL) await expect(row(page, id)).toBeVisible();
    for (const id of data.camera_1) await expect(box(page, id)).toBeChecked();
  }
});

test("48-CT1-96 the_delete_all_events_button_is_gone @issue-1160", async ({ page }) => {
  await openEvents(page);

  await expect(deleteSelected(page)).toBeVisible();
  await expect(page.getByRole("button", { name: "Delete all events", exact: true })).toHaveCount(0);
});

test.describe("desktop width", () => {
  test.use({ viewport: data.viewport });

  test("48-CT1-97 the_five_filters_sit_on_one_row_at_1280_px @issue-1160", async ({ page }) => {
    await openEvents(page);

    const filters = page.locator("#event-filter-controls > *");
    await expect(filters).toHaveCount(5);
    const tops = [];
    for (const filter of await filters.all()) tops.push(Math.round((await filter.boundingBox()).y));
    expect(new Set(tops).size, `tops: ${tops}`).toBe(1);
  });
});
