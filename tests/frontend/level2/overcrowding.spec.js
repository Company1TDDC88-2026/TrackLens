import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { answerDiscard, choose, discardDialog, discardMessage, openAdmin, pill, saveButton, unsavedLine } from "../admin-helpers.js";

// #1146 (FR-260, test issue #1157): Admin -> "Overcrowding" -> Statistical has
// one Enable checkbox, saved per camera with PUT /cameras/{id}/rules/
// overcrowding and on without a saved file. Its (i) text says the baseline
// keeps learning while events are off. GET answers the unsaved state, as the
// API does, also after a DELETE.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/overcrowding.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const RULE = "overcrowding";
const enableBox = (page) => page.getByRole("checkbox", { name: /^Enabled?$/ });
const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

async function openOvercrowdingAdmin(page, saved = {}) {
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

async function showOvercrowdingEditor(page) {
  await pill(page, data.event).check();
  await pill(page, data.detector).check();
  await expect(enableBox(page)).toBeVisible();
}

test("48-CT2-18 overcrowding_is_listed_with_enable_and_its_help @issue-1146", async ({ page }) => {
  const state = await openOvercrowdingAdmin(page);
  await expect(pill(page, data.event)).toBeVisible();
  await showOvercrowdingEditor(page);
  await page.getByRole("button", { name: /^About Enabled?$/ }).click();
  const help = page.getByRole("region", { name: /^About Enabled?$/ });
  for (const word of data.help) await expect(help).toContainText(new RegExp(word, "i"));
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("48-CT2-19 enable_starts_checked_and_save_rule_stores_it_per_camera @issue-1146", async ({ page }) => {
  const state = await openOvercrowdingAdmin(page);
  await showOvercrowdingEditor(page);
  await expect(enableBox(page)).toBeChecked();
  await enableBox(page).uncheck();
  await saveButton(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0]).toMatchObject({ type: RULE, camera: 1 });
  expect(state.puts[0].body).toMatchObject({ enabled: false });
  expect(Object.keys(state.puts[0].body).filter((key) => key !== "version")).toEqual(["enabled"]);

  await page.reload();
  await showOvercrowdingEditor(page);
  await expect(enableBox(page)).not.toBeChecked();
  await camera(page).selectOption("2");
  await expect(enableBox(page)).toBeChecked();
  await camera(page).selectOption("1");
  await expect(enableBox(page)).not.toBeChecked();
  expect(state.puts).toHaveLength(1);
});

test("48-CT2-20 unsaved_enable_change_asks_before_choosing_another_event @issue-1146", async ({ page }) => {
  const state = await openOvercrowdingAdmin(page);
  await showOvercrowdingEditor(page);
  await enableBox(page).uncheck();
  await expect(unsavedLine(page)).toBeVisible();

  await choose(page, data.other_event);
  await expect(discardDialog(page)).toContainText(discardMessage(data.event, data.detector));
  await answerDiscard(page, "Cancel");
  await expect(enableBox(page)).not.toBeChecked();
  await choose(page, data.other_event);
  await answerDiscard(page, "Discard");
  await showOvercrowdingEditor(page);
  await expect(enableBox(page)).toBeChecked();
  expect(state.puts).toEqual([]);
});

test("48-CT2-21 clear_all_rules_returns_overcrowding_to_events_on @issue-1146", async ({ page }) => {
  const state = await openOvercrowdingAdmin(page, { [RULE]: data.saved_camera_1 });
  await showOvercrowdingEditor(page);
  await expect(enableBox(page)).not.toBeChecked();

  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" })).first();
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => state.deletes.filter((entry) => entry.camera === 1).map((entry) => entry.type)).toContain(RULE);
  await showOvercrowdingEditor(page);
  await expect(enableBox(page)).toBeChecked();
  expect(state.deletes.filter((entry) => entry.type === RULE).map((entry) => entry.camera)).toEqual([1]);
});

// #1229 (FR-184, FR-084, FR-255 to FR-257, test issue #1230): below the Enable
// checkbox, a baseline status from the overcrowding entry of
// GET /cameras/{id}/baselines (samples for the current hour against n_min,
// Active or Not active, last update, and that the baseline keeps learning
// while events are off) and a chart for the chosen hour from
// GET /cameras/{id}/baselines/overcrowding/distribution?hour=, defaulting to
// the current hour in the entry's timezone (Europe/Stockholm, not the
// browser's UTC). It marks flagged bins, draws the threshold, states the
// percentile and has a count y-axis in Intervals (#1177). There is no preview:
// no request sends a percentile. Answers come from
// tests/data/mocks_data/ui/overcrowding-chart.json. The tests check requests
// and texts, not pixels.
const chartData = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/overcrowding-chart.json"), "utf8"));

// state.requests lists each chart request's query; state.answer(query) gives
// {status, body}; state.hold holds the next answer.
function chartAnswer(query, variant = "active") {
  const body = structuredClone(chartData.distribution[variant]);
  body.hour = Number(query.hour);
  body.camera_id = query.camera;
  if (query.camera === chartData.camera_2.camera_id) Object.assign(body, chartData.camera_2);
  return { status: 200, body };
}

async function openOvercrowdingChart(page, { baselines = chartData.baselines, answer, baselineReply, hold = null, holdFor } = {}) {
  await page.clock.install({ time: new Date(chartData.now) });
  const admin = await openOvercrowdingAdmin(page);
  const state = { admin, requests: [], hold, baselineHold: null };
  state.answer = answer ?? ((query) => chartAnswer(query));
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines$`), async (route) => {
    const body = structuredClone(baselines);
    const cameraId = Number(new URL(route.request().url()).pathname.split("/")[2]);
    if (cameraId === chartData.camera_2.camera_id) {
      body.camera_id = cameraId;
      body.baselines.forEach((entry) => Object.assign(entry, chartData.camera_2));
    }
    const waiting = state.baselineHold;
    state.baselineHold = null;
    if (waiting) await waiting;
    return route.fulfill({ status: 200, headers: cors, json: body, ...baselineReply });
  });
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines/overcrowding/distribution(\\?.*)?$`), async (route) => {
    const url = new URL(route.request().url());
    const query = { ...Object.fromEntries(url.searchParams), camera: Number(url.pathname.split("/")[2]) };
    state.requests.push(query);
    const { status, body } = state.answer(query);
    const hold = state.hold ?? holdFor?.(query);
    state.hold = null;
    if (hold) await hold;
    return route.fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await showOvercrowdingEditor(page);
  return state;
}

const baselineStatus = (page) => page.getByRole("region", { name: "Baseline status", exact: true });
const chartRegion = (page) => page.getByRole("region", { name: "Overcrowding baseline chart", exact: true });
const charts = (page) => page.locator("svg[role='img']");
const hourSelector = (page) => page.getByRole("combobox", { name: /hour/i }).first();
const flaggedBars = (page) => charts(page).locator("title").filter({ hasText: /flagged/i });

test("48-CT2-47 status_shows_samples_against_n_min_and_keeps_learning @issue-1229", async ({ page }) => {
  await openOvercrowdingChart(page);
  const entry = chartData.baselines.baselines[0];

  await expect(baselineStatus(page)).toHaveCount(1);
  await expect(baselineStatus(page)).toContainText(new RegExp(`${entry.n}\\D+${entry.n_min}`));
  await expect(baselineStatus(page)).toContainText(/active/i);
  await expect(baselineStatus(page)).not.toContainText(/not active/i);
  await expect(baselineStatus(page)).toContainText(/last update/i);
  await expect(baselineStatus(page)).toContainText(/learn/i);
  await expect(baselineStatus(page)).toContainText(/events are off|events off/i);
  // a defaults-file detector: no Learning on/off of statistics.json
  await expect(baselineStatus(page)).not.toContainText(/learning (is )?(on|off)/i);
  // below the Enable checkbox
  const enable = await enableBox(page).boundingBox();
  const status = await baselineStatus(page).boundingBox();
  expect(status.y).toBeGreaterThan(enable.y);
});

test("48-CT2-48 chart_starts_at_the_baselines_current_hour @issue-1229", async ({ page }) => {
  const state = await openOvercrowdingChart(page);

  await expect.poll(() => state.requests.map((r) => r.hour)).toContain(String(chartData.default_hour));
  expect(state.requests.map((r) => r.hour)).not.toContain(String(chartData.utc_hour));
  await expect(charts(page)).toHaveCount(1);

  await hourSelector(page).selectOption({ index: chartData.other_hour });
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(String(chartData.other_hour));
  // no preview: the percentile is the defaults file's, never sent
  for (const request of state.requests) expect(request).not.toHaveProperty("percentile");
  expect(state.admin.puts).toEqual([]);
});

test("48-CT2-49 chart_marks_flagged_counts_threshold_percentile_and_intervals_axis @issue-1229", async ({ page }) => {
  await openOvercrowdingChart(page);

  await expect(charts(page)).toHaveCount(1);
  await expect(chartRegion(page)).toContainText(new RegExp(`threshold\\D*${chartData.threshold}`, "i"));
  await expect(chartRegion(page)).toContainText(new RegExp(`${chartData.percentile}\\D*percentile|percentile\\D*${chartData.percentile}`, "i"));
  // the count y-axis names its unit (#1177)
  await expect(charts(page)).toContainText(chartData.unit);
  await expect(charts(page)).toHaveAccessibleName(new RegExp(chartData.unit));
  // a bar's title says flagged, as the other baseline charts
  await expect(flaggedBars(page)).toHaveCount(chartData.flagged_bins);
  await expect(page.getByRole("table")).toHaveCount(0);
});

test("48-CT2-50 inactive_loading_missing_and_failed_are_text @issue-1229", async ({ page }) => {
  let release;
  const answers = { status: 200, body: chartData.distribution.inactive };
  const state = await openOvercrowdingChart(page, { baselines: chartData.inactive_baselines,
    answer: (query) => ({ ...answers, body: { ...answers.body, hour: Number(query.hour) } }) });

  // inactive: the status says so, the bins stay, without threshold or flags
  await expect(baselineStatus(page)).toContainText(/not active/i);
  const inactive = chartData.inactive_baselines.baselines[0];
  await expect(baselineStatus(page)).toContainText(new RegExp(`${inactive.n}\\D+${inactive.n_min}`));
  await expect(charts(page)).toHaveCount(1);
  await expect(chartRegion(page)).toContainText(/not active|inactive|too few|insufficient/i);
  await expect(chartRegion(page)).toContainText(String(chartData.distribution.inactive.n_min));
  await expect(flaggedBars(page)).toHaveCount(0);

  // loading: the next answer is held
  state.hold = new Promise((resolve) => { release = resolve; });
  await hourSelector(page).selectOption({ index: chartData.other_hour });
  await expect(page.getByText(/loading/i).first()).toBeVisible();
  release();

  // missing baseline: text, no empty chart
  Object.assign(answers, { status: 404, body: chartData.errors.baseline_not_found });
  await hourSelector(page).selectOption({ index: chartData.default_hour });
  await expect(page.getByText(/not loaded|no baseline|not found/i).first()).toBeVisible();
  await expect(charts(page)).toHaveCount(0);

  // failed: text, no empty chart
  Object.assign(answers, { status: 503, body: chartData.errors.unavailable });
  await hourSelector(page).selectOption({ index: chartData.other_hour });
  await expect(page.getByText(/unable to load baseline/i).first()).toBeVisible();
  await expect(charts(page)).toHaveCount(0);
});

// #1259, FR-392/394–399: the extended #1257 contract supplies conditions,
// readiness and context; fixtures contain observations, never event counts.
const barRects = (page) => charts(page).locator(":scope > g > rect");
const cutoff = (page) => chartRegion(page).locator(".admin-dwell-cutoff");

test("49-CT1-11 strict threshold, sample definition and event confirmation @issue-1259", async ({ page }) => {
  const state = await openOvercrowdingChart(page);
  await expect(charts(page)).toHaveCount(1);
  const chart = chartRegion(page);
  await expect(chart).toContainText("Camera 1 · 11:00 · Europe/Stockholm");
  await expect(chart).toContainText("strictly above the threshold of 4");
  await expect(chart).toContainText("Equality is not high");
  await expect(chart).toContainText("first valid frame in each fixed 10-second interval");
  await expect(chart).toContainText("distinct Human track IDs");
  await expect(chart).toContainText("Zero-person observations are included");
  await expect(chart).toContainText("intervals without a valid frame are missing samples");
  await expect(chart).toContainText("baseline observations, not detected events");
  await expect(chart).toContainText("threshold uses historical baseline samples");
  await expect(chart).toContainText("2 consecutive 10-second intervals while no Overcrowding event is active");
  await expect(chart).toContainText("suppressed until a valid, baseline-ready observation is at or below its applicable threshold");
  await expect(chart).toContainText("Missing intervals do not end an active event");
  await expect(chart).toContainText("A highlighted value alone does not guarantee an event");
  const titles = await barRects(page).locator("title").allTextContents();
  expect(titles).toEqual(chartData.distribution.active.bins.map((bin) =>
    `${bin.people} people: ${bin.count} intervals${bin.flagged ? ", flagged — meets value condition" : ""}`));
  expect(titles[chartData.threshold]).not.toContain("flagged");
  await expect(cutoff(page)).toContainText("> 4");
  expect(state.admin.errors).toEqual([]);
});

test("49-CT1-12 saved enable changes refresh conditions without losing the hour @issue-1259", async ({ page }) => {
  const state = await openOvercrowdingChart(page);
  await expect(charts(page)).toHaveCount(1);
  await hourSelector(page).selectOption(String(chartData.other_hour));
  await expect(charts(page)).toHaveCount(1);
  await enableBox(page).uncheck();
  await expect(page.getByText(/chart uses the saved Enabled setting/)).toBeVisible();
  await expect(flaggedBars(page)).toHaveCount(chartData.flagged_bins);
  state.answer = (query) => chartAnswer(query, state.admin.saved[RULE]?.enabled === false ? "disabled" : "active");
  const before = state.requests.length;
  await saveButton(page).click();
  await expect.poll(() => state.requests.length).toBeGreaterThan(before);
  await expect(chartRegion(page)).toContainText("Not active: Disabled");
  await expect(charts(page)).toHaveCount(1);
  await expect(flaggedBars(page)).toHaveCount(0);
  await expect(cutoff(page)).toHaveCount(0);
  await expect(baselineStatus(page)).toContainText("Detection inactive: Disabled");
  await expect(baselineStatus(page)).toContainText("baseline keeps learning while events are off");
  await expect(hourSelector(page)).toHaveValue(String(chartData.other_hour));
  await expect(barRects(page)).toHaveCount(chartData.distribution.active.bins.length);
  await enableBox(page).check();
  await saveButton(page).click();
  await expect(flaggedBars(page)).toHaveCount(chartData.flagged_bins);
  await expect(cutoff(page)).toHaveCount(1);
  await expect(hourSelector(page)).toHaveValue(String(chartData.other_hour));
  expect(state.admin.puts.map((put) => put.body.enabled)).toEqual([false, true]);
  expect(state.admin.errors).toEqual([]);
});

for (const variant of ["inactive", "incompatible"]) {
  test(`49-CT1-13 ${variant} baseline retains samples without eligible values @issue-1259`, async ({ page }) => {
    await openOvercrowdingChart(page, { answer: (query) => chartAnswer(query, variant) });
    await expect(charts(page)).toHaveCount(1);
    await expect(chartRegion(page)).toContainText(chartData.distribution[variant].readiness);
    await expect(chartRegion(page)).toContainText("no currently eligible values are highlighted");
    await expect(flaggedBars(page)).toHaveCount(0);
    await expect(cutoff(page)).toHaveCount(0);
    await expect(barRects(page)).toHaveCount(chartData.distribution[variant].bins.length);
  });
}

test("49-CT1-14 genuine zero observations differ from an empty or absent baseline @issue-1259", async ({ page }) => {
  const state = await openOvercrowdingChart(page, { answer: (query) => chartAnswer(query, "zeros") });
  await expect(charts(page)).toHaveCount(1);
  await expect(chartRegion(page)).toContainText("30 samples");
  await expect(barRects(page).locator("title")).toHaveText("0 people: 30 intervals");
  await expect(chartRegion(page)).not.toContainText("No baseline data");
  await chartRegion(page).getByText("Exact sample counts", { exact: true }).click();
  await expect(chartRegion(page).getByText("0 people: 30 baseline samples", { exact: true })).toBeVisible();
  state.answer = (query) => chartAnswer(query, "empty");
  await hourSelector(page).selectOption(String(chartData.other_hour));
  await expect(chartRegion(page)).toContainText("No baseline data for this local hour");
  await expect(charts(page)).toHaveCount(0);
  state.answer = () => ({ status: 404, body: chartData.errors.baseline_not_found });
  await hourSelector(page).selectOption(String(chartData.default_hour));
  await expect(chartRegion(page).getByText("No baseline data.", { exact: true })).toBeVisible();
  await expect(charts(page)).toHaveCount(0);
});

test("49-CT1-15 loading and late replies never show another hour or camera @issue-1259", async ({ page }) => {
  let release;
  const heldReplies = [];
  const state = await openOvercrowdingChart(page, {
    // An earlier default-hour request may still reach the mock after the
    // chart is restored from state. It must not consume the delayed reply.
    holdFor: (query) => query.camera === 1 && Number(query.hour) === chartData.other_hour
      ? heldReplies.shift() : null,
  });
  await expect(charts(page)).toHaveCount(1);
  state.answer = (query) => chartAnswer(query, Number(query.hour) === chartData.other_hour ? "dense" : "active");
  heldReplies.push(new Promise((resolve) => { release = resolve; }));
  await hourSelector(page).selectOption(String(chartData.other_hour));
  await expect(chartRegion(page)).toContainText("Loading baseline chart");
  await expect(charts(page)).toHaveCount(0);
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(String(chartData.other_hour));
  await hourSelector(page).selectOption(String(chartData.default_hour));
  await expect(charts(page)).toHaveCount(1);
  const lateHour = page.waitForResponse((response) => response.url().endsWith(`overcrowding/distribution?hour=${chartData.other_hour}`));
  release();
  await lateHour;
  await expect(chartRegion(page)).toContainText("40 samples at 11:00");
  await expect(chartRegion(page)).not.toContainText("121 samples");

  heldReplies.push(new Promise((resolve) => { release = resolve; }));
  const beforeCamera = state.requests.length;
  await hourSelector(page).selectOption(String(chartData.other_hour));
  await expect.poll(() => state.requests.length).toBeGreaterThan(beforeCamera);
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(String(chartData.other_hour));
  let releaseStatus;
  state.baselineHold = new Promise((resolve) => { releaseStatus = resolve; });
  await camera(page).selectOption("2");
  await expect(page.getByText("Loading baseline status…", { exact: true })).toBeVisible();
  await expect(charts(page)).toHaveCount(0);
  releaseStatus();
  await expect(chartRegion(page)).toContainText("Camera 2 · 19:00 · Asia/Tokyo");
  await expect(charts(page)).toHaveCount(1);
  const lateCamera = page.waitForResponse((response) => response.url().includes(`/cameras/1/baselines/overcrowding/distribution?hour=${chartData.other_hour}`));
  release();
  await lateCamera;
  await expect(chartRegion(page)).toContainText("Camera 2 · 19:00 · Asia/Tokyo");
  await expect(hourSelector(page)).toHaveValue(String(chartData.camera_2_hour));
  expect(state.requests.at(-1)).toEqual({ camera: 2, hour: String(chartData.camera_2_hour) });
  expect(state.admin.errors).toEqual([]);
});

for (const [index, malformed] of chartData.malformed.entries()) {
  test(`49-CT1-16 malformed response ${index} is a failure, never zero data @issue-1259`, async ({ page }) => {
    const state = await openOvercrowdingChart(page, { answer: (query) => ({ status: 200,
      body: malformed === null || Object.keys(malformed).length === 0
        ? malformed : { ...chartAnswer(query).body, ...malformed },
    }) });
    await expect(chartRegion(page).getByRole("alert")).toContainText("Unable to load baseline: Invalid baseline response");
    await expect(charts(page)).toHaveCount(0);
    await expect(chartRegion(page)).not.toContainText("No baseline data");
    expect(state.admin.errors).toEqual([]);
  });
}

for (const status of [404, 503]) {
  test(`49-CT1-17 omitted status entry still distinguishes ${status} distribution @issue-1259`, async ({ page }) => {
    const state = await openOvercrowdingChart(page, { baselines: chartData.empty_baselines,
      answer: () => ({ status, body: status === 404 ? chartData.errors.baseline_not_found : chartData.errors.unavailable }),
    });
    await expect.poll(() => state.requests.length).toBeGreaterThan(0);
    await expect(chartRegion(page)).toContainText(status === 404 ? "No baseline data." : "Unable to load baseline");
    await expect(charts(page)).toHaveCount(0);
    if (status === 503) await expect(chartRegion(page)).not.toContainText("No baseline data");
  });
}

test("49-CT1-18 status failure is readable and recovery discovers the actual timezone @issue-1259", async ({ page }) => {
  await openOvercrowdingChart(page, { baselineReply: { status: 503, json: chartData.errors.unavailable } });
  await expect(page.getByRole("alert")).toContainText("Unable to load baseline status");
  await expect(charts(page)).toHaveCount(0);
  await page.reload();
  const state = await openOvercrowdingChart(page, { baselines: chartData.empty_baselines,
    answer: (query) => ({ status: 200, body: { ...chartAnswer(query).body, timezone: chartData.camera_2.timezone } }),
  });
  await expect(chartRegion(page)).toContainText("Camera 1 · 19:00 · Asia/Tokyo");
  await expect(charts(page)).toHaveCount(1);
  expect(state.requests.at(-1)?.hour).toBe(String(chartData.camera_2_hour));
  expect(state.admin.errors).toEqual([]);
});

for (const width of chartData.widths) {
  test(`49-CT1-19 readable axes and patterns at ${width}px including dense counts @issue-1259`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const state = await openOvercrowdingChart(page);
    for (const variant of ["active", "dense"]) {
      if (variant === "dense") {
        state.answer = (query) => chartAnswer(query, variant);
        await hourSelector(page).selectOption(String(chartData.other_hour));
      }
      await expect(charts(page)).toHaveCount(1);
      await expect(charts(page)).toContainText("People (count)");
      await expect(charts(page)).toHaveAccessibleName(/Intervals/);
      await expect(chartRegion(page)).toContainText("Striped bars meet the value condition");
      const striped = barRects(page).filter({ has: page.locator("title", { hasText: /flagged/ }) });
      const expected = chartData.distribution[variant];
      await expect(striped).toHaveCount(expected.bins.filter((bin) => bin.flagged).length);
      for (const fill of await striped.evaluateAll((elements) => elements.map((element) => element.style.fill))) expect(fill).toContain("url(");
      const ticks = await charts(page).locator(".admin-count-axis g").evaluateAll((groups) => groups.map((group) => ({
        value: Number(group.querySelector("text").textContent), y: Number(group.querySelector("line").getAttribute("y1")),
      })));
      expect(ticks[0].value).toBe(0);
      expect(ticks.every(({ value }) => Number.isInteger(value))).toBe(true);
      const bars = await barRects(page).evaluateAll((elements) => elements.map((element) => ({
        y: Number(element.getAttribute("y")), height: Number(element.getAttribute("height")),
      })));
      bars.forEach((bar, index) => {
        expect(bar.height).toBeCloseTo(ticks[0].y * expected.bins[index].count / ticks.at(-1).value);
        expect(bar.y + bar.height).toBeCloseTo(ticks[0].y);
      });
      const labels = await charts(page).locator(":scope > g:not(.admin-count-axis):not(.admin-dwell-cutoff) > text").evaluateAll(
        (elements) => elements.map((element) => { const box = element.getBoundingClientRect(); return { left: box.left, right: box.right, height: box.height }; }));
      labels.forEach((label, index) => {
        expect(label.height).toBeGreaterThanOrEqual(10);
        expect(label.left).toBeGreaterThanOrEqual(0);
        expect(label.right).toBeLessThanOrEqual(width);
        if (index) expect(label.left).toBeGreaterThan(labels[index - 1].right);
      });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    }
    expect(state.admin.errors).toEqual([]);
  });
}

