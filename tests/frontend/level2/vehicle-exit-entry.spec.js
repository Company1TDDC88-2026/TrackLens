import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { cameraHealth, expectAllDelivering, headerStatus, mockApi } from "../helpers.js";
import { root } from "../setup.js";
import { answerDiscard, choose, discardDialog, discardMessage, openAdmin, pill, saveButton, unsavedLine } from "../admin-helpers.js";

// #869 (FR-276, FR-279): event types and per-camera frame availability.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/vehicle-exit-entry.json"), "utf8"));
const typeChoice = (page) => page.getByLabel("Event type", { exact: true });
const row = (page, id) => page.locator(`button[data-id='${id}']`);
const rows = (page) => page.locator("button[data-id]");

async function openEvents(page, initialEvents) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.cameras = state.cameras.map((camera) => ({ ...camera, frames: data.frames_ok }));
  state.history = structuredClone(initialEvents);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  return state;
}

test("47-CT3-5 vehicle_exit_and_entry_have_distinct_event_list_labels @issue-869", async ({ page }) => {
  await openEvents(page, data.events);
  await expect(rows(page)).toHaveCount(data.events.length);
  for (const event of data.events) {
    await expect(row(page, event.event_id).getByText(data.labels[event.event_type], { exact: true })).toBeVisible();
  }
});

test("47-CT3-6 vehicle_exit_and_entry_each_filter_event_history @issue-869", async ({ page }) => {
  const state = await openEvents(page, []);
  await expect(rows(page)).toHaveCount(0);
  for (const [type, label] of Object.entries(data.labels)) {
    await expect(typeChoice(page).locator(`option[value='${type}']`)).toHaveText(label);
  }

  // These stored events have yet to be loaded into the browser session.
  state.history = structuredClone(data.events);
  for (const event of data.events) {
    await typeChoice(page).selectOption(event.event_type);
    await expect.poll(() => state.queries.at(-1)?.get("event_type")).toBe(event.event_type);
    await expect(row(page, event.event_id)).toBeVisible();
    await expect(rows(page)).toHaveCount(1);
  }
});

async function expectUnavailableOnCamera(page, scenario) {
  const affectedId = data.affected_camera[scenario];
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  // Existing API fixture has one camera without a topic and one stopped stream.
  state.cameras = cameraHealth("frames_stopped");
  const healthy = state.cameras.find((camera) => camera.camera_id !== affectedId);
  healthy.frames = data.frames_ok;
  await page.goto("/#/");
  const status = headerStatus(page);
  await status.click();
  const panel = page.getByRole("dialog", { name: "System status" });
  const cameraStatus = (id) => panel.locator(":scope > div").filter({
    has: page.locator("strong").filter({ hasText: `Camera ${id} ` }),
  });
  await expect(cameraStatus(healthy.camera_id)).toContainText(`Camera ${healthy.camera_id} OK`);
  await expect(cameraStatus(affectedId)).toBeVisible();

  // The requirements name the detector and the inactive state, leaving the wording open.
  const unavailable = /(?:vehicle exit\b.*\bentry\b.*(?:not run|unavailable|disabled|cannot run|won't run)|(?:no|disabled)\s+vehicle exit\b.*\bentry\b)/i;
  await expect(cameraStatus(affectedId)).toContainText(unavailable);
  await expect(cameraStatus(healthy.camera_id)).not.toContainText(unavailable);
}

test("47-CT3-7 missing_frame_topic_shows_vehicle_detection_unavailable @issue-869", async ({ page }) => {
  await expectUnavailableOnCamera(page, "missing_topic");
});

test("47-CT3-8 stopped_frame_stream_shows_vehicle_detection_unavailable @issue-869", async ({ page }) => {
  await expectUnavailableOnCamera(page, "stopped_stream");
});

// #1110 (FR-363): Admin -> "Vehicle exit and entry" -> Rule-based has one
// Enabled checkbox, saved per camera with PUT /cameras/{id}/rules/
// vehicle_exit_entry and off without a saved file. GET answers the unsaved
// state, as the API does, also after a DELETE.
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const rule = data.rule;
const RULE = "vehicle_exit_entry";
const enabledBox = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });

