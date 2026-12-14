import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { HEADINGS, openAdmin, openEditor, unsavedLine } from "../admin-helpers.js";

// The statistical settings (#269 FR-097, #270 FR-098/099, #271 FR-100/101)
// with GET and PUT /cameras/{id}/statistics (ADR 0014), in the shape of CT3's
// draft !188 (#292): settings inside `statistics` both ways, a 422 as
// FastAPI's {"detail": [{loc, msg}]}, 409 and 404 as {"detail": {"error"}}.
// The mocked levels, rates and ranges differ from FR-099's numbers, so values
// written into the UI fail.
// Since #672 (FR-098) Wrong way / Statistical shows only the direction
// detector and Long dwell / Statistical only the dwell detector
// (statistics-detectors.json). The older tests check each detector in its own
// view and the other detector through the PUT body, so they hold before and
// after #672; 46-495..501 test the split itself.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/statistics.json"), "utf8"));
const fr120 = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/statistics-fr120.json"), "utf8"));
const baselineStatus = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/baseline-status.json"), "utf8"));
const detectors = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/statistics-detectors.json"), "utf8"));
const url = `http://127.0.0.1:8000/cameras/${data.camera_id}/statistics`;
const cors = { "access-control-allow-origin": "*" };
const { get } = data;
const levelOf = (name) => get.levels.find((level) => level.level === name);
const VIEWS = detectors.views;
const otherView = (view) => (view === "direction" ? "dwell" : "direction");
// the keys a view shows: every key but the other view's own
const shown = (view, keys) => keys.filter((key) => !VIEWS[otherView(view)].own.includes(key));

// a copy of fixture whose answer also holds a parameter the UI does not know
function withUnknown(fixture) {
  const { key, value, parameter } = detectors.unknown_parameter;
  const copy = structuredClone(fixture);
  copy.get.statistics[key] = value;
  copy.get.parameters[key] = parameter;
  return copy;
}

// state.get answers GET; state.answer, if set, answers the next PUT. type is
// the event whose Statistical view opens.
async function openStatistics(page, { getAnswer, fixture = data, type = "long_dwell" } = {}) {
  const state = { get: structuredClone(fixture.get), gets: 0, puts: [], answer: null };
  const admin = await openAdmin(page);
  await page.route(url, (route) => {
    const request = route.request();
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { ...cors,
      "access-control-allow-methods": "GET, PUT", "access-control-allow-headers": "content-type" } });
    const fulfil = ({ status, body }) => route.fulfill({ status, contentType: "application/json", headers: cors,
      body: JSON.stringify(body) });
    if (request.method() === "GET") {
      state.gets += 1;
      return fulfil(getAnswer ?? { status: 200, body: state.get });
    }
    state.puts.push(request.postDataJSON());
    return fulfil(state.answer ?? { status: 200, body: fixture.saved_put });
  });
  await openEditor(page, type, "statistical");
  await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();
  return { state, admin };
}

const group = (page, name) => page.getByRole("group", { name, exact: true });
const direction = (page) => group(page, VIEWS.direction.group);
const dwell = (page) => group(page, VIEWS.dwell.group);
const ownGroup = (page, view) => group(page, VIEWS[view].group);
const checked = (g) => g.getByRole("radio", { checked: true });
const levelRadio = (g, level) => g.getByRole("radio", { name: new RegExp(`^${level.label}\\b`) });
const field = (page, key) => page.locator(`input[name='${key}']`);
const saveSettings = (page) => page.getByRole("button", { name: "Save settings", exact: true });

