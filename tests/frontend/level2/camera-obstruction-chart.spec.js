import { expect, test } from "@playwright/test";
import data from "../../data/mocks_data/ui/camera-obstruction-chart.json" with { type: "json" };
import {
  baselineRegion, cameraChoice, chooseObstruction, data as settingsData, editor, field, openObstruction,
  puts, resetBaseline, saveButton,
} from "../obstruction-helpers.js";

const cors = { "access-control-allow-origin": "*" };
const region = (page) => page.getByRole("region", { name: "Camera obstruction baseline chart", exact: true });
const hour = (page) => region(page).getByRole("combobox", { name: /Hour/ });
const bars = (page) => region(page).locator("svg > rect");
const flagged = (page) => region(page).locator('svg > rect[style*="url("]');

function inactive(chart) {
  chart.active = false;
  chart.condition.value = null;
  chart.bins.forEach((bin) => { bin.flagged = null; });
  return chart;
}

function distribution(query, admin) {
  const chart = structuredClone(data.distribution);
  if (query.camera === data.camera_2.camera_id) Object.assign(chart, structuredClone(data.camera_2));
  chart.hour = query.hour;
  const saved = admin.obstruction[query.camera];
  Object.keys(chart.settings).forEach((key) => { chart.settings[key] = saved[key]; });
  chart.detector_enabled = saved.enabled;
  chart.condition.consecutive_windows = saved.k_windows;
  if (!saved.enabled) {
    chart.readiness = "Disabled";
    inactive(chart);
  }
  return chart;
}

async function open(page, { answer, baselineReply } = {}) {
  await page.clock.install({ time: new Date(data.now) });
  const admin = await openObstruction(page, {
    camera2: { ...settingsData.camera_2, ...data.camera_2.settings },
  });
  const state = { admin, requests: [], hold: null, baselineReply };
  state.answer = answer ?? ((query) => ({ status: 200, body: distribution(query, admin) }));
  await page.route("**/cameras/*/baselines", (route) => {
    if (state.baselineReply) return route.fulfill({ headers: cors, ...state.baselineReply });
    const cameraId = Number(new URL(route.request().url()).pathname.split("/")[2]);
    const chart = { ...data.distribution, ...(cameraId === data.camera_2.camera_id ? data.camera_2 : {}) };
    return route.fulfill({ headers: cors, json: { camera_id: cameraId, baselines: [{
      ...chart, feature: "activity_count", hour_of_day: cameraId === 1 ? data.hour : data.camera_2_hour,
    }] } });
  });
  await page.route("**/cameras/*/baselines/camera_obstruction/distribution?*", async (route) => {
    const url = new URL(route.request().url());
    const query = { camera: Number(url.pathname.split("/")[2]), hour: Number(url.searchParams.get("hour")) };
    state.requests.push(query);
    const reply = state.answer(query);
    const hold = state.hold;
    state.hold = null;
    if (hold) await hold;
    await route.fulfill({ headers: cors, status: reply.status, json: reply.body });
  });
  await chooseObstruction(page);
  return state;
}

