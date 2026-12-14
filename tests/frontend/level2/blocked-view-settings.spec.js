import { expect, test } from "@playwright/test";
import { pill } from "../admin-helpers.js";
import {
  bodyOf, cameraChoice, chooseBlockedView, data, editor, enter, expectShown, field, labelOf, lastBody,
  openBlockedView, puts, saveButton,
} from "../blocked-view-helpers.js";
import {
  chooseObstruction, data as obstruction, expectShown as expectObstructionShown,
} from "../obstruction-helpers.js";

// #1286 (FR-403, FR-404): the Blocked camera view editor in Admin (test issue
// #1301); the editor and the API it reads are described in
// tests/frontend/blocked-view-helpers.js. Opening it reads the selected
// camera's settings: Enabled and the confirmation duration, with labels and
// help from GET's parameters table. Its settings are saved apart from Camera
// obstruction's. Its Event list state and Clear all rules follow AGENTS.md
// section 12. Data: tests/data/mocks_data/ui/blocked-view-settings.json.
const about = (page, name) => page.getByRole("region", { name: `About ${name}`, exact: true });
const saved = (page) => editor(page).getByRole("status").filter({ hasText: "Settings saved." });

test("49-CT5-32 blocked_view_is_rule_based_and_loads_the_cameras_saved_settings @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  await expect(pill(page, data.detector)).toBeChecked();
  await expect(pill(page, "Statistical")).toHaveCount(0);
  expect(admin.gets.some((entry) => entry.type === "blocked_view" && entry.camera === 1)).toBe(true);
  await expectShown(page, data.saved);
  expect(puts(admin)).toEqual([]);
});

test("49-CT5-33 without_saved_settings_the_defaults_show_disabled_and_6_seconds @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page, { saved: null });
  await chooseBlockedView(page);
  await expectShown(page, data.defaults);
  const duration = field(page, "confirmation_seconds");
  const { min, max } = data.parameters.confirmation_seconds;
  await expect(duration).toHaveAttribute("min", String(min));
  await expect(duration).toHaveAttribute("max", String(max));
  for (const setting of data.keys) {
    await page.getByRole("button", { name: `About ${labelOf(setting)}`, exact: true }).first().click();
    await expect(about(page, labelOf(setting))).toContainText(data.parameters[setting].help);
    await page.keyboard.press("Escape");
  }
  expect(puts(admin)).toEqual([]);
});

test("49-CT5-34 durations_2_and_540_are_saved_with_the_full_body_and_version @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  let version = data.saved.version;
  for (const seconds of data.boundaries) {
    await enter(page, { seconds });
    await saveButton(page).click();
    await expect.poll(() => lastBody(admin, 1)).toEqual(bodyOf({ ...data.saved, version }, { confirmation_seconds: seconds }));
    await expect(saved(page)).toBeVisible();
    version = admin.blocked[1].version;
  }

  // a first save sends version null and the defaults with the edits
  await page.goto("about:blank");
  await page.unrouteAll({ behavior: "ignoreErrors" });
  const fresh = await openBlockedView(page, { saved: null });
  await chooseBlockedView(page);
  await enter(page, { enabled: true });
  await saveButton(page).click();
  await expect.poll(() => lastBody(fresh, 1)).toEqual(bodyOf({ ...data.defaults, version: null }, { enabled: true }));
});

test("49-CT5-35 out_of_range_and_fractional_durations_are_rejected_and_the_saved_values_kept @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  // a valid duration is saved
  await enter(page, { seconds: data.valid_edit });
  await saveButton(page).click();
  await expect(saved(page)).toBeVisible();
  const stored = structuredClone(admin.blocked[1]);
  expect(stored.confirmation_seconds).toBe(data.valid_edit);

  for (const seconds of data.rejected) {
    await enter(page, { seconds });
    // the editor may refuse the value itself, with Save disabled
    if (await saveButton(page).isEnabled()) await saveButton(page).click();
    // rejected in the editor or by the API's 422: shown at the field, never saved
    await expect(field(page, "confirmation_seconds")).toHaveAttribute("aria-invalid", "true");
    expect(admin.blocked[1]).toEqual(stored);
  }
  await page.reload();
  await chooseBlockedView(page);
  await expectShown(page, stored);
});

test("49-CT5-36 saved_settings_are_shown_again_after_reload @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  await enter(page, { enabled: false, seconds: data.valid_edit });
  await saveButton(page).click();
  await expect(saved(page)).toBeVisible();
  const answered = admin.blocked[1].version;
  await page.reload();
  await chooseBlockedView(page);
  await expectShown(page, { enabled: false, confirmation_seconds: data.valid_edit });
  await enter(page, { enabled: true });
  await saveButton(page).click();
  await expect.poll(() => puts(admin, 1).length).toBe(2);
  expect(lastBody(admin, 1).version).toBe(answered);
});

test("49-CT5-37 another_camera_shows_its_own_settings_and_saves_only_there @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  await expectShown(page, data.saved);
  await cameraChoice(page).selectOption("2");
  await chooseBlockedView(page);
  await expectShown(page, data.camera_2);
  await enter(page, { seconds: data.camera_2_edit });
  await saveButton(page).click();
  await expect.poll(() => lastBody(admin, 2)).toEqual(bodyOf(data.camera_2, { confirmation_seconds: data.camera_2_edit }));
  await expect(saved(page)).toBeVisible();
  expect(puts(admin, 1)).toEqual([]);
  expect(admin.blocked[1]).toEqual(data.saved);
  await cameraChoice(page).selectOption("1");
  await chooseBlockedView(page);
  await expectShown(page, data.saved);
});

test("49-CT5-38 saving_blocked_view_leaves_camera_obstruction_untouched @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  await chooseBlockedView(page);
  await enter(page, { enabled: false, seconds: data.valid_edit });
  await saveButton(page).click();
  await expect.poll(() => lastBody(admin, 1)).toEqual(bodyOf(data.saved, { enabled: false, confirmation_seconds: data.valid_edit }));
  await expect(saved(page)).toBeVisible();
  expect(puts(admin, undefined, "camera_obstruction")).toEqual([]);
  expect(admin.obstruction[1]).toEqual(obstruction.saved);
  // Camera obstruction's own editor still shows its own switch and settings
  await chooseObstruction(page);
  await expectObstructionShown(page, obstruction.saved);
});

test("49-CT5-39 event_list_state_and_clear_all_rules_include_blocked_view @issue-1286", async ({ page }) => {
  const admin = await openBlockedView(page);
  const state = pill(page, data.event);
  await expect(state).toHaveAccessibleDescription("Enabled");
  admin.blocked[1] = { ...data.saved, enabled: false };
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Disabled");
  admin.blocked[1] = null;
  await page.reload();
  await expect(state).toHaveAccessibleDescription(/Not configured|not saved/);
  admin.blocked[1] = structuredClone(data.saved);
  admin.answer.blocked_view = { status: 500, body: { error: "unavailable" } };
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Not loaded");
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Enabled");

  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  await expect(confirmation).toContainText(data.event);
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => admin.deletes.filter((entry) => entry.type === "blocked_view")).toEqual([{ type: "blocked_view", camera: 1 }]);
  await expect(state).toHaveAccessibleDescription(/Not configured|not saved/);
  await chooseBlockedView(page);
  await expectShown(page, data.defaults);
  expect(admin.blocked[2]).toEqual(data.camera_2);
});