// Opens Advanced settings; n_min shows in both views.
async function openAdvanced(page) {
  const nMin = field(page, "n_min");
  if (!(await nMin.isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
  await expect(nMin).toBeVisible();
}

// Opens the direction view, then the dwell view after a reload, and runs
// check(view, opened) in each. openStatistics' routes stay for the reload.
async function eachView(page, options, check) {
  let opened;
  for (const view of Object.keys(VIEWS)) {
    if (opened) {
      await page.reload();
      await openEditor(page, VIEWS[view].type, "statistical");
    } else {
      opened = await openStatistics(page, { ...options, type: VIEWS[view].type });
    }
    await expect(ownGroup(page, view)).toBeVisible();
    await check(view, opened);
  }
}

// #672: a view shows its own sensitivity group and not the other's
async function expectOwnGroupOnly(page, view) {
  await expect(ownGroup(page, view)).toBeVisible();
  await expect(group(page, VIEWS[otherView(view)].group)).toHaveCount(0);
}

async function expectValue(input, value) {
  if (typeof value === "boolean") {
    await (value ? expect(input).toBeChecked() : expect(input).not.toBeChecked());
  } else {
    await expect.poll(async () => Number(await input.inputValue())).toBe(value);
  }
}

// the text next to a field: its description and its container's text
const nearby = (input) => input.evaluate((el) => [
  ...(el.getAttribute("aria-describedby") ?? "").split(" ").map((id) => document.getElementById(id)?.textContent ?? ""),
  el.parentElement?.textContent ?? "",
].join(" "));

const infoButton = (page, label) => page.getByRole("button", { name: `About ${label}`, exact: true });
const infoRegion = (page, label) => page.getByRole("region", { name: `About ${label}`, exact: true });

async function expectHelpFromInfoButton(page, parameter) {
  const button = infoButton(page, parameter.label);
  await expect(button).toHaveCount(1);
  await expect(button).toHaveAttribute("aria-expanded", "false");
  await expect(infoRegion(page, parameter.label)).toHaveCount(0);
  await button.click();
  await expect(infoRegion(page, parameter.label)).toContainText(parameter.help);
  await button.click();
  await expect(infoRegion(page, parameter.label)).toHaveCount(0);
}

const editable = Object.entries(get.parameters).filter(([, p]) => p.editable).map(([key]) => key);
const numeric = editable.filter((key) => typeof get.statistics[key] === "number");

test("42-195 statistical_settings_show_the_saved_levels_and_values @issue-269", async ({ page }) => {
  await eachView(page, {}, async (view) => {
    const { level, threshold } = VIEWS[view];
    const saved = get[level];
    await expect(checked(ownGroup(page, view)))
      .toHaveAccessibleName(saved === "custom" ? /^Custom\b/ : new RegExp(`^${levelOf(saved).label}\\b`));
    if (saved === "custom") await expect(ownGroup(page, view)).toContainText(String(get.statistics[threshold]));
    await openAdvanced(page);
    for (const key of shown(view, editable)) await expectValue(field(page, key), get.statistics[key]);
  });
});

test("42-196 labels_come_from_the_api_and_fixed_values_are_not_editable @issue-269", async ({ page }) => {
  await eachView(page, {}, async (view) => {
    for (const level of get.levels) {
      await expect(levelRadio(ownGroup(page, view), level)).toHaveCount(1);
      await expect(ownGroup(page, view)).toContainText(level.rate);
    }
    await openAdvanced(page);
    await expect(page.locator("input[name^='learning_']")).toHaveCount(0);
    for (const key of shown(view, ["k", "timezone"])) {
      const input = field(page, key);
      if (await input.count()) await expect(input).not.toBeEditable();
    }
  });
});

test("42-197 unknown_camera_is_said @issue-269", async ({ page }) => {
  await openStatistics(page, { getAnswer: { status: 404, body: data.unknown_camera } });
  await expect(page.getByText(/unknown/i)).toBeVisible();
  await expect(direction(page)).toHaveCount(0);
});

test("42-198 each_detector_offers_the_levels_with_their_rates @issue-270", async ({ page }) => {
  await eachView(page, {}, async (view) => {
    const g = ownGroup(page, view);
    await expect(g.getByRole("radio")).toHaveCount(get.levels.length + 1);
    for (const level of get.levels) {
      await expect(levelRadio(g, level)).toHaveAccessibleName(new RegExp(level.rate.replaceAll(/[.*+?^${}()|[\]\\]/g, "\\$&")));
    }
    await expect(g.getByRole("radio", { name: /^Custom\b/ })).toHaveCount(1);
  });
});

// The other detector's level and threshold are checked in the PUT body, as
// its view may be closed (#672).
test("42-199 a_level_fills_only_its_own_threshold @issue-270", async ({ page }) => {
  const veryRare = levelOf("very_rare");
  await eachView(page, {}, async (view, { state }) => {
    const own = VIEWS[view];
    const other = VIEWS[otherView(view)];
    await openAdvanced(page);
    await levelRadio(ownGroup(page, view), veryRare).check();
    await expectValue(field(page, own.threshold), veryRare[own.threshold]);
    const puts = state.puts.length;
    await saveSettings(page).click();
    await expect.poll(() => state.puts.length).toBe(puts + 1);
    const sent = state.puts.at(-1);
    expect(sent[own.level]).toBe("very_rare");
    expect(sent.statistics[own.threshold]).toBe(veryRare[own.threshold]);
    expect(sent[other.level]).toBe(get[other.level]);
    expect(sent.statistics[other.threshold]).toBe(get.statistics[other.threshold]);
  });
});

test("42-200 a_typed_threshold_without_a_level_is_custom @issue-270", async ({ page }) => {
  const { state } = await openStatistics(page, { type: VIEWS.direction.type });
  await openAdvanced(page);
  const veryRare = levelOf("very_rare");
  await field(page, "alpha").fill(data.typed.alpha);
  await expect(checked(direction(page))).toHaveAccessibleName(/^Custom\b/);
  await expect(direction(page)).toContainText(data.typed.alpha);
  // a typed value equal to a level selects that level
  await field(page, "alpha").fill(String(veryRare.alpha));
  await expect(checked(direction(page))).toHaveAccessibleName(new RegExp(`^${veryRare.label}\\b`));
  // the other detector keeps its level
  await saveSettings(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0].direction_sensitivity_level).toBe("very_rare");
  expect(state.puts[0].dwell_sensitivity_level).toBe(get.dwell_sensitivity_level);
  expect(state.puts[0].statistics.dwell_percentile).toBe(get.statistics.dwell_percentile);
});

test("42-201 advanced_settings_have_a_field_and_ranges_per_editable_parameter @issue-270", async ({ page }) => {
  await eachView(page, {}, async (view) => {
    await openAdvanced(page);
    for (const key of shown(view, editable)) await expect(field(page, key)).toHaveCount(1);
    for (const key of shown(view, numeric)) {
      const text = await nearby(field(page, key));
      const bounds = ["min", "min_exclusive", "max", "max_exclusive", "recommended_min", "recommended_max"]
        .map((bound) => get.parameters[key][bound]).filter((value) => value !== undefined);
      for (const value of bounds) expect(text, `${key} shows ${value}`).toContain(String(value));
    }
  });
});

test("42-202 save_sends_the_settings_the_levels_and_the_loaded_version @issue-271", async ({ page }) => {
  const veryRare = levelOf("very_rare");
  // per view: an edit of its own detector and what it changes in the body
  const edits = {
    direction: {
      edit: () => field(page, "alpha").fill(data.typed.alpha),
      levels: { direction_sensitivity_level: "custom", dwell_sensitivity_level: get.dwell_sensitivity_level },
      statistics: { alpha: data.typed.no_level_value },
    },
    dwell: {
      edit: () => levelRadio(dwell(page), veryRare).check(),
      levels: { direction_sensitivity_level: get.direction_sensitivity_level, dwell_sensitivity_level: "very_rare" },
      statistics: { dwell_percentile: veryRare.dwell_percentile },
    },
  };
  await eachView(page, {}, async (view, { state, admin }) => {
    await openAdvanced(page);
    await edits[view].edit();
    const puts = state.puts.length;
    await saveSettings(page).click();
    await expect.poll(() => state.puts.length).toBe(puts + 1);
    expect(state.puts.at(-1)).toEqual({
      file_version: get.file_version,
      ...edits[view].levels,
      statistics: { ...get.statistics, ...edits[view].statistics },
    });
    // the statistics save is its own request
    expect(admin.puts).toEqual([]);
  });
});

test("42-203 a_saved_answer_shows_the_versions_and_warnings @issue-271", async ({ page }) => {
  await eachView(page, {}, async (view) => {
    await levelRadio(ownGroup(page, view), levelOf("very_rare")).check();
    await saveSettings(page).click();
    await expect(page.getByText(data.saved_put.config_versions[view])).toBeVisible();
    for (const warning of data.saved_put.warnings) await expect(page.getByText(warning)).toBeVisible();
  });
});

test("42-204 a_rejected_value_is_shown_at_its_field_and_kept @issue-271", async ({ page }) => {
  const { state } = await openStatistics(page, { type: VIEWS.direction.type });
  state.answer = { status: 422, body: data.invalid.answer };
  await openAdvanced(page);
  await field(page, "alpha").fill(data.invalid.alpha);
  await saveSettings(page).click();
  const alpha = field(page, "alpha");
  await expect(alpha).toHaveAttribute("aria-invalid", "true");
  await expect(alpha).toHaveAccessibleDescription(new RegExp(data.invalid.answer.detail[0].msg));
  await expect(alpha).toHaveValue(data.invalid.alpha);
});

test("42-205 a_version_conflict_offers_to_reload @issue-271", async ({ page }) => {
  const { state } = await openStatistics(page, { type: VIEWS.direction.type });
  state.answer = { status: 409, body: data.conflict };
  await levelRadio(direction(page), levelOf("very_rare")).check();
  await saveSettings(page).click();
  const reload = page.getByRole("button", { name: /reload/i });
  await expect(reload).toBeVisible();
  state.get = structuredClone(data.reloaded);
  const reads = state.gets;
  await reload.click();
  await openAdvanced(page);
  await expectValue(field(page, "alpha"), data.reloaded.statistics.alpha);
  await expectValue(field(page, "d_min"), data.reloaded.statistics.d_min);
  expect(state.gets).toBeGreaterThan(reads);
  expect(state.puts).toHaveLength(1);
});

test("42-206 a_save_for_an_unknown_camera_is_said @issue-271", async ({ page }) => {
  const { state } = await openStatistics(page);
  state.answer = { status: 404, body: data.unknown_camera };
  await levelRadio(dwell(page), levelOf("very_rare")).check();
  await saveSettings(page).click();
  await expect(page.getByText(/unknown/i)).toBeVisible();
});

test("46-121_api_labels_and_help_are_shown_for_every_statistical_setting @issue-510", async ({ page }) => {
  await openStatistics(page, { fixture: fr120, type: VIEWS.direction.type });
  await openAdvanced(page);
  const parameter = fr120.get.parameters.alpha;
  const field = page.getByLabel(parameter.label, { exact: true });
  await expect(field).toHaveAttribute("name", "alpha");
  await expectHelpFromInfoButton(page, parameter);

  const button = infoButton(page, parameter.label);
  await button.focus();
  await button.press("Enter");
  await expect(infoRegion(page, parameter.label)).toContainText(parameter.help);
  await button.press("Escape");
  await expect(infoRegion(page, parameter.label)).toHaveCount(0);
});

test("46-122_read_only_and_learning_settings_follow_api_metadata @issue-510", async ({ page }) => {
  await eachView(page, { fixture: fr120 }, async (view) => {
    await openAdvanced(page);
    for (const key of shown(view, ["k", "timezone"])) {
      const field = page.locator(`[name='${key}']`);
      await expect(field).toHaveValue(String(fr120.get.statistics[key]));
      await expect(field).not.toBeEditable();
      await expect(field.locator("..")).toContainText(fr120.get.parameters[key].label);
      await expectHelpFromInfoButton(page, fr120.get.parameters[key]);
    }
    for (const key of ["learning_enabled", "learning_window_days", "learning_update_minutes"]) {
      await expect(page.locator(`[name='${key}']`)).toBeEditable();
    }
    await expect(page.locator("[name='learning_settling_minutes']")).toHaveCount(0);
  });
});

test("46-123_learning_help_is_complete_and_save_preserves_the_statistics_payload @issue-510", async ({ page }) => {
  const { state } = await openStatistics(page, { fixture: fr120 });
  await openAdvanced(page);

  await expectHelpFromInfoButton(page, fr120.get.parameters.learning_enabled);
  await page.locator("[name='learning_enabled']").check();
  await page.locator("[name='learning_window_days']").fill("5");
  await page.locator("[name='learning_update_minutes']").fill("30");
  await saveSettings(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0]).toEqual({
    file_version: fr120.get.file_version,
    direction_sensitivity_level: fr120.get.direction_sensitivity_level,
    dwell_sensitivity_level: fr120.get.dwell_sensitivity_level,
    statistics: {
      ...fr120.get.statistics,
      learning_enabled: true,
      learning_window_days: 5,
      learning_update_minutes: 30,
    },
  });
  // the Long dwell view names its own version (#672)
  await expect(page.getByText(fr120.saved_put.config_versions.dwell)).toBeVisible();
});