async function openVehicleAdmin(page, saved = {}) {
  const state = await openAdmin(page, { [RULE]: rule.unsaved_camera_1, [`2:${RULE}`]: rule.unsaved_camera_2, ...saved });
  for (const camera of [1, 2]) {
    const key = camera === 1 ? RULE : `${camera}:${RULE}`;
    await page.route(`${API}/cameras/${camera}/rules/${RULE}`, (route) => {
      if (route.request().method() !== "GET" || state.saved[key]) return route.fallback();
      state.gets.push({ type: RULE, camera });
      return route.fulfill({ status: 200, contentType: "application/json", headers: cors,
        body: JSON.stringify(rule[`unsaved_camera_${camera}`]) });
    });
  }
  return state;
}

async function showVehicleEditor(page) {
  await pill(page, rule.event).check();
  await pill(page, rule.detector).check();
  await expect(enabledBox(page)).toBeVisible();
}

const camera = (page) => page.getByRole("combobox", { name: "Camera", exact: true });

test("48-CT1-12 vehicle_exit_and_entry_is_listed_and_off_without_a_saved_file @issue-1110", async ({ page }) => {
  const state = await openVehicleAdmin(page);
  await expect(pill(page, rule.event)).toBeVisible();
  await showVehicleEditor(page);
  await expect(enabledBox(page)).not.toBeChecked();
  expect(state.puts).toEqual([]);
  expect(state.errors).toEqual([]);
});

test("48-CT1-13 save_rule_stores_enabled_per_camera_and_shows_it_again @issue-1110", async ({ page }) => {
  const state = await openVehicleAdmin(page);
  await showVehicleEditor(page);
  await enabledBox(page).check();
  await saveButton(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0]).toMatchObject({ type: RULE, camera: 1 });
  expect(state.puts[0].body).toMatchObject({ enabled: true });
  expect(Object.keys(state.puts[0].body).filter((key) => key !== "version")).toEqual(["enabled"]);

  await page.reload();
  await showVehicleEditor(page);
  await expect(enabledBox(page)).toBeChecked();
  await camera(page).selectOption("2");
  await expect(enabledBox(page)).not.toBeChecked();
  await camera(page).selectOption("1");
  await expect(enabledBox(page)).toBeChecked();
  expect(state.puts).toHaveLength(1);
});

test("48-CT1-14 unsaved_enabled_change_asks_before_choosing_another_event @issue-1110", async ({ page }) => {
  const state = await openVehicleAdmin(page);
  await showVehicleEditor(page);
  await enabledBox(page).check();
  await expect(unsavedLine(page)).toBeVisible();

  await choose(page, rule.other_event);
  await expect(discardDialog(page)).toContainText(discardMessage(rule.event, rule.detector));
  await answerDiscard(page, "Cancel");
  await expect(enabledBox(page)).toBeChecked();
  await choose(page, rule.other_event);
  await answerDiscard(page, "Discard");
  await showVehicleEditor(page);
  await expect(enabledBox(page)).not.toBeChecked();
  expect(state.puts).toEqual([]);
});

test("48-CT1-15 clear_all_rules_deletes_the_vehicle_rule_and_shows_it_off @issue-1110", async ({ page }) => {
  const state = await openVehicleAdmin(page, { [RULE]: rule.saved_camera_1 });
  await showVehicleEditor(page);
  await expect(enabledBox(page)).toBeChecked();

  await page.getByRole("button", { name: "Clear all rules", exact: true }).click();
  const confirmation = page.getByRole("alertdialog").or(page.getByRole("dialog").filter({ hasNotText: "System status" })).first();
  await confirmation.getByRole("button", { name: /clear/i }).click();
  await expect.poll(() => state.deletes.filter((entry) => entry.camera === 1).map((entry) => entry.type)).toContain(RULE);
  await showVehicleEditor(page);
  await expect(enabledBox(page)).not.toBeChecked();
  expect(state.deletes.filter((entry) => entry.type === RULE).map((entry) => entry.camera)).toEqual([1]);
});