test("49-CT1-48 histogram counts complete healthy windows, genuine zeros and only the zero value condition @issue-1260", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(1);
  expect(state.requests[0]).toEqual({ camera: 1, hour: data.hour });
  await expect(region(page)).toContainText("Camera 1 · 10:00 · Europe/Stockholm");
  await expect(region(page)).toContainText("52 baseline windows; 40 needed (N_activity)");
  await expect(region(page)).toContainText("distinct track IDs observed over the entire complete healthy window, W = 45 seconds");
  await expect(region(page)).toContainText("Missing, incomplete or unhealthy windows are excluded, never zero samples");
  await expect(region(page)).toContainText("baseline observations, not detected events or persons in one frame or completed tracks");
  await expect(region(page)).toContainText("Lower-percentile expected count (15th percentile): 4 distinct tracks per window");
  await expect(region(page)).toContainText("Expected count must be ≥ A_min = 3 tracks per window");
  await expect(region(page)).toContainText("observed count = 0 distinct tracks per window");
  await expect(region(page)).toContainText("A nonzero count below the baseline percentile does not qualify");
  await expect(region(page)).toContainText("monitoring enabled, healthy metadata delivery and K = 4 consecutive complete zero-count windows");
  await expect(region(page)).toContainText("must hold throughout confirmation, including across local hours");
  await expect(region(page)).toContainText("Confirmation span W × K = 180 seconds");
  await expect(region(page)).toContainText("A nonqualifying window breaks the pending sequence");
  await expect(region(page)).toContainText("until a healthy window contains at least one track");
  await expect(region(page)).toContainText("A highlighted value alone does not guarantee an event or prove physical obstruction");
  await expect(bars(page)).toHaveCount(data.distribution.bins.length);
  await expect(flagged(page)).toHaveCount(1);
  const titles = await bars(page).locator("title").allTextContents();
  expect(titles).toEqual(data.distribution.bins.map((bin) =>
    `${bin.tracks} distinct tracks per window: ${bin.count} baseline windows${bin.flagged ? "; meets value condition" : ""}`));
  expect(titles.find((title) => title.startsWith("2 "))).not.toContain("meets value condition");
  await expect(region(page).locator(".admin-dwell-cutoff text")).toHaveText("= 0");
  const ticks = await region(page).locator(".admin-count-axis g").evaluateAll((groups) => groups.map((group) => ({
    value: Number(group.querySelector("text").textContent), y: Number(group.querySelector("line").getAttribute("y1")),
  })));
  expect(ticks[0].value).toBe(0);
  expect(ticks.every(({ value }) => Number.isInteger(value))).toBe(true);
  const geometry = await bars(page).evaluateAll((elements) => elements.map((element) => ({
    y: Number(element.getAttribute("y")), height: Number(element.getAttribute("height")),
  })));
  geometry.forEach((bar, index) => {
    expect(bar.height).toBeCloseTo(ticks[0].y * data.distribution.bins[index].count / ticks.at(-1).value);
    expect(bar.y + bar.height).toBeCloseTo(ticks[0].y);
  });
  expect(puts(state.admin)).toEqual([]);
  expect(state.admin.errors).toEqual([]);
});

for (const variant of data.inactive) {
  test(`49-CT1-49 ${variant.readiness} retains samples without eligible highlighting @issue-1260`, async ({ page }) => {
    const state = await open(page);
    await expect(region(page).getByRole("img")).toHaveCount(1);
    state.answer = (query) => ({ status: 200, body: inactive(Object.assign(distribution(query, state.admin), structuredClone(variant))) });
    await hour(page).selectOption(String(data.other_hour));
    await expect(region(page)).toContainText(`Detection inactive: ${variant.readiness}`);
    await expect(region(page)).toContainText("Inactive status is not proof of physical obstruction");
    await expect(bars(page)).toHaveCount(variant.bins?.length ?? data.distribution.bins.length);
    await expect(flagged(page)).toHaveCount(0);
    await expect(region(page).locator(".admin-dwell-cutoff")).toHaveCount(0);
    await expect(region(page)).toContainText("Value condition inactive; no currently eligible values are highlighted");
    if (variant.readiness === "Insufficient baseline") {
      await expect(region(page)).toContainText("39 baseline windows; 40 needed");
      await expect(region(page)).toContainText("unavailable until enough baseline windows exist");
    }
    if (variant.readiness === "Low expected activity") {
      await expect(bars(page).locator("title")).toHaveText("0 distinct tracks per window: 52 baseline windows");
    }
    if (variant.readiness === "Incompatible baseline") {
      await expect(region(page)).toContainText("W = 90 seconds");
      await expect(region(page)).toContainText("Detection window W = 45 seconds");
    }
    expect(state.admin.errors).toEqual([]);
  });
}

test("49-CT1-50 unknown metadata health retains baseline samples without eligible highlighting @issue-1260", async ({ page }) => {
  const state = await open(page, {
    baselineReply: { json: { camera_id: data.distribution.camera_id, baselines: [{
      ...data.distribution, feature: "activity_count", hour_of_day: data.hour,
      input_readiness: data.unknown_health.input_readiness,
    }] } },
    answer: (query) => ({ status: 200, body: inactive({ ...structuredClone(data.distribution),
      ...data.unknown_health, hour: query.hour }) }),
  });
  await expect(region(page).getByRole("img")).toHaveCount(1);
  await expect(region(page)).toContainText("52 baseline windows; 40 needed");
  await expect(region(page)).toContainText("Detection inactive: Data unavailable");
  await expect(region(page)).toContainText("Metadata input: Unknown (health not yet established)");
  await expect(baselineRegion(page)).toContainText("Input: Unknown (health not yet established)");
  await expect(bars(page)).toHaveCount(data.distribution.bins.length);
  await expect(flagged(page)).toHaveCount(0);
  await expect(region(page).locator(".admin-dwell-cutoff")).toHaveCount(0);
  await expect(editor(page).getByRole("alert")).toHaveCount(0);
  expect(state.admin.errors).toEqual([]);
});

