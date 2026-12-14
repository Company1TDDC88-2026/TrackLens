import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root } from "./setup.js";
import { mockApi } from "./helpers.js";

// The rule routes of ADR 0016 section 4 for the Admin editors (#295, #272,
// #273, #274, #410): GET, PUT and DELETE /cameras/{id}/rules/{type}. DELETE
// answers 204, also when nothing was saved. The old PUT
// /cameras/{id}/rule is gone (#387): mockApi answers it 404, so a save through
// it fails.
export const rules = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/admin-rules.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };

// saved: type -> configuration of camera 1, or "<camera>:<type>" for another
// camera (#347). state.gets, state.puts and state.deletes list {type, camera,
// body}. state.answer[type] = {status, body} or "offline" answers the next
// request of that type instead of the store. state.hold[type] = a promise
// holds the next request of that type until it settles. state.api is the
// mockApi state, for the Events page.
export async function openAdmin(page, saved = {}) {
  const state = { saved: structuredClone(saved), gets: [], puts: [], deletes: [], answer: {}, hold: {}, errors: [] };
  page.on("pageerror", (error) => state.errors.push(error.message));
  state.api = await mockApi(page);
  await page.route(new RegExp(`^${API}/cameras/\\d+/rules/[a-z_]+$`), async (route) => {
    const request = route.request();
    const [, camera, ruleType] = new URL(request.url()).pathname.match(/^\/cameras\/(\d+)\/rules\/([a-z_]+)$/);
    const fulfil = (status, body) => route.fulfill({ status, contentType: "application/json", headers: cors,
      body: JSON.stringify(body) });
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { ...cors,
      "access-control-allow-methods": "GET, PUT, DELETE", "access-control-allow-headers": "content-type" } });
    const entry = { type: ruleType, camera: Number(camera) };
    const key = Number(camera) === rules.camera_id ? ruleType : `${camera}:${ruleType}`;
    if (request.method() === "GET") state.gets.push(entry);
    if (request.method() === "PUT") state.puts.push({ ...entry, body: request.postDataJSON() });
    if (request.method() === "DELETE") state.deletes.push(entry);
    const hold = state.hold[ruleType];
    if (hold) {
      delete state.hold[ruleType];
      await hold;
    }
    const answer = state.answer[ruleType];
    if (answer) {
      delete state.answer[ruleType];
      return answer === "offline" ? route.abort("connectionrefused") : fulfil(answer.status, answer.body);
    }
    if (request.method() === "PUT") {
      const body = request.postDataJSON();
      state.saved[key] = { version: `v${state.puts.length}`, camera_id: Number(camera), ...body };
      return fulfil(200, { ...state.saved[key], warnings: [] });
    }
    if (request.method() === "DELETE") {
      delete state.saved[key];
      return route.fulfill({ status: 204, headers: cors });
    }
    const configuration = state.saved[key];
    return configuration ? fulfil(200, configuration) : fulfil(404, { error: "rule_not_found" });
  });
  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
  return state;
}

// Admin -> event type -> Rule-based or Statistical (decided in #269).
export const TYPES = { wrong_direction: "Wrong way", forbidden_zone: "Forbidden zone", long_dwell: "Long dwell", tailgating: "Tailgating", man_down: "Man down", bag_handover: "Bag handover" };
const DETECTORS = { rule: "Rule-based", statistical: "Statistical" };

// An Event or Detector pill by its name. The pills get no unsaved marker
// (#673, decision of 2026-11-16), so the name is exact.
export const pill = (page, name) => page.getByRole("radio", { name, exact: true });

export async function openEditor(page, type, detector = "rule") {
  await pill(page, TYPES[type]).check();
  const choice = pill(page, DETECTORS[detector]);
  if (type !== "forbidden_zone" || detector !== "rule") await choice.check();
}

