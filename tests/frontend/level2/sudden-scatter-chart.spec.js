import { expect, test } from "@playwright/test";
import data from "../../data/mocks_data/ui/sudden-scatter-chart.json" with { type: "json" };
import { openAdmin } from "../admin-helpers.js";
import { parameter, settingsResponse, type } from "../scatter-helpers.js";

const cors = { "access-control-allow-origin": "*" };
const region = (page) => page.getByRole("region", { name: "Sudden scatter baseline charts", exact: true });
const histogram = (page, name) => region(page).getByRole("region", { name: `Sudden scatter ${name} histogram` });
const hour = (page) => region(page).getByRole("combobox", { name: /Local hour/ });
const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });
const bars = (chart) => chart.locator("svg > rect");
const flagged = (chart) => chart.locator('svg > rect[style*="url("]');

function distribution(query) {
  const chart = structuredClone(data.distribution);
  if (query.camera === data.camera_2.camera_id) Object.assign(chart, data.camera_2);
  chart.settings.timezone = chart.timezone;
  chart.hour = query.hour;
  if (query.minimum === data.filtered.minimum) {
    chart.n = chart.sample_count = data.filtered.n;
    chart.settings.n_min_scatter = chart.condition.minimum_tracks_moving_away = query.minimum;
    chart.active = false;
    chart.readiness = chart.baseline_readiness = "Insufficient baseline";
    for (const name of ["size", "speed"]) {
      chart.distributions[name].sample_count = chart.n;
      chart.distributions[name].bins = structuredClone(data.filtered[name]);
      chart.distributions[name].cutoff = chart.distributions[name].cutoff_inclusive = null;
    }
  }
  return chart;
}

async function open(page, { baselineReply = null, answer } = {}) {
  await page.clock.install({ time: new Date(data.now) });
  const admin = await openAdmin(page, {
    [type]: settingsResponse(1, data.saved),
    [`2:${type}`]: settingsResponse(2, { ...data.saved, timezone: data.camera_2.timezone }),
  });
  const state = { admin, requests: [], puts: [], hold: null, baselineReply };
  state.answer = answer ?? ((query) => ({ status: 200, body: distribution(query) }));
  await page.route("**/cameras/*/baselines", (route) => {
    if (state.baselineReply) return route.fulfill({ headers: cors, ...state.baselineReply });
    const cameraId = Number(new URL(route.request().url()).pathname.split("/")[2]);
    const context = cameraId === data.camera_2.camera_id ? data.camera_2 : data.distribution;
    return route.fulfill({ headers: cors, json: { camera_id: cameraId, baselines: [{
      feature: "scatter_size", timezone: context.timezone, hour_of_day: context.hour,
      baseline_id: context.baseline_id, n: data.distribution.n, n_min: data.distribution.n_min, active: true,
    }] } });
  });
  await page.route("**/cameras/*/baselines/sudden_scatter/distribution?*", async (route) => {
    const url = new URL(route.request().url());
    const query = {
      camera: Number(url.pathname.split("/")[2]),
      hour: Number(url.searchParams.get("hour")),
      minimum: Number(url.searchParams.get("n_min_scatter")),
    };
    state.requests.push(query);
    const { status, body } = state.answer(query);
    const hold = state.hold;
    state.hold = null;
    if (hold) await hold;
    await route.fulfill({ headers: cors, status, json: body });
  });
  await page.route(`**/cameras/*/rules/${type}`, (route) => {
    if (route.request().method() !== "PUT") return route.fallback();
    const body = route.request().postDataJSON();
    state.puts.push(body);
    const saved = settingsResponse(1, { ...body, version: data.saved_version });
    state.admin.saved[type] = saved;
    return route.fulfill({ headers: cors, json: saved });
  });
  await page.getByRole("radio", { name: "Sudden scatter", exact: true }).check();
  return state;
}

async function advanced(page) {
  const toggle = page.getByRole("button", { name: "Advanced settings", exact: true });
  if ((await toggle.getAttribute("aria-expanded")) === "false") await toggle.click();
}