async function openBaselineStatus(page, answers = {}, waitForResponse = true, type = "long_dwell") {
  const admin = await openAdmin(page);
  await page.route(/http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/baselines$/, async (route) => {
    const cameraId = route.request().url().match(/cameras\/(\d+)\/baselines$/)[1];
    const answer = answers[cameraId] ?? baselineStatus[`camera_${cameraId}`];
    if (answer?.hold) await answer.hold;
    return route.fulfill({
      status: answer?.status ?? 200,
      contentType: "application/json",
      headers: cors,
      body: JSON.stringify(answer?.body ?? { ...data.get, camera_id: Number(cameraId), ...answer }),
    });
  });
  await openEditor(page, type, "statistical");
  if (waitForResponse) await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();
  return admin;
}

const baselineRegion = (page) => page.getByRole("region", { name: /Baseline status/i });

test("46-243_learning_on_and_off_are_displayed @issue-512", async ({ page }) => {
  await openBaselineStatus(page);
  await expect(page.getByText(/Learning on/i)).toBeVisible();
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByText(/Learning off/i)).toBeVisible();
});

// Each feature in its own view (#672), in #674's words and time format (UTC
// in the tests).
test("46-244_each_baseline_shows_its_feature_sample_count_and_build_time @issue-512", async ({ page }) => {
  const lines = {
    direction: ["Statistical Wrong way", "42 tracks", "9 Nov 2026, 08:15"],
    dwell: ["Statistical Long dwell", "17 tracks", "9 Nov 2026, 09:45"],
  };
  for (const [index, view] of Object.keys(VIEWS).entries()) {
    if (index === 0) {
      await openBaselineStatus(page, {}, true, VIEWS[view].type);
    } else {
      await page.reload();
      await openEditor(page, VIEWS[view].type, "statistical");
    }
    for (const text of lines[view]) await expect(baselineRegion(page)).toContainText(text);
  }
});

