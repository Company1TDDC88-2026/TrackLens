import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin } from "../admin-helpers.js";

const mockData = (name) => JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui", name), "utf8",
));
const data = mockData("gathering-learning.json");
const readiness = mockData("gathering-readiness.json");
const cameraSelect = (page) => page.getByRole("combobox", { name: "Camera", exact: true });
const save = (editor) => editor.getByRole("button", { name: "Save settings", exact: true });
const toggle = (editor) => editor.getByRole("checkbox", { name: data.parameter.label, exact: true });

const pageErrors = new WeakMap();
test.beforeEach(async ({ page }) => {
  const errors = [];
  pageErrors.set(page, errors);
  page.on("pageerror", (error) => errors.push(error.message));
});
test.afterEach(async ({ page }, info) => {
  const errors = pageErrors.get(page);
  if (errors.length || info.status === "timedOut" || info.errors.some(
    (error) => /strict mode violation|TypeError|ReferenceError|ENOENT/.test(error.message ?? ""),
  )) {
    test.fail(false, "fixture and runtime errors are not #1014 expected failures");
  }
  expect(errors).toEqual([]);
});

async function openGathering(page, { learning, conflict = false, ready = false }) {
  const first = structuredClone(readiness.settings);
  first.learning_enabled = learning;
  first.parameters.learning_enabled = data.parameter;
  for (const [name, label] of Object.entries(data.editable)) first.parameters[name].label = label;
  const second = { ...structuredClone(first), camera_id: 2, version: "camera-2", learning_enabled: true };
  const state = await openAdmin(page, { gathering: first, "2:gathering": second });
  await page.route("**/cameras/*/baselines", async (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    const saved = state.saved[camera === 1 ? "gathering" : "2:gathering"];
    const baselines = ready
      ? [{ ...readiness.status.baselines[0], ...readiness.ready_status.baselines[0] }]
      : readiness.status.baselines;
    await route.fulfill({
      headers: { "access-control-allow-origin": "*" },
      json: { ...readiness.status, baselines, camera_id: camera, learning_enabled: saved.learning_enabled },
    });
  });
  await page.route("**/cameras/1/rules/gathering", async (route) => {
    if (route.request().method() !== "PUT") return route.fallback();
    const body = route.request().postDataJSON();
    state.puts.push({ type: "gathering", camera: 1, body });
    if (conflict && state.puts.length === 1) {
      state.saved.gathering.version = "outside-save";
      await route.fulfill({
        status: 409, headers: { "access-control-allow-origin": "*" },
        json: { error: "version_conflict", current_version: "outside-save" },
      });
      return;
    }
    state.saved.gathering = { ...state.saved.gathering, ...body, version: "after-save" };
    await route.fulfill({
      headers: { "access-control-allow-origin": "*" },
      json: { ...state.saved.gathering, warnings: [] },
    });
  });
  await page.getByRole("radio", { name: "Gathering", exact: true }).check();
  const editor = page.getByRole("region", { name: "Rule editor", exact: true });
  await expect(editor.getByRole("heading", { name: "Gathering settings", exact: true })).toBeVisible();
  await editor.getByRole("button", { name: "Advanced settings", exact: true }).click();
  await expect(editor.getByRole("spinbutton", { name: "Gathering radius", exact: true })).toBeVisible();
  return { editor, state };
}

