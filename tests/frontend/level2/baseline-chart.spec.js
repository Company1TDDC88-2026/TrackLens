import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { bundle, bundleGuards, expected, openFrameAdmin } from "../readiness-admin-helpers.js";
import { root } from "../setup.js";
import { HEADINGS, openAdmin, openEditor } from "../admin-helpers.js";

// The Long dwell baseline chart on Long dwell / Statistical (#676, FR-097):
// a histogram of #675's bins for an hour, a cut-off line, a sentence that
// explains it, and a live preview of the draft dwell_percentile. Answers come
// from baseline-distribution.json (#675's mock); the expected texts from
// long-dwell-chart.json. The tests check the sentence, the labels and the
// requests, not pixels.
const read = (name) => JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui", name), "utf8"));
const statistics = read("statistics.json");
const distribution = read("baseline-distribution.json");
const chart = read("long-dwell-chart.json");
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const saved = {
  ...statistics.get,
  statistics: { ...statistics.get.statistics, ...distribution.saved_statistics },
};

// state.requests lists each distribution request's {feature, hour,
// dwell_percentile, alpha, at}; state.answer(params) picks the answer, by
// default the feature's saved one, or its preview while a threshold other
// than the saved one is asked; state.hold, a promise, holds the next answer.
// now, if given, is the browser's time (it keeps running), for the default
// hour. type is the event whose Statistical view opens (#677: wrong_direction).
const THRESHOLD = { dwell: "dwell_percentile", direction: "alpha" };
async function openChart(page, { answer, now, type = "long_dwell" } = {}) {
  if (now) await page.clock.install({ time: new Date(now) });
  const state = { requests: [], hold: null };
  state.answer = answer ?? ((params) => {
    const threshold = THRESHOLD[params.feature];
    const asked = params[threshold];
    const preview = asked !== null && Number(asked) !== saved.statistics[threshold];
    return { status: 200, body: distribution[params.feature][preview ? "preview" : "saved"] };
  });
  await openAdmin(page);
  await page.route(new RegExp(`^${API}/cameras/\\d+/statistics$`), (route) => route.fulfill({
    status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(saved),
  }));
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines/[a-z]+/distribution(\\?.*)?$`), async (route) => {
    const url = new URL(route.request().url());
    const params = {
      feature: url.pathname.split("/")[4],
      hour: url.searchParams.get("hour"),
      dwell_percentile: url.searchParams.get("dwell_percentile"),
      alpha: url.searchParams.get("alpha"),
      at: Date.now(),
    };
    state.requests.push(params);
    const hold = state.hold;
    state.hold = null;
    if (hold) await hold;
    const { status, body } = state.answer(params);
    return route.fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await openEditor(page, type, "statistical");
  await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();
  return state;
}

const svgChart = (page) => page.locator("svg[role='img']");
const sentence = (page, text) => page.getByText(text, { exact: false });
const dwellRequests = (state) => state.requests.filter((r) => r.feature === "dwell");
// a chart text: not one of the baseline status' or the settings' own texts
const chartText = (page, text) => page.getByText(text).filter({ hasNotText: /baseline status|statistical settings/i });
const percentileField = (page) => page.locator("input[name='dwell_percentile']");

async function openAdvanced(page) {
  if (!(await percentileField(page).isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
  await expect(percentileField(page)).toBeVisible();
}

test("46-521 the_hour_selector_starts_at_the_cameras_current_hour @issue-676", async ({ page }) => {
  const state = await openChart(page, { now: distribution.now });
  const hour = page.getByRole("combobox", { name: new RegExp(chart.hour_label, "i") });
  await expect(hour).toBeVisible();
  await expect(hour.locator("option")).toHaveCount(24);
  await expect(hour.locator("option").first()).toHaveText(/^0?0/);
  await expect(hour.locator("option").last()).toHaveText(/^23/);
  await expect.poll(() => dwellRequests(state).map((r) => Number(r.hour))).toContain(chart.default_hour);
  // another hour asks for that hour
  await hour.selectOption({ index: distribution.dwell.fallback.hour });
  await expect.poll(() => dwellRequests(state).at(-1)?.hour).toBe(String(distribution.dwell.fallback.hour));
});

test("46-522 the_chart_and_its_sentence_explain_the_cut_off @issue-676", async ({ page }) => {
  await openChart(page);
  await expect(sentence(page, chart.sentences.saved)).toBeVisible();
  await expect(sentence(page, chart.sentences.typical)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(1);
  // the chart's accessible name is the visible sentence
  await expect(svgChart(page)).toHaveAccessibleName(new RegExp(chart.sentences.saved.replaceAll(/[.*+?^${}()|[\]\\]/g, "\\$&")));
});

test("46-523 a_whole_day_fallback_is_said @issue-676", async ({ page }) => {
  await openChart(page, { answer: () => ({ status: 200, body: distribution.dwell.fallback }) });
  await expect(page.getByText(new RegExp(`are flagged.*${chart.fallback}|${chart.fallback}.*are flagged`, "i"))).toBeVisible();
  await expect(page.getByText(/between \d\d:00 and \d\d:00/)).toHaveCount(0);
});

test("46-524 a_draft_sensitivity_is_previewed_and_labelled @issue-676", async ({ page }) => {
  const state = await openChart(page);
  await expect(sentence(page, chart.sentences.saved)).toBeVisible();
  await expect(page.getByText(chart.preview_label, { exact: true })).toHaveCount(0);
  await openAdvanced(page);
  await percentileField(page).fill(String(chart.preview_value));
  await expect.poll(() => dwellRequests(state).at(-1)?.dwell_percentile).toBe(String(chart.preview_value));
  await expect(sentence(page, chart.sentences.preview)).toBeVisible();
  await expect(page.getByText(chart.preview_label, { exact: true })).toBeVisible();
  // back to the saved value: no longer a preview
  await percentileField(page).fill(String(saved.statistics.dwell_percentile));
  await expect(sentence(page, chart.sentences.saved)).toBeVisible();
  await expect(page.getByText(chart.preview_label, { exact: true })).toHaveCount(0);
});

test("46-525 a_level_change_is_previewed_too @issue-676", async ({ page }) => {
  const state = await openChart(page);
  const veryRare = statistics.get.levels.find((level) => level.level === "very_rare");
  await page.getByRole("group", { name: "Long dwell sensitivity", exact: true })
    .getByRole("radio", { name: new RegExp(`^${veryRare.label}\\b`) }).check();
  await expect.poll(() => dwellRequests(state).at(-1)?.dwell_percentile).toBe(String(veryRare.dwell_percentile));
  await expect(page.getByText(chart.preview_label, { exact: true })).toBeVisible();
});

test("46-526 typing_quickly_asks_at_most_once_per_300_ms @issue-676", async ({ page }) => {
  const state = await openChart(page);
  await expect(sentence(page, chart.sentences.saved)).toBeVisible();
  await openAdvanced(page);
  const before = dwellRequests(state).length;
  const started = Date.now();
  for (const value of chart.custom_values) await percentileField(page).fill(value);
  const typed = Date.now() - started;
  const last = chart.custom_values.at(-1);
  await expect.poll(() => dwellRequests(state).at(-1)?.dwell_percentile).toBe(last);
  const asked = dwellRequests(state).slice(before);
  // no two requests closer than the throttle (a little slack for timers)
  for (let index = 1; index < asked.length; index++) {
    expect(asked[index].at - asked[index - 1].at).toBeGreaterThanOrEqual(chart.throttle_ms - 50);
  }
  expect(asked.length).toBeLessThanOrEqual(Math.floor(typed / chart.throttle_ms) + 2);
});

test("46-527 an_inactive_or_empty_baseline_says_how_many_tracks_are_needed @issue-676", async ({ page }) => {
  const answers = { body: distribution.dwell.too_small };
  await openChart(page, { answer: () => ({ status: 200, body: answers.body }) });
  await expect(page.getByText(chart.inactive)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(1);
  await expect(page.getByText(/are flagged/)).toHaveCount(0);

  // no stays at all: only the text, no chart
  answers.body = distribution.dwell.empty;
  await page.reload();
  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByText(chart.empty_inactive)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(0);
});

test("46-528 loading_and_errors_are_text_not_an_empty_chart @issue-676", async ({ page }) => {
  let release;
  const answers = { status: 200, body: distribution.dwell.saved };
  const state = await openChart(page, { answer: () => answers });
  await expect(sentence(page, chart.sentences.saved)).toBeVisible();

  // loading: the next answer is held
  state.hold = new Promise((resolve) => { release = resolve; });
  await page.reload();
  await openEditor(page, "long_dwell", "statistical");
  await expect(chartText(page, /loading/i)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(0);
  release();
  await expect(svgChart(page)).toHaveCount(1);

  // an error: its text, no chart
  answers.status = 404;
  answers.body = distribution.errors.baseline_not_found;
  await page.reload();
  await openEditor(page, "long_dwell", "statistical");
  await expect(chartText(page, /not loaded|no baseline|not found|failed/i).first()).toBeVisible();
  await expect(svgChart(page)).toHaveCount(0);
});

// The Wrong way rose chart on Wrong way / Statistical (#677, FR-097): one
// sector per bin of #675's direction answer, bins named by degree range and,
// for multiples of 45 degrees, image directions, flagged bins listed in a
// sentence, and the same live preview as #676 for alpha. Expected texts from
// wrong-way-chart.json.
const rose = read("wrong-way-chart.json");
const directionRequests = (state) => state.requests.filter((r) => r.feature === "direction");
const alphaField = (page) => page.locator("input[name='alpha']");
const flaggedText = (page) => page.getByText(/^Flagged:/);
const escaped = (text) => text.replaceAll(/[.*+?^${}()|[\]\\]/g, "\\$&");
const openRose = (page, options = {}) => openChart(page, { ...options, type: "wrong_direction" });

// text anywhere in the page, also an SVG <title>
const pageText = (page) => page.evaluate(() => document.body.textContent);

async function expectFlagged(page, { parts, rule }) {
  const text = flaggedText(page);
  await expect(text).toBeVisible();
  for (const part of parts) await expect(text).toContainText(part);
  await expect(text).toContainText(rule);
  // bins that are not flagged are not listed
  for (const name of rose.bin_names_k8) {
    if (!parts.some((part) => part.startsWith(name))) await expect(text).not.toContainText(name);
  }
}

test("46-529 the_rose_names_each_bin_by_degrees_and_image_directions @issue-677", async ({ page }) => {
  const state = await openRose(page);
  await expect(svgChart(page)).toHaveCount(1);
  await expect.poll(() => directionRequests(state).length).toBeGreaterThan(0);
  const text = await pageText(page);
  for (const name of rose.bin_names_k8) expect(text, name).toContain(name);
});

test("46-530 other_bin_counts_are_named_by_degrees_only @issue-677", async ({ page }) => {
  await openRose(page, { answer: () => ({ status: 200, body: distribution.direction.k12 }) });
  await expect(svgChart(page)).toHaveCount(1);
  await expect.poll(() => pageText(page)).toContain(rose.bin_names_k12.at(-1));
  const text = await pageText(page);
  for (const name of rose.bin_names_k12) expect(text, name).toContain(name);
  for (const direction of rose.image_directions) {
    expect(text, direction).not.toMatch(new RegExp(`°, ${escaped(direction)} to `));
  }
});

test("46-531 flagged_bins_are_listed_in_a_sentence_that_names_the_chart @issue-677", async ({ page }) => {
  await openRose(page);
  await expectFlagged(page, rose.flagged.saved);
  await expect(svgChart(page)).toHaveAccessibleName(new RegExp(escaped(rose.flagged.saved.parts[0])));
});

test("46-532 a_draft_alpha_is_previewed_and_labelled @issue-677", async ({ page }) => {
  const state = await openRose(page);
  await expectFlagged(page, rose.flagged.saved);
  await expect(page.getByText(rose.preview_label, { exact: true })).toHaveCount(0);
  if (!(await alphaField(page).isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
  await alphaField(page).fill(String(rose.preview_alpha));
  await expect.poll(() => directionRequests(state).at(-1)?.alpha).toBe(String(rose.preview_alpha));
  await expectFlagged(page, rose.flagged.preview);
  await expect(page.getByText(rose.preview_label, { exact: true })).toBeVisible();
  // a level change is previewed too
  const veryRare = statistics.get.levels.find((level) => level.level === "very_rare");
  await page.getByRole("group", { name: "Direction sensitivity", exact: true })
    .getByRole("radio", { name: new RegExp(`^${veryRare.label}\\b`) }).check();
  await expect.poll(() => directionRequests(state).at(-1)?.alpha).toBe(String(veryRare.alpha));
  // back to the saved value: no longer a preview
  await alphaField(page).fill(String(saved.statistics.alpha));
  await expectFlagged(page, rose.flagged.saved);
  await expect(page.getByText(rose.preview_label, { exact: true })).toHaveCount(0);
});

test("46-533 typing_alpha_quickly_asks_at_most_once_per_300_ms @issue-677", async ({ page }) => {
  const state = await openRose(page);
  await expectFlagged(page, rose.flagged.saved);
  if (!(await alphaField(page).isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
  const before = directionRequests(state).length;
  const started = Date.now();
  for (const value of rose.custom_values) await alphaField(page).fill(value);
  const typed = Date.now() - started;
  await expect.poll(() => directionRequests(state).at(-1)?.alpha).toBe(rose.custom_values.at(-1));
  const asked = directionRequests(state).slice(before);
  for (let index = 1; index < asked.length; index++) {
    expect(asked[index].at - asked[index - 1].at).toBeGreaterThanOrEqual(rose.throttle_ms - 50);
  }
  expect(asked.length).toBeLessThanOrEqual(Math.floor(typed / rose.throttle_ms) + 2);
});

test("46-534 an_inactive_baseline_shows_the_sectors_without_flags @issue-677", async ({ page }) => {
  await openRose(page, { answer: () => ({ status: 200, body: distribution.direction.too_small }) });
  await expect(page.getByText(rose.inactive)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(1);
  await expect(flaggedText(page)).toHaveCount(0);
});

test("46-535 loading_and_errors_are_text_not_an_empty_rose @issue-677", async ({ page }) => {
  let release;
  const answers = { status: 200, body: distribution.direction.saved };
  const state = await openRose(page, { answer: () => answers });
  await expectFlagged(page, rose.flagged.saved);
  state.hold = new Promise((resolve) => { release = resolve; });
  await page.reload();
  await openEditor(page, "wrong_direction", "statistical");
  await expect(chartText(page, /loading/i)).toBeVisible();
  await expect(svgChart(page)).toHaveCount(0);
  release();
  await expect(svgChart(page)).toHaveCount(1);
  answers.status = 404;
  answers.body = distribution.errors.baseline_not_found;
  await page.reload();
  await openEditor(page, "wrong_direction", "statistical");
  await expect(chartText(page, /not loaded|no baseline|not found|failed/i).first()).toBeVisible();
  await expect(svgChart(page)).toHaveCount(0);
});

// #887: Gathering uses the agreed read-only status/distribution API. Reuse
// Admin's existing routes; no browser-side percentile calculation is copied.
test.describe("Gathering baseline readiness #887", () => {
  const gathering = read("gathering-readiness.json");
  const checkedPages = new WeakMap();
  test.beforeEach(async ({ page }) => {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("requestfailed", (request) => errors.push(request.url()));
    checkedPages.set(page, errors);
  });
  test.afterEach(async ({ page }, info) => {
    const errors = checkedPages.get(page);
    if (errors.length || info.status === "timedOut") test.fail(false, "Setup/runtime/network failures are not #887 TDD failures");
    expect(errors).toEqual([]);
  });

  async function openGathering(page, baselineStatus = gathering.status) {
    await page.clock.setFixedTime(new Date(gathering.now));
    const state = await openAdmin(page, { gathering: gathering.settings });
    state.status = structuredClone(baselineStatus);
    state.distribution = structuredClone(state.status.baselines[0].active ? gathering.distribution : gathering.inactive_distribution);
    state.distributionStatus = 200;
    state.distributionHold = null;
    state.requests = [];
    await page.route(new RegExp(`^${API}/cameras/\\d+/baselines$`), (route) => route.fulfill({
      status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(state.status),
    }));
    await page.route(new RegExp(`^${API}/cameras/\\d+/baselines/gathering/distribution(\\?.*)?$`), async (route) => {
      const query = Object.fromEntries(new URL(route.request().url()).searchParams);
      state.requests.push(query);
      const hold = state.distributionHold;
      state.distributionHold = null;
      if (hold) await hold;
      return route.fulfill({ status: state.distributionStatus, contentType: "application/json", headers: cors,
        body: JSON.stringify(state.distribution) });
    });
    // A healthy working Admin page is required before expected feature failure.
    await expect(page.getByRole("radio", { name: "Wrong way", exact: true })).toBeChecked();
    await expect(page.getByRole("radio", { name: "Gathering", exact: true })).toBeVisible();
    await page.getByRole("radio", { name: "Gathering", exact: true }).check();
    return state;
  }

  test("47-CT4-141 test_47_ct4_141_ui_readiness_states @issue-887", async ({ page }) => {
    const state = await openGathering(page);
    const status = page.getByRole("region", { name: "Baseline status", exact: true });
    await expect(status).toContainText(/Gathering.*not.*active/i);
    await expect(status).toContainText(/9 groups/);
    await expect(status).not.toContainText(/9 tracks/);
    // The mocked stream is healthy and enabled, yet the baseline is short.
    await expect(status).toContainText(/live frames/i);
    await expect(status).toContainText(/10/);
    state.status = structuredClone(gathering.ready_status);
    state.distribution = structuredClone(gathering.distribution);
    await page.reload();
    await page.getByRole("radio", { name: "Gathering", exact: true }).check();
    await expect(status).toContainText(/Gathering is active/i);
    await expect(status).toContainText(/10 groups/);
  });

  test("47-CT4-142 test_47_ct4_142_ui_distribution_preview @issue-887", async ({ page }) => {
    const state = await openGathering(page, gathering.ready_status);
    await expect.poll(() => state.requests.length).toBeGreaterThan(0);
    expect(state.requests.at(-1)).toMatchObject({ input: "frame", hour: String(gathering.hour) });
    await expect(page.locator("svg[role='img']")).toBeVisible();
    await expect(page.getByText(/group sizes.*5|5.*group sizes/i).first()).toBeVisible();
    state.distribution = structuredClone(gathering.preview);
    const percentile = page.locator("input[name='gathering_percentile']");
    if (!(await percentile.isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
    await percentile.fill(String(gathering.preview_percentile));
    await expect.poll(() => state.requests.at(-1)?.gathering_percentile).toBe(String(gathering.preview_percentile));
    await expect(page.getByText(/preview/i).first()).toBeVisible();
    await expect(page.getByText(/group sizes.*6|6.*group sizes/i).first()).toBeVisible();
    expect(state.puts).toEqual([]);
    state.distributionStatus = 404;
    state.distribution = { error: "baseline_not_found" };
    let release;
    state.distributionHold = new Promise((resolve) => { release = resolve; });
    await percentile.fill(String(gathering.error_percentile));
    await expect(page.getByText(/loading/i).first()).toBeVisible();
    release();
    await expect(page.getByText(/not loaded|not found|no baseline/i).first()).toBeVisible();
  });
});

test.describe("Bundle C Gathering frame status", () => {
  bundleGuards(test);
  test("48-CT4-158 test_48_ct4_158_gathering_frame_readiness_has_no_publishing_path @issue-1216", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering");
    const status = page.getByRole("region", { name: "Baseline status", exact: true });
    await expect(status).toContainText(/Gathering is not yet active for this camera/i);
    await expect(status).toContainText(`${expected.filtered.n} groups`);
    await expect(status).not.toContainText(new RegExp(bundle.publishing_text, "i"));
    subject.state.ready = true;
    await page.reload();
    await page.getByRole("radio", { name: "Gathering", exact: true }).check();
    await expect(status).toContainText(/Gathering is active/i);
    await expect(status).not.toContainText(/not yet active/i);
    await expect(status).not.toContainText(new RegExp(bundle.publishing_text, "i"));
  });
  test("48-CT4-159 test_48_ct4_159_gathering_distribution_keeps_learned_pairs @issue-1216", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering");
    await expect.poll(() => subject.state.distributionRequests.length).toBeGreaterThan(0);
    expect(subject.state.distributionRequests.at(-1)).toMatchObject({ input: "frame", hour: String(bundle.hour) });
    const chart = page.getByRole("region", { name: "Gathering baseline chart", exact: true });
    await expect(chart.getByRole("img")).toBeVisible();
    for (const bin of expected.distribution.bins) {
      await expect(chart.locator("svg text").filter({ hasText: new RegExp(`^${bin.size}$`) })).toHaveCount(1);
    }
    expect(subject.state.puts).toEqual([]);
  });
});