test("49-CT1-20 initial hour survives an hour boundary and saving Enabled @issue-1259", async ({ page }) => {
  const state = await openOvercrowdingChart(page);
  await expect(charts(page)).toHaveCount(1);
  await expect(hourSelector(page)).toHaveValue(String(chartData.default_hour));
  state.answer = (query) => chartAnswer(query, state.admin.saved[RULE]?.enabled === false ? "disabled" : "active");
  const count = state.requests.length;
  await page.clock.setSystemTime(new Date(chartData.hour_rollover.after));
  await enableBox(page).uncheck();
  await expect(page.getByText(/chart uses the saved Enabled setting/)).toBeVisible();
  await expect(hourSelector(page)).toHaveValue(String(chartData.default_hour));
  await expect(chartRegion(page)).toContainText(`40 samples at ${String(chartData.default_hour).padStart(2, "0")}:00`);
  await saveButton(page).click();
  await expect.poll(() => state.requests.length).toBeGreaterThan(count);
  await expect(chartRegion(page)).toContainText("Not active: Disabled");
  await expect(hourSelector(page)).toHaveValue(String(chartData.default_hour));
  expect(state.requests.map((query) => query.hour)).not.toContain(String(chartData.hour_rollover.next_hour));
  expect(state.admin.errors).toEqual([]);
});