test("46-245_camera_change_replaces_previous_baseline_summaries @issue-512", async ({ page }) => {
  await openBaselineStatus(page, {}, true, VIEWS.direction.type);
  const status = baselineRegion(page);
  await expect(status).toContainText("42");
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await openEditor(page, VIEWS.direction.type, "statistical");
  await expect(status).toContainText("8");
  await expect(status).not.toContainText("42");
  await expect(status).not.toContainText("dwell");
});

test("46-246_loading_error_and_empty_baseline_states_are_distinct @issue-512", async ({ page }) => {
  let release;
  const loading = new Promise((resolve) => { release = resolve; });
  const answers = { "1": { hold: loading, ...baselineStatus.loading } };
  await openBaselineStatus(page, answers, false);
  await expect(page.getByText(/Loading baseline/i)).toBeVisible();
  release();
  await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();

  // The same view must distinguish a failed result from an empty, successful result.
  answers["1"] = { status: 500, body: { detail: "baseline unavailable" } };
  await page.reload();
  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByText(/Baseline status not loaded/i)).toBeVisible();
  answers["1"] = { ...baselineStatus.empty };
  await page.reload();
  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByText(/No baseline data/i)).toBeVisible();
});

// Each feature in its own view (#672): its count, never the other's or a sum.
test("46-247_baselines_are_not_combined_across_features_or_cameras @issue-512", async ({ page }) => {
  const counts = { direction: "42", dwell: "17" };
  for (const [index, view] of Object.keys(VIEWS).entries()) {
    if (index === 0) {
      await openBaselineStatus(page, {}, true, VIEWS[view].type);
    } else {
      await page.reload();
      await openEditor(page, VIEWS[view].type, "statistical");
    }
    await expect(baselineRegion(page)).toContainText(counts[view]);
    await expect(baselineRegion(page)).not.toContainText("59");
  }
});

// FR-085 (#518): one warning per statistical detector whose baseline holds
// fewer than n_min tracks, with the n_min − n tracks it still needs. GET
// /statistics and GET /baselines (#527) are both built from the same
// baseline-warning.json entry, so the tests do not decide which route the UI
// reads n_min and the enabled flags from. answers[cameraId] is a fixture key,
// or { entry, statistics, baselines } where a route's value is { hold } (a
// promise) or { status, body }.
const warningData = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/baseline-warning.json"), "utf8"));
const FEATURES = ["direction", "dwell"];
const DETECTOR_LABELS = { direction: "Statistical direction", dwell: "Statistical Long dwell" };

const statisticsOf = (entry, cameraId) => ({
  ...structuredClone(data.get),
  camera_id: cameraId,
  statistics: { ...data.get.statistics, n_min: entry.n_min,
    direction_enabled: entry.direction.enabled, dwell_enabled: entry.dwell.enabled },
});

