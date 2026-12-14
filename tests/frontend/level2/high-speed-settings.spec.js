import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { answerDiscard, deleteButton, discardDialog, discardMessage, openAdmin, pill, unsavedLine } from "../admin-helpers.js";

// #919 (FR-193 to FR-195): the High speed editor in Admin (test issue #973).
// Admin -> "High speed" -> Rule-based or Statistical edits one
// high_speed.json per camera (#917): per class (groups "Vehicle", "Human")
// Rule detection, High speed threshold (box heights/s, #1246) and Confirmation time
// in Rule-based ("live after confirmation"), Statistical detection and
// Statistical sensitivity in Statistical ("completed-track processing").
// Labels, help, defaults and ranges come from GET
// /cameras/{id}/rules/high_speed/parameters (decided in the tester session),
// served from config/defaults/high_speed.json; this spec routes it after
// openAdmin and reloads. Out-of-range input is blocked at the field before
// any PUT; the PUT is the whole configuration with version (null after a
// 404) and n_min/timezone unchanged. Choosing a view never changes the other
// method. Save feedback, 422 and 409 are #903's and not tested here. Help
// facts are tests/data/expected_results/ct5/high_speed_help_facts.json.
// Data: tests/data/mocks_data/ui/high-speed-settings.json.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/high-speed-settings.json"), "utf8"));
const facts = JSON.parse(fs.readFileSync(path.join(root, "tests/data/expected_results/ct5/high_speed_help_facts.json"), "utf8")).facts;
const cors = { "access-control-allow-origin": "*" };
const CLASSES = ["Vehicle", "Human"];
const BOOLEANS = ["rule_enabled", "statistical_enabled"];
const DETECTORS = { rule: "Rule-based", statistical: "Statistical" };
const SAVE = { rule: "Save rule", statistical: "Save settings" };
const viewOf = (setting) => (data.views.rule.includes(setting) ? "rule" : "statistical");

async function open(page, { saved = data.saved, camera2 = data.camera_2, parameters = data.parameters } = {}) {
  const stored = {};
  if (saved) stored.high_speed = structuredClone(saved);
  if (camera2) stored["2:high_speed"] = structuredClone(camera2);
  const admin = await openAdmin(page, stored);
  admin.parameters = [];
  await page.route(/http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/rules\/high_speed\/parameters$/, (route) => {
    admin.parameters.push(route.request().url());
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(parameters) });
  });
  await page.reload();
  return admin;
}

async function chooseView(page, view) {
  await pill(page, "High speed").check();
  await pill(page, DETECTORS[view]).check();
  await expect(page.getByRole("heading", { name: data.headings[view], exact: true })).toBeVisible();
}

const group = (page, classType) => page.getByRole("group", { name: classType, exact: true });
const labelOf = (setting, parameters = data.parameters) => parameters.parameters[setting].label;
function field(page, classType, setting, parameters = data.parameters) {
  const role = BOOLEANS.includes(setting) ? "checkbox" : "spinbutton";
  const label = labelOf(setting, parameters);
  const name = setting === "speed_limit" ? `${label} (${data.units.speed_limit})` : label;
  return group(page, classType).getByRole(role, { name, exact: true });
}
const displayed = (setting, value) => (value === null ? "" : String(value));
const puts = (admin) => admin.puts.filter((entry) => entry.type === "high_speed");
const lastBody = (admin) => puts(admin).at(-1)?.body;
const saveIn = (page, view) => page.getByRole("button", { name: SAVE[view], exact: true }).click();
const factsMatch = (setting, text) => facts[setting].every((pattern) => new RegExp(pattern, "i").test(text));

async function expectSaved(page, saved) {
  for (const view of ["rule", "statistical"]) {
    await chooseView(page, view);
    for (const classType of CLASSES) {
      for (const setting of data.views[view]) {
        const value = saved[classType][setting];
        const control = field(page, classType, setting);
        if (BOOLEANS.includes(setting)) await expect(control).toBeChecked({ checked: value });
        else await expect(control).toHaveValue(displayed(setting, value));
      }
    }
  }
}

test("47-CT5-114 high_speed_event_has_rule_based_and_statistical_views @issue-919", async ({ page }) => {
  const admin = await open(page);
  for (const view of ["rule", "statistical"]) {
    await chooseView(page, view);
    await expect(page.getByText(new RegExp(data.markers[view], "i")).first()).toBeVisible();
  }
  await page.getByRole("button", { name: "About Event", exact: true }).click();
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toContainText("High speed");
  expect(admin.gets.some((entry) => entry.type === "high_speed" && entry.camera === data.camera_id)).toBe(true);
  expect(admin.parameters.some((url) => url.includes(`/cameras/${data.camera_id}/`))).toBe(true);
});

