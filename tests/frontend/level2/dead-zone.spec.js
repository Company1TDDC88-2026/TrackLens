import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { answerDiscard, choose, discardDialog, discardMessage, openAdmin, pill, saveButton, unsavedLine } from "../admin-helpers.js";

// #1181 (FR-294, test issue for #1181): Admin -> "Dead Zone" -> Statistical
// has one Enabled checkbox, saved per camera with PUT /cameras/{id}/rules/
// dead_zone and off without a saved file. Its (i) text says the baseline
// keeps learning while events are off. GET answers the unsaved state, as the
// API does, also after a DELETE.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/dead-zone.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const RULE = "dead_zone";
const enableBox = (page) => page.getByRole("checkbox", { name: /^Enabled?$/ });
const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

// The page reads the rule while openAdmin loads it, before the routes below
// exist, so openAdmin answers the unsaved state then, as Overcrowding's spec.
async function openDeadZoneAdmin(page, saved = {}) {
  const state = await openAdmin(page, { [RULE]: data.unsaved_camera_1, [`2:${RULE}`]: data.unsaved_camera_2, ...saved });
  for (const id of [1, 2]) {
    const key = id === 1 ? RULE : `${id}:${RULE}`;
    await page.route(`${API}/cameras/${id}/rules/${RULE}`, (route) => {
      if (route.request().method() !== "GET" || state.saved[key]) return route.fallback();
      state.gets.push({ type: RULE, camera: id });
      return route.fulfill({ status: 200, contentType: "application/json", headers: cors,
        body: JSON.stringify(data[`unsaved_camera_${id}`]) });
    });
  }
  return state;
}

async function showDeadZoneEditor(page) {
  await pill(page, data.event).check();
  await pill(page, data.detector).check();
  await expect(enableBox(page)).toBeVisible();
}

test("48-CT2-37 dead_zone_is_listed_with_enabled_and_its_help @issue-1181", async ({ page }) => {
  const state = await openDeadZoneAdmin(page);
  await expect(pill(page, data.event)).toBeVisible();
  await showDeadZoneEditor(page);
  await page.getByRole("button", { name: /^About Enabled?$/ }).click();
  const help = page.getByRole("region", { name: /^About Enabled?$/ });
  for (const word of data.help) await expect(help).toContainText(new RegExp(word, "i"));
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("48-CT2-38 enabled_starts_unchecked_and_save_rule_stores_it_per_camera @issue-1181", async ({ page }) => {
  const state = await openDeadZoneAdmin(page);
  await showDeadZoneEditor(page);
  await expect(enableBox(page)).not.toBeChecked();
  await enableBox(page).check();
  await saveButton(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0]).toMatchObject({ type: RULE, camera: 1 });
  expect(state.puts[0].body).toMatchObject({ enabled: true });
  expect(Object.keys(state.puts[0].body).filter((key) => key !== "version")).toEqual(["enabled"]);

  await page.reload();
  await showDeadZoneEditor(page);
  await expect(enableBox(page)).toBeChecked();
  await camera(page).selectOption("2");
  await expect(enableBox(page)).not.toBeChecked();
  await camera(page).selectOption("1");
  await expect(enableBox(page)).toBeChecked();
  expect(state.puts).toHaveLength(1);
});

test("48-CT2-39 unsaved_enabled_change_asks_before_choosing_another_event @issue-1181", async ({ page }) => {
  const state = await openDeadZoneAdmin(page);
  await showDeadZoneEditor(page);
  await enableBox(page).check();
  await expect(unsavedLine(page)).toBeVisible();

  await choose(page, data.other_event);
  await expect(discardDialog(page)).toContainText(discardMessage(data.event, data.detector));
  await answerDiscard(page, "Cancel");
  await expect(enableBox(page)).toBeChecked();
  await choose(page, data.other_event);
  await answerDiscard(page, "Discard");
  await showDeadZoneEditor(page);
  await expect(enableBox(page)).not.toBeChecked();
  expect(state.puts).toEqual([]);
});

test("48-CT2-40 clear_all_rules_returns_dead_zone_to_events_off @issue-1181", async ({ page }) => {
  const state = await openDeadZoneAdmin(page, { [RULE]: data.saved_camera_1 });
  await showDeadZoneEditor(page);
  await expect(enableBox(page)).toBeChecked();

  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" })).first();
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => state.deletes.filter((entry) => entry.camera === 1).map((entry) => entry.type)).toContain(RULE);
  await showDeadZoneEditor(page);
  await expect(enableBox(page)).not.toBeChecked();
  expect(state.deletes.filter((entry) => entry.type === RULE).map((entry) => entry.camera)).toEqual([1]);
});