const baselinesOf = (entry, cameraId) => ({
  camera_id: cameraId,
  learning_enabled: true,
  n_min: entry.n_min,
  baselines: FEATURES.filter((feature) => entry[feature].n !== null).map((feature) => ({
    feature,
    detector_enabled: entry[feature].enabled,
    baseline_id: `fictional-${feature}-${cameraId}`,
    source: "learned",
    n: entry[feature].n,
    active: entry[feature].n >= entry.n_min,
    built_at: "2026-11-10T12:00:00Z",
    data_from: "2026-11-03T12:00:00Z",
    data_to: "2026-11-10T12:00:00Z",
    ...(feature === "dwell" ? { counts_by_hour: Array.from({ length: 24 }, (_, h) => (h === 12 ? entry.dwell.n : 0)) } : {}),
  })),
});

// requests.reads lists "<camera> <resource>" per GET; requests.open counts
// the requests not yet answered. type is the event whose Statistical view opens.
async function openWarnings(page, answers = {}, type = "long_dwell") {
  const requests = { reads: [], open: 0 };
  await openAdmin(page);
  await page.route(/http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/(statistics|baselines)$/, async (route) => {
    const request = route.request();
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { ...cors,
      "access-control-allow-methods": "GET, PUT", "access-control-allow-headers": "content-type" } });
    const [, camera, resource] = request.url().match(/cameras\/(\d+)\/(statistics|baselines)$/);
    if (request.method() === "GET") requests.reads.push(`${camera} ${resource}`);
    requests.open += 1;
    const cameraId = Number(camera);
    const given = answers[camera] ?? `camera_${camera}`;
    const answer = typeof given === "string" ? { entry: given } : given;
    const special = answer[resource];
    if (special?.hold) await special.hold;
    const entry = warningData[answer.entry ?? `camera_${camera}`];
    const body = special?.body ?? (resource === "statistics" ? statisticsOf(entry, cameraId) : baselinesOf(entry, cameraId));
    try {
      await route.fulfill({ status: special?.status ?? 200, contentType: "application/json", headers: cors,
        body: JSON.stringify(body) });
    } finally {
      requests.open -= 1;
    }
  });
  await openEditor(page, type, "statistical");
  return requests;
}

async function reopen(page, type = "long_dwell") {
  await page.reload();
  await openEditor(page, type, "statistical");
}

async function selectCamera(page, cameraId, type = "long_dwell") {
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption(cameraId);
  await openEditor(page, type, "statistical");
}

// The seam: one element per warned detector that names the detector and says
// it is not yet active, with "<count> more tracks" in the same element.
const warning = (page, feature) => page.getByText(new RegExp(`${DETECTOR_LABELS[feature]}.*not yet active`, "i"));
const anyWarning = (page) => page.getByText(/not yet active/i);

async function expectWarning(page, feature, needed) {
  await expect(warning(page, feature)).toHaveCount(1);
  await expect(warning(page, feature)).toContainText(new RegExp(`\\b${needed} more tracks?\\b`, "i"));
}

async function expectNoWarningOrCount(page) {
  await expect(anyWarning(page)).toHaveCount(0);
  await expect(page.getByText(/more tracks?\b/i)).toHaveCount(0);
  await expect(page.getByText(/\b0 tracks\b/i)).toHaveCount(0);
}

// Since #672 each warning shows in its own detector's view. eachWarningView
// opens the direction view, then the dwell view after a reload, and runs
// check(view) in each; the feature names are the view names.
async function eachWarningView(page, answers, check) {
  let requests;
  for (const view of Object.keys(VIEWS)) {
    if (requests) await reopen(page, VIEWS[view].type);
    else requests = await openWarnings(page, answers, VIEWS[view].type);
    await check(view, requests);
  }
}

// A view with no warning to wait for: its settings and baseline status are
// shown and every request is answered.
async function settled(page, view, requests) {
  await expect(ownGroup(page, view)).toBeVisible();
  await expect(baselineRegion(page)).toBeVisible();
  await expect.poll(() => requests.open).toBe(0);
}

test("46-371_below_n_min_warns_each_detector_with_the_tracks_needed @issue-518", async ({ page }) => {
  const needed = { direction: 12, dwell: 30 };
  await eachWarningView(page, { 1: "both_below" }, (view) => expectWarning(page, view, needed[view]));
});

// Each case keeps the other detector below n_min, so a warning is shown in
// that detector's view and the absence in this one is not only the missing feature.
test("46-372_equal_to_or_above_n_min_shows_no_warning @issue-518", async ({ page }) => {
  // The fast tests exercise equality and above-threshold cases for both
  // detectors. Keep the UI boundary case where the other detector warns.
  const requests = await openWarnings(page, { 1: "dwell_equal" }, VIEWS.direction.type);
  await expectWarning(page, "direction", 12);
  await reopen(page, VIEWS.dwell.type);
  await settled(page, "dwell", requests);
  await expect(warning(page, "dwell")).toHaveCount(0);
});

test("46-373_one_detector_is_warned_and_the_other_is_not @issue-518", async ({ page }) => {
  await eachWarningView(page, {}, async (view, requests) => {
    if (view === "direction") {
      await expectWarning(page, "direction", 12);
      await expect(anyWarning(page)).toHaveCount(1);
    } else {
      await settled(page, view, requests);
      await expect(warning(page, "dwell")).toHaveCount(0);
    }
  });
});

