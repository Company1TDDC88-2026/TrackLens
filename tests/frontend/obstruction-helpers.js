import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root } from "./setup.js";
import { openAdmin, pill } from "./admin-helpers.js";

// #1166 (FR-205 to FR-207, FR-211): the Camera obstruction editor in Admin,
// test issue #1184. Admin -> "Camera obstruction" -> "Statistical" (its only
// method) shows, in the "Rule editor" region, Enabled and K as inputs and W
// and A_min as values; "Advanced settings" (aria-expanded) holds the inputs
// for W, A_min, lower percentile and N_activity. Each input is named by its
// label and has an (i) "About <label>". "Save settings" saves; "Reset
// baseline" resets the camera's baseline.
//
// The API of #1170, decided in the tester session as Gathering's (#883) and
// Sudden scatter's (#1142): GET /cameras/{id}/rules/camera_obstruction
// answers the flat settings with camera_id, version, saved and the screen's
// parameters table {label, help, default, min, max}; for a camera with
// nothing saved, the defaults with enabled false, saved false and version
// null. A PUT sends the whole configuration: version (null when unsaved) and
// every setting, timezone and baseline_reset included. Reset baseline (#1169)
// is a PUT of the saved settings, the saved enabled and the current version
// with a new non-null baseline_reset; after its 200 the editor reads GET
// /cameras/{id}/baselines again. DELETE answers 204 and the camera is unsaved
// again.
//
// openObstruction's state is openAdmin's, plus obstruction (camera -> its
// saved file or null), baselines (camera -> GET /baselines answer) and
// baselineReads (the cameras read). answer and hold work for
// camera_obstruction as in openAdmin.
const read = (name) => JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui", name), "utf8"));
export const data = read("camera-obstruction-settings.json");
export const TYPE = "camera_obstruction";
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };

// what GET and a successful PUT answer
function answerOf(camera, stored) {
  const configuration = stored ?? { ...data.defaults, version: null };
  return { ...configuration, camera_id: camera, saved: Boolean(stored), parameters: data.parameters };
}

export async function openObstruction(page, { saved = data.saved, camera2 = data.camera_2, baselines = {} } = {}) {
  const admin = await openAdmin(page);
  admin.obstruction = { 1: saved && structuredClone(saved), 2: camera2 && structuredClone(camera2) };
  admin.baselines = structuredClone(baselines);
  admin.baselineReads = [];
  await page.route(new RegExp(`^${API}/cameras/\\d+/rules/${TYPE}$`), async (route) => {
    const request = route.request();
    const camera = Number(new URL(request.url()).pathname.split("/")[2]);
    const fulfil = (status, body) => route.fulfill({ status, contentType: "application/json", headers: cors,
      body: JSON.stringify(body) });
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { ...cors,
      "access-control-allow-methods": "GET, PUT, DELETE", "access-control-allow-headers": "content-type" } });
    const entry = { type: TYPE, camera };
    if (request.method() === "GET") admin.gets.push(entry);
    if (request.method() === "PUT") admin.puts.push({ ...entry, body: request.postDataJSON() });
    if (request.method() === "DELETE") admin.deletes.push(entry);
    const hold = admin.hold[TYPE];
    if (hold) {
      delete admin.hold[TYPE];
      await hold;
    }
    const answer = admin.answer[TYPE];
    if (answer) {
      delete admin.answer[TYPE];
      return answer === "offline" ? route.abort("connectionrefused") : fulfil(answer.status, answer.body);
    }
    if (request.method() === "PUT") {
      admin.obstruction[camera] = { ...request.postDataJSON(), version: `obstruction-c${camera}-saved-${admin.puts.length}` };
      return fulfil(200, answerOf(camera, admin.obstruction[camera]));
    }
    if (request.method() === "DELETE") {
      admin.obstruction[camera] = null;
      return route.fulfill({ status: 204, headers: cors });
    }
    return fulfil(200, answerOf(camera, admin.obstruction[camera]));
  });
  await page.route(new RegExp(`^${API}/cameras/\\d+/baselines$`), (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    admin.baselineReads.push(camera);
    const body = admin.baselines[camera] ?? { camera_id: camera, baselines: [] };
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  });
  await page.reload();
  return admin;
}

