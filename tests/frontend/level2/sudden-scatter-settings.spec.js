import { expect, test } from "@playwright/test";
import { bundle, bundleGuards, cancelThenConfirm, confirmation, editFrameSetting, expected, openFrameAdmin, saveFrameSettings } from "../readiness-admin-helpers.js";
import { openAdmin, rules } from "../admin-helpers.js";
import { data, label, parameter, settingsResponse, type } from "../scatter-helpers.js";

const cors = { "access-control-allow-origin": "*" };
const cameraChoice = (page) => page.getByRole("combobox", { name: "Camera", exact: true });
const editor = (page) => page.getByRole("region", { name: "Rule editor", exact: true });
const radius = (page) => editor(page).getByRole("spinbutton", { name: parameter.r_origin.label, exact: true });
const toggle = (page) => editor(page).getByRole("button", { name: "Advanced settings", exact: true });
const scatterUrl = `**/cameras/1/rules/${type}`;

async function chooseScatter(page, issue) {
  await expect(cameraChoice(page)).toBeVisible();
  const scatter = page.getByRole("radio", { name: label, exact: true });
  await expect(scatter, `#${issue} Scatter Admin entry`).toHaveCount(1, { timeout: 1_000 });
  await scatter.check();
}

async function advanced(page) {
  if ((await toggle(page).getAttribute("aria-expanded")) === "false") await toggle(page).click();
  await expect(radius(page)).toBeVisible();
}

function admin(page) {
  return openAdmin(page, {
    ...rules.saved,
    [type]: settingsResponse(1, data.saved),
    [`2:${type}`]: settingsResponse(2),
    "2:wrong_direction": rules.saved.wrong_direction,
  });
}

test("48-CT4-48 test_48_ct4_48_readiness_updates_in_statistics_ui @issue-1137", async ({ page }) => {
  const fixture = data.readiness;
  await page.clock.install({ time: new Date(fixture.before) });
  const state = await admin(page);
  state.saved[`2:${type}`] = settingsResponse(2, { enabled: true, timezone: fixture.other_timezone });
  const requests = [];
  await page.route("**/cameras/*/baselines", async (route) => {
    const camera = Number(new URL(route.request().url()).pathname.split("/")[2]);
    const later = (await page.evaluate(() => Date.now())) >= Date.parse(fixture.after);
    const other = camera === fixture.camera_2;
    const hour = other ? fixture.other_hour : later ? fixture.next_hour : fixture.hour;
    const n = other ? 19 : later ? fixture.n_min : fixture.n_min - 1;
    const counts = Array(24).fill(0);
    counts[hour] = n;
    requests.push({ camera, hour, n });
    await route.fulfill({
      headers: cors,
      json: { camera_id: camera, baselines: [{
        feature: "scatter_size", input: "frame", timezone: other ? fixture.other_timezone : fixture.timezone,
        hour_of_day: hour, counts_by_hour: counts, n, n_min: fixture.n_min,
        active: n >= fixture.n_min, baseline_id: `fictional-scatter-${camera}-${hour}`,
      }] },
    });
  });
  await chooseScatter(page, 1137);
  const baseline = page.getByRole("region", { name: "Baseline status", exact: true });
  await expect(baseline).toContainText(/Sudden scatter.*(?:insufficient|not yet active)/i);
  await expect(baseline).toContainText("9");
  await cameraChoice(page).selectOption("2");
  await expect(baseline).toContainText(/Sudden scatter.*(?:is active|ready)/i);
  await expect(baseline).toContainText("19");
  await cameraChoice(page).selectOption("1");
  await expect(baseline).toContainText(/Sudden scatter.*(?:insufficient|not yet active)/i);
  await page.clock.runFor(Date.parse(fixture.after) - Date.parse(fixture.before) + 1_000);
  await expect.poll(() => requests.at(-1)).toEqual({ camera: 1, hour: fixture.next_hour, n: 10 });
  await expect(baseline).toContainText(/Sudden scatter.*(?:is active|ready)/i);
  await expect(baseline).not.toContainText(/not yet active/i);
});

test("48-CT4-65 test_48_ct4_65_camera_switch_handles_unsaved_and_late_read @issue-1143", async ({ page }) => {
  const state = await admin(page);
  await chooseScatter(page, 1143);
  await advanced(page);
  await expect(radius(page)).toHaveValue(String(data.saved.r_origin));
  await radius(page).fill(String(data.save.r_origin));
  const dialog = page.getByRole("alertdialog").or(page.getByRole("dialog"));
  await cameraChoice(page).selectOption("2");
  await expect(dialog.filter({ hasText: /unsaved|discard/i })).toBeVisible();
  await dialog.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(cameraChoice(page)).toHaveValue("1");
  await expect(radius(page)).toHaveValue(String(data.save.r_origin));

  await cameraChoice(page).selectOption("2");
  await dialog.getByRole("button", { name: /discard|switch camera/i }).click();
  await expect(cameraChoice(page)).toHaveValue("2");
  await advanced(page);
  await expect(radius(page)).toHaveValue("0.1");
  expect(state.puts).toEqual([]);

  let release;
  let heldRequest;
  await page.route(scatterUrl, async (route) => {
    if (route.request().method() !== "GET" || heldRequest) return route.fallback();
    heldRequest = route.request();
    await new Promise((resolve) => { release = resolve; });
    await route.fulfill({ headers: cors, json: settingsResponse(1, data.saved) });
  });
  try {
    await cameraChoice(page).selectOption("1");
    await expect.poll(() => Boolean(heldRequest)).toBe(true);
    await cameraChoice(page).selectOption("2");
    await advanced(page);
    await expect(radius(page)).toHaveValue("0.1");
    const settled = page.waitForResponse((response) => response.request() === heldRequest);
    release();
    await settled;
    await expect(cameraChoice(page)).toHaveValue("2");
    await expect(radius(page)).toHaveValue("0.1");
  } finally {
    release?.();
  }
});