test("47-CT5-115 saved_settings_of_both_classes_are_shown_with_units @issue-919", async ({ page }) => {
  const admin = await open(page);
  await expectSaved(page, data.saved);
  await chooseView(page, "rule");
  for (const classType of CLASSES) {
    for (const unit of Object.values(data.units)) await expect(group(page, classType)).toContainText(unit);
  }
  expect(puts(admin)).toEqual([]);
  expect(admin.deletes).toEqual([]);
});

test("47-CT5-116 without_saved_settings_the_service_defaults_are_shown @issue-919", async ({ page }) => {
  await open(page, { saved: null });
  const defaults = Object.fromEntries(CLASSES.map((classType) => [classType, Object.fromEntries(
    [...data.views.rule, ...data.views.statistical].map((setting) => [setting, data.parameters.parameters[setting].default]),
  )]));
  await expectSaved(page, defaults);
});

test("47-CT5-117 each_class_is_saved_on_its_own_with_the_full_body @issue-919", async ({ page }) => {
  const admin = await open(page);
  const { class: classType, setting, value } = data.edit;
  await chooseView(page, "rule");
  await field(page, classType, setting).fill(displayed(setting, value));
  await saveIn(page, "rule");
  const { version, Vehicle, Human, n_min: nMin, timezone } = data.saved;
  const expected = { version, Vehicle, Human, n_min: nMin, timezone };
  expected[classType] = { ...expected[classType], [setting]: value };
  await expect.poll(() => lastBody(admin)).toEqual(expected);

  // a first save after a 404 sends version null and the service's defaults
  await page.goto("about:blank");
  await page.unrouteAll({ behavior: "ignoreErrors" });
  const fresh = await open(page, { saved: null });
  await chooseView(page, "rule");
  for (const name of CLASSES) await field(page, name, "speed_limit").fill(displayed("speed_limit", data.saved[name].speed_limit));
  await saveIn(page, "rule");
  const parameters = data.parameters.parameters;
  const classDefaults = (name) => ({
    ...Object.fromEntries(Object.keys(data.saved[name]).map((key) => [key, parameters[key].default])),
    speed_limit: data.saved[name].speed_limit,
  });
  await expect.poll(() => lastBody(fresh)).toEqual({
    version: null, Vehicle: classDefaults("Vehicle"), Human: classDefaults("Human"),
    n_min: parameters.n_min.default, timezone: parameters.timezone.default,
  });
});

test("47-CT5-118 rule_and_statistical_detection_toggle_independently @issue-919", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  await field(page, "Vehicle", "rule_enabled").uncheck();
  await field(page, "Human", "rule_enabled").check();
  await saveIn(page, "rule");
  await expect.poll(() => puts(admin).length).toBe(1);
  await chooseView(page, "statistical");
  await field(page, "Vehicle", "statistical_enabled").check();
  await field(page, "Human", "statistical_enabled").uncheck();
  await saveIn(page, "statistical");
  await expect.poll(() => puts(admin).length).toBe(2);
  const body = lastBody(admin);
  expect([body.Vehicle.rule_enabled, body.Vehicle.statistical_enabled]).toEqual([false, true]);
  expect([body.Human.rule_enabled, body.Human.statistical_enabled]).toEqual([true, false]);
});

test("47-CT5-119 choosing_a_method_view_never_disables_the_other_method @issue-919", async ({ page }) => {
  const admin = await open(page);
  for (const view of ["rule", "statistical", "rule", "statistical"]) await chooseView(page, view);
  expect(puts(admin)).toEqual([]);
  await expectSaved(page, data.saved);

  await chooseView(page, "rule");
  await field(page, "Vehicle", "t_speed").fill("3");
  await saveIn(page, "rule");
  await expect.poll(() => puts(admin).length).toBe(1);
  for (const classType of CLASSES) {
    for (const setting of data.views.statistical) expect(lastBody(admin)[classType][setting]).toBe(data.saved[classType][setting]);
  }
  await chooseView(page, "statistical");
  await field(page, "Human", "percentile").fill("96");
  await saveIn(page, "statistical");
  await expect.poll(() => puts(admin).length).toBe(2);
  const body = lastBody(admin);
  expect(body.Vehicle.t_speed).toBe(3);
  for (const classType of CLASSES) {
    for (const setting of ["rule_enabled", "speed_limit"]) expect(body[classType][setting]).toBe(data.saved[classType][setting]);
  }
});

test("47-CT5-120 allowed_boundaries_are_saved @issue-919", async ({ page }) => {
  const admin = await open(page);
  for (const view of ["rule", "statistical"]) {
    await chooseView(page, view);
    for (const { class: classType, setting, value } of data.boundaries.filter((b) => viewOf(b.setting) === view)) {
      await field(page, classType, setting).fill(displayed(setting, value));
      const before = puts(admin).length;
      await saveIn(page, view);
      await expect.poll(() => puts(admin).length).toBe(before + 1);
      expect(lastBody(admin)[classType][setting]).toBe(value);
    }
  }
});

