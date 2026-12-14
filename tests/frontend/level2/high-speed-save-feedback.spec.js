import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin, pill, unsavedLine } from "../admin-helpers.js";

// #903 (FR-211, High speed only): save feedback of the High speed editor
// (#919) in Admin -> "High speed" -> Rule-based ("Save rule") and Statistical
// ("Save settings"), test issue #974. Only the PUT
// /cameras/{id}/rules/high_speed answer (#917) decides the feedback: 200 the
// saved file, 422 {"errors": [{field, message}]} with "<class>.<setting>",
// 409 {"error": "version_conflict", "current_version"}. Decided in the tester
// session, as the other Admin editors do it (ManDown.jsx,
// StatisticsSettings.jsx): one role="status" by the save button in the "Rule
// editor" region says "Saving…", then "Rule saved." / "Settings saved." only
// after a 200 for the shown draft, or "Rule not saved: …" / "Settings not
// saved: …". The button is disabled while saving. A 422 marks each named
// field of its class (aria-invalid, message in its description); other
// messages go in the status. A 409 says the settings were "changed elsewhere
// since they were loaded" and shows "Reload saved settings"; until it is
// pressed nothing is read or resent with another version. Reloading reads the
// saved settings again and replaces the form, its version and the unsaved
// line. Every failure keeps the entered values and the unsaved line. The next
// save sends the version of the last answer. The editor itself is #919's.
// Data: tests/data/mocks_data/ui/high-speed-save-feedback.json.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/high-speed-save-feedback.json"), "utf8"));
const cors = { "access-control-allow-origin": "*" };
const CLASSES = ["Vehicle", "Human"];
const BOOLEANS = ["rule_enabled", "statistical_enabled"];
const DETECTORS = { rule: "Rule-based", statistical: "Statistical" };
const SAVE = { rule: "Save rule", statistical: "Save settings" };
const SAVED = { rule: "Rule saved.", statistical: "Settings saved." };
const NOT_SAVED = { rule: "Rule not saved:", statistical: "Settings not saved:" };
const CONFLICT = "changed elsewhere since they were loaded";
const RELOAD = "Reload saved settings";

async function open(page) {
  const admin = await openAdmin(page, { high_speed: structuredClone(data.saved) });
  await page.route(/http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/rules\/high_speed\/parameters$/, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(data.parameters) }));
  await page.reload();
  return admin;
}

async function chooseView(page, view) {
  await pill(page, "High speed").check();
  await pill(page, DETECTORS[view]).check();
  await expect(page.getByRole("heading", { name: data.headings[view], exact: true })).toBeVisible();
}

const editor = (page) => page.getByRole("region", { name: "Rule editor", exact: true });
const status = (page) => editor(page).getByRole("status").filter({ hasText: /Saving…|saved|changed elsewhere/i });
const saveButton = (page, view) => page.getByRole("button", { name: SAVE[view], exact: true });
const reloadButton = (page) => page.getByRole("button", { name: RELOAD, exact: true });
function field(page, classType, setting) {
  const role = BOOLEANS.includes(setting) ? "checkbox" : "spinbutton";
  const label = data.parameters.parameters[setting].label;
  const name = setting === "speed_limit" ? `${label} (box heights/s)` : label;
  return page.getByRole("group", { name: classType, exact: true }).getByRole(role, { name, exact: true });
}
const displayed = (setting, value) => String(value);
const puts = (admin) => admin.puts.filter((entry) => entry.type === "high_speed");
const gets = (admin) => admin.gets.filter((entry) => entry.type === "high_speed").length;
const lastBody = (admin) => puts(admin).at(-1)?.body;
const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

async function enter(page, edits) {
  for (const { class: classType, setting, value } of edits) {
    if (BOOLEANS.includes(setting)) await field(page, classType, setting).setChecked(value);
    else await field(page, classType, setting).fill(displayed(setting, value));
  }
}

async function expectEntered(page, edits) {
  for (const { class: classType, setting, value } of edits) {
    if (BOOLEANS.includes(setting)) await expect(field(page, classType, setting)).toBeChecked({ checked: value });
    else await expect(field(page, classType, setting)).toHaveValue(displayed(setting, value));
  }
}

async function expectShown(page, view, configuration) {
  await expectEntered(page, CLASSES.flatMap((classType) =>
    data.views[view].map((setting) => ({ class: classType, setting, value: configuration[classType][setting] }))));
}