test("46-374_detector_without_baseline_needs_n_min_tracks @issue-518", async ({ page }) => {
  const needed = { direction: 12, dwell: 50 };
  await eachWarningView(page, { 1: "no_dwell_baseline" }, (view) => expectWarning(page, view, needed[view]));
});

test("46-375_switched_off_detector_shows_no_warning @issue-518", async ({ page }) => {
  await eachWarningView(page, { 1: "dwell_off" }, async (view, requests) => {
    if (view === "direction") {
      await expectWarning(page, "direction", 12);
      await expect(anyWarning(page)).toHaveCount(1);
    } else {
      await settled(page, view, requests);
      await expect(warning(page, "dwell")).toHaveCount(0);
    }
  });
});

// In the direction view, whose detector camera_1 warns.
test("46-376_loading_and_failed_loading_show_no_warning_or_count @issue-518", async ({ page }) => {
  const answers = {};
  const loadingText = { statistics: /Loading statistical settings/i, baselines: /Loading baseline status/i };
  const failedText = { statistics: /Statistical settings not loaded/i, baselines: /Baseline status not loaded/i };
  const type = VIEWS.direction.type;
  let opened = false;

  for (const resource of ["statistics", "baselines"]) {
    let release;
    const hold = new Promise((resolve) => { release = resolve; });
    answers[1] = { entry: "camera_1", [resource]: { hold } };
    if (opened) await reopen(page, type);
    else await openWarnings(page, answers, type);
    opened = true;
    await expect(page.getByText(loadingText[resource])).toBeVisible();
    await expectNoWarningOrCount(page);
    release();
    await expectWarning(page, "direction", 12);
  }

  for (const resource of ["statistics", "baselines"]) {
    answers[1] = { entry: "camera_1", [resource]: { status: 500, body: { detail: `${resource} unavailable` } } };
    await reopen(page, type);
    await expect(page.getByText(failedText[resource])).toBeVisible();
    await expectNoWarningOrCount(page);
  }
});

// camera_1 warns direction (12 more) and not dwell; camera_2 warns dwell (10
// more) and not direction.
test("46-377_camera_change_recalculates_from_the_new_camera_only @issue-518", async ({ page }) => {
  const answers = {};
  const requests = await openWarnings(page, answers, VIEWS.direction.type);
  await expectWarning(page, "direction", 12);
  await selectCamera(page, "2", VIEWS.direction.type);
  await settled(page, "direction", requests);
  await expect(warning(page, "direction")).toHaveCount(0);
  await expect(page.getByText(/\b12 more tracks?\b/i)).toHaveCount(0);

  await openEditor(page, VIEWS.dwell.type, "statistical");
  await expectWarning(page, "dwell", 10);

  // camera 1's answers arrive after camera 2 is selected: they must not replace camera 2's warnings
  let release;
  const hold = new Promise((resolve) => { release = resolve; });
  answers[1] = { entry: "camera_1", statistics: { hold }, baselines: { hold } };
  await selectCamera(page, "1", VIEWS.dwell.type);
  await selectCamera(page, "2", VIEWS.dwell.type);
  await expectWarning(page, "dwell", 10);
  release();
  await expect.poll(() => requests.open).toBe(0);
  await expectWarning(page, "dwell", 10);
  await expect(page.getByText(/\b12 more tracks?\b/i)).toHaveCount(0);
});

// #672 (FR-098): each statistical view shows only its own detector's
// settings, baseline and warning; shared and unknown settings show in both;
// a save still sends everything; each route is read once per camera.

// own settings show, the other view's own settings and their labels do not
async function expectOnlyOwnSettings(page, view) {
  const { parameters } = fr120.get;
  const other = VIEWS[otherView(view)];
  await openStatistics(page, { fixture: fr120, type: VIEWS[view].type });
  await expectOwnGroupOnly(page, view);
  await openAdvanced(page);
  for (const key of VIEWS[view].own) {
    const input = page.locator(`[name='${key}']`);
    await expect(input).toHaveCount(1);
    await expect(input.locator("..")).toContainText(parameters[key].label);
    if (!parameters[key].editable) await expect(input).not.toBeEditable();
  }
  for (const key of other.own) {
    await expect(page.locator(`[name='${key}']`)).toHaveCount(0);
    await expect(page.getByText(parameters[key].label, { exact: true })).toHaveCount(0);
  }
}

test("46-495 wrong_way_statistical_shows_only_the_direction_settings @issue-672", async ({ page }) => {
  await expectOnlyOwnSettings(page, "direction");
});

test("46-496 long_dwell_statistical_shows_only_the_dwell_settings @issue-672", async ({ page }) => {
  await expectOnlyOwnSettings(page, "dwell");
});

test("46-497 shared_and_unknown_settings_show_in_both_views @issue-672", async ({ page }) => {
  const fixture = withUnknown(fr120);
  await eachView(page, { fixture }, async (view) => {
    await expectOwnGroupOnly(page, view);
    await openAdvanced(page);
    for (const key of [...detectors.shared, detectors.unknown_parameter.key]) {
      const input = page.locator(`[name='${key}']`);
      await expect(input, `${key} in the ${view} view`).toHaveCount(1);
      await expect(input.locator("..")).toContainText(fixture.get.parameters[key].label);
    }
  });
});