test("47-CT5-121 values_outside_the_ranges_are_blocked_with_a_message @issue-919", async ({ page }) => {
  const admin = await open(page);
  for (const view of ["rule", "statistical"]) {
    for (const { class: classType, setting, value, bounds } of data.invalid.filter((c) => viewOf(c.setting) === view)) {
      await page.reload();
      await chooseView(page, view);
      const control = field(page, classType, setting);
      await control.fill(value);
      await expect(control).toHaveAttribute("aria-invalid", "true");
      for (const bound of bounds) await expect(control).toHaveAccessibleDescription(new RegExp(bound.replace(".", "\\.")));
      const other = CLASSES.find((name) => name !== classType);
      await expect(field(page, other, setting)).not.toHaveAttribute("aria-invalid", "true");
      await saveIn(page, view);
      expect(puts(admin), `${classType} ${setting} ${value}`).toEqual([]);
    }
  }
});

test("47-CT5-122 labels_ranges_and_help_come_from_the_configuration_service @issue-919", async ({ page }) => {
  const changed = data.changed_parameters;
  const admin = await open(page, { parameters: changed });
  for (const [setting, value] of data.changed_checks.blocked) {
    await page.reload();
    await chooseView(page, viewOf(setting));
    const control = field(page, "Vehicle", setting, changed);
    await control.fill(value);
    await expect(control).toHaveAttribute("aria-invalid", "true");
  }
  expect(puts(admin)).toEqual([]);
  for (const [setting, value] of data.changed_checks.saved) {
    await page.reload();
    await chooseView(page, viewOf(setting));
    await field(page, "Vehicle", setting, changed).fill(String(value));
    const before = puts(admin).length;
    await saveIn(page, viewOf(setting));
    await expect.poll(() => puts(admin).length).toBe(before + 1);
    expect(lastBody(admin).Vehicle[setting]).toBe(value);
  }
  await chooseView(page, "rule");
  const label = labelOf("t_speed", changed);
  await group(page, "Vehicle").getByRole("button", { name: `About ${label}`, exact: true }).click();
  await expect(page.getByRole("region", { name: `About ${label}`, exact: true })).toContainText(changed.parameters.t_speed.help);
});

test("47-CT5-123 info_buttons_explain_units_perspective_t_speed_and_percentile @issue-919", async ({ page }) => {
  const admin = await open(page);
  for (const view of ["rule", "statistical"]) {
    await chooseView(page, view);
    for (const setting of data.views[view]) {
      const label = labelOf(setting);
      const help = data.parameters.parameters[setting].help;
      expect(factsMatch(setting, help), setting).toBe(true);
      await page.getByRole("button", { name: `About ${label}`, exact: true }).first().click();
      const region = page.getByRole("region", { name: `About ${label}`, exact: true });
      await expect(region).toContainText(help);
      await page.keyboard.press("Escape");
      await expect(region).toBeHidden();
    }
  }
  expect(puts(admin)).toEqual([]);
  await expectSaved(page, data.saved);
});

test("47-CT5-124 saved_values_are_shown_again_after_reload @issue-919", async ({ page }) => {
  const admin = await open(page);
  const { class: classType, setting, value } = data.edit;
  await chooseView(page, "rule");
  await field(page, classType, setting).fill(displayed(setting, value));
  await saveIn(page, "rule");
  await expect.poll(() => puts(admin).length).toBe(1);
  // the version the save answered and the GET after a reload serves
  const answered = admin.saved.high_speed.version;
  expect(answered).toBeTruthy();
  await page.reload();
  await chooseView(page, "rule");
  await expect(field(page, classType, setting)).toHaveValue(displayed(setting, value));
  await page.getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("link", { name: "Admin", exact: true }).click();
  await chooseView(page, "rule");
  await expect(field(page, classType, setting)).toHaveValue(displayed(setting, value));
  await field(page, "Human", "t_speed").fill("4");
  await saveIn(page, "rule");
  await expect.poll(() => puts(admin).length).toBe(2);
  expect(lastBody(admin).version).toBe(answered);
});

test("threshold is shown as saved in box heights per second with a unit hint @issue-1246", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  const { loaded, edited, saved_limit, hint, cleared_message } = data.threshold;
  const vehicle = field(page, "Vehicle", "speed_limit");
  await expect(vehicle).toHaveValue(loaded);
  await expect(group(page, "Vehicle").getByText(hint, { exact: true })).toBeVisible();
  await expect(vehicle).toHaveAccessibleDescription(new RegExp(hint.replace(".", "\\.")));
  await expect(page.getByText(cleared_message)).toHaveCount(0);

  await vehicle.fill(edited);
  await saveIn(page, "rule");
  await expect.poll(() => lastBody(admin)?.Vehicle.speed_limit).toBe(saved_limit);
  await expect(page.getByText("Rule saved.", { exact: true })).toBeVisible();
  await page.reload();
  await chooseView(page, "rule");
  await expect(vehicle).toHaveValue(edited);
});