// the PUT body #919 decided: the whole configuration with its version
function bodyOf(configuration, { class: classType, setting, value }) {
  const { version, Vehicle, Human, n_min: nMin, timezone } = structuredClone(configuration);
  const body = { version, Vehicle, Human, n_min: nMin, timezone };
  body[classType][setting] = value;
  return body;
}

// holds the next high_speed request until the returned function is called
function hold(admin) {
  let release;
  admin.hold.high_speed = new Promise((resolve) => { release = resolve; });
  return () => release();
}

test("47-CT5-129 held_save_shows_saving_and_no_success_until_the_answer @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  const release = hold(admin);
  await saveButton(page, "rule").click();
  await expect.poll(() => puts(admin).length).toBe(1);
  await expect(status(page)).toHaveText("Saving…");
  await expect(saveButton(page, "rule")).toBeDisabled();
  await expect(editor(page)).not.toContainText(SAVED.rule);
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await expectEntered(page, data.edits.rule);
  release();
  await expect(status(page)).toHaveText(SAVED.rule);
  await expect(saveButton(page, "rule")).toBeEnabled();
  await expect(unsavedLine(page, SAVE.rule)).toHaveCount(0);
});

test("47-CT5-130 a_second_click_while_saving_sends_no_second_put @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  const release = hold(admin);
  await saveButton(page, "rule").dblclick();
  await expect(saveButton(page, "rule")).toBeDisabled();
  await saveButton(page, "rule").click({ force: true });
  release();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(puts(admin)).toHaveLength(1);
});

test("47-CT5-131 success_follows_the_answer_and_the_next_save_uses_its_version @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  admin.answer.high_speed = data.saved_answer;
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(lastBody(admin).version).toBe(data.saved.version);
  await expectEntered(page, data.edits.rule);
  await enter(page, [data.late_edit]);
  await expect(status(page)).toHaveCount(0);
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(puts(admin)).toHaveLength(2);
  expect(lastBody(admin)).toEqual(bodyOf(data.saved_answer.body, data.late_edit));
});

test("47-CT5-132 an_answer_for_an_older_draft_shows_no_success @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  const release = hold(admin);
  admin.answer.high_speed = data.saved_answer;
  await saveButton(page, "rule").click();
  await expect.poll(() => puts(admin).length).toBe(1);
  await enter(page, [data.late_edit]);
  release();
  // fetch completion includes React's handling of the answer
  await page.waitForLoadState("networkidle");
  await expect(editor(page)).not.toContainText(SAVED.rule);
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await expectEntered(page, [...data.edits.rule, data.late_edit]);
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(lastBody(admin)).toEqual(bodyOf(data.saved_answer.body, data.late_edit));
});

test("47-CT5-133 field_errors_are_shown_at_their_class_and_field_and_values_are_kept @issue-903", async ({ page }) => {
  const admin = await open(page);
  const { edits, answer, corrected } = data.validation.rule;
  await chooseView(page, "rule");
  await enter(page, edits);
  admin.answer.high_speed = answer;
  await saveButton(page, "rule").click();
  await expect(status(page)).toContainText(NOT_SAVED.rule);
  await expect(editor(page)).not.toContainText(SAVED.rule);
  for (const { field: name, message } of answer.body.errors) {
    if (!name.includes(".")) {
      await expect(status(page)).toContainText(message);
      continue;
    }
    const [classType, setting] = name.split(".");
    const control = field(page, classType, setting);
    await expect(control).toHaveAttribute("aria-invalid", "true");
    await expect(control).toHaveAccessibleDescription(new RegExp(escape(message)));
    const other = CLASSES.find((c) => c !== classType);
    await expect(field(page, other, setting)).not.toHaveAttribute("aria-invalid", "true");
  }
  await expect(field(page, "Vehicle", "speed_limit")).not.toHaveAttribute("aria-invalid", "true");
  await expectEntered(page, edits);
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await expect(saveButton(page, "rule")).toBeEnabled();
  // an edited field's message no longer applies
  await enter(page, [corrected]);
  await expect(field(page, corrected.class, corrected.setting)).not.toHaveAttribute("aria-invalid", "true");
  expect(puts(admin)).toHaveLength(1);
});

test("47-CT5-134 server_error_keeps_the_values_and_allows_a_retry @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  admin.answer.high_speed = data.failure;
  await saveButton(page, "rule").click();
  await expect(status(page)).toContainText(NOT_SAVED.rule);
  await expect(editor(page)).not.toContainText(SAVED.rule);
  await expectEntered(page, data.edits.rule);
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await expect(saveButton(page, "rule")).toBeEnabled();
  const first = lastBody(admin);
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(puts(admin)).toHaveLength(2);
  expect(lastBody(admin)).toEqual(first);
});