test("46-498 save_sends_the_hidden_and_unknown_settings_as_loaded @issue-672", async ({ page }) => {
  const fixture = withUnknown(data);
  const veryRare = levelOf("very_rare");
  await eachView(page, { fixture }, async (view, { state }) => {
    const own = VIEWS[view];
    const other = VIEWS[otherView(view)];
    await expectOwnGroupOnly(page, view);
    await levelRadio(ownGroup(page, view), veryRare).check();
    const puts = state.puts.length;
    await saveSettings(page).click();
    await expect.poll(() => state.puts.length).toBe(puts + 1);
    expect(state.puts.at(-1)).toEqual({
      file_version: fixture.get.file_version,
      [own.level]: "very_rare",
      [other.level]: fixture.get[other.level],
      statistics: { ...fixture.get.statistics, [own.threshold]: veryRare[own.threshold] },
    });
  });
});

test("46-499 saved_message_names_only_the_shown_detectors_version @issue-672", async ({ page }) => {
  const { config_versions: versions } = data.saved_put;
  await eachView(page, {}, async (view) => {
    await saveSettings(page).click();
    const message = page.getByRole("status").filter({ hasText: versions[view] });
    await expect(message).toBeVisible();
    await expect(message).not.toContainText(versions[otherView(view)]);
    await expect(page.getByText(versions[otherView(view)])).toHaveCount(0);
  });
});

// both_below warns both detectors, so each view has the other's warning to leave out
test("46-500 baseline_status_and_warning_cover_only_the_shown_detector @issue-672", async ({ page }) => {
  const needed = { direction: 12, dwell: 30 };
  const baselineCount = { direction: warningData.both_below.direction.n, dwell: warningData.both_below.dwell.n };
  await eachWarningView(page, { 1: "both_below" }, async (view) => {
    const other = otherView(view);
    await expectWarning(page, view, needed[view]);
    // by track count, which #674's wording keeps
    await expect(baselineRegion(page)).toContainText(new RegExp(`\\b${baselineCount[view]} tracks\\b`));
    await expect(baselineRegion(page)).not.toContainText(new RegExp(`\\b${baselineCount[other]} tracks\\b`));
    await expect(warning(page, other)).toHaveCount(0);
  });
});

test("46-501 statistics_and_baselines_are_each_read_once_per_camera @issue-672", async ({ page }) => {
  const timesRead = (reads) => Object.fromEntries([...new Set(reads)].map((r) => [r, reads.filter((x) => x === r).length]));
  // camera 2 warns direction too, so both cameras have a warning to wait for:
  // settings, status and warning shown means every read has been answered
  const requests = await openWarnings(page, { 2: "both_below" }, VIEWS.direction.type);
  await expectWarning(page, "direction", 12);
  await settled(page, "direction", requests);
  expect(timesRead(requests.reads)).toEqual({ "1 statistics": 1, "1 baselines": 1 });

  await selectCamera(page, "2", VIEWS.direction.type);
  await expectWarning(page, "direction", 12);
  await settled(page, "direction", requests);
  expect(timesRead(requests.reads)).toEqual({ "1 statistics": 1, "1 baselines": 1, "2 statistics": 1, "2 baselines": 1 });
});

// #674 (FR-084): the baseline status in plain words, from every field GET
// /cameras/{id}/baselines returns (baseline-text.json), in the browser's time
// zone and the same format in every locale. Each view shows its own detector
// (#672). The warning (#518) is not part of the status.
const baselineText = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/baseline-text.json"), "utf8"));

