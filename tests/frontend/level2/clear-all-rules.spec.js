import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { cellStates, expectGrid, openAdmin, pill, rules } from "../admin-helpers.js";

// "Clear all rules" on Admin (#671, FR-108): one confirmed step deletes the
// selected camera's rule types with DELETE /cameras/{id}/rules/{type},
// all of them even if one fails. The editors then show nothing saved; Man down
// shows its defaults, read again. The statistical settings are left alone. The button sits in the #664 overview; these
// tests find it by its name anywhere on Admin, so they do not depend on how
// #664 is built. The overview's refresh is #664's to test.
// Since #1110 (FR-363) Vehicle exit and entry is one of the cleared types, so
// the tests that list or compare every type wait for #1110. Since #1146
// (FR-260) Overcrowding is one too, so those tests wait for #1146.
// Since #1181 (FR-294) Dead Zone is one too, so those tests wait for #1181.
const data = path.join(root, "tests/data/mocks_data/ui");
const read = (name) => JSON.parse(fs.readFileSync(path.join(data, name), "utf8"));
const clear = read("clear-all-rules.json");
const tailgating = read("tailgating-zone.json");
const manDown = read("man-down.json");
const statistics = read("statistics.json");
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const camera = clear.camera_id;
const TYPES = Object.keys(clear.types);

// Every rule type saved for the camera, the statistical settings readable,
// and GET man_down answering its defaults once nothing is saved, as the API
// does. state.statistics lists the methods sent to /statistics.
async function open(page) {
  const state = await openAdmin(page, {
    ...rules.saved, tailgating: tailgating.camera_1, man_down: manDown.camera_1,
  });
  state.statistics = [];
  // after openAdmin, so these answer before its general rule mock
  await page.route(`${API}/cameras/${camera}/statistics`, (route) => {
    state.statistics.push(route.request().method());
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(statistics.get) });
  });
  await page.route(`${API}/cameras/${camera}/rules/man_down`, (route) => {
    if (route.request().method() !== "GET" || state.saved.man_down) return route.fallback();
    state.gets.push({ type: "man_down", camera });
    return route.fulfill({ status: 200, contentType: "application/json", headers: cors,
      body: JSON.stringify(clear.man_down_defaults) });
  });
  await expect(clearAll(page)).toBeEnabled();
  return state;
}

const clearAll = (page) => page.getByRole("button", { name: "Clear all rules", exact: true });
const dialog = (page) => page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" }));
const deleted = (state) => state.deletes.filter((entry) => entry.camera === camera).map((entry) => entry.type).sort();

async function confirmClear(page) {
  await clearAll(page).click();
  const confirmation = dialog(page).first();
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect(dialog(page)).toHaveCount(0);
}

async function show(page, event, detector = "Rule-based") {
  await pill(page, event).check();
  await pill(page, detector).check();
}

const held = () => {
  let release;
  const promise = new Promise((resolve) => { release = resolve; });
  return { promise, release };
};

