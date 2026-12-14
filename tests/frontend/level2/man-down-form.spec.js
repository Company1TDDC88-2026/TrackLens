import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  answerDiscard, choose, discardDialog, discardMessage, openAdmin, openEditor, pill, rules,
} from "../admin-helpers.js";

const fixture = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/man-down.json"),
  "utf8",
));
const infoTexts = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/man-down-info.json"),
  "utf8",
));

const field = (page, name) => page.getByRole("spinbutton", { name, exact: true });
const enabled = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });
const advanced = (page) => page.getByRole("button", { name: /Advanced settings/i });

async function openManDown(page, saved = {}) {
  await openAdmin(page, saved);
  await openEditor(page, "man_down");
  await expect(page.getByRole("heading", { name: /Man down/i })).toBeVisible();
}

async function openManDownNavigation(page, saved = {}) {
  const state = await openAdmin(page, saved);
  await openEditor(page, "man_down");
  return state;
}

const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

async function chooseCamera(page, id, reply) {
  let asked = false;
  const native = async (dialog) => {
    asked = true;
    await (reply === "accept" ? dialog.accept() : dialog.dismiss());
  };
  page.once("dialog", native);
  await cameraChoice(page).selectOption(String(id));
  const dialog = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  try {
    await dialog.first().waitFor({ state: "visible", timeout: 1_500 });
  } catch {
    page.off("dialog", native);
    return asked;
  }
  const name = reply === "accept" ? /switch camera|confirm|continue/i : /cancel|keep|stay/i;
  await dialog.first().getByRole("button", { name }).click();
  return true;
}

test("46-248_man_down_form_renders_supplied_state_and_rule_based_method @issue-511", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  await expect(enabled(page)).toBeChecked();
  await expect(field(page, "Lying confirmation duration")).toHaveValue("12");
  await expect(field(page, "Upright ratio threshold")).toHaveValue("1.8");
  await expect(field(page, "Lying ratio threshold")).toHaveValue("0.7");
  await expect(field(page, "Upright confirmation duration")).toHaveValue("8");
  await expect(page.getByText("Rule-based", { exact: true })).toBeVisible();
});

test("46-249_man_down_numeric_edits_preserve_the_other_values @issue-511", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  await field(page, "Lying confirmation duration").fill("18");
  await field(page, "Upright ratio threshold").fill("2.0");
  await field(page, "Lying ratio threshold").fill("0.65");
  await field(page, "Upright confirmation duration").fill("11");

  await expect(field(page, "Lying confirmation duration")).toHaveValue("18");
  await expect(field(page, "Upright ratio threshold")).toHaveValue("2.0");
  await expect(field(page, "Lying ratio threshold")).toHaveValue("0.65");
  await expect(field(page, "Upright confirmation duration")).toHaveValue("11");
  await expect(enabled(page)).toBeChecked();
});

test("46-250_man_down_advanced_section_preserves_values_when_collapsed @issue-511", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });

  await expect(field(page, "Upright ratio threshold")).toBeHidden();
  await advanced(page).click();
  await expect(field(page, "Upright ratio threshold")).toBeVisible();
  await expect(field(page, "Upright ratio threshold")).toHaveValue("1.8");
  await expect(field(page, "Lying ratio threshold")).toHaveValue("0.7");
  await expect(field(page, "Upright confirmation duration")).toHaveValue("8");
  await advanced(page).click();
  await expect(field(page, "Upright ratio threshold")).toBeHidden();
});

test("46-150_man_down_controls_have_accessible_labels_and_keyboard_operation @issue-511", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  for (const name of [
    "Lying confirmation duration",
    "Upright ratio threshold",
    "Lying ratio threshold",
    "Upright confirmation duration",
  ]) {
    await expect(field(page, name)).toHaveAccessibleName(name);
  }
  await expect(enabled(page)).toHaveAccessibleName("Enabled");
  await enabled(page).focus();
  await page.keyboard.press("Space");
  await expect(enabled(page)).not.toBeChecked();
  await page.keyboard.press("Space");
  await expect(enabled(page)).toBeChecked();
});

test("46-151_man_down_values_are_isolated_between_cameras @issue-511", async ({ page }) => {
  await openManDown(page, {
    man_down: fixture.camera_1,
    [`2:man_down`]: fixture.camera_2,
  });
  await advanced(page).click();

  await expect(field(page, "Lying confirmation duration")).toHaveValue("12");
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await expect(field(page, "Lying confirmation duration")).toHaveValue("20");
  await expect(enabled(page)).not.toBeChecked();
  await expect(field(page, "Upright ratio threshold")).toHaveValue("2.1");
});

test("46-355_man_down_is_an_accessible_event_choice @issue-515", async ({ page }) => {
  await openManDownNavigation(page, { ...rules.saved, man_down: fixture.camera_1 });

  for (const name of ["Wrong way", "Forbidden zone", "Long dwell", "Man down"]) {
    await expect(page.getByRole("radio", { name, exact: true })).toBeVisible();
  }
  const manDown = page.getByRole("radio", { name: "Man down", exact: true });
  await manDown.focus();
  await page.keyboard.press("Space");
  await expect(manDown).toBeChecked();
  await page.getByRole("radio", { name: "Wrong way", exact: true }).check();
  await expect(page.getByRole("radio", { name: "Wrong way", exact: true })).toBeChecked();
});