test("49-CT1-1 two observation histograms, zeros, inclusive boundaries and extra conditions @issue-1258", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  expect(state.requests[0]).toEqual({ camera: 1, hour: data.hour, minimum: data.saved.n_min_scatter });
  await expect(region(page)).toContainText(`Camera 1 · 10:00 · ${data.distribution.timezone}`);
  await expect(region(page)).toContainText("10 baseline samples from candidates with at least 3 member tracks");
  await expect(region(page)).toContainText("Baseline observations, not detected events");
  await expect(region(page)).toContainText("at least 3 tracks moving away");
  await expect(region(page)).toContainText("size percentile OR the speed percentile must be at or above 0.7");
  await expect(region(page)).toContainText("A highlighted value alone does not guarantee an event");
  await expect(region(page)).toContainText("speed increase, not absolute track speed");
  await expect(region(page)).toContainText("3rd largest qualifying increase");
  await expect(region(page)).toContainText("2 seconds before and after the origin");
  await expect(region(page)).toContainText("The same member tracks must remain within the origin radius of 0.1 image units for at least 2 seconds before the group breaks up");
  await expect(region(page)).toContainText("suppresses a repeat");
  for (const name of ["size", "speed"]) {
    const chart = histogram(page, name);
    const expected = data.distribution.distributions[name];
    await expect(bars(chart)).toHaveCount(expected.bins.length);
    await expect(flagged(chart)).toHaveCount(expected.bins.filter((bin) => bin.flagged).length);
    await expect(chart).toContainText(`${expected.cutoff_inclusive ? "≥" : ">"} ${expected.cutoff} ${expected.unit}`);
    const titles = await bars(chart).locator("title").allTextContents();
    expect(titles).toEqual(expected.bins.map((bin) =>
      `${bin.value} ${expected.unit}: ${bin.count} baseline samples${bin.flagged ? "; meets value condition" : ""}`));
    // Both values exactly at midrank 0.7 qualify, using the API's flags.
    expect(titles.find((title) => title.startsWith(`${expected.cutoff} `))).toContain("meets value condition");
    const geometry = await chart.locator(".admin-count-axis g").evaluateAll((groups) => groups.map((group) => ({
      value: Number(group.querySelector("text").textContent), y: Number(group.querySelector("line").getAttribute("y1")),
    })));
    expect(geometry[0].value).toBe(0);
    expect(geometry.every(({ value }) => Number.isInteger(value))).toBe(true);
    const scale = geometry.at(-1);
    const barGeometry = await bars(chart).evaluateAll((elements) => elements.map((element) => ({
      y: Number(element.getAttribute("y")), height: Number(element.getAttribute("height")),
    })));
    barGeometry.forEach((bar, index) => {
      expect(bar.height).toBeCloseTo(geometry[0].y * expected.bins[index].count / scale.value);
      expect(bar.y + bar.height).toBeCloseTo(geometry[0].y);
    });
  }
  expect(state.puts).toEqual([]);
  expect(state.admin.errors).toEqual([]);
});

for (const inactive of data.inactive) {
  test(`49-CT1-2 ${inactive.readiness} retains samples without eligible highlighting @issue-1258`, async ({ page }) => {
    const state = await open(page);
    state.answer = (query) => {
      const body = Object.assign(distribution(query), inactive, { active: false });
      for (const chart of Object.values(body.distributions)) {
        chart.cutoff = chart.cutoff_inclusive = null;
        chart.bins.forEach((bin) => { bin.flagged = bin.percentile_rank = null; });
      }
      return { status: 200, body };
    };
    await hour(page).selectOption(String(data.other_hour));
    await expect(region(page)).toContainText(`Detection inactive: ${inactive.readiness}`);
    await expect(region(page).getByRole("img")).toHaveCount(2);
    await expect(region(page).locator('svg > rect[style*="url("]')).toHaveCount(0);
    await expect(region(page).locator(".admin-dwell-cutoff")).toHaveCount(0);
    await expect(region(page)).toContainText(`${inactive.n_min ?? data.distribution.n_min} baseline samples needed; 10 available`);
  });
}