export async function chooseObstruction(page) {
  await pill(page, data.event).check();
  await pill(page, data.detector).check();
  await expect(field(page, "enabled")).toBeVisible();
}

export const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
export const editor = (page) => page.getByRole("region", { name: "Rule editor", exact: true });
export const labelOf = (setting) => data.parameters[setting].label;
export function field(page, setting) {
  const role = setting === "enabled" ? "checkbox" : "spinbutton";
  return editor(page).getByRole(role, { name: labelOf(setting), exact: true });
}
export const advancedToggle = (page) => editor(page).getByRole("button", { name: "Advanced settings", exact: true });
export const saveButton = (page) => page.getByRole("button", { name: "Save settings", exact: true });
export const resetButton = (page) => editor(page).getByRole("button", { name: "Reset baseline", exact: true });
export const baselineRegion = (page) => page.getByRole("region", { name: "Baseline status", exact: true });
export const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

export async function openAdvanced(page) {
  if ((await advancedToggle(page).getAttribute("aria-expanded")) !== "true") await advancedToggle(page).click();
  await expect(field(page, "window_seconds")).toBeVisible();
}

// W or A_min as shown in the main view: its label, then its value
export const shownValue = (setting, value) => new RegExp(`${escape(labelOf(setting))}\\D*${value}(?!\\d)`);

export async function enter(page, edits) {
  for (const { setting, value } of edits) {
    if (data.advanced.includes(setting)) await openAdvanced(page);
    if (setting === "enabled") await field(page, setting).setChecked(value);
    else await field(page, setting).fill(String(value));
  }
}

export async function expectEntered(page, edits) {
  for (const { setting, value } of edits) {
    if (data.advanced.includes(setting)) await openAdvanced(page);
    if (setting === "enabled") await expect(field(page, setting)).toBeChecked({ checked: value });
    else await expect(field(page, setting)).toHaveValue(String(value));
  }
}

// the main view of a configuration, then its Advanced settings
export async function expectShown(page, configuration) {
  await expect(field(page, "enabled")).toBeChecked({ checked: configuration.enabled });
  await expect(field(page, "k_windows")).toHaveValue(String(configuration.k_windows));
  for (const setting of data.shown) await expect(editor(page)).toContainText(shownValue(setting, configuration[setting]));
  await expectEntered(page, data.advanced.map((setting) => ({ setting, value: configuration[setting] })));
}

// the PUT body: the version and every setting, with the edits
export function bodyOf(configuration, edits = []) {
  const body = { version: configuration.version ?? null, ...Object.fromEntries(data.keys.map((key) => [key, configuration[key]])) };
  for (const { setting, value } of edits) body[setting] = value;
  return body;
}

export const puts = (admin, camera) => admin.puts.filter((entry) => entry.type === TYPE && (camera === undefined || entry.camera === camera));
export const lastBody = (admin, camera) => puts(admin, camera).at(-1)?.body;
export const gets = (admin, camera = 1) => admin.gets.filter((entry) => entry.type === TYPE && entry.camera === camera).length;

// holds the next camera_obstruction request until the returned function is called
export function hold(admin) {
  let release;
  admin.hold[TYPE] = new Promise((resolve) => { release = resolve; });
  return () => release();
}

// Reset baseline, confirming it if the editor asks first
export async function resetBaseline(page) {
  await resetButton(page).click();
  const dialog = page.getByRole("alertdialog");
  try {
    await dialog.first().waitFor({ state: "visible", timeout: 1500 });
  } catch {
    return;
  }
  await dialog.first().getByRole("button", { name: /reset/i }).click();
  await expect(dialog).toHaveCount(0);
}