// #1284 (FR-184, FR-290, FR-291, test issue #1313): below the Enabled
// checkbox, a region "Dead Zone baseline chart" shows GET /cameras/{id}/
// baselines/dead_zone/distribution (the proposed contract in
// tests/python/level2/ct2/test_ct2_dead_zone_chart.py) as a 24-hour bar chart
// (svg role img) of the share of observed prior dates with Human presence,
// with a labelled maximum share line, the current hour, and a table with one
// row per hour starting with its two-digit hour. A qualifying hour says it
// qualifies in text; an insufficient hour gives available and required
// dates; an hour without observed dates is missing history, not 0 %. Event
// publication ("Event publication: Off/On") and readiness are separate. The
// developer of #1284 may revise the names.
const chartData = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/dead-zone-chart.json"), "utf8"));
const chartRegion = (page) => page.getByRole("region", { name: "Dead Zone baseline chart", exact: true });
const hourTable = (page) => chartRegion(page).getByRole("table");
const hourRow = (page, hour) =>
  hourTable(page).getByRole("row").filter({ hasText: new RegExp(`^\\s*${String(hour).padStart(2, "0")}(:00)?(?!\\d)`) });
const QUALIFIES = /(?<!not )qualif(ies|ying)/i;

// #1327 (test issue #1328): the hour table is in an "Exact values per hour"
// dropdown, and the baseline's context in "Baseline details". showHourTable
// opens the table's dropdown only when it is closed (clicking an open one's
// summary would close it), and does nothing without a dropdown.
const dropdown = (page, name) => chartRegion(page).locator("details").filter({ has: page.locator("summary", { hasText: name }) });
async function showHourTable(page) {
  const details = dropdown(page, "Exact values per hour");
  await expect(hourTable(page).or(details).first()).toBeAttached();
  if ((await details.count()) && !(await details.evaluate((element) => element.open))) {
    await details.locator("summary").click();
  }
}

