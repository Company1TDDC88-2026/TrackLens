import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { unsavedLine } from "../admin-helpers.js";
import {
  baselineRegion, bodyOf, cameraChoice, chooseObstruction, data, field, openObstruction, puts, resetBaseline,
  resetButton,
} from "../obstruction-helpers.js";

// #1166 (FR-205, FR-206): Camera obstruction's input and baseline readiness
// and Reset baseline in Admin (test issue #1184). The Baseline status region
// of the editor names "Statistical Suspected camera obstruction" and shows,
// from the activity_count entry of GET /cameras/{id}/baselines (#1169), the
// input readiness ("Available" or "Data unavailable"), the current local
// hour's sample count and its readiness: "Insufficient baseline", "Low
// expected activity" or "Ready". It is status, not an error: no alert.
// Without the entry it says "Baseline status unavailable" (#1260); the
// distribution distinguishes missing baseline data from a retrieval failure.
// Reset baseline is offered
// enabled or disabled; it PUTs the saved settings with their version and a
// new baseline_reset, keeps enabled as saved, and then reads /baselines
// again. Only the selected camera is reset. The editor and its API are
// described in tests/frontend/obstruction-helpers.js.
// Data: tests/data/mocks_data/ui/camera-obstruction-readiness.json.
const readiness = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/camera-obstruction-readiness.json"), "utf8"));
const answerOf = (camera, entry) => ({ camera_id: camera, baselines: [{ ...readiness.entry, camera_id: camera, ...entry }] });
const reads = (admin, camera = 1) => admin.baselineReads.filter((read) => read === camera).length;

async function expectReset(page, admin, saved) {
  await expect(baselineRegion(page)).toContainText(readiness.reset.before.readiness);
  admin.baselines[1] = answerOf(1, readiness.reset.after);
  const before = reads(admin);
  await expect(resetButton(page)).toBeVisible();
  await resetBaseline(page);
  await expect.poll(() => puts(admin, 1).length).toBe(1);
  const body = puts(admin, 1)[0].body;
  expect(body).toEqual({ ...bodyOf(saved), baseline_reset: body.baseline_reset });
  expect(body.baseline_reset).not.toBeNull();
  expect(body.baseline_reset).not.toBe(saved.baseline_reset);
  await expect.poll(() => reads(admin)).toBeGreaterThan(before);
  await expect(baselineRegion(page)).toContainText(readiness.reset.after.readiness);
  await expect(field(page, "enabled")).toBeChecked({ checked: saved.enabled });
  await expect(unsavedLine(page, "Save settings")).toHaveCount(0);
  await page.reload();
  await chooseObstruction(page);
  await expect(field(page, "enabled")).toBeChecked({ checked: saved.enabled });
  await expect(baselineRegion(page)).toContainText(readiness.reset.after.readiness);
}

test("48-CT5-69 data_unavailable_insufficient_baseline_and_low_activity_are_told_apart @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page);
  for (const { name, entry, shows, hides } of readiness.cases) {
    admin.baselines[1] = answerOf(1, entry);
    await page.reload();
    await chooseObstruction(page);
    const region = baselineRegion(page);
    await expect(region, name).toContainText(readiness.status);
    for (const text of shows) await expect(region, name).toContainText(text);
    for (const text of hides) await expect(region, name).not.toContainText(text);
    await expect(region.getByRole("alert")).toHaveCount(0);
  }
  expect(puts(admin)).toEqual([]);
});

test("48-CT5-70 without_an_activity_count_entry_it_says_status_unavailable @issue-1166", async ({ page }) => {
  await openObstruction(page);
  await chooseObstruction(page);
  await expect(baselineRegion(page)).toContainText("Baseline status unavailable");
  await expect(baselineRegion(page)).not.toContainText("No baseline data");
  for (const { readiness: word } of readiness.cases.map((c) => c.entry)) {
    await expect(baselineRegion(page)).not.toContainText(word);
  }
});

test("48-CT5-71 reset_while_enabled_keeps_enabled_and_refreshes_readiness @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page, { baselines: { 1: answerOf(1, readiness.reset.before) } });
  await chooseObstruction(page);
  await expectReset(page, admin, data.saved);
});

test("48-CT5-72 reset_while_disabled_keeps_disabled_after_reload @issue-1166", async ({ page }) => {
  const saved = { ...data.saved, enabled: false };
  const admin = await openObstruction(page, { saved, baselines: { 1: answerOf(1, readiness.reset.before) } });
  await chooseObstruction(page);
  await expectReset(page, admin, saved);
});

test("48-CT5-73 reset_of_one_camera_leaves_the_other_cameras_baseline @issue-1166", async ({ page }) => {
  const admin = await openObstruction(page, {
    baselines: { 1: answerOf(1, readiness.reset.before), 2: answerOf(2, readiness.camera_2) },
  });
  await chooseObstruction(page);
  admin.baselines[1] = answerOf(1, readiness.reset.after);
  await resetBaseline(page);
  await expect.poll(() => puts(admin, 1).length).toBe(1);
  await expect(baselineRegion(page)).toContainText(readiness.reset.after.readiness);
  expect(puts(admin, 2)).toEqual([]);
  expect(admin.obstruction[2]).toEqual(data.camera_2);
  await cameraChoice(page).selectOption("2");
  await chooseObstruction(page);
  await expect(baselineRegion(page)).toContainText(String(readiness.camera_2.n));
  await expect(baselineRegion(page)).toContainText(readiness.camera_2.readiness);
  await expect(baselineRegion(page)).not.toContainText(readiness.reset.after.readiness);
  expect(puts(admin, 2)).toEqual([]);
});