test("46-356_man_down_renders_the_selected_camera_values @issue-515", async ({ page }) => {
  await openManDownNavigation(page, {
    man_down: fixture.camera_1,
    [`${fixture.camera_2.camera_id}:man_down`]: fixture.camera_2,
  });

  await expect(page.getByRole("heading", { name: /Man down/i })).toBeVisible();
  await advanced(page).click();
  await expect(enabled(page)).toBeChecked();
  await expect(field(page, "Lying confirmation duration")).toHaveValue("12");
  await expect(field(page, "Upright ratio threshold")).toHaveValue("1.8");
  await expect(page.getByRole("heading", { name: /Wrong way configuration/i })).toHaveCount(0);
  await cameraChoice(page).selectOption(String(fixture.camera_2.camera_id));
  await expect(enabled(page)).not.toBeChecked();
  await expect(field(page, "Lying confirmation duration")).toHaveValue("20");
  await expect(field(page, "Upright ratio threshold")).toHaveValue("2.1");
});

test("46-357_man_down_is_rule_based_when_selected_from_statistical_mode @issue-515", async ({ page }) => {
  await openManDownNavigation(page, { man_down: fixture.camera_1 });

  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByRole("heading", { name: "Statistical settings", exact: true })).toBeVisible();
  await openEditor(page, "man_down");
  await expect(page.getByRole("radio", { name: "Rule-based", exact: true })).toBeChecked();
  await expect(page.getByRole("radio", { name: "Statistical", exact: true })).toHaveCount(0);
});

// Since #673 no draft is kept: leaving the unsaved Man down asks, Cancel
// keeps the edit and Discard shows the saved settings when it opens again.
test("46-358_switching_editors_asks_and_discard_shows_the_saved_man_down_settings @issue-515 @issue-673", async ({ page }) => {
  const state = await openManDownNavigation(page, { man_down: fixture.camera_1 });
  const lying = field(page, "Lying confirmation duration");
  await expect(lying).toHaveValue(String(fixture.camera_1.lying_confirmation_duration));

  await lying.fill("18");
  await choose(page, "Wrong way");
  await expect(discardDialog(page)).toContainText(discardMessage("Man down", "Rule-based"));
  await answerDiscard(page, "Cancel");
  await expect(pill(page, "Man down")).toBeChecked();
  await expect(lying).toHaveValue("18");
  await choose(page, "Wrong way");
  await answerDiscard(page, "Discard");
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
  await choose(page, "Man down");
  await expect(discardDialog(page)).toHaveCount(0);
  await expect(lying).toHaveValue(String(fixture.camera_1.lying_confirmation_duration));
  await expect(page.getByRole("radio", { name: "Rule-based", exact: true })).toBeChecked();
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

test("46-359_camera_change_confirmation_keeps_or_replaces_man_down_draft @issue-515", async ({ page }) => {
  const state = await openManDownNavigation(page, {
    man_down: fixture.camera_1,
    [`${fixture.camera_2.camera_id}:man_down`]: fixture.camera_2,
  });

  await field(page, "Lying confirmation duration").fill("18");
  expect(await chooseCamera(page, fixture.camera_2.camera_id, "dismiss")).toBe(true);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 1");
  await expect(field(page, "Lying confirmation duration")).toHaveValue("18");
  expect(await chooseCamera(page, fixture.camera_2.camera_id, "accept")).toBe(true);
  await expect(cameraChoice(page).locator("option:checked")).toContainText("Camera 2");
  await expect(field(page, "Lying confirmation duration")).toHaveValue("20");
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

test("46-360_missing_man_down_values_show_unavailable_state_without_defaults @issue-515", async ({ page }) => {
  await openManDownNavigation(page);

  await expect(page.getByText(/loading|unavailable|not available/i).first()).toBeVisible();
  await expect(page.getByRole("spinbutton")).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "Enabled", exact: true })).toHaveCount(0);
});

// #517 (FR-153): one (i) per Man down setting, with the #424 Info behaviour.
const BASIC_SETTINGS = ["Enabled", "Lying confirmation duration"];
const ADVANCED_SETTINGS = ["Upright ratio threshold", "Lying ratio threshold", "Upright confirmation duration"];
const SETTINGS = [...BASIC_SETTINGS, ...ADVANCED_SETTINGS];
const about = (page, name) => page.getByRole("button", { name: `About ${name}`, exact: true });
const explanation = (page, name) => page.getByRole("region", { name: `About ${name}`, exact: true });
const openExplanations = (page) => page.getByRole("region", { name: /^About / });

async function formState(page) {
  const state = {
    enabled: await enabled(page).isChecked(),
    advanced: await advanced(page).getAttribute("aria-expanded"),
  };
  for (const name of ["Lying confirmation duration", ...ADVANCED_SETTINGS]) {
    if (await field(page, name).count()) state[name] = await field(page, name).inputValue();
  }
  return state;
}

test("46-380_each_man_down_setting_has_one_accessible_info_button @issue-517", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });

  for (const name of BASIC_SETTINGS) {
    await expect(about(page, name)).toHaveCount(1);
    expect(await about(page, name).evaluate((element) => element.tagName)).toBe("BUTTON");
  }
  for (const name of ADVANCED_SETTINGS) await expect(about(page, name)).toHaveCount(0);

  await advanced(page).click();
  const section = page.locator(`[id="${await advanced(page).getAttribute("aria-controls")}"]`);
  for (const name of ADVANCED_SETTINGS) {
    await expect(about(page, name)).toHaveCount(1);
    await expect(section.getByRole("button", { name: `About ${name}`, exact: true })).toHaveCount(1);
    expect(await about(page, name).evaluate((element) => element.tagName)).toBe("BUTTON");
  }
});