// state.requests lists each request's camera; state.answer(camera, n) gives
// {status, body} for the n-th request; state.hold holds the next reply.
async function openDeadZoneChart(page, { saved = {}, answer } = {}) {
  await page.clock.install({ time: new Date(chartData.now) });
  const admin = await openDeadZoneAdmin(page, saved);
  const state = { admin, requests: [], hold: null };
  state.answer = answer ?? ((id) => ({ status: 200, body: id === 2 ? chartData.camera_2 : chartData.camera_1 }));
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines/dead_zone/distribution(\\?.*)?$`), async (route) => {
    const id = Number(new URL(route.request().url()).pathname.split("/")[2]);
    state.requests.push(id);
    const { status, body } = state.answer(id, state.requests.length);
    const hold = state.hold;
    state.hold = null;
    if (hold) await hold;
    return route.fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await showDeadZoneEditor(page);
  return state;
}

test("49-CT2-28 chart_has_hours_0_23_percent_axis_current_hour_and_threshold_line @issue-1284", async ({ page }) => {
  const state = await openDeadZoneChart(page);

  await expect(chartRegion(page).locator("svg[role='img']")).toHaveCount(1);
  const text = chartRegion(page);
  for (const label of ["00", "23", "0%", "100%"]) await expect(text).toContainText(label);
  await expect(text).toContainText(/local hour/i);
  await expect(text).toContainText(/human presence/i);
  await expect(text).toContainText(/current hour\D*00/i);
  await expect(text).toContainText(/maximum[^.]*5\s?%|5\s?%[^.]*maximum/i);
  expect(state.requests).toContain(1);
  expect(state.admin.puts).toEqual([]);
});

test("49-CT2-29 exact_values_and_context_are_text_and_qualifying_hours_marked_without_colour @issue-1284", async ({ page }) => {
  await openDeadZoneChart(page);
  const answer = chartData.camera_1;

  for (const value of [answer.baseline_id, answer.timezone, answer.reference_date]) await expect(chartRegion(page)).toContainText(value);
  await showHourTable(page);
  await expect(hourTable(page).getByRole("row")).toHaveCount(25);
  // 1 of 20 Human-presence dates is exactly 5 %
  await expect(hourRow(page, 3)).toContainText(/\b20\b/);
  await expect(hourRow(page, 3)).toContainText(/\b1\b/);
  await expect(hourRow(page, 3)).toContainText(/\b5(\.0+)?\s?%/);
  for (const hour of chartData.qualifying) await expect(hourRow(page, hour)).toContainText(QUALIFIES);
  await expect(hourRow(page, 2)).toContainText(/\b0(\.0+)?\s?%/);
  for (const hour of chartData.ready_not_qualifying) await expect(hourRow(page, hour)).not.toContainText(QUALIFIES);
});

test("49-CT2-30 insufficient_and_missing_hours_are_labelled_not_zero @issue-1284", async ({ page }) => {
  await openDeadZoneChart(page);
  await showHourTable(page);

  for (const { hour, available, required } of chartData.insufficient) {
    await expect(hourRow(page, hour)).toContainText(/insufficient/i);
    await expect(hourRow(page, hour)).toContainText(new RegExp(`\\b${available}\\b\\D+\\b${required}\\b`));
    await expect(hourRow(page, hour)).not.toContainText(QUALIFIES);
  }
  for (const hour of chartData.missing) {
    await expect(hourRow(page, hour)).toContainText(/missing|no (observed )?history/i);
    await expect(hourRow(page, hour)).not.toContainText(/%/);
    await expect(hourRow(page, hour)).not.toContainText(QUALIFIES);
  }
});

test("49-CT2-31 explains_conditions_shows_disabled_publication_and_keeps_the_chart_and_enabled_switch @issue-1284", async ({ page }) => {
  const enabledAnswer = { ...chartData.camera_1, detector_enabled: true };
  let answer = { status: 200, body: chartData.camera_1 };
  const state = await openDeadZoneChart(page, { answer: () => answer });

  await expect(chartRegion(page)).toContainText(/eligible human sighting/i);
  await expect(chartRegion(page)).toContainText(/active visit/i);
  await expect(chartRegion(page)).toContainText(/event publication:?\s*off/i);
  await expect(chartRegion(page)).toContainText(/readiness/i);
  await expect(chartRegion(page).locator("svg[role='img']")).toHaveCount(1);
  await showHourTable(page);
  await expect(hourTable(page)).toBeVisible();
  // the maximum share is read-only: no sensitivity editor
  await expect(chartRegion(page).getByRole("spinbutton")).toHaveCount(0);
  await expect(chartRegion(page).getByRole("slider")).toHaveCount(0);
  await expect(chartRegion(page).getByRole("textbox")).toHaveCount(0);
  await expect(enableBox(page)).not.toBeChecked();

  answer = { status: 200, body: enabledAnswer };
  await enableBox(page).check();
  await saveButton(page).click();
  await expect.poll(() => state.admin.puts.length).toBe(1);
  expect(Object.keys(state.admin.puts[0].body).filter((key) => key !== "version")).toEqual(["enabled"]);
  await page.reload();
  await showDeadZoneEditor(page);
  await expect(chartRegion(page)).toContainText(/event publication:?\s*on/i);
  await showHourTable(page);
  await expect(hourRow(page, 3)).toContainText(QUALIFIES);
});

test("49-CT2-32 loading_none_failed_and_malformed_are_distinct_text_and_camera_or_hour_change_shows_no_stale_reply @issue-1284", async ({ page }) => {
  let release;
  let answer = (id) => ({ status: 200, body: id === 2 ? chartData.camera_2 : chartData.camera_1 });
  const state = await openDeadZoneChart(page, { answer: (id, n) => answer(id, n) });
  await showHourTable(page);
  await expect(hourTable(page)).toBeVisible();

  // loading
  state.hold = new Promise((resolve) => (release = resolve));
  await page.reload();
  await showDeadZoneEditor(page);
  await expect(chartRegion(page)).toContainText(/loading/i);
  await expect(hourTable(page)).toHaveCount(0);
  release();
  await showHourTable(page);
  await expect(hourTable(page)).toBeVisible();

  // no baseline, failure and a malformed answer never show 0 % hours
  const cases = [
    [chartData.errors.not_found, /no baseline/i],
    [chartData.errors.unavailable, /not available|could not|failed/i],
    [{ status: 200, body: chartData.malformed }, /not available|could not|failed|invalid/i],
  ];
  const seen = [];
  for (const [reply, text] of cases) {
    answer = () => reply;
    await page.reload();
    await showDeadZoneEditor(page);
    await expect(chartRegion(page)).toContainText(text);
    await expect(hourTable(page)).toHaveCount(0);
    await expect(chartRegion(page)).not.toContainText(/\b0\s?%/);
    seen.push(await chartRegion(page).innerText());
  }
  expect(new Set(seen).size).toBe(cases.length);

  // a late camera 1 reply never replaces camera 2's chart
  answer = (id) => ({ status: 200, body: id === 2 ? chartData.camera_2 : chartData.camera_1 });
  await page.reload();
  await showDeadZoneEditor(page);
  await showHourTable(page);
  await expect(hourTable(page)).toBeVisible();
  state.hold = new Promise((resolve) => (release = resolve));
  await page.reload();
  await showDeadZoneEditor(page);
  await camera(page).selectOption("2");
  await expect(chartRegion(page)).toContainText(chartData.camera_2.baseline_id);
  release();
  await expect(chartRegion(page)).toContainText(chartData.camera_2.timezone);
  await expect(chartRegion(page)).not.toContainText(chartData.camera_1.baseline_id);
  await showHourTable(page);
  await expect(hourRow(page, 2)).toContainText(/insufficient/i);

  // crossing a local hour refreshes the current hour
  await camera(page).selectOption("1");
  await expect(chartRegion(page)).toContainText(chartData.camera_1.baseline_id);
  const before = state.requests.length;
  answer = () => ({ status: 200, body: chartData.next_hour });
  await page.clock.fastForward("31:00");
  await expect.poll(() => state.requests.length).toBeGreaterThan(before);
  await expect(chartRegion(page)).toContainText(/current hour\D*01/i);
});

test("50-CT2-1 hour_table_and_baseline_details_start_closed @issue-1327", async ({ page }) => {
  await openDeadZoneChart(page);

  for (const name of ["Exact values per hour", "Baseline details"]) {
    await expect(dropdown(page, name)).toHaveCount(1);
    await expect(dropdown(page, name)).not.toHaveAttribute("open");
  }
  await expect(hourTable(page)).toBeHidden();
  await showHourTable(page);
  await expect(hourTable(page)).toBeVisible();
  await expect(dropdown(page, "Baseline details")).not.toHaveAttribute("open");
});
