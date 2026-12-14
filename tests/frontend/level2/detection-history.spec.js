import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi } from "../helpers.js";
import { missingFeature } from "../grid-helpers.js";

// The Detection History page (QAT, US-044; ADR 0023 decision 7, proposed in
// !646), with GET /incidents/summary mocked in the contract proposed in test
// issues #1150/#1151. Proposed UI contract, for the developer to confirm:
// - #1097 (test issue #1153): the overview shows each label with its value;
//   the summary is a table with the four headers of #1097, one row per event
//   type named by its usual label ("Long dwell").
// - #1098 (test issue #1154): Camera, Event type, Detection topic and
//   Detection method are menu buttons (named starting with that name) that
//   show checkboxes; closing the menu (Escape) applies its selection, sent as
//   repeated query values. From and To are datetime-local inputs as on the
//   Events page (local time sent as UTC ISO).
// - #1099 (test issue #1155): no matching incident shows a "no matching
//   incidents" message and no rows; "Clear all" resets every filter.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/detection-history.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };

// state.requests lists each summary request's URLSearchParams;
// state.answer(params) gives the body.
async function openHistory(page, answer = () => data.full) {
  await mockApi(page);
  const state = { requests: [], answer };
  await page.route(new RegExp(`^${API}/incidents/summary(\\?.*)?$`), (route) => {
    const params = new URL(route.request().url()).searchParams;
    state.requests.push(params);
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors,
      body: JSON.stringify(state.answer(params)) });
  });
  await page.goto("/#/");
  await expectAllDelivering(page);
  await page.getByRole("navigation").getByRole("link", { name: "Detection History", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Detection History", exact: true })).toBeVisible();
  return state;
}

const section = (page, name) => page.getByRole("region", { name, exact: true });
const overview = (page) => section(page, "Event Overview");
const summaryTable = (page) => section(page, "Event Summary").getByRole("table");
const filters = (page) => section(page, "Filters");
const menuButton = (page, name) => filters(page).getByRole("button", { name: new RegExp(`^${name}`) });
const visibleBoxes = (page) => filters(page).getByRole("checkbox");
const dataRows = (page) => summaryTable(page).getByRole("row").filter({ has: page.getByRole("cell") });
const filtered = (params) => [...params.keys()].length > 0;

async function expectOverview(page, answer) {
  for (const [key, label] of Object.entries(data.overview_labels)) {
    await expect(overview(page)).toContainText(new RegExp(`${label}\\D*${answer.overview[key]}\\b`));
  }
}

// From and To, opening their menu first if the interval has one
async function fillInterval(page, from, to) {
  const interval = filters(page).getByRole("button", { name: /interval|time/i });
  if (await interval.count()) await interval.first().click();
  await filters(page).getByLabel("From", { exact: true }).fill(from);
  await filters(page).getByLabel("To", { exact: true }).fill(to);
  await page.keyboard.press("Escape");
}

async function chooseInMenu(page, name, count) {
  await menuButton(page, name).click();
  const boxes = visibleBoxes(page);
  await expect(boxes.nth(count - 1)).toBeVisible();
  for (let index = 0; index < count; index++) await boxes.nth(index).check();
}

test("48-CT1-70 overview_labels_and_table_headers_show_the_query_counts @issue-1097", async ({ page }) => {
  missingFeature(1097, page);
  await openHistory(page);

  await expectOverview(page, data.full);
  const headers = summaryTable(page).getByRole("columnheader");
  await expect(headers).toHaveText(data.headers);
  await expect(dataRows(page)).toHaveCount(data.full.event_types.length);
});

test("48-CT1-71 a_long_dwell_incident_shows_1_2_and_1 @issue-1097", async ({ page }) => {
  missingFeature(1097, page);
  await openHistory(page, () => data.counting_example);

  const row = dataRows(page).filter({ hasText: data.long_dwell_label });
  await expect(row).toHaveCount(1);
  const numbers = row.getByRole("cell").filter({ hasText: /^\s*\d+\s*$/ });
  await expect(numbers).toHaveText(["1", "2", "1"]);
  await expectOverview(page, data.counting_example);
});

test("48-CT1-72 closing_a_menu_applies_its_values_to_both_sections @issue-1098", async ({ page }) => {
  missingFeature(1098, page);
  const state = await openHistory(page, (params) => (filtered(params) ? data.filtered : data.full));
  await expectOverview(page, data.full);

  await chooseInMenu(page, "Event type", 2);
  // nothing is applied while the menu is open
  expect(state.requests.filter(filtered)).toHaveLength(0);
  await page.keyboard.press("Escape");

  await expect.poll(() => state.requests.at(-1)?.getAll("event_type").length).toBe(2);
  await expectOverview(page, data.filtered);
  await expect(dataRows(page)).toHaveCount(data.filtered.event_types.length);
  // reopening shows the applied selection
  await menuButton(page, "Event type").click();
  await expect(visibleBoxes(page).nth(0)).toBeChecked();
  await expect(visibleBoxes(page).nth(1)).toBeChecked();
});

test("48-CT1-73 every_categorical_filter_takes_several_values @issue-1098", async ({ page }) => {
  missingFeature(1098, page);
  const state = await openHistory(page);

  for (const [name, parameter] of Object.entries(data.filters)) {
    await chooseInMenu(page, name, 2);
    await page.keyboard.press("Escape");
    await expect.poll(() => state.requests.at(-1)?.getAll(parameter).length, { message: name }).toBe(2);
  }
  // the earlier choices stay applied
  const last = state.requests.at(-1);
  for (const parameter of Object.values(data.filters)) expect(last.getAll(parameter)).toHaveLength(2);
});

test.describe("local time", () => {
  test.use({ timezoneId: data.timezone });

  test("48-CT1-74 the_interval_is_sent_as_utc_like_the_events_page @issue-1098", async ({ page }) => {
    missingFeature(1098, page);
    const state = await openHistory(page);

    await fillInterval(page, data.interval.from, data.interval.to);

    await expect.poll(() => state.requests.at(-1)?.get("start")).toBe(data.interval.start);
    await expect.poll(() => state.requests.at(-1)?.get("end")).toBe(data.interval.end);
  });
});

test("48-CT1-75 no_match_shows_a_message_and_clear_all_restores_the_history @issue-1099", async ({ page }) => {
  missingFeature(1099, page);
  const state = await openHistory(page, (params) => (filtered(params) ? data.empty : data.full));
  await expectOverview(page, data.full);
  const before = await dataRows(page).allTextContents();

  await chooseInMenu(page, "Event type", 1);
  await page.keyboard.press("Escape");
  await fillInterval(page, data.interval.from, data.interval.to);

  const message = page.getByText(/no matching incidents/i);
  await expect(message).toBeVisible();
  await expect(dataRows(page)).toHaveCount(0);
  await expectOverview(page, data.empty);

  await page.getByRole("button", { name: "Clear all", exact: true }).click();

  await expect.poll(() => filtered(state.requests.at(-1))).toBe(false);
  await expect(message).toHaveCount(0);
  await expectOverview(page, data.full);
  await expect(dataRows(page)).toHaveText(before);
  await expect(filters(page).getByLabel("From", { exact: true })).toHaveValue("");
  await expect(filters(page).getByLabel("To", { exact: true })).toHaveValue("");
  await menuButton(page, "Event type").click();
  for (const box of await visibleBoxes(page).all()) await expect(box).not.toBeChecked();
});
