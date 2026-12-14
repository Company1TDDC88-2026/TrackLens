import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { cameraHealth } from "../helpers.js";
import {
  TYPES, answerDiscard, cell, cellStates, choose, deleteButton, discardDialog, discardMessage, expectGrid, markWrongWay,
  openAdmin, openEditor, pill, rowMajor, rules, saveButton, saveStatus, unsavedLine,
} from "../admin-helpers.js";

// Choosing the camera to configure on Admin (#347, FR-115). Decided in the
// tester session: the list is GET /health/cameras (#324), and switching with
// unsaved edits asks first, like FR-104 (#274).
const statistics = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/statistics.json"), "utf8"));
const cameras = cameraHealth("all_ok").map((camera) => camera.camera_id);
const other = rules.camera_2;
const API = "http://127.0.0.1:8000";

const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

async function openWithRequests(page, saved = {}) {
  const requests = [];
  page.on("request", (request) => requests.push(`${request.method()} ${request.url()}`));
  const state = await openAdmin(page, saved);
  return { state, requests };
}

// Choose a camera; unsaved edits may ask first, as a native confirm or a
// dialog. Returns whether it asked.
async function chooseCamera(page, id, reply = "accept") {
  let asked = false;
  const native = async (dialog) => {
    asked = true;
    await (reply === "accept" ? dialog.accept() : dialog.dismiss());
  };
  page.once("dialog", native);
  const choice = cameraChoice(page);
  await expect(choice).toBeVisible();
  const option = await choice.locator("option").evaluateAll(
    (options, wanted) => options.find((o) => new RegExp(`\\b${wanted}\\b`).test(o.textContent))?.value, id,
  );
  await choice.selectOption(option);
  const dialog = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  try {
    await dialog.first().waitFor({ state: "visible", timeout: 1500 });
  } catch {
    page.off("dialog", native);
    return asked;
  }
  const name = reply === "accept" ? /confirm|ok|yes|switch|discard|continue/i : /cancel|no|keep|stay/i;
  await dialog.first().getByRole("button", { name }).first().click();
  return true;
}

const selectedCamera = (page) => cameraChoice(page).locator("option:checked");

test("42-211 admin_lists_every_camera_and_selects_the_first @issue-347", async ({ page }) => {
  await openWithRequests(page);
  const options = cameraChoice(page).locator("option");
  await expect(options).toHaveCount(cameras.length);
  for (const [index, id] of cameras.entries()) await expect(options.nth(index)).toContainText(new RegExp(`\\b${id}\\b`));
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${cameras[0]}\\b`));
});

test("42-212 choosing_a_camera_shows_its_still_and_saved_rule @issue-347", async ({ page }) => {
  const { state, requests } = await openWithRequests(page, { [`${other.camera_id}:wrong_direction`]: other.wrong_direction });
  await chooseCamera(page, other.camera_id);
  await expect.poll(() => requests.some((r) => r === `GET ${API}/cameras/${other.camera_id}/snapshot`)).toBe(true);
  expect(state.gets).toContainEqual(expect.objectContaining({ type: "wrong_direction", camera: other.camera_id }));
  const rule = other.wrong_direction;
  await expectGrid(page, "wrong_direction", rule.grid_resolution);
  await expect.poll(() => cellStates(page, "wrong_direction", rule.grid_resolution.columns)).toEqual({
    A: rowMajor(rule.source_cells), B: rowMajor(rule.destination_cells),
  });
});

test("42-213 a_save_after_the_switch_goes_to_that_camera_only @issue-347", async ({ page }) => {
  const { state } = await openWithRequests(page);
  await chooseCamera(page, other.camera_id);
  const { columns } = rules.default_resolution;
  await markWrongWay(page, "A (start)", rules.wrong_way_cells.a, columns);
  await markWrongWay(page, "B (end)", rules.wrong_way_cells.b, columns);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts.map((put) => put.camera)).toEqual([other.camera_id]);
});

test("42-214 statistical_settings_are_read_for_the_chosen_camera @issue-347", async ({ page }) => {
  const reads = [];
  await openWithRequests(page);
  // after openAdmin, so this route wins over the shared mock
  await page.route(new RegExp(`^${API}/cameras/\\d+/statistics$`), (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    if (route.request().method() === "GET") reads.push(camera);
    return route.fulfill({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" },
      body: JSON.stringify({ ...statistics.get, camera_id: camera }) });
  });
  await chooseCamera(page, other.camera_id);
  await openEditor(page, "long_dwell", "statistical");
  await expect.poll(() => reads).toContain(other.camera_id);
  expect(reads).not.toContain(rules.camera_id);
});

test("42-215 unsaved_edits_ask_before_switching_camera @issue-347", async ({ page }) => {
  const { state } = await openWithRequests(page);
  const { columns } = rules.default_resolution;
  const { a } = rules.wrong_way_cells;
  await markWrongWay(page, "A (start)", a, columns);
  expect(await chooseCamera(page, other.camera_id, "dismiss")).toBe(true);
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${rules.camera_id}\\b`));
  await expect.poll(() => cellStates(page, "wrong_direction", columns)).toEqual({ A: [a] });
  expect(await chooseCamera(page, other.camera_id, "accept")).toBe(true);
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${other.camera_id}\\b`));
  await expect.poll(() => cellStates(page, "wrong_direction", columns)).toEqual({});
  // without unsaved edits, no question
  expect(await chooseCamera(page, rules.camera_id)).toBe(false);
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${rules.camera_id}\\b`));
  expect(state.puts).toEqual([]);
});

