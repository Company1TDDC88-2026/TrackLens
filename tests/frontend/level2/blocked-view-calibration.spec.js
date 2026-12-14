import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  cameraChoice, chooseBlockedView, data as settings, editor, enter, expectShown, openBlockedView, puts,
} from "../blocked-view-helpers.js";

// #1288 (FR-410): Capture new reference in the Blocked camera view editor
// (test issue #1310), on top of #1286's editor. The developer of #1288 may
// revise this contract. In the "Rule editor" region: the button "Capture new
// reference" with an (i) "About Capture new reference" that says to capture
// while the view is clear. The button asks, in admin/ConfirmDialog.jsx's
// alertdialog, to confirm that the view is clear; its confirm button has the
// same name. Confirming POSTs /cameras/{id}/rules/blocked_view/calibration.
// The editor reads the state with GET on that route and reads it again while
// it is calibrating, and shows it as a role="status": "Calibrating" or
// "Insufficient reference". A POST that fails is shown as a role="alert".
// Data: tests/data/mocks_data/ui/blocked-view-calibration.json.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/blocked-view-calibration.json"), "utf8"));
const RESULT = { timeout: 15_000 }; // the editor's next read

// openBlockedView's state, plus calibration (camera -> its state), posts (the
// cameras asked for) and postAnswer (the answer to the next POST)
async function openCalibration(page, { state = "ready", ...options } = {}) {
  const admin = await openBlockedView(page, options);
  Object.assign(admin, { calibration: { 1: state, 2: "ready" }, posts: [], postAnswer: null });
  await page.route(/^http:\/\/127\.0\.0\.1:8000\/cameras\/\d+\/rules\/blocked_view\/calibration$/, (route) => {
    const request = route.request();
    const headers = { "access-control-allow-origin": "*" };
    const fulfil = ({ status, body }) => route.fulfill({ status, contentType: "application/json", headers, body: JSON.stringify(body) });
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: { ...headers,
      "access-control-allow-methods": "GET, POST", "access-control-allow-headers": "content-type" } });
    const camera = Number(new URL(request.url()).pathname.split("/")[2]);
    if (request.method() === "POST") {
      admin.posts.push(camera);
      const answer = admin.postAnswer ?? data.accepted;
      admin.postAnswer = null;
      if (answer === data.accepted) admin.calibration[camera] = "calibrating";
      return fulfil(answer);
    }
    return fulfil({ status: 200, body: { camera_id: camera, ...data.states[admin.calibration[camera]] } });
  });
  await page.reload();
  await chooseBlockedView(page);
  return admin;
}

const button = (page) => editor(page).getByRole("button", { name: data.button, exact: true });
const dialog = (page) => page.getByRole("alertdialog");
const shown = (page, text) => editor(page).getByRole("status").filter({ hasText: text });

async function capture(page) {
  await button(page).click();
  await dialog(page).getByRole("button", { name: data.button, exact: true }).click();
  await expect(dialog(page)).toHaveCount(0);
}

test("49-CT5-81 capture_new_reference_asks_for_a_clear_view_and_cancel_sends_nothing @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page);
  await editor(page).getByRole("button", { name: `About ${data.button}`, exact: true }).click();
  await expect(page.getByRole("region", { name: `About ${data.button}`, exact: true })).toContainText(/clear/i);
  await page.keyboard.press("Escape");
  await button(page).click();
  await expect(dialog(page)).toContainText(/clear/i);
  await dialog(page).getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(dialog(page)).toHaveCount(0);
  expect(admin.posts).toEqual([]);
  // the same button sends one when confirmed
  await capture(page);
  await expect.poll(() => admin.posts).toEqual([1]);
});

test("49-CT5-82 confirming_posts_for_the_camera_and_saves_no_settings @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page);
  await enter(page, { enabled: false, seconds: settings.valid_edit });
  await capture(page);
  await expect.poll(() => admin.posts).toEqual([1]);
  await expect(shown(page, data.calibrating)).toBeVisible();
  expect(puts(admin)).toEqual([]);
  expect(admin.blocked[1]).toEqual(settings.saved);
  // the unsaved edits are still there
  await expectShown(page, { enabled: false, confirmation_seconds: settings.valid_edit });
});

test("49-CT5-83 calibrating_is_shown_until_the_result @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page);
  await expect(button(page)).toBeVisible();
  await expect(shown(page, data.calibrating)).toHaveCount(0);
  await capture(page);
  await expect(shown(page, data.calibrating)).toBeVisible();
  // also after a reload
  await page.reload();
  await chooseBlockedView(page);
  await expect(shown(page, data.calibrating)).toBeVisible();
  admin.calibration[1] = "ready";
  await expect(shown(page, data.calibrating)).toHaveCount(0, RESULT);
  await expect(shown(page, data.insufficient)).toHaveCount(0);
});

test("49-CT5-84 insufficient_reference_is_shown_and_can_be_retried @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page);
  await capture(page);
  await expect(shown(page, data.calibrating)).toBeVisible();
  admin.calibration[1] = "insufficient_reference";
  await expect(shown(page, data.insufficient)).toBeVisible(RESULT);
  await expect(shown(page, data.calibrating)).toHaveCount(0);
  await capture(page);
  await expect.poll(() => admin.posts).toEqual([1, 1]);
  await expect(shown(page, data.calibrating)).toBeVisible();
  admin.calibration[1] = "ready";
  await expect(shown(page, data.calibrating)).toHaveCount(0, RESULT);
  await expect(shown(page, data.insufficient)).toHaveCount(0);
});

test("49-CT5-85 button_works_when_disabled_and_when_nothing_is_saved @issue-1288", async ({ page }) => {
  for (const saved of [{ ...settings.saved, enabled: false }, null]) {
    await page.goto("about:blank");
    await page.unrouteAll({ behavior: "ignoreErrors" });
    const admin = await openCalibration(page, { saved, state: "no_reference" });
    await capture(page);
    await expect.poll(() => admin.posts).toEqual([1]);
    await expect(shown(page, data.calibrating)).toBeVisible();
    expect(puts(admin)).toEqual([]);
    expect(admin.blocked[1]).toEqual(saved);
  }
});

test("49-CT5-86 each_camera_shows_its_own_status @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page, { state: "insufficient_reference" });
  await expect(shown(page, data.insufficient)).toBeVisible();
  await cameraChoice(page).selectOption("2");
  await chooseBlockedView(page);
  await expectShown(page, settings.camera_2);
  await expect(shown(page, data.insufficient)).toHaveCount(0);
  await capture(page);
  await expect.poll(() => admin.posts).toEqual([2]);
  await expect(shown(page, data.calibrating)).toBeVisible();
  await cameraChoice(page).selectOption("1");
  await chooseBlockedView(page);
  await expect(shown(page, data.insufficient)).toBeVisible();
  await expect(shown(page, data.calibrating)).toHaveCount(0);
});

test("49-CT5-87 failed_request_is_shown_and_can_be_retried @issue-1288", async ({ page }) => {
  const admin = await openCalibration(page);
  admin.postAnswer = data.failed;
  await capture(page);
  await expect(editor(page).getByRole("alert")).toBeVisible();
  await expect(shown(page, data.calibrating)).toHaveCount(0);
  await capture(page);
  await expect.poll(() => admin.posts).toEqual([1, 1]);
  await expect(shown(page, data.calibrating)).toBeVisible();
  await expect(editor(page).getByRole("alert")).toHaveCount(0);
});