test("46-381_man_down_info_buttons_open_by_click_and_keyboard_not_hover @issue-517", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  for (const name of SETTINGS) {
    await about(page, name).hover();
    await expect(explanation(page, name)).toBeHidden();
    for (const key of ["Enter", "Space"]) {
      await about(page, name).focus();
      await page.keyboard.press(key);
      await expect(explanation(page, name)).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(explanation(page, name)).toBeHidden();
    }
    await about(page, name).click();
    await expect(explanation(page, name)).toBeVisible();
    await page.keyboard.press("Escape");
  }
});

test("46-382_man_down_explanations_close_by_escape_outside_click_and_second_press @issue-517", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();
  const outside = page.getByRole("heading", { name: "Man down configuration", exact: true });

  for (const name of SETTINGS) {
    await about(page, name).click();
    await expect(explanation(page, name)).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(explanation(page, name)).toBeHidden();

    await about(page, name).click();
    await expect(explanation(page, name)).toBeVisible();
    await outside.click();
    await expect(explanation(page, name)).toBeHidden();

    await about(page, name).click();
    await expect(explanation(page, name)).toBeVisible();
    await about(page, name).click();
    await expect(explanation(page, name)).toBeHidden();
  }
});

test("46-383_only_one_explanation_is_open_including_admin_headings @issue-517", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  await page.getByRole("button", { name: "About Event", exact: true }).click();
  await expect(explanation(page, "Event")).toBeVisible();
  await about(page, "Lying confirmation duration").click();
  await expect(explanation(page, "Lying confirmation duration")).toBeVisible();
  await expect(explanation(page, "Event")).toHaveCount(0);
  await expect(openExplanations(page)).toHaveCount(1);

  for (const name of SETTINGS) {
    await about(page, name).click();
    await expect(explanation(page, name)).toBeVisible();
    await expect(openExplanations(page)).toHaveCount(1);
  }
  await page.getByRole("button", { name: "About Detector", exact: true }).click();
  await expect(explanation(page, "Detector")).toBeVisible();
  await expect(openExplanations(page)).toHaveCount(1);
});

test("46-384_opening_a_man_down_explanation_keeps_values_advanced_state_and_saves_nothing @issue-517", async ({ page }) => {
  const state = await openManDownNavigation(page, { man_down: fixture.camera_1 });
  await expect(page.getByRole("heading", { name: /Man down/i })).toBeVisible();

  for (const names of [BASIC_SETTINGS, SETTINGS]) {
    if (names === SETTINGS) await advanced(page).click();
    const before = await formState(page);
    for (const name of names) {
      await about(page, name).click();
      await expect(explanation(page, name)).toBeVisible();
      await about(page, name).click();
      await about(page, name).focus();
      await page.keyboard.press("Space");
      await expect(explanation(page, name)).toBeVisible();
      await page.keyboard.press("Escape");
      expect(await formState(page)).toEqual(before);
    }
  }
  await expect(page.getByRole("status").filter({ hasText: /unsaved|changed/i })).toHaveCount(0);
  expect(state.puts).toEqual([]);
  expect(state.deletes).toEqual([]);
});

test("46-385_man_down_explanations_state_unit_and_effect_of_higher_and_lower_values @issue-517", async ({ page }) => {
  await openManDown(page, { man_down: fixture.camera_1 });
  await advanced(page).click();

  for (const name of SETTINGS) {
    await about(page, name).click();
    for (const pattern of infoTexts[name]) {
      await expect(explanation(page, name)).toContainText(new RegExp(pattern, "i"));
    }
    await about(page, name).click();
  }
});

test.describe("phone", () => {
  test.use({ hasTouch: true });

  test("46-386_man_down_explanations_open_by_tap_and_fit_a_phone_viewport @issue-517", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await openManDown(page, { man_down: fixture.camera_1 });
    await advanced(page).tap();

    for (const name of SETTINGS) {
      await about(page, name).tap();
      await expect(explanation(page, name)).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
      await about(page, name).tap();
      await expect(explanation(page, name)).toBeHidden();
    }
  });
});