test("49-CT1-3 loading, missing, failed, malformed, empty and genuine zero-only baselines @issue-1258", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  let release;
  state.hold = new Promise((resolve) => { release = resolve; });
  try {
    await hour(page).selectOption(String(data.other_hour));
    await expect(region(page).getByRole("status")).toHaveText("Loading baseline…");
    await expect(region(page).getByRole("img")).toHaveCount(0);
  } finally { release(); }
  await expect(region(page).getByRole("img")).toHaveCount(2);
  const answers = [
    { status: 404, body: data.errors.missing, message: "No baseline data." },
    { status: 503, body: data.errors.unavailable, message: "Unable to load baseline: Baseline copy is unreadable" },
    { status: 200, body: null, message: "Unable to load baseline: Invalid baseline response." },
    { status: 200, body: {}, message: "Unable to load baseline: Invalid baseline response." },
  ];
  let selected = data.other_hour;
  for (const answer of answers) {
    state.answer = () => answer;
    selected = selected === data.hour ? data.other_hour : data.hour;
    await hour(page).selectOption(String(selected));
    await expect(region(page).getByText(answer.message, { exact: true })).toBeVisible();
    await expect(region(page).getByRole("img")).toHaveCount(0);
  }
  state.answer = (query) => {
    const body = distribution(query);
    body.n = body.sample_count = 0;
    body.active = false;
    body.readiness = "Insufficient baseline";
    for (const chart of Object.values(body.distributions)) {
      chart.sample_count = 0;
      chart.bins = [];
    }
    return { status: 200, body };
  };
  await hour(page).selectOption(String(data.hour));
  await expect(region(page)).toContainText("No baseline data for this local hour and member minimum");
  await expect(region(page).getByRole("img")).toHaveCount(0);
  state.answer = (query) => {
    const body = distribution(query);
    for (const chart of Object.values(body.distributions)) chart.bins = [data.zero_only];
    // Ready but neither observed zero satisfies the value condition. The
    // cutoff can lie beyond all observations and must still fit the axis.
    body.distributions.size.cutoff = data.saved.n_min_scatter;
    body.distributions.speed.cutoff = body.distributions.speed.step;
    return { status: 200, body };
  };
  await hour(page).selectOption(String(data.other_hour));
  await expect(region(page).getByRole("img")).toHaveCount(2);
  for (const name of ["size", "speed"]) {
    await expect(bars(histogram(page, name))).toHaveCount(1);
    await expect(bars(histogram(page, name)).locator("title")).toContainText("10 baseline samples");
    await expect(flagged(histogram(page, name))).toHaveCount(0);
  }
});

test("49-CT1-4 member selection filters both distributions; invalid selections hide stale data @issue-1258", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  await advanced(page);
  const minimum = page.getByRole("spinbutton", { name: parameter.n_min_scatter.label, exact: true });
  await minimum.fill(String(data.filtered.minimum));
  await expect(region(page)).toContainText("Sample selection preview, not saved");
  await expect(region(page)).toContainText("5 baseline samples from candidates with at least 4 member tracks");
  expect(state.requests.at(-1)?.minimum).toBe(data.filtered.minimum);
  for (const name of ["size", "speed"]) {
    await expect(bars(histogram(page, name))).toHaveCount(data.filtered[name].length);
    await expect(flagged(histogram(page, name))).toHaveCount(0);
  }
  const count = state.requests.length;
  for (const invalid of data.invalid_minimums) {
    await minimum.fill(invalid);
    await expect(region(page)).toContainText("Enter a whole-number minimum group size");
    await expect(region(page).getByRole("img")).toHaveCount(0);
    await page.clock.runFor(350);
    expect(state.requests).toHaveLength(count);
  }
  await minimum.fill(String(data.saved.n_min_scatter));
  await expect(region(page)).toContainText("10 baseline samples from candidates with at least 3 member tracks");
  expect(state.puts).toEqual([]);
});