test("46-489 clear_all_rules_asks_first_and_cancel_or_escape_sends_nothing @issue-671", async ({ page }) => {
  const state = await open(page);
  await clearAll(page).click();
  const confirmation = dialog(page).first();
  await expect(confirmation).toBeVisible();
  const cancel = confirmation.getByRole("button", { name: "Cancel", exact: true });
  await expect(cancel).toBeFocused();
  await expect(confirmation).toContainText(`Camera ${camera}`);
  for (const name of Object.values(clear.types)) await expect(confirmation).toContainText(name);
  await expect(confirmation).toContainText(/unsaved/i);
  await cancel.click();
  await expect(dialog(page)).toHaveCount(0);

  await clearAll(page).click();
  await expect(confirmation).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog(page)).toHaveCount(0);
  expect(state.deletes).toEqual([]);
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("46-490 confirming_deletes_the_rule_types_of_the_camera @issue-671", async ({ page }) => {
  const state = await open(page);
  await confirmClear(page);
  await expect.poll(() => deleted(state)).toEqual([...TYPES].sort());
  expect(state.deletes.every((entry) => entry.camera === camera)).toBe(true);
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("46-491 a_failed_delete_is_named_and_the_others_are_still_cleared @issue-671", async ({ page }) => {
  const state = await open(page);
  const { failure } = clear;
  // the next request of that type is its DELETE
  state.answer[failure.type] = { status: failure.status, body: failure.body };
  await confirmClear(page);
  // all are sent, the failed one too
  await expect.poll(() => deleted(state)).toEqual([...TYPES].sort());
  const status = page.getByRole("status").filter({ hasText: failure.body.detail });
  await expect(status).toHaveCount(1);
  await expect(status).toContainText(clear.types[failure.type]);
  // the failed type keeps its saved value, a cleared one shows as cleared
  await show(page, clear.types[failure.type]);
  await expect(page.getByRole("spinbutton", { name: "Minutes", exact: true })).toHaveValue(rules.long_dwell.saved_fields.minutes);
  await expect(page.getByRole("spinbutton", { name: "Seconds", exact: true })).toHaveValue(rules.long_dwell.saved_fields.seconds);
  await show(page, clear.types.wrong_direction);
  await expectGrid(page, "wrong_direction", rules.default_resolution);
  expect(await cellStates(page, "wrong_direction", rules.default_resolution.columns)).toEqual({});
  expect(state.errors).toEqual([]);
});

test("46-492 every_editor_shows_nothing_saved_after_clearing @issue-671", async ({ page }) => {
  const state = await open(page);
  const manDownReads = state.gets.filter((entry) => entry.type === "man_down").length;
  await confirmClear(page);
  await expect.poll(() => deleted(state)).toEqual([...TYPES].sort());

  for (const type of ["wrong_direction", "forbidden_zone"]) {
    await show(page, clear.types[type]);
    await expectGrid(page, type, rules.default_resolution);
    expect(await cellStates(page, type, rules.default_resolution.columns), `${type} cells`).toEqual({});
  }

  await show(page, clear.types.long_dwell);
  await expect(page.getByRole("spinbutton", { name: "Minutes", exact: true })).toHaveValue("");
  await expect(page.getByRole("spinbutton", { name: "Seconds", exact: true })).toHaveValue("");

  await show(page, clear.types.tailgating);
  await expectGrid(page, "tailgating", rules.default_resolution);
  expect(await cellStates(page, "tailgating", rules.default_resolution.columns), "Tailgating A and B cells").toEqual({});
  await expect(page.getByRole("checkbox", { name: "Enabled", exact: true })).not.toBeChecked();

  // Man down: the defaults, read again from the API
  await show(page, clear.types.man_down);
  await expect.poll(() => state.gets.filter((entry) => entry.type === "man_down").length).toBeGreaterThan(manDownReads);
  await expect(page.getByRole("checkbox", { name: "Enabled", exact: true })).not.toBeChecked();
  const advanced = page.getByRole("button", { name: /Advanced settings/i });
  if ((await advanced.getAttribute("aria-expanded")) !== "true") await advanced.click();
  for (const [field, label] of Object.entries(clear.man_down_fields)) {
    await expect(page.getByRole("spinbutton", { name: label, exact: true }), label)
      .toHaveValue(String(clear.man_down_defaults[field]));
  }
  expect(state.errors).toEqual([]);
});

test("46-493 statistical_settings_are_left_alone @issue-671", async ({ page }) => {
  const state = await open(page);
  const alpha = page.locator("input[name='alpha']");
  const openAdvanced = async () => {
    if (!(await alpha.isVisible())) await page.getByText("Advanced settings", { exact: true }).click();
    await expect(alpha).toBeVisible();
  };
  await show(page, clear.types.wrong_direction, "Statistical");
  await openAdvanced();
  const alphaBefore = await alpha.inputValue();

  await show(page, clear.types.wrong_direction);
  await confirmClear(page);
  await expect.poll(() => deleted(state)).toEqual([...TYPES].sort());
  expect(state.statistics.filter((method) => method !== "GET")).toEqual([]);

  await show(page, clear.types.wrong_direction, "Statistical");
  await openAdvanced();
  await expect(alpha).toHaveValue(alphaBefore);
  expect(state.errors).toEqual([]);
});

test("46-494 clear_all_rules_is_off_while_a_rule_loads_saves_or_deletes @issue-671", async ({ page }) => {
  const state = await open(page);

  // saving: the Wrong way rule's PUT is held
  const saving = held();
  state.hold.wrong_direction = saving.promise;
  await page.getByRole("button", { name: "Save rule", exact: true }).click();
  await expect.poll(() => state.puts.length).toBe(1);
  await expect(clearAll(page)).toBeDisabled();
  saving.release();
  await expect(clearAll(page)).toBeEnabled();

  // deleting: one of the DELETEs is held
  const deleting = held();
  state.hold.man_down = deleting.promise;
  await confirmClear(page);
  await expect.poll(() => state.deletes.some((entry) => entry.type === "man_down")).toBe(true);
  await expect(clearAll(page)).toBeDisabled();
  deleting.release();
  await expect(clearAll(page)).toBeEnabled();

  // loading: the other camera's Man down read is held
  const loading = held();
  state.hold.man_down = loading.promise;
  const other = rules.camera_2?.camera_id ?? 2;
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption(String(other));
  await expect.poll(() => state.gets.some((entry) => entry.type === "man_down" && entry.camera === other)).toBe(true);
  await expect(clearAll(page)).toBeDisabled();
  loading.release();
  await expect(clearAll(page)).toBeEnabled();
  expect(state.errors).toEqual([]);
});