export const HEADINGS = {
  wrong_direction: "Wrong way configuration",
  forbidden_zone: "Forbidden zone configuration",
  long_dwell: "Long dwell configuration",
  statistical: "Statistical settings",
};
const GRIDS = { wrong_direction: "Direction grid", forbidden_zone: "Forbidden zone grid", tailgating: "Tailgating grid" };

export const grid = (page, type) => page.getByRole("grid", { name: GRIDS[type], exact: true });
export const resolution = (page) => page.getByRole("combobox", { name: "Grid resolution" });
export const saveButton = (page) => page.getByRole("button", { name: "Save rule", exact: true });
export const deleteButton = (page) => page.getByRole("button", { name: "Delete rule", exact: true });
export const saveStatus = (page) => page.getByRole("status").filter({ hasText: /Rule|Saving/ });

// Unsaved edits in Admin (#673, FR-115): choosing another event or detector
// while the shown editor has unsaved edits asks first. Discard resets that
// editor to its saved settings and shows the chosen one; Cancel keeps both.
// The unsaved line names the editor's save button: "Save settings" for the
// statistical settings, else "Save rule".
export const discardDialog = (page) => page.getByRole("alertdialog", { name: "Discard unsaved changes?", exact: true });
export const discardMessage = (event, detector) =>
  `Your unsaved changes to ${event} (${detector}) are discarded. The saved settings stay as they are.`;
export const unsavedLine = (page, button = "Save rule") =>
  page.getByText(`Unsaved changes. ${button} to apply them.`, { exact: true });

// Click an Event or Detector pill: a click, not check(), since the choice
// stays as it was while the dialog asks.
export const choose = (page, name) => pill(page, name).click();

// Answer the open discard dialog with "Discard" or "Cancel".
export async function answerDiscard(page, reply) {
  const dialog = discardDialog(page);
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: reply, exact: true }).click();
  await expect(dialog).toHaveCount(0);
}
const resolutionValue = ({ rows, columns }) => `${rows}x${columns}`;

export function cell(page, type, position, columns) {
  return grid(page, type).getByRole("gridcell").nth(position.row * columns + position.column);
}

export async function expectGrid(page, type, { rows, columns }) {
  await expect(resolution(page)).toHaveValue(resolutionValue({ rows, columns }));
  await expect(grid(page, type).getByRole("gridcell")).toHaveCount(rows * columns);
}

// every cell's data-state, as {state: [{row, column}]}, in row-major order
export async function cellStates(page, type, columns) {
  const states = await grid(page, type).getByRole("gridcell").evaluateAll(
    (cells) => cells.map((el) => el.dataset.state ?? "unselected"),
  );
  const result = {};
  states.forEach((state, index) => {
    if (state === "unselected") return;
    (result[state] ??= []).push({ row: Math.floor(index / columns), column: index % columns });
  });
  return result;
}

export const rowMajor = (cells) => [...cells].sort((a, b) => a.row - b.row || a.column - b.column);

export async function markWrongWay(page, mode, position, columns) {
  await page.getByRole("radio", { name: mode, exact: true }).check();
  await cell(page, "wrong_direction", position, columns).getByRole("button").click();
}

// Choose a resolution; FR-104 may ask first, as a native confirm or a
// dialog. reply is "accept" or "dismiss". Returns whether it asked.
export async function chooseResolution(page, { rows, columns }, reply = "accept") {
  let asked = false;
  const native = async (dialog) => {
    asked = true;
    await (reply === "accept" ? dialog.accept() : dialog.dismiss());
  };
  page.once("dialog", native);
  await resolution(page).selectOption(resolutionValue({ rows, columns }));
  const dialog = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  try {
    await dialog.first().waitFor({ state: "visible", timeout: 1500 });
  } catch {
    page.off("dialog", native);
    return asked;
  }
  const name = reply === "accept" ? /confirm|ok|yes|change|clear|continue/i : /cancel|no|keep/i;
  await dialog.first().getByRole("button", { name }).first().click();
  await expect(dialog).toHaveCount(0);
  return true;
}