test("49-CT1-5 camera and hour switches discard late responses and use baseline local timezone @issue-1258", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  let release;
  state.hold = new Promise((resolve) => { release = resolve; });
  const beforeHourSwitch = state.requests.length;
  await hour(page).selectOption(String(data.other_hour));
  await expect.poll(() => state.requests.length).toBeGreaterThan(beforeHourSwitch);
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.other_hour);
  await hour(page).selectOption(String(data.hour));
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.hour);
  await expect(region(page)).toContainText("10:00 · Europe/Stockholm");
  await expect(region(page).getByRole("img")).toHaveCount(2);
  const oldHour = page.waitForResponse((response) => response.url().includes(`hour=${data.other_hour}&`));
  release();
  await oldHour;
  await expect(hour(page)).toHaveValue(String(data.hour));
  await expect(region(page)).toContainText("10:00 · Europe/Stockholm");

  state.hold = new Promise((resolve) => { release = resolve; });
  const beforeCameraSwitch = state.requests.length;
  await hour(page).selectOption(String(data.other_hour));
  await expect.poll(() => state.requests.length).toBeGreaterThan(beforeCameraSwitch);
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.other_hour);
  await camera(page).selectOption(String(data.camera_2.camera_id));
  await expect(region(page)).toContainText("Camera 2 · 18:00 · Asia/Tokyo");
  await expect(region(page).getByRole("img")).toHaveCount(2);
  expect(state.requests.at(-1)).toEqual({ camera: 2, hour: data.camera_2_hour, minimum: data.saved.n_min_scatter });
  const oldCamera = page.waitForResponse((response) => response.url().includes(`/cameras/1/baselines/sudden_scatter/distribution?hour=${data.other_hour}&`));
  release();
  await oldCamera;
  await expect(region(page)).toContainText("Camera 2 · 18:00 · Asia/Tokyo");
  await expect(hour(page)).toHaveValue(String(data.camera_2_hour));
  expect(state.admin.errors).toEqual([]);
});