// #673 (FR-115, FR-103, FR-109), decided on 2026-11-16: no hidden drafts.
// Each editor opens with its saved settings. Choosing another event or
// detector while the shown editor has unsaved edits asks "Discard unsaved
// changes?"; Discard resets that editor and shows the chosen one, Cancel
// keeps the editor, its edits and both choices. Wrong way / Statistical and
// Long dwell / Statistical are separate editors. The shown editor's unsaved
// line ("Save settings" for the statistical settings) goes after a successful
// save, a delete, a discard or a reload of the saved settings. The pills get no marker. Unsaved statistical settings
// ask before a camera switch, and any unsaved Admin edit triggers the
// browser's leave-page warning.
const enabledRules = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/enabled-rules.json"), "utf8"));
const bagHandover = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/bag-handover.json"), "utf8"));
const unsaved = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/unsaved-changes.json"), "utf8"));
const { edits } = unsaved;
// a saved configuration for every editor of camera 1
const allSaved = { ...rules.saved, tailgating: enabledRules.tailgating, man_down: enabledRules.man_down };
allSaved.bag_handover = bagHandover.saved;
const field = (page, name) => page.getByRole("spinbutton", { name, exact: true });
const minutes = (page) => field(page, "Minutes");
const enabledBox = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });
const heading = (page, name) => page.getByRole("heading", { name, exact: true });
const alpha = (page) => page.locator("input[name='alpha']");
const dwellPercentile = (page) => page.locator("input[name='dwell_percentile']");
const saveSettings = (page) => page.getByRole("button", { name: "Save settings", exact: true });

// Admin with saved rules and statistical settings for every camera.
// state.statistics answers the next statistics PUT (default: saved), and
// state.statisticsPuts counts them.
async function openWithStatistics(page, saved = rules.saved) {
  const admin = await openAdmin(page, saved);
  admin.statistics = null;
  admin.statisticsPuts = 0;
  await page.route(new RegExp(`^${API}/cameras/\\d+/statistics$`), (route) => {
    const request = route.request();
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { "access-control-allow-origin": "*",
      "access-control-allow-methods": "GET, PUT", "access-control-allow-headers": "content-type" } });
    const camera = Number(new URL(request.url()).pathname.split("/")[2]);
    const answer = request.method() === "PUT" ? admin.statistics ?? { status: 200, body: statistics.saved_put }
      : { status: 200, body: { ...statistics.get, camera_id: camera } };
    if (request.method() === "PUT") {
      admin.statistics = null;
      admin.statisticsPuts += 1;
    }
    return route.fulfill({ status: answer.status, contentType: "application/json",
      headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(answer.body) });
  });
  return admin;
}