async function openBaselineText(page, view) {
  await openAdmin(page);
  await page.route(/http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/(statistics|baselines)$/, (route) => {
    const body = route.request().url().endsWith("/baselines") ? baselineText.baselines : data.get;
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await openEditor(page, VIEWS[view].type, "statistical");
  await expect(baselineRegion(page)).toBeVisible();
}

// opens the direction view, then the dwell view after a reload
async function eachTextView(page, check) {
  for (const [index, view] of Object.keys(VIEWS).entries()) {
    if (index === 0) {
      await openBaselineText(page, view);
    } else {
      await page.reload();
      await openEditor(page, VIEWS[view].type, "statistical");
      await expect(baselineRegion(page)).toBeVisible();
    }
    await check(view, baselineText.expected[view]);
  }
}

test.describe("#674 readable baseline status", () => {
  test.use({ timezoneId: baselineText.timezone, locale: "sv-SE" });

  test("46-510 status_names_the_detector_as_the_ui_does @issue-674", async ({ page }) => {
    await eachTextView(page, async (view, expected) => {
      await expect(baselineRegion(page)).toContainText(expected.name);
      await expect(baselineRegion(page)).not.toContainText(`${view}:`);
    });
  });

  test("46-511 status_shows_the_state_count_and_source @issue-674", async ({ page }) => {
    await eachTextView(page, async (view, expected) => {
      const status = baselineRegion(page);
      await expect(status).toContainText(expected.count);
      await expect(status).toContainText(expected.source);
      if (expected.active) {
        await expect(status).toContainText(/\bactive\b/i);
        await expect(status).not.toContainText(/not active/i);
      } else {
        await expect(status).toContainText(/not active/i);
      }
      // the learning line stays
      await expect(page.getByText(/Learning on/i)).toBeVisible();
    });
  });

  test("46-512 times_use_one_format_in_the_browser_time_zone_in_every_locale @issue-674", async ({ page }) => {
    await eachTextView(page, async (view, expected) => {
      for (const time of [...(expected.period ?? []), expected.built]) {
        await expect(baselineRegion(page), `${time} in ${view}`).toContainText(time);
      }
    });
  });

  test("46-513 a_missing_data_period_is_left_out @issue-674", async ({ page }) => {
    const expected = baselineText.expected.dwell;
    await openBaselineText(page, "dwell");
    await expect(baselineRegion(page)).toContainText(expected.built);
    for (const time of expected.absent) await expect(baselineRegion(page)).not.toContainText(time);
  });
});

// #1111 (FR-102, FR-069, FR-120): the shown detector's switch
// (<detector>_enabled) and the camera's learning_enabled are the first
// controls of a statistical view, below the baseline status and above the
// sensitivity levels, while Advanced settings is closed. They are no longer
// listed under Advanced settings. Labels and help come from the API.
const SWITCH = { direction: "direction_enabled", dwell: "dwell_enabled" };
const LEARNING = "learning_enabled";
const advancedToggle = (page) => page.getByRole("button", { name: "Advanced settings", exact: true });

// the names of the page's form controls in document order
const controlNames = (page) => page.evaluate(() =>
  [...document.querySelectorAll("input, select, textarea")].map((el) => el.getAttribute("name")));

async function expectSwitchesOnTop(page, view) {
  const { parameters } = fr120.get;
  await expect(advancedToggle(page)).toHaveAttribute("aria-expanded", "false");
  for (const key of [SWITCH[view], LEARNING]) {
    const input = field(page, key);
    await expect(input, key).toBeVisible();
    await expect(input).toHaveAttribute("type", "checkbox");
    await expect(input).toBeChecked({ checked: fr120.get.statistics[key] });
    await expect(page.getByLabel(parameters[key].label, { exact: true })).toHaveAttribute("name", key);
    await expectHelpFromInfoButton(page, parameters[key]);
  }
  await expect(field(page, SWITCH[otherView(view)])).toHaveCount(0);
  await expect(page.getByText(parameters[SWITCH[otherView(view)]].label, { exact: true })).toHaveCount(0);
  // detector switch, then learning, then the first sensitivity level
  const names = await controlNames(page);
  const at = names.indexOf(SWITCH[view]);
  expect(at, "the detector switch is a control").toBeGreaterThanOrEqual(0);
  expect(names.slice(at, at + 3)).toEqual([SWITCH[view], LEARNING, VIEWS[view].level]);
  // below the baseline status, loaded or not (openStatistics does not answer /baselines)
  const status = await baselineRegion(page).or(page.getByText(/Baseline status not loaded/)).first().elementHandle();
  const below = await field(page, SWITCH[view]).evaluate(
    (el, region) => Boolean(region.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING), status);
  expect(below, "the detector switch is below the baseline status").toBe(true);
}

test("48-CT1-16 wrong_way_statistical_shows_its_switch_and_learning_on_top @issue-1111", async ({ page }) => {
  await openStatistics(page, { fixture: fr120, type: VIEWS.direction.type });
  await expectOwnGroupOnly(page, "direction");
  await expectSwitchesOnTop(page, "direction");
});

test("48-CT1-17 long_dwell_statistical_shows_its_switch_and_learning_on_top @issue-1111", async ({ page }) => {
  await openStatistics(page, { fixture: fr120, type: VIEWS.dwell.type });
  await expectOwnGroupOnly(page, "dwell");
  await expectSwitchesOnTop(page, "dwell");
});

test("48-CT1-18 changed_switches_are_unsaved_and_sent_with_the_settings @issue-1111", async ({ page }) => {
  const { statistics } = fr120.get;
  await eachView(page, { fixture: fr120 }, async (view, { state }) => {
    await expect(advancedToggle(page)).toHaveAttribute("aria-expanded", "false");
    await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
    for (const key of [SWITCH[view], LEARNING]) await field(page, key).click();
    await expect(unsavedLine(page, "Save settings")).toBeVisible();
    const puts = state.puts.length;
    await saveSettings(page).click();
    await expect.poll(() => state.puts.length).toBe(puts + 1);
    expect(state.puts.at(-1)).toEqual({
      file_version: fr120.get.file_version,
      direction_sensitivity_level: fr120.get.direction_sensitivity_level,
      dwell_sensitivity_level: fr120.get.dwell_sensitivity_level,
      statistics: { ...statistics, [SWITCH[view]]: !statistics[SWITCH[view]], [LEARNING]: !statistics[LEARNING] },
    });
  });
});

test("48-CT1-19 advanced_settings_no_longer_lists_the_switches @issue-1111", async ({ page }) => {
  await eachView(page, { fixture: fr120 }, async (view) => {
    await openAdvanced(page);
    await expect(advancedToggle(page)).toHaveAttribute("aria-expanded", "true");
    const advanced = page.locator(`#${await advancedToggle(page).getAttribute("aria-controls")}`);
    await expect(advanced).toBeVisible();
    for (const key of [...Object.values(SWITCH), LEARNING]) {
      await expect(advanced.locator(`[name='${key}']`), `${key} under Advanced settings`).toHaveCount(0);
    }
    for (const key of ["learning_window_days", "learning_update_minutes"]) {
      await expect(advanced.locator(`[name='${key}']`), key).toHaveCount(1);
    }
    for (const key of [SWITCH[view], LEARNING]) await expect(field(page, key), key).toHaveCount(1);
  });
});