test("47-CT5-135 network_failure_keeps_the_values_and_shows_an_error @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  admin.answer.high_speed = "offline";
  await saveButton(page, "rule").click();
  await expect(status(page)).toContainText(NOT_SAVED.rule);
  await expect(editor(page)).not.toContainText(SAVED.rule);
  await expectEntered(page, data.edits.rule);
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(puts(admin)).toHaveLength(2);
});

test("47-CT5-136 version_conflict_is_explained_and_nothing_is_overwritten @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await expect(reloadButton(page)).toHaveCount(0);
  await enter(page, data.edits.rule);
  const reads = gets(admin);
  for (const attempt of [1, 2]) {
    admin.answer.high_speed = data.conflict;
    await saveButton(page, "rule").click();
    await expect.poll(() => puts(admin).length).toBe(attempt);
    await expect(status(page)).toContainText(NOT_SAVED.rule);
    await expect(status(page)).toContainText(CONFLICT);
    await expect(reloadButton(page)).toBeVisible();
    await expect(editor(page)).not.toContainText(SAVED.rule);
    await expectEntered(page, data.edits.rule);
    await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
    // never the conflict's current_version: that would overwrite silently
    expect(lastBody(admin).version).toBe(data.saved.version);
  }
  expect(gets(admin)).toBe(reads);
});

test("47-CT5-137 reload_after_a_conflict_shows_the_saved_settings_and_saves_their_version @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await enter(page, data.edits.rule);
  admin.answer.high_speed = data.conflict;
  await saveButton(page, "rule").click();
  await expect(reloadButton(page)).toBeVisible();
  admin.saved.high_speed = structuredClone(data.current);
  const reads = gets(admin);
  await reloadButton(page).click();
  await expect.poll(() => gets(admin)).toBeGreaterThan(reads);
  await expectShown(page, "rule", data.current);
  await expect(editor(page)).not.toContainText(CONFLICT);
  await expect(reloadButton(page)).toHaveCount(0);
  await expect(unsavedLine(page, SAVE.rule)).toHaveCount(0);
  await chooseView(page, "statistical");
  await expectShown(page, "statistical", data.current);
  await chooseView(page, "rule");
  const edit = data.after_reload_edit.rule;
  await enter(page, [edit]);
  await saveButton(page, "rule").click();
  await expect(status(page)).toHaveText(SAVED.rule);
  expect(lastBody(admin)).toEqual(bodyOf(data.current, edit));
});

test("47-CT5-138 statistical_view_gives_the_same_save_feedback @issue-903", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "statistical");
  await enter(page, data.edits.statistical);
  const release = hold(admin);
  await saveButton(page, "statistical").click();
  await expect(status(page)).toHaveText("Saving…");
  await expect(saveButton(page, "statistical")).toBeDisabled();
  await expect(editor(page)).not.toContainText(SAVED.statistical);
  release();
  await expect(status(page)).toHaveText(SAVED.statistical);
  await expect(unsavedLine(page, SAVE.statistical)).toHaveCount(0);

  const { edits, answer } = data.validation.statistical;
  await enter(page, edits);
  admin.answer.high_speed = answer;
  await saveButton(page, "statistical").click();
  await expect(status(page)).toContainText(NOT_SAVED.statistical);
  const [{ field: name, message }] = answer.body.errors;
  const [classType, setting] = name.split(".");
  await expect(field(page, classType, setting)).toHaveAttribute("aria-invalid", "true");
  await expect(field(page, classType, setting)).toHaveAccessibleDescription(new RegExp(escape(message)));
  await expect(field(page, CLASSES.find((c) => c !== classType), setting)).not.toHaveAttribute("aria-invalid", "true");
  await expectEntered(page, edits);

  admin.answer.high_speed = data.conflict;
  await saveButton(page, "statistical").click();
  await expect(status(page)).toContainText(CONFLICT);
  await expectEntered(page, edits);
  admin.saved.high_speed = structuredClone(data.current);
  await reloadButton(page).click();
  await expectShown(page, "statistical", data.current);
  await expect(unsavedLine(page, SAVE.statistical)).toHaveCount(0);
  const edit = data.after_reload_edit.statistical;
  await enter(page, [edit]);
  await saveButton(page, "statistical").click();
  await expect(status(page)).toHaveText(SAVED.statistical);
  expect(lastBody(admin)).toEqual(bodyOf(data.current, edit));
});
