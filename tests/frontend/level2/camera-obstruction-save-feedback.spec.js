import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { unsavedLine } from "../admin-helpers.js";
import {
  bodyOf, cameraChoice, chooseObstruction, data, editor, enter, escape, expectEntered, expectShown, field, gets, hold,
  lastBody, openObstruction, puts, saveButton,
} from "../obstruction-helpers.js";

// #1166 (FR-211, Camera obstruction): save feedback of the Camera
// obstruction editor (test issue #1184), as High speed's (#903,
// high-speed-save-feedback.spec.js). Only the PUT
// /cameras/{id}/rules/camera_obstruction answer decides the feedback: 200 the
// saved file, 422 {"errors": [{field, message}]} with the setting's name, 409
// {"error": "version_conflict", "current_version"}. One role="status" in the
// "Rule editor" region says "Saving…", then "Settings saved." only after a
// 200, or "Settings not saved: …". The button is disabled while saving. A 422
// marks each named field (aria-invalid, message in its description; the
// Advanced fields too); a 409 says the settings were "changed elsewhere since
// they were loaded" and shows "Reload saved settings", which reads the saved
// settings again and replaces the form, its version and the unsaved line.
// Every failure keeps the entered values and the unsaved line. Feedback
// belongs to its camera. The editor and its API are described in
// tests/frontend/obstruction-helpers.js.
// Data: tests/data/mocks_data/ui/camera-obstruction-save-feedback.json.
const feedback = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/camera-obstruction-save-feedback.json"), "utf8"));
const SAVED = "Settings saved.";
const NOT_SAVED = "Settings not saved:";
const CONFLICT = "changed elsewhere since they were loaded";
const status = (page) => editor(page).getByRole("status").filter({ hasText: /Saving…|saved|changed elsewhere/i });
const reloadButton = (page) => page.getByRole("button", { name: "Reload saved settings", exact: true });
const unsaved = (page) => unsavedLine(page, "Save settings");

test("48-CT5-74 held_save_shows_saving_and_success_only_after_the_answer @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await enter(page, feedback.edits);
  const release = hold(admin);
  await saveButton(page).click();
  await expect.poll(() => puts(admin, 1).length).toBe(1);
  await expect(status(page)).toHaveText("Saving…");
  await expect(saveButton(page)).toBeDisabled();
  await expect(editor(page)).not.toContainText(SAVED);
  await expect(unsaved(page)).toBeVisible();
  await expectEntered(page, feedback.edits);
  release();
  await expect(status(page)).toHaveText(SAVED);
  await expect(saveButton(page)).toBeEnabled();
  await expect(unsaved(page)).toHaveCount(0);
  expect(lastBody(admin, 1)).toEqual(bodyOf(data.saved, feedback.edits));
});

test("48-CT5-75 field_errors_are_shown_at_their_field_and_values_are_kept @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  const { edits, answer, untouched, corrected } = feedback.validation;
  await chooseObstruction(page);
  await enter(page, edits);
  admin.answer.camera_obstruction = answer;
  await saveButton(page).click();
  await expect(status(page)).toContainText(NOT_SAVED);
  await expect(editor(page)).not.toContainText(SAVED);
  await expectEntered(page, edits);
  for (const { field: setting, message } of answer.body.errors) {
    await expect(field(page, setting)).toHaveAttribute("aria-invalid", "true");
    await expect(field(page, setting)).toHaveAccessibleDescription(new RegExp(escape(message)));
  }
  await expect(field(page, untouched)).not.toHaveAttribute("aria-invalid", "true");
  await expect(unsaved(page)).toBeVisible();
  await expect(saveButton(page)).toBeEnabled();
  // an edited field's message no longer applies
  await enter(page, [corrected]);
  await expect(field(page, corrected.setting)).not.toHaveAttribute("aria-invalid", "true");
  expect(puts(admin, 1)).toHaveLength(1);
});