test("a cleared threshold asks for a new one until it is saved @issue-1246", async ({ page }) => {
  const { cleared, cleared_message, edited, saved_limit } = data.threshold;
  const admin = await open(page, { saved: cleared });
  await chooseView(page, "rule");
  for (const classType of CLASSES) {
    await expect(field(page, classType, "speed_limit")).toHaveValue("");
    await expect(group(page, classType).getByText(cleared_message, { exact: true })).toBeVisible();
  }
  for (const classType of CLASSES) await field(page, classType, "speed_limit").fill(edited);
  await saveIn(page, "rule");
  await expect.poll(() => lastBody(admin)?.Vehicle.speed_limit).toBe(saved_limit);
  await expect(page.getByText("Rule saved.", { exact: true })).toBeVisible();
  await expect(page.getByText(cleared_message)).toHaveCount(0);
  await page.reload();
  await chooseView(page, "rule");
  await expect(page.getByText(cleared_message)).toHaveCount(0);
});

test("47-CT5-125 delete_rule_removes_high_speed_for_this_camera_only @issue-919", async ({ page }) => {
  const admin = await open(page);
  await chooseView(page, "rule");
  const dialog = page.getByRole("alertdialog", { name: "Delete rule?", exact: true });
  await deleteButton(page).click();
  await dialog.getByRole("button", { name: "Cancel", exact: true }).click();
  expect(admin.deletes).toEqual([]);
  await deleteButton(page).click();
  await dialog.getByRole("button", { name: /delete/i }).click();
  await expect.poll(() => admin.deletes).toEqual([{ type: "high_speed", camera: data.camera_id }]);
  await expect(field(page, "Vehicle", "speed_limit")).toHaveValue("");
  await expect(field(page, "Vehicle", "t_speed")).toHaveValue(String(data.parameters.parameters.t_speed.default));
  await expect(pill(page, "High speed")).toHaveAccessibleDescription("Not configured");
  expect(admin.saved["2:high_speed"]).toBeTruthy();
});

test("47-CT5-126 clear_all_rules_includes_high_speed @issue-919", async ({ page }) => {
  const admin = await open(page);
  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
  await expect(confirmation).toContainText("High speed");
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => admin.deletes.some((entry) => entry.type === "high_speed" && entry.camera === data.camera_id)).toBe(true);
  await expect(pill(page, "High speed")).toHaveAccessibleDescription("Not configured");
  await chooseView(page, "rule");
  await expect(field(page, "Vehicle", "speed_limit")).toHaveValue("");
});

test("47-CT5-127 event_list_shows_the_high_speed_rule_state @issue-919", async ({ page }) => {
  const admin = await open(page);
  const state = pill(page, "High speed");
  await expect(state).toHaveAccessibleDescription("Enabled");
  await chooseView(page, "statistical");
  await expect(state).toHaveAccessibleDescription("Enabled");
  admin.saved.high_speed = structuredClone(data.all_off);
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Disabled");
  delete admin.saved.high_speed;
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Not configured");
  admin.answer.high_speed = { status: 500, body: { error: "unavailable" } };
  await page.reload();
  await expect(state).toHaveAccessibleDescription("Not loaded");
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await expect(state).toHaveAccessibleDescription("Enabled");
});

test("47-CT5-128 unsaved_changes_ask_before_switching_event_detector_or_camera @issue-919", async ({ page }) => {
  await open(page);
  const { class: classType, setting, value } = data.edit;
  await chooseView(page, "rule");
  await field(page, classType, setting).fill(displayed(setting, value));
  await expect(unsavedLine(page, SAVE.rule)).toBeVisible();
  await pill(page, DETECTORS.statistical).click();
  await expect(discardDialog(page)).toContainText(discardMessage("High speed", DETECTORS.rule));
  await answerDiscard(page, "Cancel");
  await expect(field(page, classType, setting)).toHaveValue(displayed(setting, value));
  await pill(page, DETECTORS.statistical).click();
  await answerDiscard(page, "Discard");
  await expect(page.getByRole("heading", { name: data.headings.statistical, exact: true })).toBeVisible();
  await pill(page, DETECTORS.rule).check();
  await expect(field(page, classType, setting)).toHaveValue(displayed(setting, data.saved[classType][setting]));
  await field(page, classType, setting).fill(displayed(setting, value));
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  await expect(page.getByRole("alertdialog").getByRole("button", { name: "Switch camera", exact: true })).toBeVisible();
});
