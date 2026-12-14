import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root } from "./setup.js";
import { openAdmin } from "./admin-helpers.js";
import { settingsResponse } from "./scatter-helpers.js";

const read = (name) => JSON.parse(fs.readFileSync(path.join(root, name), "utf8"));
export const bundle = read("tests/data/samples_data/ct4/readiness_admin.json");
export const expected = read("tests/data/expected_results/ct4/readiness_admin.json");
const gathering = read("tests/data/mocks_data/ui/gathering-readiness.json");
const learning = read("tests/data/mocks_data/ui/gathering-learning.json");
const cors = { "access-control-allow-origin": "*" };

// Expected failures are only assertion failures after a healthy Admin load.
// Missing packages, bad fixtures, runtime/network errors and total test
// timeouts must still fail the run rather than masquerading as feature gaps.
export function bundleGuards(test) {
  const pages = new WeakMap();
  test.beforeEach(async ({ page }) => {
    const errors = [];
    pages.set(page, errors);
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("requestfailed", (request) => errors.push(request.url()));
  });
  test.afterEach(async ({ page }, info) => {
    const errors = pages.get(page);
    if (errors.length || info.status === "timedOut" || info.errors.some(
      (error) => /strict mode violation|TypeError|ReferenceError|ENOENT|SyntaxError/.test(error.message ?? ""),
    )) test.fail(false, "Runtime, fixture and timeout errors are not expected feature failures");
    expect(errors).toEqual([]);
  });
}

export async function openFrameAdmin(page, event, { ready = false, learningEnabled = true } = {}) {
  await page.clock.setFixedTime(new Date(bundle.now));
  const first = event === "gathering"
    ? { ...structuredClone(gathering.settings), learning_enabled: learningEnabled }
    : settingsResponse(bundle.camera_id, { version: "fictional-bundle-c-saved", enabled: true });
  first.n_min_baseline = bundle.n_min_baseline;
  first.learning_window_days = bundle.window.saved;
  first.parameters.timezone.editable = true;
  if (event === "gathering") first.parameters.learning_enabled = learning.parameter;
  const second = { ...structuredClone(first), camera_id: bundle.other_camera_id, version: "fictional-bundle-c-other" };
  const state = await openAdmin(page, { [event]: first, [`${bundle.other_camera_id}:${event}`]: second });
  state.ready = ready;
  state.baselineRequests = [];
  state.distributionRequests = [];
  await page.route("**/cameras/*/baselines", async (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    const values = state.ready ? expected.lowered : expected.filtered;
    const counts = Array(24).fill(0);
    counts[bundle.hour] = values.n;
    state.baselineRequests.push(camera);
    await route.fulfill({ headers: cors, json: {
      camera_id: camera, learning_enabled: learningEnabled,
      baselines: [{
        ...structuredClone(gathering.status.baselines[0]), ...values,
        feature: event === "gathering" ? event : "scatter_size", input: "frame",
        baseline_id: bundle.baseline_id, timezone: bundle.timezone,
        hour_of_day: bundle.hour, counts_by_hour: counts,
      }],
    } });
  });
  await page.route("**/cameras/*/baselines/gathering/distribution?*", async (route) => {
    state.distributionRequests.push(Object.fromEntries(new URL(route.request().url()).searchParams));
    await route.fulfill({ headers: cors, json: { baseline_id: bundle.baseline_id, ...expected.distribution } });
  });
  await page.route(`**/cameras/*/rules/${event}`, async (route) => {
    const request = route.request();
    if (request.method() !== "PUT") return route.fallback();
    const camera = Number(new URL(request.url()).pathname.split("/")[2]);
    const key = camera === bundle.camera_id ? event : `${camera}:${event}`;
    const body = request.postDataJSON();
    state.puts.push({ type: event, camera, body });
    state.saved[key] = { ...state.saved[key], ...body, version: `fictional-bundle-c-${state.puts.length}` };
    await route.fulfill({ headers: cors, json: { ...state.saved[key], warnings: [] } });
  });
  // A working page, editor and saved metadata are prerequisites, not xfail.
  await expect(page.getByRole("radio", { name: "Wrong way", exact: true })).toBeChecked();
  await page.getByRole("radio", { name: event === "gathering" ? "Gathering" : "Sudden scatter", exact: true }).check();
  const editor = page.getByRole("region", { name: "Rule editor", exact: true });
  await expect(editor.getByRole("heading", { name: `${event === "gathering" ? "Gathering" : "Sudden scatter"} settings`, exact: true })).toBeVisible();
  await editor.getByRole("button", { name: "Advanced settings", exact: true }).click();
  return { editor, state, settings: first, event, page };
}

export const saveFrameSettings = (subject) => subject.editor.getByRole("button", { name: "Save settings", exact: true }).click();
export const confirmation = (page) => page.getByRole("alertdialog");

export async function editFrameSetting(subject, name, value) {
  if (name === "sensitivity_level") {
    const level = subject.settings.levels.find((item) => item.level === value);
    await subject.editor.getByRole("radio", { name: level.label, exact: true }).check();
    return;
  }
  const label = subject.settings.parameters[name].label;
  const field = subject.editor.getByLabel(label, { exact: true });
  await expect(field, `${name} is an editable Admin setting`).toHaveCount(1);
  if (typeof value === "boolean") await field.setChecked(value);
  else {
    await expect(field).toBeEditable();
    await field.fill(String(value));
  }
}

export async function expectSaveConfirmation(subject, { restart = false, prune = false } = {}) {
  const dialog = confirmation(subject.page);
  await expect(dialog).toHaveCount(1);
  await expect(dialog).toBeVisible();
  if (restart) {
    await expect(dialog).toContainText(new RegExp(bundle.restart_text, "is"));
    await expect(dialog).toContainText(new RegExp(bundle.empty_text, "i"));
    await expect(dialog).toContainText(/camera/i);
  }
  if (prune) await expect(dialog).toContainText(new RegExp(bundle.delete_text, "is"));
  expect(subject.state.puts).toEqual([]);
  return dialog;
}

export async function confirmFrameSave(subject, dialog) {
  // ConfirmDialog has exactly Cancel and its action button. The requirement
  // fixes the consequences, not the action button's wording.
  await dialog.getByRole("button").filter({ hasNotText: /^Cancel$/ }).click();
  await expect.poll(() => subject.state.puts.length).toBe(1);
  await expect(dialog).toHaveCount(0);
  await expect(subject.editor.getByRole("status").filter({ hasText: "Settings saved." })).toBeVisible();
  expect(subject.state.puts[0]).toMatchObject({ camera: bundle.camera_id, type: subject.event });
}

export async function cancelThenConfirm(subject, changes, consequences) {
  for (const [name, value] of Object.entries(changes)) await editFrameSetting(subject, name, value);
  await saveFrameSettings(subject);
  const dialog = await expectSaveConfirmation(subject, consequences);
  await dialog.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(subject.state.puts).toEqual([]);
  for (const [name, value] of Object.entries(changes)) {
    const field = subject.editor.getByLabel(subject.settings.parameters[name].label, { exact: true });
    await expect(field).toHaveValue(String(value));
    expect(subject.state.saved[subject.event][name]).toEqual(subject.settings[name]);
  }
  await saveFrameSettings(subject);
  await expectSaveConfirmation(subject, consequences);
  await confirmFrameSave(subject, dialog);
  expect(subject.state.puts[0].body).toMatchObject({ ...changes, version: subject.settings.version });
}