test("49-CT1-51 N_activity and A_min equality are eligible while nonzero counts below expected are not @issue-1260", async ({ page }) => {
  const state = await open(page);
  state.answer = (query) => ({ status: 200, body: Object.assign(distribution(query, state.admin), structuredClone(data.boundary)) });
  await hour(page).selectOption(String(data.other_hour));
  await expect(region(page)).toContainText("40 baseline windows; 40 needed");
  await expect(region(page)).toContainText("15th percentile): 3 distinct tracks per window");
  await expect(region(page)).toContainText("Detection available for these settings");
  await expect(flagged(page)).toHaveCount(1);
  await expect(flagged(page).locator("title")).toContainText("0 distinct tracks");
});

test("49-CT1-52 loading, missing, failed, malformed and empty responses never become zero samples @issue-1260", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(1);
  let release;
  state.hold = new Promise((resolve) => { release = resolve; });
  try {
    await hour(page).selectOption(String(data.other_hour));
    await expect(region(page).getByRole("status")).toHaveText("Loading baseline…");
    await expect(region(page).getByRole("img")).toHaveCount(0);
  } finally { release(); }
  await expect(region(page).getByRole("img")).toHaveCount(1);
  let selected = data.other_hour;
  for (const reply of data.errors) {
    state.answer = () => reply;
    selected = selected === data.hour ? data.other_hour : data.hour;
    await hour(page).selectOption(String(selected));
    await expect(region(page).getByText(reply.message, { exact: true })).toBeVisible();
    await expect(region(page).getByRole("img")).toHaveCount(0);
  }
  for (const patch of data.malformed) {
    state.answer = (query) => ({ status: 200, body: Object.assign(distribution(query, state.admin), structuredClone(patch)) });
    selected = selected === data.hour ? data.other_hour : data.hour;
    await hour(page).selectOption(String(selected));
    await expect(region(page).getByRole("alert")).toHaveText("Unable to load baseline: Invalid baseline response.");
    await expect(region(page).getByRole("img")).toHaveCount(0);
  }
  state.answer = (query) => ({ status: 200, body: inactive(Object.assign(distribution(query, state.admin), structuredClone(data.empty))) });
  selected = selected === data.hour ? data.other_hour : data.hour;
  await hour(page).selectOption(String(selected));
  await expect(region(page)).toContainText("No baseline data for this local hour");
  await expect(region(page).getByRole("img")).toHaveCount(0);
  expect(state.admin.errors).toEqual([]);
});

test("49-CT1-53 camera and hour changes discard old and late data and select the baseline timezone @issue-1260", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(1);
  let release;
  state.hold = new Promise((resolve) => { release = resolve; });
  await hour(page).selectOption(String(data.other_hour));
  await expect(region(page).getByRole("img")).toHaveCount(0);
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.other_hour);
  await hour(page).selectOption(String(data.late_hour));
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.late_hour);
  await expect(region(page).getByRole("img")).toHaveCount(1);
  const oldHour = page.waitForResponse((response) => response.url().endsWith(`distribution?hour=${data.other_hour}`));
  release();
  await oldHour;
  await expect(hour(page)).toHaveValue(String(data.late_hour));
  await expect(region(page)).toContainText("Camera 1 · 12:00 · Europe/Stockholm");
  state.hold = new Promise((resolve) => { release = resolve; });
  await hour(page).selectOption(String(data.other_hour));
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.other_hour);
  await cameraChoice(page).selectOption(String(data.camera_2.camera_id));
  await chooseObstruction(page);
  await expect(region(page)).toContainText("Camera 2 · 18:00 · Asia/Tokyo");
  await expect(region(page)).toContainText(data.camera_2.baseline_id);
  await expect(region(page)).not.toContainText(data.distribution.baseline_id);
  expect(state.requests.at(-1)).toEqual({ camera: 2, hour: data.camera_2_hour });
  const oldCamera = page.waitForResponse((response) => response.url().includes(`/cameras/1/baselines/camera_obstruction/distribution?hour=${data.other_hour}`));
  release();
  await oldCamera;
  await expect(region(page)).toContainText(data.camera_2.baseline_id);
  await expect(hour(page)).toHaveValue(String(data.camera_2_hour));
  await page.clock.fastForward(3_600_000);
  await expect(hour(page)).toHaveValue(String(data.camera_2_hour));
  expect(state.admin.errors).toEqual([]);
});