test("48-CT5-76 server_or_network_failure_keeps_the_values_and_allows_a_retry @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await enter(page, feedback.edits);
  admin.answer.camera_obstruction = feedback.failure;
  await saveButton(page).click();
  await expect(status(page)).toContainText(NOT_SAVED);
  await expect(editor(page)).not.toContainText(SAVED);
  await expectEntered(page, feedback.edits);
  await expect(unsaved(page)).toBeVisible();
  await expect(saveButton(page)).toBeEnabled();
  const first = lastBody(admin, 1);
  await saveButton(page).click();
  await expect(status(page)).toHaveText(SAVED);
  expect(puts(admin, 1)).toHaveLength(2);
  expect(lastBody(admin, 1)).toEqual(first);

  await enter(page, [feedback.offline_edit]);
  admin.answer.camera_obstruction = "offline";
  await saveButton(page).click();
  await expect(status(page)).toContainText(NOT_SAVED);
  await expectEntered(page, [feedback.offline_edit]);
  await expect(unsaved(page)).toBeVisible();
  await saveButton(page).click();
  await expect(status(page)).toHaveText(SAVED);
  expect(puts(admin, 1)).toHaveLength(4);
});

test("48-CT5-77 version_conflict_is_explained_and_reload_shows_the_saved_settings_and_version @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await expect(reloadButton(page)).toHaveCount(0);
  await enter(page, feedback.edits);
  const reads = gets(admin);
  for (const attempt of [1, 2]) {
    admin.answer.camera_obstruction = feedback.conflict;
    await saveButton(page).click();
    await expect.poll(() => puts(admin, 1).length).toBe(attempt);
    await expect(status(page)).toContainText(NOT_SAVED);
    await expect(status(page)).toContainText(CONFLICT);
    await expect(reloadButton(page)).toBeVisible();
    await expect(editor(page)).not.toContainText(SAVED);
    await expectEntered(page, feedback.edits);
    await expect(unsaved(page)).toBeVisible();
    // never the conflict's current_version: that would overwrite silently
    expect(lastBody(admin, 1).version).toBe(data.saved.version);
  }
  expect(gets(admin)).toBe(reads);

  admin.obstruction[1] = structuredClone(feedback.current);
  await reloadButton(page).click();
  await expect.poll(() => gets(admin)).toBeGreaterThan(reads);
  await expectShown(page, feedback.current);
  await expect(editor(page)).not.toContainText(CONFLICT);
  await expect(reloadButton(page)).toHaveCount(0);
  await expect(unsaved(page)).toHaveCount(0);
  await enter(page, [feedback.after_reload_edit]);
  await saveButton(page).click();
  await expect(status(page)).toHaveText(SAVED);
  expect(lastBody(admin, 1)).toEqual(bodyOf(feedback.current, [feedback.after_reload_edit]));
});

test("48-CT5-78 save_feedback_stays_with_its_camera @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  await chooseObstruction(page);
  await enter(page, feedback.edits);
  admin.answer.camera_obstruction = feedback.conflict;
  await saveButton(page).click();
  await expect(status(page)).toContainText(CONFLICT);
  await cameraChoice(page).selectOption("2");
  const switchCamera = page.getByRole("alertdialog").getByRole("button", { name: "Switch camera", exact: true });
  await switchCamera.click();
  await chooseObstruction(page);
  await expectShown(page, data.camera_2);
  await expect(editor(page)).not.toContainText(CONFLICT);
  await expect(reloadButton(page)).toHaveCount(0);
  await expect(status(page)).toHaveCount(0);
  await enter(page, [feedback.camera_2_edit]);
  await saveButton(page).click();
  await expect(status(page)).toHaveText(SAVED);
  expect(lastBody(admin, 2)).toEqual(bodyOf(data.camera_2, [feedback.camera_2_edit]));
  expect(puts(admin, 1)).toHaveLength(1);
  expect(admin.obstruction[1]).toEqual(data.saved);
});
