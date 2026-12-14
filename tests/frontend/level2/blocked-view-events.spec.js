import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";

// #1289 (FR-407, FR-412, FR-413, test issue #1311): Blocked camera view in
// the operator workflow, as obstruction-events.spec.js (#1168). Proposed UI
// contract, for the developer to confirm:
// - blocked_view is labelled "Blocked camera view" in the notification, the
//   event list, the detail, the timeline and the Event type filter;
// - history, live feed and timeline include it although its class_type is
//   null, and the Event type filter queries it without class_type;
// - the detail shows Detector "Rule-based", Track "No track", Time
//   (event_time), "Confirmation time", "Confirmation duration" ("120 s"),
//   "Changed regions" ("10 of 12", of the usable ones) and "Region losses"
//   (every usable region's loss in whole percent);
// - media use the existing clip and image states and never hide these fields.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/blocked-view-events.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const blocked = ["first", "second", "camera_9", "no_video"];
const everything = Object.keys(data.events);
const event = (name) => structuredClone(data.events[name]);
const idOf = (name) => data.events[name].event_id;
const fullTime = (iso) => new Date(iso).toLocaleString("en-GB", {
  timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});
const clock = (iso) => new Date(iso).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false });

async function open(page, names, route = "/#/events") {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = names.map(event);
  state.reviewedAt = data.reviewed_at;
  for (const stored of state.history) state.current.set(stored.event_id, stored);
  await page.goto(route);
  return state;
}

// on Home, after the first poll took the feed cursor, so a published event is new
async function openLive(page) {
  const state = await open(page, [], "/#/");
  await expectAllDelivering(page);
  return state;
}

const row = (page, name) => page.locator(`button[data-id='${idOf(name)}']`);
const detail = (page) => page.locator("section.detail");
const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");
const markButton = (page) => detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });
const notifications = (page) => page.getByRole("button", { name: /New event/ });

async function expectRows(page, names) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((element) => element.dataset.id).sort(),
  )).toEqual(names.map(idOf).sort());
}

async function openDetail(page, name, label = data.label) {
  await row(page, name).click();
  await expect(row(page, name)).toHaveAttribute("aria-expanded", "true");
  await expect(detail(page).getByRole("heading", { name: label, exact: true })).toBeVisible();
}

async function expectNoMissingValue(locator) {
  await expect(locator).not.toContainText("null");
  await expect(locator).not.toContainText("undefined");
}

async function expectEvidence(page, name) {
  const { camera_id, event_time, attributes } = data.events[name];
  await expect(field(page, "Event type")).toHaveText(data.label);
  await expect(field(page, "Camera")).toHaveText(`Camera ${camera_id}`);
  await expect(field(page, "Detector")).toHaveText(data.method);
  await expect(field(page, "Time")).toHaveText(fullTime(event_time));
  await expect(field(page, "Confirmation time")).toHaveText(fullTime(attributes.confirmation_time));
  await expect(field(page, "Confirmation duration")).toHaveText(data.duration);
  await expect(field(page, "Changed regions")).toContainText(data.changed_regions);
  const losses = Object.values(attributes.region_losses).map((loss) => `${Math.round(loss * 100)}`);
  await expect.poll(async () => (await field(page, "Region losses").innerText()).match(/\d+(?=\s*%)/g)?.sort()).toEqual(losses.sort());
}

test("49-CT5-88 notification_shows_label_camera_and_event_time_without_track @issue-1289", async ({ page }) => {
  const state = await openLive(page);
  const { camera_id, event_time, attributes } = publish(state, event("first"));
  const notification = notifications(page).filter({ hasText: data.label });
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(`Camera ${camera_id}`);
  // the first blocked sample, not the later confirmation
  await expect(notification).toContainText(clock(event_time));
  await expect(notification).not.toContainText(clock(attributes.confirmation_time));
  await expectNoMissingValue(notification);
});

test("49-CT5-89 repeated_delivery_notifies_once_and_notification_opens_its_episode @issue-1289", async ({ page }) => {
  const state = await openLive(page);
  publish(state, event("first"));
  await expect(notifications(page).filter({ hasText: data.label })).toHaveCount(1);
  publish(state, event("first")); // delivered again
  const second = publish(state, event("second"));
  await expect(notifications(page).filter({ hasText: data.label })).toHaveCount(2);
  await notifications(page).filter({ hasText: clock(second.event_time) }).click();
  await expect(row(page, "second")).toHaveAttribute("aria-expanded", "true");
  await expect(row(page, "first")).not.toHaveAttribute("aria-expanded", "true");
  await expect(field(page, "Time")).toHaveText(fullTime(second.event_time));
});

test("49-CT5-90 history_and_live_feed_include_blocked_view_with_null_class @issue-1289", async ({ page }) => {
  const history = ["first", "camera_9", "wrong_way"];
  const state = await open(page, history);
  await expectRows(page, history);
  publish(state, event("second"));
  await expectRows(page, [...history, "second"]);
  for (const name of ["first", "camera_9", "second"]) {
    await expect(row(page, name)).toContainText(data.label);
    await expect(row(page, name)).toContainText(`Camera ${data.events[name].camera_id}`);
  }
});