test("49-CT1-21 distribution timezone supersedes stale status before bins appear @issue-1259", async ({ page }) => {
  let release;
  const correctedHour = new Promise((resolve) => { release = resolve; });
  const state = await openOvercrowdingChart(page, {
    answer: (query) => {
      const answer = chartAnswer(query);
      answer.body.timezone = answer.body.settings.timezone = chartData.camera_2.timezone;
      return answer;
    },
    holdFor: (query) => Number(query.hour) === chartData.camera_2_hour ? correctedHour : null,
  });
  await expect.poll(() => state.requests.map((query) => query.hour)).toContain(String(chartData.camera_2_hour));
  await expect(chartRegion(page)).toContainText(`Camera 1 · ${chartData.camera_2_hour}:00 · ${chartData.camera_2.timezone}`);
  await expect(chartRegion(page)).toContainText("Loading baseline chart");
  await expect(charts(page)).toHaveCount(0);
  await expect(chartRegion(page)).not.toContainText("40 samples");
  release();
  await expect(charts(page)).toHaveCount(1);
  await expect(hourSelector(page)).toHaveValue(String(chartData.camera_2_hour));
  await expect(chartRegion(page)).toContainText(`40 samples at ${chartData.camera_2_hour}:00`);
  await expect(chartRegion(page)).not.toContainText(chartData.baselines.baselines[0].timezone);
  await hourSelector(page).selectOption(String(chartData.other_hour));
  await expect(charts(page)).toHaveCount(1);
  await expect(hourSelector(page)).toHaveValue(String(chartData.other_hour));
  await expect(chartRegion(page)).toContainText(`Camera 1 · 08:00 · ${chartData.camera_2.timezone}`);
  expect(state.admin.errors).toEqual([]);
});