// a statistical settings field under Advanced settings, opened if closed
async function advancedField(page, input) {
  if (!(await input(page).isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
  return input(page);
}

// an unsaved statistical settings edit, by click and typing
async function editStatistics(page) {
  await openEditor(page, "wrong_direction", "statistical");
  await (await advancedField(page, alpha)).click();
  await alpha(page).fill(statistics.typed.alpha);
}

const savedWrongWay = rules.saved.wrong_direction;
async function expectSavedWrongWay(page) {
  await expect.poll(() => cellStates(page, "wrong_direction", savedWrongWay.grid_resolution.columns)).toEqual({
    A: rowMajor(savedWrongWay.source_cells), B: rowMajor(savedWrongWay.destination_cells),
  });
}

// Every editor with allSaved: how to open it, an edit, the pill that leaves
// it (and the heading that pill shows), the pill back, and its saved settings.
const EDITORS = [
  {
    event: "Wrong way", type: "wrong_direction", detector: "rule", button: "Save rule",
    edit: (page) => markWrongWay(page, "A (start)", edits.wrong_way_a, savedWrongWay.grid_resolution.columns),
    away: ["Long dwell", "Long dwell configuration"], back: "Wrong way",
    expectSaved: expectSavedWrongWay,
  },
  {
    event: "Forbidden zone", type: "forbidden_zone", detector: "rule", button: "Save rule",
    edit: (page) => cell(page, "forbidden_zone", edits.forbidden_cell, rules.saved.forbidden_zone.grid_resolution.columns)
      .getByRole("button").click(),
    away: ["Tailgating", "Tailgating configuration"], back: "Forbidden zone",
    expectSaved: (page) => expect.poll(() => cellStates(page, "forbidden_zone", rules.saved.forbidden_zone.grid_resolution.columns))
      .toEqual({ forbidden: rowMajor(rules.saved.forbidden_zone.forbidden_cells) }),
  },
  {
    event: "Tailgating", label: "Tailgating zone", type: "tailgating", detector: "rule", button: "Save rule",
    edit: (page) => cell(page, "tailgating", edits.tailgating_cell, enabledRules.tailgating.grid_resolution.columns)
      .getByRole("button").click(),
    away: ["Man down", "Man down configuration"], back: "Tailgating",
    expectSaved: (page) => expect.poll(() => cellStates(page, "tailgating", enabledRules.tailgating.grid_resolution.columns))
      .toEqual({ A: rowMajor(enabledRules.tailgating.source_cells), B: rowMajor(enabledRules.tailgating.destination_cells) }),
  },
  {
    event: "Tailgating", label: "Tailgating Enabled", type: "tailgating", detector: "rule", button: "Save rule",
    edit: (page) => enabledBox(page).uncheck(),
    away: ["Forbidden zone", "Forbidden zone configuration"], back: "Tailgating",
    expectSaved: (page) => expect(enabledBox(page)).toBeChecked(),
  },
  {
    event: "Long dwell", type: "long_dwell", detector: "rule", button: "Save rule",
    edit: (page) => minutes(page).fill(edits.minutes),
    away: ["Statistical", "Statistical settings"], back: "Rule-based",
    expectSaved: async (page) => {
      await expect(minutes(page)).toHaveValue(rules.long_dwell.saved_fields.minutes);
      await expect(field(page, "Seconds")).toHaveValue(rules.long_dwell.saved_fields.seconds);
    },
  },
  {
    event: "Man down", type: "man_down", detector: "rule", button: "Save rule",
    edit: (page) => field(page, "Lying confirmation duration").fill(edits.lying_confirmation_duration),
    away: ["Wrong way", "Wrong way configuration"], back: "Man down",
    expectSaved: (page) => expect(field(page, "Lying confirmation duration"))
      .toHaveValue(String(enabledRules.man_down.lying_confirmation_duration)),
  },
  {
    event: "Wrong way", type: "wrong_direction", detector: "statistical", button: "Save settings",
    edit: async (page) => (await advancedField(page, alpha)).fill(edits.alpha),
    away: ["Rule-based", "Wrong way configuration"], back: "Statistical",
    expectSaved: async (page) => expect(await advancedField(page, alpha)).toHaveValue(String(statistics.get.statistics.alpha)),
  },
  {
    event: "Long dwell", type: "long_dwell", detector: "statistical", button: "Save settings",
    edit: async (page) => (await advancedField(page, dwellPercentile)).fill(edits.dwell_percentile),
    away: ["Forbidden zone", "Forbidden zone configuration"], back: "Long dwell",
    expectSaved: async (page) => expect(await advancedField(page, dwellPercentile))
      .toHaveValue(String(statistics.get.statistics.dwell_percentile)),
  },
];
const DETECTOR_NAMES = { rule: "Rule-based", statistical: "Statistical" };
const editorName = (editor) => editor.label ?? `${editor.event} / ${DETECTOR_NAMES[editor.detector]}`;

// Going back to an editor from EDITORS' away pill: Long dwell / Statistical
// left through Forbidden zone, which has no Statistical, so back needs both.
async function goBack(page, editor) {
  await choose(page, editor.back);
  if (editor.detector === "statistical" && editor.back !== "Statistical") await choose(page, "Statistical");
}

test("46-502 switching_event_with_unsaved_rule_edits_asks_before_discarding @issue-673", async ({ page }) => {
  const state = await openAdmin(page, rules.saved);
  const { columns } = savedWrongWay.grid_resolution;
  await expectSavedWrongWay(page);
  await expect(unsavedLine(page)).toHaveCount(0);
  await markWrongWay(page, "A (start)", edits.wrong_way_a, columns);
  await expect(unsavedLine(page)).toBeVisible();
  // Cancel keeps the editor, the edit and the choice
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Wrong way")).toBeChecked();
  await expect(heading(page, "Wrong way configuration")).toBeVisible();
  expect((await cellStates(page, "wrong_direction", columns)).A).toContainEqual(edits.wrong_way_a);
  await expect(unsavedLine(page)).toBeVisible();
  // Discard shows the chosen editor, and Wrong way opens with its saved rule
  await choose(page, "Long dwell");
  await answerDiscard(page, "Discard");
  await expect(pill(page, "Long dwell")).toBeChecked();
  await expect(heading(page, "Long dwell configuration")).toBeVisible();
  await expect(minutes(page)).toHaveValue(rules.long_dwell.saved_fields.minutes);
  await choose(page, "Wrong way");
  await expect(pill(page, "Wrong way")).toBeChecked();
  await expect(discardDialog(page)).toHaveCount(0);
  await expectSavedWrongWay(page);
  await expect(unsavedLine(page)).toHaveCount(0);
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

test("46-503 switching_detector_with_unsaved_statistical_settings_asks_before_discarding @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page);
  await editStatistics(page);
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  await expect(unsavedLine(page, "Save rule")).toHaveCount(0);
  await choose(page, "Rule-based");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Statistical"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Statistical")).toBeChecked();
  await expect(alpha(page)).toHaveValue(statistics.typed.alpha);
  await choose(page, "Rule-based");
  await answerDiscard(page, "Discard");
  await expect(pill(page, "Rule-based")).toBeChecked();
  await expect(heading(page, "Wrong way configuration")).toBeVisible();
  await choose(page, "Statistical");
  await expect(discardDialog(page)).toHaveCount(0);
  await expect(await advancedField(page, alpha)).toHaveValue(String(statistics.get.statistics.alpha));
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  expect(state.statisticsPuts).toBe(0);
});

test("46-505 a_successful_save_removes_the_unsaved_line_and_the_question @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page);
  await markWrongWay(page, "A (start)", edits.wrong_way_a, savedWrongWay.grid_resolution.columns);
  await expect(unsavedLine(page)).toBeVisible();
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toHaveLength(1);
  await expect(unsavedLine(page)).toHaveCount(0);

  await editStatistics(page);
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  await saveSettings(page).click();
  await expect(page.getByText(statistics.saved_put.config_versions.direction)).toBeVisible();
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  // nothing unsaved: the next choice does not ask
  await choose(page, "Rule-based");
  await expect(pill(page, "Rule-based")).toBeChecked();
  await expect(heading(page, "Wrong way configuration")).toBeVisible();
  await expect(discardDialog(page)).toHaveCount(0);
  expect(state.statisticsPuts).toBe(1);
});

