import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root } from "./setup.js";
import { pill } from "./admin-helpers.js";
import { openObstruction } from "./obstruction-helpers.js";

// #1286 (FR-403, FR-404): the Blocked camera view editor in Admin, test
// issue #1301. Admin -> "Blocked camera view" -> "Rule-based" (its only
// method, ADR 0024: detector rule) shows, in the "Rule editor" region, the
// "Enabled" checkbox and the duration as a spinbutton named by its label from
// GET's parameters table; "Save settings" saves. The editor is its own
// component (AGENTS.md section 12), apart from Camera obstruction's.
//
// The API, as Camera obstruction's (#1170): GET
// /cameras/{id}/rules/blocked_view answers the flat settings with camera_id,
// version, saved and parameters {label, help, default, min, max}; for a
// camera with nothing saved, the defaults with enabled false, saved false and
// version null. A PUT sends version (null when unsaved) and every setting. A
// duration that is not a whole number from 2 to 540 is answered 422 with the
// field's error. DELETE answers 204 and the camera is unsaved again.
//
// openBlockedView's state is openObstruction's (camera_obstruction mocked as
// in obstruction-helpers.js), plus blocked (camera -> its saved file or null).
const read = (name) => JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui", name), "utf8"));
export const data = read("blocked-view-settings.json");
export const TYPE = "blocked_view";
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };

function answerOf(camera, stored) {
  const configuration = stored ?? { ...data.defaults, version: null };
  return { ...configuration, camera_id: camera, saved: Boolean(stored), parameters: data.parameters };
}

function allowed(body) {
  const { min, max } = data.parameters.confirmation_seconds;
  const value = body.confirmation_seconds;
  return Number.isInteger(value) && value >= min && value <= max;
}

export async function openBlockedView(page, { saved = data.saved, camera2 = data.camera_2 } = {}) {
  const admin = await openObstruction(page);
  admin.blocked = { 1: saved && structuredClone(saved), 2: camera2 && structuredClone(camera2) };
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
    const answer = admin.answer[TYPE];
    if (answer) {
      delete admin.answer[TYPE];
      return answer === "offline" ? route.abort("connectionrefused") : fulfil(answer.status, answer.body);
    }
    if (request.method() === "PUT") {
      const body = request.postDataJSON();
      if (!allowed(body)) return fulfil(data.field_error.status, data.field_error.body);
      admin.blocked[camera] = { ...body, version: `blocked-c${camera}-saved-${admin.puts.length}` };
      return fulfil(200, answerOf(camera, admin.blocked[camera]));
    }
    if (request.method() === "DELETE") {
      admin.blocked[camera] = null;
      return route.fulfill({ status: 204, headers: cors });
    }
    return fulfil(200, answerOf(camera, admin.blocked[camera]));
  });
  await page.reload();
  return admin;
}

export const editor = (page) => page.getByRole("region", { name: "Rule editor", exact: true });
export const labelOf = (setting) => data.parameters[setting].label;
export function field(page, setting) {
  const role = setting === "enabled" ? "checkbox" : "spinbutton";
  return editor(page).getByRole(role, { name: labelOf(setting), exact: true });
}
export const saveButton = (page) => page.getByRole("button", { name: "Save settings", exact: true });
export const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

export async function chooseBlockedView(page) {
  await pill(page, data.event).check();
  await pill(page, data.detector).check();
  await expect(field(page, "confirmation_seconds")).toBeVisible();
}

export async function expectShown(page, configuration) {
  await expect(field(page, "enabled")).toBeChecked({ checked: configuration.enabled });
  await expect(field(page, "confirmation_seconds")).toHaveValue(String(configuration.confirmation_seconds));
}

export async function enter(page, { enabled, seconds }) {
  if (enabled !== undefined) await field(page, "enabled").setChecked(enabled);
  if (seconds !== undefined) await field(page, "confirmation_seconds").fill(String(seconds));
}

// the PUT body: the version and every setting, with the edits
export function bodyOf(configuration, edits = {}) {
  return { version: configuration.version ?? null, ...Object.fromEntries(data.keys.map((key) => [key, configuration[key]])), ...edits };
}

export const puts = (admin, camera, type = TYPE) => admin.puts.filter((entry) => entry.type === type && (camera === undefined || entry.camera === camera));
export const lastBody = (admin, camera) => puts(admin, camera).at(-1)?.body;