for (const conflict of [false, true]) {
  test(`48-CT4-21 test_48_ct4_21_gathering_learning_save_and_camera_readback ${conflict ? "with conflict" : ""} @issue-1014`, async ({ page }) => {
    const { editor, state } = await openGathering(page, { learning: true, conflict });
    const learning = toggle(editor);
    await expect(learning).toBeVisible();
    await expect(learning).toBeChecked();
    await editor.getByRole("button", { name: "About Enable learning", exact: true }).click();
    await expect(editor.getByRole("region", { name: "About Enable learning", exact: true })).toHaveText(data.parameter.help);
    await learning.uncheck();
    await expect(editor.getByText(data.insufficient_message, { exact: true })).toHaveCount(0);
    expect(state.puts).toEqual([]);
    await save(editor).click();
    if (conflict) {
      const reload = editor.getByRole("button", { name: "Reload saved settings", exact: true });
      await expect(reload).toBeVisible();
      await reload.click();
      await expect(learning).toBeChecked();
      await learning.uncheck();
      await save(editor).click();
      expect(state.puts.at(-1).body.version).toBe("outside-save");
    }
    await expect(editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
    expect(state.puts.at(-1).body.learning_enabled).toBe(false);
    await expect(editor.getByText(data.insufficient_message, { exact: true })).toBeVisible();
    await cameraSelect(page).selectOption("2");
    await editor.getByRole("button", { name: "Advanced settings", exact: true }).click();
    await expect(learning).toBeChecked();
    await cameraSelect(page).selectOption("1");
    await editor.getByRole("button", { name: "Advanced settings", exact: true }).click();
    await expect(learning).toBeVisible();
    await expect(learning).not.toBeChecked();
  });
}

test("48-CT4-22 test_48_ct4_22_gathering_learning_locks_and_unlocks_only_baseline_settings @issue-1014", async ({ page }) => {
  const { editor, state } = await openGathering(page, { learning: false });
  const learning = toggle(editor);
  await expect(learning).toBeVisible();
  await expect(learning).not.toBeChecked();
  const fields = Object.entries(data.editable).filter(([name]) => !["timezone", "n_min_group"].includes(name)).map(([, label]) => label);
  if (await editor.getByLabel(data.editable.timezone, { exact: true }).count()) fields.push(data.editable.timezone);
  for (const label of fields) {
    const field = editor.getByLabel(label, { exact: true });
    await expect(field).toBeVisible();
    await expect(field).toBeDisabled();
    await expect(field).not.toHaveValue("");
  }
  await expect(editor.getByText(data.locked_message, { exact: true })).toBeVisible();
  const minimum = editor.getByLabel(data.editable.n_min_group, { exact: true });
  await expect(minimum).toBeEditable();
  await minimum.fill(String(data.minimum));
  await save(editor).click();
  await expect(editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  expect(state.puts).toEqual([expect.objectContaining({
    camera: 1, body: expect.objectContaining({ learning_enabled: false, n_min_group: data.minimum }),
  })]);
  state.puts.length = 0;
  const activation = editor.getByRole("checkbox", { name: /^(Enable|Gathering detection|Gathering enabled)$/ });
  const sensitivity = editor.getByRole("spinbutton", { name: /Gathering sensitivity|Gathering percentile/ });
  await expect(activation).toBeEnabled();
  await expect(sensitivity).toBeEditable();
  await learning.check();
  for (const label of fields) {
    await expect(editor.getByLabel(label, { exact: true })).toBeEnabled();
  }
  await sensitivity.fill(data.percentile);
  const explanation = editor.getByText(data.rebuild_message, { exact: true });
  await expect(explanation).toHaveCount(0);
  const radius = editor.getByRole("spinbutton", { name: "Gathering radius", exact: true });
  await radius.fill(data.radius);
  await expect(explanation).toHaveCount(0);
  await learning.uncheck();
  await expect(radius).toHaveValue(data.radius);
  await expect(editor.getByText(/restore.*(edit|change)|enable learning before saving/i)).toBeVisible();
  if (await save(editor).isEnabled()) await save(editor).click();
  await expect(radius).toHaveValue(data.radius);
  expect(state.puts).toEqual([]);
  await learning.check();
  await save(editor).click();
  const confirmation = page.getByRole("alertdialog");
  await expect(confirmation).toContainText(/Learning starts again from empty for Camera 1/);
  expect(state.puts).toEqual([]);
  await confirmation.getByRole("button", { name: "Save settings", exact: true }).click();
  await expect(editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  expect(state.puts).toEqual([expect.objectContaining({
    camera: 1, body: expect.objectContaining({ learning_enabled: true, r_gather: Number(data.radius) }),
  })]);
});

test("48-CT4-21 test_48_ct4_21_gathering_learning_save_and_camera_readback [frozen period] @issue-1014", async ({ page }) => {
  const { editor } = await openGathering(page, { learning: false, ready: true });
  const baseline = editor.getByRole("region", { name: "Baseline status", exact: true });
  const interval = readiness.status.baselines[0];
  const format = new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  });
  for (const time of [interval.data_from, interval.data_to]) {
    await expect(baseline).toContainText(format.format(new Date(time)));
  }
  await expect(baseline).toContainText(/Gathering is active|\bready\b/i);
  await expect(baseline).toContainText(/frozen/i);
  await expect(baseline).not.toContainText(data.insufficient_message);
});
