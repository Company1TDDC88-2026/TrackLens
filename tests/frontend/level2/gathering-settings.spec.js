import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { bundle, bundleGuards, cancelThenConfirm, confirmation, editFrameSetting, openFrameAdmin, saveFrameSettings } from "../readiness-admin-helpers.js";
import { root } from "../setup.js";
import { openAdmin } from "../admin-helpers.js";

const fixture = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/gathering_editor_saved.json"),
  "utf8",
));
const pageState = new WeakMap();

test.beforeEach(async ({ page }) => {
  const state = { errors: [], failedRequests: [] };
  pageState.set(page, state);
  page.on("pageerror", (error) => state.errors.push(error.message));
  page.on("requestfailed", (request) => state.failedRequests.push(request.url()));
});

test.afterEach(async ({ page }, testInfo) => {
  const state = pageState.get(page);
  if (state.errors.length || state.failedRequests.length || testInfo.status === "timedOut") {
    test.fail(false, "Runtime/network errors and test timeouts are not accepted #886 TDD failures");
  }
  expect(state.errors).toEqual([]);
  expect(state.failedRequests).toEqual([]);
});

test("47-CT4-5 test_47_ct4_5_gathering_editor_displays_saved_api_values @issue-886", async ({ page }) => {
  const response = fixture.get;
  const state = await openAdmin(page, { gathering: response });
  // Establish a working Admin page before enabling the expected feature failure.
  await expect(page).toHaveURL(/#\/admin$/);
  await expect(page.getByRole("combobox", { name: "Camera", exact: true })).toHaveValue(String(response.camera_id));
  await expect(page.getByRole("radio", { name: "Wrong way", exact: true })).toBeChecked();

  const gathering = page.getByRole("radio", { name: "Gathering", exact: true });
  await expect(gathering).toBeVisible();
  await gathering.check();
  await expect.poll(() => state.gets.filter((get) => get.type === "gathering" && get.camera === response.camera_id).length)
    .toBeGreaterThan(0);

  const editor = page.getByRole("region", { name: "Rule editor", exact: true });
  await expect(editor.getByRole("checkbox", { name: response.parameters.enabled.label, exact: true })).toBeChecked();
  const selectedLevel = response.levels.find((level) => level.level === response.sensitivity_level);
  const sensitivity = editor.getByRole("radio", { name: new RegExp(`^${selectedLevel.label}\\b`) });
  await expect(sensitivity).toBeChecked();

  await editor.getByRole("button", { name: "Advanced settings", exact: true }).click();
  for (const key of ["r_gather", "t_confirm", "n_min_group", "learning_window_days"]) {
    const field = editor.getByRole("spinbutton", { name: response.parameters[key].label, exact: true });
    await expect(field).toBeVisible();
    await expect(field).toHaveValue(String(response[key]));
  }
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

const usability = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/gathering-usability.json"), "utf8",
));
const preview = (page, camera) => page.getByRole("img", { name: `Camera ${camera} still`, exact: true });
const save = (editor) => editor.getByRole("button", { name: "Save settings", exact: true });

async function openGathering(page, { missingCamera } = {}) {
  const first = structuredClone(fixture.get);
  first.parameters.enabled.label = usability.activation_label;
  Object.assign(first.parameters.gathering_percentile, {
    label: "Gathering sensitivity", help: usability.sensitivity_help,
  });
  const second = { ...structuredClone(first), camera_id: 2, r_gather: usability.other_radius, version: "camera-2" };
  const state = await openAdmin(page, { gathering: first, "2:gathering": second });
  await page.route("**/cameras/*/snapshot", async (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    if (camera === missingCamera) {
      await route.fulfill({ status: 404, body: "" });
    } else {
      await route.fulfill({ path: path.join(root, "tests/data/mocks_data/ui/fictional-camera.jpg") });
    }
  });
  // The real API answers the baseline status; without it the editor shows a
  // "Baseline status not loaded" alert beside the save alerts checked below.
  await page.route("**/cameras/*/baselines", (route) => route.fulfill({
    headers: { "access-control-allow-origin": "*" }, json: { baselines: [] },
  }));
  // Preserve GET metadata in the save response, as the real settings API does.
  await page.route("**/cameras/*/rules/gathering", async (route) => {
    const request = route.request();
    if (request.method() !== "PUT") return route.fallback();
    const body = request.postDataJSON();
    const camera = Number(new URL(request.url()).pathname.split("/")[2]);
    const key = camera === 1 ? "gathering" : "2:gathering";
    state.puts.push({ type: "gathering", camera, body });
    const invalid = body.gathering_percentile <= 0;
    if (!invalid) state.saved[key] = { ...state.saved[key], ...body, version: "saved-v2" };
    await route.fulfill({
      status: invalid ? 422 : 200,
      headers: { "access-control-allow-origin": "*" },
      json: invalid ? { errors: [{ field: "gathering_percentile", message: "Must be greater than 0" }] }
        : { ...state.saved[key], warnings: [] },
    });
  });
  await page.reload();
  await page.getByRole("radio", { name: "Gathering", exact: true }).check();
  const editor = page.getByRole("region", { name: "Rule editor", exact: true });
  await expect(editor.getByRole("heading", { name: "Gathering settings" })).toBeVisible();
  return { state, editor };
}

async function advanced(editor) {
  const toggle = editor.getByRole("button", { name: "Advanced settings", exact: true });
  if (await toggle.getAttribute("aria-expanded") === "false") await toggle.click();
  return editor.getByRole("spinbutton", { name: "Gathering radius", exact: true });
}

function radiusShape(image) {
  return image.locator("..").locator("svg :is(circle, ellipse)");
}

async function expectRadius(image, radius) {
  const shape = radiusShape(image);
  await expect(shape, "Gathering radius is drawn over the selected camera still").toBeVisible();
  const imageBounds = await image.boundingBox();
  const bounds = await shape.boundingBox();
  expect(imageBounds.width).not.toBe(imageBounds.height);
  expect(bounds.width / imageBounds.width).toBeCloseTo(2 * radius, 2);
  expect(bounds.height / imageBounds.height).toBeCloseTo(2 * radius, 2);
  return {
    x: bounds.x + bounds.width / 2 - imageBounds.x,
    y: bounds.y + bounds.height / 2 - imageBounds.y,
  };
}

test("48-CT4-2 test_48_ct4_2_gathering_enable_saves_and_reloads @issue-1005", async ({ page }) => {
  const { state, editor } = await openGathering(page);
  const enable = editor.getByRole("checkbox", { name: usability.activation_label, exact: true });
  await expect(enable).toBeChecked();
  await enable.uncheck();
  await save(editor).click();
  await expect(editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  expect(state.puts).toEqual([expect.objectContaining({ camera: 1, body: expect.objectContaining({ enabled: false, version: fixture.get.version }) })]);
  await page.reload();
  await page.getByRole("radio", { name: "Gathering", exact: true }).check();
  await expect(enable).not.toBeChecked();
});

test("48-CT4-3 test_48_ct4_3_gathering_radius_uses_normalized_draft_geometry @issue-1005", async ({ page }) => {
  const { state, editor } = await openGathering(page);
  const image = preview(page, 1);
  await expect(image).toBeVisible();
  const input = await advanced(editor);
  await expect(input).toHaveValue(String(fixture.get.r_gather));
  const centre = await expectRadius(image, fixture.get.r_gather);
  await input.fill(usability.draft_radius);
  const moved = await expectRadius(image, Number(usability.draft_radius));
  expect(moved.x).toBeCloseTo(centre.x, 1);
  expect(moved.y).toBeCloseTo(centre.y, 1);
  expect(state.puts).toEqual([]);
});

test("48-CT4-4 test_48_ct4_4_gathering_radius_handles_preview_states [invalid and camera switch] @issue-1005", async ({ page }) => {
  const { state, editor } = await openGathering(page);
  const input = await advanced(editor);
  const image = preview(page, 1);
  await expect(image).toBeVisible();
  await input.fill("");
  await expect(input).toHaveValue("");
  await expect(radiusShape(image)).toHaveCount(0);
  await input.fill("-0.1");
  await expect(radiusShape(image)).toHaveCount(0);
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  const switchCamera = page.getByRole("alertdialog").filter({ hasText: "Switch camera?" });
  await switchCamera.getByRole("button", { name: "Switch camera", exact: true }).click();
  await expect.poll(() => state.gets.some(({ camera, type }) => camera === 2 && type === "gathering")).toBe(true);
  await advanced(editor);
  await expect(input).toHaveValue(String(usability.other_radius));
  await expectRadius(preview(page, 2), usability.other_radius);
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("1");
  await advanced(editor);
  await expect(input).toHaveValue(String(fixture.get.r_gather));
  await expectRadius(image, fixture.get.r_gather);
  expect(state.puts).toEqual([]);
});

test("48-CT4-4 test_48_ct4_4_gathering_radius_handles_preview_states [no image] @issue-1005", async ({ page }) => {
  const { state, editor } = await openGathering(page, { missingCamera: 1 });
  const input = await advanced(editor);
  await input.fill(usability.draft_radius);
  await expect(input).toHaveValue(usability.draft_radius);
  expect(state.puts).toEqual([]);
  await expect(preview(page, 1)).toHaveCount(0);
  await expect(page.getByText(/(?:camera image|radius preview).*(?:unavailable|could not be loaded)/i)).toBeVisible();
  await expect(radiusShape(preview(page, 1))).toHaveCount(0);
});

test("48-CT4-5 test_48_ct4_5_gathering_sensitivity_shows_api_help @issue-1005", async ({ page }) => {
  const { editor } = await openGathering(page);
  const name = "About Gathering sensitivity";
  await editor.getByRole("button", { name, exact: true }).click();
  await expect(editor.getByRole("region", { name, exact: true })).toHaveText(usability.sensitivity_help);
});

test("48-CT4-6 test_48_ct4_6_gathering_can_return_from_preset_to_custom @issue-1005", async ({ page }) => {
  const { state, editor } = await openGathering(page);
  const rare = editor.getByRole("radio", { name: /^Rare$/ });
  const custom = editor.getByRole("radio", { name: /^Custom\b/ });
  await rare.check();
  await expect(rare).toBeChecked();
  await custom.click();
  await expect(custom, "Custom is selectable after a preset").toBeChecked();
  await advanced(editor);
  const percentile = editor.getByRole("spinbutton", { name: "Gathering sensitivity", exact: true });
  await percentile.fill("0");
  await save(editor).click();
  // The editor shows a 422 message at its field, as since #886.
  await expect(editor.getByRole("alert")).toContainText("Settings not saved");
  await expect(editor.getByText("Must be greater than 0", { exact: true })).toBeVisible();
  await percentile.fill(usability.custom_percentile);
  await save(editor).click();
  await expect(editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  expect(state.puts.at(-1).body).toMatchObject({
    sensitivity_level: "custom", gathering_percentile: Number(usability.custom_percentile),
  });
  await page.reload();
  await page.getByRole("radio", { name: "Gathering", exact: true }).check();
  await expect(custom).toBeChecked();
  await advanced(editor);
  await expect(percentile).toHaveValue(usability.custom_percentile);
});

test.describe("Bundle C Gathering warnings", () => {
  bundleGuards(test);
  for (const [name, value] of Object.entries(bundle.gathering_changes)) {
    test(`48-CT4-162 test_48_ct4_162_gathering_sample_change_cancel_and_confirm [${name}] @issue-1223`, async ({ page }) => {
      const subject = await openFrameAdmin(page, "gathering");
      await cancelThenConfirm(subject, { [name]: value }, { restart: true });
      await expect(subject.editor).not.toContainText(/Saving these changes rebuilds/i);
    });
  }
  test("48-CT4-164 test_48_ct4_164_gathering_shorter_window_warns_before_save @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering");
    await cancelThenConfirm(subject, { learning_window_days: bundle.window.shorter }, { prune: true });
  });
  test("48-CT4-166 test_48_ct4_166_gathering_combined_change_has_one_confirmation @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering");
    await cancelThenConfirm(subject, { r_gather: bundle.gathering_changes.r_gather, learning_window_days: bundle.window.shorter }, { restart: true, prune: true });
  });
  for (const [name, value] of Object.entries(bundle.gathering_preserving)) {
    test(`48-CT4-168 test_48_ct4_168_gathering_preserving_changes_need_no_confirmation [${name}] @issue-1223`, async ({ page }) => {
      const subject = await openFrameAdmin(page, "gathering");
      await editFrameSetting(subject, name, value);
      await saveFrameSettings(subject);
      await expect.poll(() => subject.state.puts.length).toBe(1);
      await expect(confirmation(page)).toHaveCount(0);
      const expectedValue = name === "sensitivity_level"
        ? subject.settings.levels.find((level) => level.level === value).gathering_percentile : value;
      const key = name === "sensitivity_level" ? "gathering_percentile" : name;
      expect(subject.state.puts[0].body[key]).toEqual(expectedValue);
      // The editor carries t_gap, which has no control, and n_min_baseline
      // unless it is the setting changed (#1245).
      expect(subject.state.puts[0].body).toMatchObject({
        t_gap: subject.settings.t_gap,
        n_min_baseline: name === "n_min_baseline" ? value : subject.settings.n_min_baseline,
      });
    });
  }
  test("48-CT4-170 test_48_ct4_170_gathering_frozen_settings_and_reenable_confirmation @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering", { learningEnabled: false });
    for (const name of bundle.gathering_locked) {
      const field = subject.editor.getByLabel(subject.settings.parameters[name].label, { exact: true });
      await expect(field).toHaveCount(1);
      await expect(field).toBeDisabled();
    }
    await editFrameSetting(subject, "learning_enabled", true);
    for (const name of bundle.gathering_locked) {
      await expect(subject.editor.getByLabel(subject.settings.parameters[name].label, { exact: true })).toBeEditable();
    }
    await cancelThenConfirm(subject, { r_gather: bundle.gathering_changes.r_gather }, { restart: true });
    expect(subject.state.puts[0].body.learning_enabled).toBe(true);
  });
  test("48-CT4-171 test_48_ct4_171_gathering_timezone_saves_after_confirmation @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "gathering");
    await cancelThenConfirm(subject, { timezone: bundle.gathering_changes.timezone }, { restart: true });
  });
});
