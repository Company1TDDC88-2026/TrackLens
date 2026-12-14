import { expect, test } from "@playwright/test";
import { pill, unsavedLine } from "../admin-helpers.js";
import {
  TYPE, advancedToggle, bodyOf, cameraChoice, chooseObstruction, data, editor, enter, expectEntered, expectShown,
  field, labelOf, lastBody, openAdvanced, openObstruction, puts, saveButton, shownValue,
} from "../obstruction-helpers.js";

// #1166 (FR-205 to FR-207): the Camera obstruction editor in Admin (test
// issue #1184); the editor and the API it reads are described in
// tests/frontend/obstruction-helpers.js. Opening it reads the selected
// camera's settings; Enabled and K are edited in the main view, where W and
// A_min are shown as values ("<label> ... <value>"), and W, A_min, lower
// percentile and N_activity only in Advanced settings. Labels and help come
// from GET's parameters table. The (i) "About Camera obstruction" in the
// editor explains the event (FR-207). Its Event list state and Clear all
// rules follow AGENTS.md section 12. Readiness and Reset baseline are in
// camera-obstruction-readiness.spec.js, save feedback in
// camera-obstruction-save-feedback.spec.js. Help facts are the help_facts of
// tests/data/mocks_data/ui/camera-obstruction-settings.json.
const facts = data.help_facts;
const matchesAll = (patterns, text) => patterns.every((pattern) => new RegExp(pattern, "i").test(text));
const about = (page, name) => page.getByRole("region", { name: `About ${name}`, exact: true });

async function openHelp(page, name) {
  await page.getByRole("button", { name: `About ${name}`, exact: true }).first().click();
  await expect(about(page, name)).toBeVisible();
  return about(page, name);
}

test("48-CT5-59 obstruction_is_statistical_and_loads_the_cameras_saved_settings @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await expect(pill(page, data.detector)).toBeChecked();
  expect(admin.gets.some((entry) => entry.type === TYPE && entry.camera === 1)).toBe(true);
  await expect(field(page, "enabled")).toBeChecked();
  await expect(field(page, "k_windows")).toHaveValue(String(data.saved.k_windows));
  for (const setting of data.shown) await expect(editor(page)).toContainText(shownValue(setting, data.saved[setting]));
  await page.getByRole("button", { name: "About Event", exact: true }).click();
  await expect(about(page, "Event")).toContainText(data.event);
  expect(puts(admin)).toEqual([]);
});

test("48-CT5-60 w_and_a_min_are_shown_in_the_main_view_and_edited_only_in_advanced @issue-1166", async ({ page }) => {
  await openObstruction(page);
  await chooseObstruction(page);
  await expect(advancedToggle(page)).toHaveAttribute("aria-expanded", "false");
  for (const setting of data.advanced) await expect(field(page, setting)).toHaveCount(0);
  for (const setting of data.shown) await expect(editor(page)).toContainText(shownValue(setting, data.saved[setting]));
  await openAdvanced(page);
  await expect(advancedToggle(page)).toHaveAttribute("aria-expanded", "true");
  await expectShown(page, data.saved);
  // the main inputs are not repeated in Advanced settings
  for (const setting of data.main) await expect(field(page, setting)).toHaveCount(1);
});

test("48-CT5-61 without_saved_settings_the_defaults_show_learning_off @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page, { saved: null });
  await chooseObstruction(page);
  await expectShown(page, data.defaults);
  await expect(field(page, "enabled")).not.toBeChecked();
  await expect(editor(page)).toContainText(/learning is off/i);
  expect(puts(admin)).toEqual([]);
});

test("48-CT5-62 enabled_and_k_are_saved_with_the_full_body_and_version @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await enter(page, data.edits.main);
  await saveButton(page).click();
  await expect.poll(() => lastBody(admin, 1)).toEqual(bodyOf(data.saved, data.edits.main));

  // a first save sends version null and the service's defaults
  await page.goto("about:blank");
  await page.unrouteAll({ behavior: "ignoreErrors" });
  const fresh = await openObstruction(page, { saved: null });
  await chooseObstruction(page);
  await enter(page, data.edits.first_save);
  await saveButton(page).click();
  await expect.poll(() => lastBody(fresh, 1)).toEqual(bodyOf({ ...data.defaults, version: null }, data.edits.first_save));
});

