import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin, pill } from "../admin-helpers.js";

// The High speed baseline chart on High speed / Statistical (#1102, FR-184,
// test issue #1147): one chart per class for the chosen local hour from
// GET /cameras/{id}/baselines/high_speed/distribution?class=&hour=&percentile=,
// flagged bins marked and the threshold drawn, a typed percentile previewed,
// and loading, missing and failed states as text. The hour defaults to the
// current hour in the high_speed entry's timezone (Asia/Tokyo here), never the
// browser's (UTC). Readiness stays beside the histogram. Answers and texts come from
// tests/data/mocks_data/ui/high-speed-chart.json. The tests check requests and
// texts, not pixels: the threshold value is expected as text (a label or the
// chart's title).
const read = (name) => JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui", name), "utf8"));
const data = read("high-speed-chart.json");
const statistics = read("statistics.json");
const { parameters } = read("high-speed-settings.json");
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const CLASSES = ["Vehicle", "Human"];

// state.requests lists each distribution request's {camera, class, hour, percentile};
// state.answer(query) gives {status, body}; state.hold holds the next answer.
async function openChart(page, answer, detector = "Statistical") {
  await page.clock.install({ time: new Date(data.now) });
  const admin = await openAdmin(page, { high_speed: structuredClone(data.saved_high_speed) });
  await page.route(new RegExp(`^${API}/cameras/\\d+/rules/high_speed/parameters$`), (route) =>
    route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(parameters) }));
  const state = { admin, requests: [], hold: null };
  state.answer = answer ?? ((query) => {
    const preview = query.percentile !== null
      && Number(query.percentile) !== data.saved_high_speed[query.class]?.percentile;
    return { status: 200, body: data.distribution[preview ? "preview" : query.class] };
  });
  await page.route(new RegExp(`^${API}/cameras/\\d+/(statistics|baselines)$`), (route) => {
    const pathname = new URL(route.request().url()).pathname;
    const body = pathname.endsWith("/statistics") ? statistics.get
      : pathname === "/cameras/1/baselines" ? data.baselines : data.reference.other_camera_baselines;
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines/high_speed/distribution(\\?.*)?$`), async (route) => {
    const url = new URL(route.request().url());
    const query = {
      camera: Number(url.pathname.split("/")[2]),
      class: url.searchParams.get("class"),
      hour: url.searchParams.get("hour"),
      percentile: url.searchParams.get("percentile"),
    };
    state.requests.push(query);
    const hold = state.hold;
    state.hold = null;
    if (hold) await hold;
    const { status, body } = await state.answer(query);
    return route.fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await pill(page, detector).check();
  await pill(page, "High speed").check();
  const heading = detector === "Statistical" ? "Statistical High speed configuration" : "High speed configuration";
  await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
  return state;
}

const charts = (page) => page.locator("svg[role='img']");
const readiness = (page, classType) => page.getByRole("region", { name: `High speed ${classType} baseline chart`, exact: true });
const percentileField = (page, classType) => page.getByRole("group", { name: classType, exact: true })
  .getByRole("spinbutton", { name: "Statistical sensitivity", exact: true });
const pageText = (page) => page.evaluate(() => document.body.textContent);
const asked = (state, classType) => state.requests.filter((r) => r.class === classType);

test("48-CT1-42 a_chart_per_class_starts_at_the_baselines_current_hour @issue-1102", async ({ page }) => {
  const state = await openChart(page);
  const hour = String(data.default_hour);

  for (const classType of CLASSES) {
    await expect.poll(() => asked(state, classType).map((r) => r.hour)).toContain(hour);
  }
  await expect(charts(page)).toHaveCount(CLASSES.length);
  for (const classType of CLASSES) {
    await expect.poll(() => pageText(page)).toContain(data.threshold_text[classType]);
    await expect(readiness(page, classType)).toContainText(`${data.distribution[classType].n} tracks`);
    await expect(readiness(page, classType)).toContainText("Active.");
  }
  await expect(page.getByRole("table")).toHaveCount(0);
  // without a preview no percentile is asked, or the saved one
  for (const request of state.requests) {
    expect([null, String(data.saved_high_speed[request.class].percentile)]).toContain(request.percentile);
  }

  // another hour asks both classes for that hour
  const selector = page.getByRole("combobox", { name: /hour/i });
  await selector.first().selectOption({ index: data.other_hour });
  for (const classType of CLASSES) {
    await expect.poll(() => asked(state, classType).at(-1)?.hour).toBe(String(data.other_hour));
  }
});

test("48-CT1-43 a_typed_percentile_is_previewed_without_saving @issue-1102", async ({ page }) => {
  const state = await openChart(page);
  await expect.poll(() => pageText(page)).toContain(data.threshold_text.Vehicle);

  await percentileField(page, "Vehicle").fill(String(data.preview_percentile));

  await expect.poll(() => asked(state, "Vehicle").at(-1)?.percentile).toBe(String(data.preview_percentile));
  await expect.poll(() => pageText(page)).toContain(data.threshold_text.preview);
  await expect(page.getByText(/preview/i).first()).toBeVisible();
  expect(state.admin.puts.filter((entry) => entry.type === "high_speed")).toEqual([]);
});

test("48-CT1-44 an_inactive_class_shows_its_bins_without_a_threshold @issue-1102", async ({ page }) => {
  const state = await openChart(page, () => ({ status: 200, body: data.distribution.inactive }));

  await expect.poll(() => asked(state, "Vehicle").length).toBeGreaterThan(0);
  await expect(page.getByText(/not active|inactive|insufficient|too few/i).first()).toBeVisible();
  await expect(charts(page).first()).toBeVisible();
  await expect(readiness(page, "Vehicle")).toContainText(`${data.distribution.inactive.n} tracks`);
  await expect(readiness(page, "Vehicle")).toContainText(`${data.distribution.inactive.n_min} tracks needed`);
  await expect(page.getByRole("table")).toHaveCount(0);
});

test("48-CT1-45 loading_missing_and_failed_charts_are_text @issue-1102", async ({ page }) => {
  let release;
  const answers = { status: 200 };
  const state = await openChart(page, (query) => ({
    status: answers.status,
    body: { 200: data.distribution[query.class], 404: data.errors.baseline_not_found }[answers.status]
      ?? data.errors.unavailable,
  }));
  await expect(charts(page)).toHaveCount(CLASSES.length);

  // loading: the next answer is held
  state.hold = new Promise((resolve) => { release = resolve; });
  await page.getByRole("combobox", { name: /hour/i }).first().selectOption({ index: data.other_hour });
  await expect(page.getByText(/loading/i).first()).toBeVisible();
  release();

  // missing baseline: text, no empty chart
  answers.status = 404;
  await page.getByRole("combobox", { name: /hour/i }).first().selectOption({ index: data.default_hour });
  await expect(page.getByText(/not loaded|no baseline|not found/i).first()).toBeVisible();
  await expect(charts(page)).toHaveCount(0);

  // failed: text, no empty chart
  answers.status = 503;
  await page.getByRole("combobox", { name: /hour/i }).first().selectOption({ index: data.other_hour });
  await expect(page.getByText(/not loaded|failed|could not/i).first()).toBeVisible();
  await expect(charts(page)).toHaveCount(0);
});


test("an_empty_percentile_hides_stale_chart_data_after_an_hour_change @issue-1102", async ({ page }) => {
  const state = await openChart(page, (query) => ({
    status: 200,
    body: {
      ...(query.class === "Vehicle" && Number(query.hour) === data.other_hour
        ? data.distribution.inactive : data.distribution[query.class]),
      hour: Number(query.hour),
    },
  }));
  const vehicle = page.getByRole("region", { name: "High speed Vehicle baseline chart", exact: true });
  await expect(charts(page)).toHaveCount(CLASSES.length);

  await percentileField(page, "Vehicle").fill("");
  await expect(vehicle).toContainText("Enter a percentile");
  await expect(vehicle.locator("svg")).toHaveCount(0);

  await page.getByRole("combobox", { name: /hour/i }).selectOption(String(data.other_hour));
  await expect.poll(() => asked(state, "Human").at(-1)?.hour).toBe(String(data.other_hour));
  await expect(vehicle).toContainText("Enter a percentile");
  await expect(vehicle.locator("svg")).toHaveCount(0);

  await percentileField(page, "Vehicle").fill(String(data.saved_high_speed.Vehicle.percentile));
  await expect.poll(() => asked(state, "Vehicle").at(-1)?.hour).toBe(String(data.other_hour));
  await expect(vehicle).toContainText("Not active:");
  await expect(vehicle.locator("svg")).toHaveCount(1);
  await expect(vehicle.locator(".admin-dwell-cutoff")).toHaveCount(0);
  expect(state.admin.puts.filter((entry) => entry.type === "high_speed")).toEqual([]);
});

test("rule uses the camera's P95 and clears it while another hour or camera loads @issue-1189", async ({ page }) => {
  const reference = data.reference;
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  const state = await openChart(page, async (query) => {
    if (Number(query.hour) === data.other_hour) {
      await gate;
      return { status: 200, body: data.distribution.inactive };
    }
    return { status: 200, body: reference.distribution[query.class] };
  }, "Rule-based");
  const group = (classType) => page.getByRole("group", { name: classType, exact: true });
  const speed = (classType) => group(classType).getByRole("spinbutton", { name: /box heights\/s/ });
  const hour = page.getByRole("combobox", { name: /hour/i });
  await expect(hour).toHaveValue(String(data.default_hour));
  for (const classType of CLASSES) {
    await expect(group(classType)).toContainText(reference.text[classType]);
    expect(asked(state, classType)).toEqual([
      { camera: 1, class: classType, hour: String(data.default_hour), percentile: "95" },
    ]);
  }

  try {
    await hour.selectOption(String(data.other_hour));
    for (const classType of CLASSES) {
      await expect(group(classType)).toContainText(reference.loading[classType]);
      await expect(group(classType)).not.toContainText(reference.text[classType]);
      await expect(speed(classType)).toBeEditable();
    }
    await expect.poll(() => state.requests.filter((query) => Number(query.hour) === data.other_hour).length).toBe(2);
  } finally {
    release();
  }
  for (const classType of CLASSES) {
    await expect(group(classType)).toContainText("P95: collecting data");
    await expect(speed(classType)).toBeEditable();
  }

  state.answer = (query) => query.class === "Vehicle"
    ? { status: 404, body: data.errors.baseline_not_found }
    : { status: 503, body: data.errors.unavailable };
  await hour.selectOption(String(data.default_hour));
  for (const classType of CLASSES) {
    await expect(group(classType)).toContainText("Baseline unavailable.");
    await expect(group(classType)).not.toContainText(reference.text[classType]);
    await expect(speed(classType)).toBeEditable();
  }

  state.answer = (query) => ({ status: 200, body: reference.distribution[query.class] });
  await hour.selectOption(String(data.other_hour));
  await expect(group("Vehicle")).toContainText("P95: 0.");
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption(String(reference.other_camera_baselines.camera_id));
  for (const classType of CLASSES) {
    await expect(group(classType)).toContainText(`Camera ${reference.other_camera_baselines.camera_id}, ${classType}: Baseline unavailable.`);
    await expect(group(classType)).not.toContainText(/P95: \d/);
    await expect(speed(classType)).toBeEditable();
  }
});