test("46-506 a_delete_removes_the_unsaved_line_and_the_question @issue-673", async ({ page }) => {
  const state = await openAdmin(page, rules.saved);
  await openEditor(page, "long_dwell");
  await expect(minutes(page)).toHaveValue(rules.long_dwell.saved_fields.minutes);
  await minutes(page).fill(edits.minutes);
  await expect(unsavedLine(page)).toBeVisible();
  await choose(page, "Statistical");
  await expect(discardDialog(page)).toContainText(discardMessage("Long dwell", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await deleteButton(page).click();
  const dialog = page.getByRole("alertdialog", { name: "Delete rule?", exact: true });
  await dialog.getByRole("button", { name: /delete/i }).click();
  await expect.poll(() => state.deletes.length).toBe(1);
  await expect(unsavedLine(page)).toHaveCount(0);
  await choose(page, "Statistical");
  await expect(pill(page, "Statistical")).toBeChecked();
  await expect(heading(page, "Statistical settings")).toBeVisible();
  await expect(discardDialog(page)).toHaveCount(0);
});

test("46-507 reloading_the_saved_settings_removes_the_unsaved_line_and_the_question @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page);
  await editStatistics(page);
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  state.statistics = { status: 409, body: statistics.conflict };
  await saveSettings(page).click();
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  await page.getByRole("button", { name: "Reload saved settings", exact: true }).click();
  await expect(alpha(page)).toHaveValue(String(statistics.get.statistics.alpha));
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  await choose(page, "Rule-based");
  await expect(pill(page, "Rule-based")).toBeChecked();
  await expect(heading(page, "Wrong way configuration")).toBeVisible();
  await expect(discardDialog(page)).toHaveCount(0);
});

test("46-508 unsaved_statistical_settings_ask_before_switching_camera @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page, {});
  await editStatistics(page);
  expect(await chooseCamera(page, other.camera_id, "dismiss")).toBe(true);
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${rules.camera_id}\\b`));
  await expect(alpha(page)).toHaveValue(statistics.typed.alpha);
  expect(await chooseCamera(page, other.camera_id, "accept")).toBe(true);
  await expect(selectedCamera(page)).toContainText(new RegExp(`\\b${other.camera_id}\\b`));
  await expect(alpha(page)).toHaveValue(String(statistics.get.statistics.alpha));
  expect(state.puts).toEqual([]);
});

// Closing the tab runs the beforeunload handlers; a warning shows as a
// "beforeunload" dialog, which is dismissed so the page stays.
async function leavingWarns(page) {
  let warned = false;
  page.once("dialog", async (dialog) => {
    warned = dialog.type() === "beforeunload";
    await dialog.dismiss();
  });
  await page.close({ runBeforeUnload: true });
  await expect.poll(() => warned, { timeout: 2_000 }).toBe(true);
  expect(page.isClosed()).toBe(false);
}

test("46-509 leaving_admin_with_unsaved_edits_warns @issue-673", async ({ page, context }) => {
  // a rule edit
  await openAdmin(page, rules.saved);
  await markWrongWay(page, "A (start)", rules.wrong_way_edit.add_a, rules.default_resolution.columns);
  await leavingWarns(page);

  // a statistical settings edit
  const second = await context.newPage();
  await openWithStatistics(second);
  await editStatistics(second);
  await leavingWarns(second);

  // without unsaved edits the tab closes without a warning
  const clean = await context.newPage();
  await openAdmin(clean, rules.saved);
  let warned = false;
  clean.once("dialog", async (dialog) => {
    warned = true;
    await dialog.accept();
  });
  await clean.close({ runBeforeUnload: true });
  await expect.poll(() => clean.isClosed()).toBe(true);
  expect(warned).toBe(false);
});

// FR-103: every editor, after a discard, shows its saved settings again; the
// dialog names the editor's event and detector.
for (const editor of EDITORS) {
  test(`47-CT1-71 each_editor_shows_its_saved_settings_after_a_discard (${editorName(editor)}) @issue-673`, async ({ page }) => {
    const state = await openWithStatistics(page, allSaved);
    await openEditor(page, editor.type, editor.detector);
    await editor.expectSaved(page);
    await editor.edit(page);
    const [awayPill, awayHeading] = editor.away;
    await choose(page, awayPill);
    await expect(discardDialog(page)).toContainText(discardMessage(editor.event, DETECTOR_NAMES[editor.detector]));
    await answerDiscard(page, "Discard");
    await expect(pill(page, awayPill)).toBeChecked();
    await expect(heading(page, awayHeading)).toBeVisible();
    await goBack(page, editor);
    await expect(discardDialog(page)).toHaveCount(0);
    await expect(pill(page, editor.event)).toBeChecked();
    await expect(pill(page, DETECTOR_NAMES[editor.detector])).toBeChecked();
    await editor.expectSaved(page);
    await expect(unsavedLine(page, editor.button)).toHaveCount(0);
    expect(state.puts).toEqual([]);
    expect(state.deletes).toEqual([]);
    expect(state.statisticsPuts).toBe(0);
  });
}

// The line names the editor's own save button, and only once it is edited.
// It is not a status: those are the save results, and 45-59 and 46-384 check
// that no status mentions unsaved changes. The rule editors show it today.
for (const editor of EDITORS) {
  test(`47-CT1-72 each_editor_shows_its_unsaved_line_only_after_an_edit (${editorName(editor)}) @issue-673`, async ({ page }) => {
    await openWithStatistics(page, allSaved);
    await openEditor(page, editor.type, editor.detector);
    await editor.expectSaved(page);
    const other = editor.button === "Save rule" ? "Save settings" : "Save rule";
    await expect(unsavedLine(page, editor.button)).toHaveCount(0);
    await editor.edit(page);
    await expect(unsavedLine(page, editor.button)).toBeVisible();
    await expect(unsavedLine(page, other)).toHaveCount(0);
    await expect(page.getByRole("status").filter({ hasText: /unsaved/i })).toHaveCount(0);
  });
}

test("47-CT1-73 cancel_keeps_the_editor_its_edits_and_both_choices @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page, allSaved);
  // another event
  await openEditor(page, "long_dwell");
  await expect(minutes(page)).toHaveValue(rules.long_dwell.saved_fields.minutes);
  await minutes(page).fill(edits.minutes);
  await choose(page, "Man down");
  await expect(discardDialog(page)).toContainText(discardMessage("Long dwell", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Long dwell")).toBeChecked();
  await expect(pill(page, "Rule-based")).toBeChecked();
  await expect(pill(page, "Man down")).not.toBeChecked();
  await expect(heading(page, "Long dwell configuration")).toBeVisible();
  await expect(minutes(page)).toHaveValue(edits.minutes);
  await expect(unsavedLine(page)).toBeVisible();
  // Discard, then another detector
  await choose(page, "Wrong way");
  await answerDiscard(page, "Discard");
  await choose(page, "Statistical");
  await (await advancedField(page, alpha)).fill(edits.alpha);
  await choose(page, "Rule-based");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Statistical"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Wrong way")).toBeChecked();
  await expect(pill(page, "Statistical")).toBeChecked();
  await expect(pill(page, "Rule-based")).not.toBeChecked();
  await expect(heading(page, "Statistical settings")).toBeVisible();
  await expect(alpha(page)).toHaveValue(edits.alpha);
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  expect(state.puts).toEqual([]);
});

// #672: the two statistical views edit one settings file, but each is its own
// editor, so moving between them with unsaved edits asks too.
test("47-CT1-74 statistical_wrong_way_and_long_dwell_are_separate_editors @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page, allSaved);
  await openEditor(page, "wrong_direction", "statistical");
  await (await advancedField(page, alpha)).fill(edits.alpha);
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Statistical"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Wrong way")).toBeChecked();
  await expect(alpha(page)).toHaveValue(edits.alpha);
  await choose(page, "Long dwell");
  await answerDiscard(page, "Discard");
  await expect(pill(page, "Long dwell")).toBeChecked();
  await expect(pill(page, "Statistical")).toBeChecked();
  await expect(page.getByRole("group", { name: "Long dwell sensitivity", exact: true })).toBeVisible();
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  await (await advancedField(page, dwellPercentile)).fill(edits.dwell_percentile);
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  await choose(page, "Wrong way");
  await expect(discardDialog(page)).toContainText(discardMessage("Long dwell", "Statistical"));
  await answerDiscard(page, "Discard");
  await expect(page.getByRole("group", { name: "Direction sensitivity", exact: true })).toBeVisible();
  await expect(await advancedField(page, alpha)).toHaveValue(String(statistics.get.statistics.alpha));
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toHaveCount(0);
  await expect(await advancedField(page, dwellPercentile)).toHaveValue(String(statistics.get.statistics.dwell_percentile));
  expect(state.statisticsPuts).toBe(0);
});

// passes today, and must still pass with the dialog
test("47-CT1-75 switching_without_unsaved_edits_never_asks @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page, allSaved);
  const choices = [
    "Forbidden zone", "Long dwell", "Statistical", "Wrong way", "Rule-based", "Tailgating", "Long dwell",
    "Statistical", "Man down", "Tailgating", "Wrong way",
  ];
  for (const name of choices) {
    await choose(page, name);
    await expect(pill(page, name), name).toBeChecked();
    await expect(discardDialog(page)).toHaveCount(0);
  }
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
  expect(state.statisticsPuts).toBe(0);
});

// No marker, dot or changed name on a pill: the Event and Detector groups are
// the same before and after an edit. Passes today.
for (const editor of [EDITORS[0], EDITORS[6], EDITORS[7]]) {
  test(`47-CT1-76 no_event_or_detector_pill_gets_an_unsaved_marker (${editorName(editor)}) @issue-673`, async ({ page }) => {
    await openWithStatistics(page, allSaved);
    const groups = ["Event", "Detector"].map((name) => page.getByRole("group", { name, exact: true }));
    const markup = () => Promise.all(groups.map((group) => group.evaluate((el) => el.innerHTML)));
    const rendered = () => page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    await openEditor(page, editor.type, editor.detector);
    for (const name of Object.values(TYPES)) await expect(pill(page, name), name).toHaveAccessibleDescription("Enabled");
    await editor.expectSaved(page);
    await rendered();
    const before = await markup();
    await editor.edit(page);
    await rendered();
    expect(await markup()).toEqual(before);
    for (const group of groups) await expect(group.getByText(/unsaved/i)).toHaveCount(0);
    for (const name of [...Object.values(TYPES), DETECTOR_NAMES[editor.detector]]) {
      await expect(pill(page, name), name).toHaveCount(1);
    }
  });
}

test("47-CT1-77 a_failed_save_keeps_the_unsaved_line_and_the_question @issue-673", async ({ page }) => {
  const state = await openWithStatistics(page, allSaved);
  await markWrongWay(page, "A (start)", edits.wrong_way_a, savedWrongWay.grid_resolution.columns);
  state.answer.wrong_direction = enabledRules.write_errors[1];
  await saveButton(page).click();
  await expect(saveStatus(page)).toContainText("Rule not saved:");
  await expect(unsavedLine(page)).toBeVisible();
  await choose(page, "Long dwell");
  await expect(discardDialog(page)).toContainText(discardMessage("Wrong way", "Rule-based"));
  await answerDiscard(page, "Discard");

  await choose(page, "Statistical");
  await (await advancedField(page, dwellPercentile)).fill(edits.dwell_percentile);
  state.statistics = unsaved.failed_statistics_save;
  await saveSettings(page).click();
  await expect(page.getByRole("alert").filter({ hasText: /^Settings not saved:/ })).toBeVisible();
  await expect(unsavedLine(page, "Save settings")).toBeVisible();
  await choose(page, "Rule-based");
  await expect(discardDialog(page)).toContainText(discardMessage("Long dwell", "Statistical"));
  await answerDiscard(page, "Cancel");
  await expect(dwellPercentile(page)).toHaveValue(edits.dwell_percentile);
  expect(state.statisticsPuts).toBe(1);
});