test("49-CT5-91 type_filter_offers_blocked_camera_view_and_queries_it @issue-1289", async ({ page }) => {
  const state = await open(page, []);
  const choice = page.getByLabel("Event type", { exact: true });
  // offered before any such event is loaded
  await expect(choice.locator("option[value='blocked_view']")).toHaveText(data.label);
  state.history = everything.map(event);
  const asked = () => ["event_type", "class_type", "detector"].map((key) => state.queries.at(-1).get(key));
  await choice.selectOption("blocked_view");
  await expect.poll(asked).toEqual(["blocked_view", null, null]);
  await expectRows(page, blocked);
  await page.getByLabel("Detector", { exact: true }).selectOption({ label: data.method });
  await expect.poll(asked).toEqual(["blocked_view", null, "rule"]);
  await expectRows(page, blocked);
  await page.getByLabel("Detector", { exact: true }).selectOption("statistical");
  await expectRows(page, []);
});

test("49-CT5-92 timeline_shows_blocked_view_without_a_track @issue-1289", async ({ page }) => {
  const state = await open(page, blocked, "/#/timeline?range=6h");
  // the range's own history includes it, not only the events the app has loaded
  await expect.poll(() => state.queries.some((query) => query.has("start") && !query.has("class_type") &&
    [null, "blocked_view"].includes(query.get("event_type")))).toBe(true);
  for (const name of blocked) {
    const line = page.locator(`[data-row='${idOf(name)}']`);
    await expect(line).toContainText(data.label);
    await expect(line).toContainText(`Camera ${data.events[name].camera_id}`);
    await expectNoMissingValue(line);
  }
  const line = page.locator(`[data-row='${idOf("first")}']`);
  await line.getByRole("button").first().click();
  await expect(line.locator(".row-open")).toBeVisible();
});

test("49-CT5-93 detail_shows_rule_based_times_and_measurements @issue-1289", async ({ page }) => {
  await open(page, ["first", "camera_9"]);
  for (const name of ["first", "camera_9"]) {
    await openDetail(page, name);
    await expectEvidence(page, name);
  }
});

test("49-CT5-94 list_row_and_detail_show_no_track @issue-1289", async ({ page }) => {
  await open(page, ["first"]);
  await expectNoMissingValue(row(page, "first"));
  await openDetail(page, "first");
  await expect(field(page, "Track")).toHaveText("No track");
  await expectNoMissingValue(detail(page).locator("dl"));
});

test("49-CT5-95 simultaneous_camera_obstruction_is_shown_independently @issue-1289", async ({ page }) => {
  const state = await openLive(page);
  const names = ["first", "obstruction"];
  for (const name of names) publish(state, event(name));
  await expect(notifications(page).filter({ hasText: data.label })).toHaveCount(1);
  await expect(notifications(page).filter({ hasText: data.obstruction_label })).toHaveCount(1);
  await page.goto("/#/events");
  await expectRows(page, names);
  await openDetail(page, "first");
  await markButton(page).click();
  await expect(detail(page)).toContainText("✓ Reviewed");
  await openDetail(page, "obstruction", data.obstruction_label);
  await expect(markButton(page)).toBeVisible();
  await expect(field(page, "Detector")).toHaveText("Statistical");
  await expect(field(page, "Changed regions")).toHaveCount(0);
});

test("49-CT5-96 available_image_and_clip_are_shown @issue-1289", async ({ page }) => {
  const shown = data.events.first;
  await open(page, ["first"]);
  await openDetail(page, "first");
  await expect(detail(page).getByRole("img", { name: "Event image", exact: true })).toHaveAttribute("src", `${API}/${shown.image_path}`);
  await expect(detail(page).locator("video")).toHaveAttribute("src", `${API}/${shown.clip.path}`);
});

test("49-CT5-97 pending_incomplete_and_unavailable_media_keep_the_metadata @issue-1289", async ({ page }) => {
  const names = Object.keys(data.media_texts);
  await open(page, names);
  for (const name of names) {
    await openDetail(page, name);
    await expect(detail(page)).toContainText(data.media_texts[name]);
    await expectEvidence(page, name);
  }
});

test("49-CT5-98 label_and_history_stay_after_a_later_episode @issue-1289", async ({ page }) => {
  const state = await open(page, ["first"]);
  await openDetail(page, "first");
  // the camera recovered, and was blocked again
  state.history.push(publish(state, event("second")));
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expectRows(page, ["first", "second"]);
    for (const name of ["first", "second"]) {
      await expect(row(page, name)).toContainText(data.label);
      await expect(row(page, name)).not.toContainText(/recovered/i);
    }
  }
  await openDetail(page, "first");
  await expectEvidence(page, "first");
  await expect(detail(page)).not.toContainText(/recovered/i);
});