test("49-CT1-6 saved settings refresh comparisons and keep the selected hour @issue-1258", async ({ page }) => {
  const state = await open(page);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  await hour(page).selectOption(String(data.other_hour));
  await expect(region(page).getByRole("img")).toHaveCount(2);
  await advanced(page);
  await page.getByRole("spinbutton", { name: parameter.n_min_scatter.label, exact: true }).fill(String(data.filtered.minimum));
  await page.getByRole("spinbutton", { name: parameter.scatter_percentile.label, exact: true }).fill("0.8");
  await expect(region(page)).toContainText("Charts use saved detection settings");
  await expect(region(page)).toContainText("at or above 0.7");
  state.answer = (query) => {
    const body = distribution(query);
    body.condition.percentile_rank = body.settings.scatter_percentile = state.admin.saved[type].scatter_percentile;
    return { status: 200, body };
  };
  const count = state.requests.length;
  await page.getByRole("button", { name: "Save settings", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  await expect.poll(() => state.requests.length).toBeGreaterThan(count);
  await expect(region(page)).toContainText("at or above 0.8");
  await expect(region(page)).not.toContainText("preview, not saved");
  await expect(hour(page)).toHaveValue(String(data.other_hour));
  expect(state.puts).toHaveLength(1);
  expect(state.puts[0].version).toBe(data.saved.version);
});

test("49-CT1-8 readiness polling refreshes a growing baseline's value conditions @issue-1258", async ({ page }) => {
  const state = await open(page);
  state.answer = (query) => {
    const body = distribution(query);
    body.n = body.sample_count = data.distribution.n - 1;
    body.active = false;
    body.readiness = body.baseline_readiness = "Insufficient baseline";
    for (const chart of Object.values(body.distributions)) {
      chart.sample_count = body.n;
      chart.bins[0].count -= 1;
      chart.bins.forEach((bin) => { bin.flagged = bin.percentile_rank = null; });
      chart.cutoff = chart.cutoff_inclusive = null;
    }
    return { status: 200, body };
  };
  await expect(region(page)).toContainText("10 baseline samples needed; 9 available");
  await expect(region(page).locator(".admin-dwell-cutoff")).toHaveCount(0);
  const count = state.requests.length;
  state.answer = (query) => ({ status: 200, body: distribution(query) });
  await page.clock.runFor(60_000);
  await expect.poll(() => state.requests.length).toBeGreaterThan(count);
  await expect(region(page)).toContainText("Detection available for these settings");
  await expect(region(page).locator(".admin-dwell-cutoff")).toHaveCount(2);
});

for (const missing of data.omitted_status_cases) {
  test(`49-CT1-9 omitted readiness entry still distinguishes ${missing.error} baseline @issue-1258`, async ({ page }) => {
    const state = await open(page, {
      baselineReply: { json: data.empty_status },
      answer: () => ({ status: missing.status, body: data.errors[missing.error] }),
    });
    await expect(region(page).getByText(missing.message, { exact: true })).toBeVisible();
    await expect.poll(() => state.requests.length).toBeGreaterThan(0);
    expect(state.requests[0]).toEqual({ camera: 1, hour: data.hour, minimum: data.saved.n_min_scatter });
    await expect(region(page).getByRole("img")).toHaveCount(0);
    if (missing.status === 503) await expect(region(page)).not.toContainText("No baseline data");
    await expect(page.getByRole("region", { name: "Baseline status", exact: true })).not.toContainText("no baseline yet");
    expect(state.admin.errors).toEqual([]);
  });
}

test("49-CT1-10 recovered distribution discovers its timezone without a readiness entry @issue-1258", async ({ page }) => {
  const state = await open(page, {
    baselineReply: { json: data.empty_status },
    answer: (query) => ({ status: 200, body: {
      ...distribution(query), timezone: data.camera_2.timezone,
      active: false, readiness: "Incompatible baseline",
    } }),
  });
  await expect(region(page)).toContainText(`Camera 1 · 18:00 · ${data.camera_2.timezone}`);
  await expect(region(page).getByRole("img")).toHaveCount(2);
  expect(state.requests.at(-1)?.hour).toBe(data.camera_2_hour);
  await hour(page).selectOption(String(data.other_hour));
  await expect.poll(() => state.requests.at(-1)?.hour).toBe(data.other_hour);
  await expect(region(page)).toContainText(`11:00 · ${data.camera_2.timezone}`);
  expect(state.admin.errors).toEqual([]);
});

for (const width of data.widths) {
  test(`49-CT1-7 readable axes and non-colour value conditions at ${width}px @issue-1258`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await open(page);
    await expect(region(page).getByRole("img")).toHaveCount(2);
    await expect(histogram(page, "size").getByText("Size value (tracks moving away)", { exact: true })).toBeVisible();
    await expect(histogram(page, "speed").getByText("Speed increase (body heights per second)", { exact: true })).toBeVisible();
    for (const name of ["size", "speed"]) {
      const chart = histogram(page, name);
      await expect(chart).toContainText("Striped bars meet this value condition; the dashed line marks its boundary");
      await expect(chart.getByRole("img")).toHaveAccessibleName(/baseline histogram Baseline samples/);
      const bounds = await chart.getByRole("img").boundingBox();
      expect(bounds.x).toBeGreaterThanOrEqual(0);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
      const tickSize = await chart.locator(".admin-count-axis g text").first().boundingBox();
      expect(tickSize.height).toBeGreaterThanOrEqual(10);
      await chart.screenshot({ path: `reports/scatter-${name}-${width}.png` });
      await chart.getByText(/exact sample counts/).click();
      await expect(chart.getByRole("listitem").first()).toBeVisible();
      await expect(chart.getByRole("listitem").filter({ hasText: "meets value condition" })).toHaveCount(2);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await region(page).screenshot({ path: `reports/scatter-chart-${width}.png` });
  });
}