test("48-CT5-63 advanced_settings_are_saved_and_shown_again_after_reload @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await enter(page, data.edits.advanced);
  await saveButton(page).click();
  await expect.poll(() => lastBody(admin, 1)).toEqual(bodyOf(data.saved, data.edits.advanced));
  const answered = admin.obstruction[1].version;
  await page.reload();
  await chooseObstruction(page);
  await expectEntered(page, data.edits.advanced);
  for (const { setting, value } of data.edits.advanced.filter(({ setting }) => data.shown.includes(setting))) {
    await expect(editor(page)).toContainText(shownValue(setting, value));
  }
  await enter(page, [data.edits.after]);
  await saveButton(page).click();
  await expect.poll(() => puts(admin, 1).length).toBe(2);
  expect(lastBody(admin, 1).version).toBe(answered);
});

test("48-CT5-64 advanced_help_says_w_restarts_learning_and_percentile_or_count_reuse_samples @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await openAdvanced(page);
  for (const setting of ["k_windows", ...data.advanced]) {
    const help = data.parameters[setting].help;
    if (facts[setting]) expect(matchesAll(facts[setting], help), setting).toBe(true);
    const region = await openHelp(page, labelOf(setting));
    await expect(region).toContainText(help);
    await page.keyboard.press("Escape");
    await expect(region).toBeHidden();
  }
  expect(puts(admin)).toEqual([]);
});

test("48-CT5-65 enabled_help_explains_pause_resume_and_learning_off_before_the_first_enable @issue-1166", async ({ page }) => {
  await openObstruction(page, { saved: null });
  await chooseObstruction(page);
  const help = data.parameters.enabled.help;
  expect(matchesAll(facts.enabled, help)).toBe(true);
  const region = await openHelp(page, labelOf("enabled"));
  await expect(region).toContainText(help);
});

test("48-CT5-66 info_explains_activity_loss_empty_frames_and_the_w_times_k_period @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  const region = await openHelp(page, data.event);
  const text = await region.innerText();
  for (const pattern of facts.event) expect(text, pattern).toMatch(new RegExp(pattern, "i"));
  expect(puts(admin)).toEqual([]);
});

test("48-CT5-67 another_camera_shows_its_own_settings_and_saves_only_there @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await expectShown(page, data.saved);
  await cameraChoice(page).selectOption("2");
  await chooseObstruction(page);
  await expectShown(page, data.camera_2);
  await enter(page, data.edits.camera_2);
  await saveButton(page).click();
  await expect.poll(() => lastBody(admin, 2)).toEqual(bodyOf(data.camera_2, data.edits.camera_2));
  // Wait for the completed save, not only the outgoing PUT, before switching.
  await expect(editor(page).getByRole("status").filter({ hasText: "Settings saved." })).toHaveText("Settings saved.");
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  expect(puts(admin, 1)).toEqual([]);
  expect(admin.obstruction[1]).toEqual(data.saved);
  await cameraChoice(page).selectOption("1");
  await chooseObstruction(page);
  await expectShown(page, data.saved);
});

test("48-CT5-68 event_list_state_and_clear_all_rules_include_camera_obstruction @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  const state = pill(page, data.event);
  await expect(state).toHaveAccessibleDescription("Enabled");
  admin.obstruction[1] = { ...data.saved, enabled: false };
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Disabled");
  admin.obstruction[1] = null;
  await page.reload();
  await expect(state).toHaveAccessibleDescription(/Not configured|not saved/);
  admin.obstruction[1] = structuredClone(data.saved);
  admin.answer[TYPE] = { status: 500, body: { error: "unavailable" } };
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Not loaded");
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Enabled");

  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  await expect(confirmation).toContainText(data.event);
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => admin.deletes.filter((entry) => entry.type === TYPE)).toEqual([{ type: TYPE, camera: 1 }]);
  await expect(state).toHaveAccessibleDescription(/Not configured|not saved/);
  await chooseObstruction(page);
  await expectShown(page, data.defaults);
  expect(admin.obstruction[2]).toEqual(data.camera_2);
});