for (const reply of data.errors.slice(0, 2)) {
  test(`49-CT1-54 omitted status entry still distinguishes ${reply.status} from real zero data @issue-1260`, async ({ page }) => {
    const state = await open(page, { baselineReply: { json: data.empty_status }, answer: () => reply });
    await expect(region(page).getByText(reply.message, { exact: true })).toBeVisible();
    await expect(baselineRegion(page)).toContainText("Baseline status unavailable");
    await expect(baselineRegion(page)).not.toContainText("No baseline data");
    if (reply.status === 503) await expect(editor(page)).not.toContainText("No baseline data");
    expect(state.requests[0]).toEqual({ camera: 1, hour: data.hour });
    await expect(region(page).getByRole("img")).toHaveCount(0);
  });
}

test("49-CT1-55 distribution discovers the baseline timezone when status omits it @issue-1260", async ({ page }) => {
  const state = await open(page, { baselineReply: { json: data.empty_status } });
  state.answer = (query) => ({ status: 200, body: inactive({ ...distribution(query, state.admin),
    timezone: data.camera_2.timezone, readiness: "Incompatible baseline" }) });
  await expect(region(page)).toContainText("Camera 1 · 18:00 · Asia/Tokyo");
  await expect(region(page).getByRole("img")).toHaveCount(1);
  await expect(baselineRegion(page)).toContainText("Baseline status unavailable");
  await expect(editor(page)).not.toContainText("No baseline data");
  expect(state.requests.at(-1)?.hour).toBe(data.camera_2_hour);
});

test("49-CT1-56 saved settings and reset refresh the chosen hour while draft changes keep saved conditions @issue-1260", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(1);
  await hour(page).selectOption(String(data.other_hour));
  await expect(region(page)).toContainText("Camera 1 · 11:00");
  await field(page, "enabled").uncheck();
  await expect(region(page)).toContainText("The chart uses saved detection settings");
  await expect(flagged(page)).toHaveCount(1);
  const before = state.requests.length;
  await saveButton(page).click();
  await expect(region(page)).toContainText("Detection inactive: Disabled");
  await expect.poll(() => state.requests.length).toBeGreaterThan(before);
  await expect(hour(page)).toHaveValue(String(data.other_hour));
  await expect(flagged(page)).toHaveCount(0);
  await field(page, "enabled").check();
  await field(page, "k_windows").fill(String(settingsData.camera_2.k_windows));
  await saveButton(page).click();
  await expect(region(page)).toContainText("K = 2 consecutive complete zero-count windows");
  await expect(region(page)).toContainText("Confirmation span W × K = 90 seconds");
  await expect(flagged(page)).toHaveCount(1);
  state.answer = (query) => ({ status: 200, body: inactive(Object.assign(distribution(query, state.admin), structuredClone(data.empty))) });
  await resetBaseline(page);
  await expect(region(page)).toContainText("No baseline data for this local hour");
  await expect(hour(page)).toHaveValue(String(data.other_hour));
  await expect(region(page).getByRole("img")).toHaveCount(0);
  expect(puts(state.admin)).toHaveLength(3);
  expect(state.admin.errors).toEqual([]);
});

for (const width of data.widths) {
  test(`49-CT1-57 readable axes and non-colour value conditions at ${width}px @issue-1260`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await open(page);
    const image = region(page).getByRole("img");
    await expect(image).toHaveAccessibleName("Camera obstruction baseline histogram Baseline windows");
    await expect(region(page).getByText("Distinct tracks per window (count)", { exact: true })).toBeVisible();
    await expect(region(page)).toContainText("Striped bars meet the zero-count value condition; the dashed line marks zero");
    const bounds = await image.boundingBox();
    expect(bounds.x).toBeGreaterThanOrEqual(0);
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
    const tick = await region(page).locator(".admin-count-axis g text").first().boundingBox();
    expect(tick.height).toBeGreaterThanOrEqual(10);
    await region(page).getByText("Exact sample counts", { exact: true }).click();
    await expect(region(page).getByRole("listitem")).toHaveCount(data.distribution.bins.length);
    await expect(region(page).getByRole("listitem").filter({ hasText: "meets value condition" })).toHaveCount(1);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await region(page).screenshot({ path: `../../reports/obstruction-chart-${width}.png` });
  });
}