for (const bulk of [false, true]) {
  test(`48-CT4-66 test_48_ct4_66_scatter_delete_and_clear_all (${bulk ? "clear all" : "individual"}) @issue-1143`, async ({ page }) => {
    const state = await admin(page);
    await chooseScatter(page, 1143);
    const action = bulk
      ? page.getByRole("button", { name: "Clear all rules", exact: true })
      : editor(page).getByRole("button", { name: /Delete (rule|settings)/i });
    const dialog = page.getByRole("alertdialog", { name: /Clear all rules|Delete (rule|settings)/i });
    const protectedRule = structuredClone(state.saved.wrong_direction);
    let reject = true;
    let deleted = false;
    const calls = [];
    await page.route(scatterUrl, async (route) => {
      const method = route.request().method();
      if (method === "DELETE") {
        calls.push(method);
        if (reject) return route.fulfill({ headers: cors, status: 503, json: { detail: "Scatter store is busy" } });
        deleted = true;
        delete state.saved[type];
        return route.fulfill({ headers: cors, status: 204 });
      }
      if (method === "GET" && deleted) {
        return route.fulfill({ headers: cors, json: settingsResponse(1) });
      }
      return route.fallback();
    });
    const confirm = async () => {
      await action.click();
      await expect(dialog).toBeVisible();
      if (bulk) await expect(dialog).toContainText(label);
      await dialog.getByRole("button", { name: /^(clear all rules|delete(?: rule| settings)?)$/i }).click();
    };
    await confirm();
    await expect.poll(() => calls.length).toBe(1);
    await expect(page.getByText(/Scatter store is busy|not deleted|could not delete/i).first()).toBeVisible();
    expect(state.saved[type].version).toBe(data.saved.version);
    if (!bulk) expect(state.saved.wrong_direction).toEqual(protectedRule);
    reject = false;
    await confirm();
    await expect.poll(() => calls.length).toBe(2);
    await expect.poll(() => state.saved[type]).toBeUndefined();
    expect(state.saved["2:wrong_direction"]).toEqual(protectedRule);
    if (!bulk) expect(state.saved.wrong_direction).toEqual(protectedRule);
    else expect(state.deletes.some(({ type: rule, camera }) => rule === "wrong_direction" && camera === 1)).toBe(true);
  });
}

test.describe("Bundle C scatter readiness and warnings", () => {
  bundleGuards(test);
  test("48-CT4-160 test_48_ct4_160_scatter_frame_readiness_updates_in_admin @issue-1222", async ({ page }) => {
    const subject = await openFrameAdmin(page, "sudden_scatter");
    const status = page.getByRole("region", { name: "Baseline status", exact: true });
    await expect(status).toContainText(/Sudden scatter is not yet active for this camera/i);
    await expect(status).toContainText(String(expected.filtered.n));
    await expect(status).toContainText(String(expected.filtered.n_min));
    subject.state.ready = true;
    await page.reload();
    await page.getByRole("radio", { name: "Sudden scatter", exact: true }).check();
    await expect(status).toContainText(/Sudden scatter is active/i);
    await expect(status).not.toContainText(/not yet active/i);
    await expect(status).toContainText(String(expected.lowered.n));
  });
  for (const [name, value] of Object.entries(bundle.scatter_changes)) {
    test(`48-CT4-163 test_48_ct4_163_scatter_sample_change_cancel_and_confirm [${name}] @issue-1223`, async ({ page }) => {
      const subject = await openFrameAdmin(page, "sudden_scatter");
      await cancelThenConfirm(subject, { [name]: value }, { restart: true });
    });
  }
  test("48-CT4-165 test_48_ct4_165_scatter_shorter_window_warns_before_save @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "sudden_scatter");
    await cancelThenConfirm(subject, { learning_window_days: bundle.window.shorter }, { prune: true });
  });
  test("48-CT4-167 test_48_ct4_167_scatter_combined_change_has_one_confirmation @issue-1223", async ({ page }) => {
    const subject = await openFrameAdmin(page, "sudden_scatter");
    await cancelThenConfirm(subject, { r_origin: bundle.scatter_changes.r_origin, learning_window_days: bundle.window.shorter }, { restart: true, prune: true });
  });
  for (const [name, value] of Object.entries(bundle.scatter_preserving)) {
    test(`48-CT4-169 test_48_ct4_169_scatter_preserving_changes_need_no_confirmation [${name}] @issue-1223`, async ({ page }) => {
      const subject = await openFrameAdmin(page, "sudden_scatter");
      await editFrameSetting(subject, name, value);
      await saveFrameSettings(subject);
      await expect.poll(() => subject.state.puts.length).toBe(1);
      await expect(confirmation(page)).toHaveCount(0);
      const key = name === "sensitivity_level" ? "scatter_percentile" : name;
      const expectedValue = name === "sensitivity_level"
        ? subject.settings.levels.find((level) => level.level === value).scatter_percentile : value;
      expect(subject.state.puts[0].body[key]).toEqual(expectedValue);
    });
  }
});
