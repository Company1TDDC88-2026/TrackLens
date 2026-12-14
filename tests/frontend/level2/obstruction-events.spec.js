import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";

// #1168 (FR-213 to FR-217, test issue #1185): Suspected camera obstruction in
// the operator workflow. The fixtures start from the agreed synthetic trackless
// event of #1167 (ADR 0022, decision 5): object_track_id, class_type and
// anomaly are null, event_time is the start of the first empty window and
// attributes.confirmation_time the end of the last one. Follows the High speed
// specs of #904 and #920. Proposed UI contract, for the developer to confirm:
// - camera_obstruction is labelled "Suspected camera obstruction" in the
//   toast, the event list, the detail, the timeline and the Event type filter;
// - initial history, the live feed and the timeline include it although its
//   class_type is null, and the Event type filter queries
//   event_type=camera_obstruction without class_type;
// - the toast, the list row and the timeline show its camera and event_time
//   and never print "null" or "undefined"; the detail's Track is "No track";
// - the detail shows Detector "Statistical", a Reason that calls it a
//   suspected obstruction, "Observed activity" with the observed counts,
//   "Expected activity" with the expected lower-percentile count and the
//   percentile, "Observation period" as windows × window_s in seconds, Time
//   (event_time) and "Confirmation time" (the full confirmation timestamp);
// - media use the existing clip and image states and never hide these fields,
//   also when the clip window left the 600 s buffer before confirmation;
// - Mark as reviewed uses PUT /events/{event_id}/reviewed and survives reload.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/obstruction-events.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const event = (name) => structuredClone(data.events[name]);
const idOf = (name) => data.events[name].event_id;
const fullTime = (iso) => new Date(iso).toLocaleString("en-GB", {
  timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});
const clock = (iso) => new Date(iso).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false });
const mixed = [...data.history, ...data.other_types];
const namesWhere = (keep) => mixed.filter((name) => keep(data.events[name]));

async function open(page, names = data.history, route = "/#/events") {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = names.map(event);
  state.reviewedAt = data.reviewed_at;
  for (const stored of state.history) state.current.set(stored.event_id, stored);
  await page.goto(route);
  return state;
}

// on Home, after the first poll took the feed cursor, so a published event is new
async function openLive(page, names) {
  const state = await open(page, names, "/#/");
  await expectAllDelivering(page);
  return state;
}

const row = (page, name) => page.locator(`button[data-id='${idOf(name)}']`);
const detail = (page) => page.locator("section.detail");
const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");
const markButton = (page) => detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });
const notifications = (page) => page.getByRole("button", { name: /New event/ });
const typeChoice = (page) => page.getByLabel("Event type", { exact: true });

async function expectRows(page, names) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((element) => element.dataset.id).sort(),
  )).toEqual(names.map(idOf).sort());
}

async function openDetail(page, name) {
  await row(page, name).click();
  await expect(detail(page).getByRole("heading", { name: data.label, exact: true })).toBeVisible();
}

// the newest GET /events after the filters were set
async function expectQuery(state, expected) {
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return query && Object.fromEntries(Object.keys(expected).map((key) => [key, query.get(key)]));
  }).toEqual(expected);
}

async function expectNoMissingValue(locator) {
  await expect(locator).not.toContainText("null");
  await expect(locator).not.toContainText("undefined");
}

async function expectEvidence(page, name) {
  const shown = data.events[name];
  const { attributes } = shown;
  await expect(field(page, "Camera")).toHaveText(`Camera ${shown.camera_id}`);
  await expect(field(page, "Detector")).toHaveText(data.labels[shown.detector]);
  await expect(field(page, "Reason")).toHaveText(/suspected.*obstruction/i);
  await expect(field(page, "Observed activity")).toContainText(attributes.observed_counts.join(", "));
  await expect(field(page, "Expected activity")).toContainText(String(attributes.expected_lower_percentile_count));
  await expect(field(page, "Expected activity")).toContainText(String(attributes.percentile));
  await expect(field(page, "Observation period")).toContainText(data.observation_period);
  await expect(field(page, "Time")).toHaveText(fullTime(shown.event_time));
  await expect(field(page, "Confirmation time")).toHaveText(fullTime(attributes.confirmation_time));
}

test("48-CT5-79 obstruction_notification_shows_label_camera_and_source_time_without_track @issue-1168", async ({ page }) => {
  const state = await openLive(page, []);
  const shown = publish(state, event("agreed"));
  const notification = notifications(page).filter({ hasText: data.label });
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(`Camera ${shown.camera_id}`);
  // the source event time, not the later confirmation
  await expect(notification).toContainText(clock(shown.event_time));
  await expect(notification).not.toContainText(clock(shown.attributes.confirmation_time));
  await expectNoMissingValue(notification);
});

test("48-CT5-80 repeated_delivery_notifies_once_and_two_episodes_stay_separate @issue-1168", async ({ page }) => {
  const state = await openLive(page, []);
  publish(state, event("agreed"));
  await expect(notifications(page)).toHaveCount(1);
  // the same event_id delivered again is not a new event
  publish(state, event("agreed"));
  publish(state, event("camera_7_second"));
  publish(state, event("camera_9"));
  const names = ["agreed", "camera_7_second", "camera_9"];
  await expect(notifications(page).filter({ hasText: data.label })).toHaveCount(names.length);
  await expect(notifications(page).filter({ hasText: "Camera 7" })).toHaveCount(2);
  await page.goto("/#/events");
  await expectRows(page, names);
});

test("48-CT5-81 obstruction_notification_opens_its_episode @issue-1168", async ({ page }) => {
  const state = await openLive(page, ["agreed"]);
  const second = publish(state, event("camera_7_second"));
  await notifications(page).filter({ hasText: clock(second.event_time) }).click();
  await expect(row(page, "camera_7_second")).toHaveAttribute("aria-expanded", "true");
  await expect(row(page, "agreed")).not.toHaveAttribute("aria-expanded", "true");
  await expect(detail(page).getByRole("heading", { name: data.label, exact: true })).toBeVisible();
  await expect(field(page, "Time")).toHaveText(fullTime(second.event_time));
});

test("48-CT5-82 initial_history_and_live_feed_include_trackless_obstruction @issue-1168", async ({ page }) => {
  const state = await open(page, mixed);
  await expectRows(page, mixed);
  publish(state, event("camera_7_second"));
  await expectRows(page, [...mixed, "camera_7_second"]);
  for (const name of [...data.history, "camera_7_second"]) {
    await expect(row(page, name)).toContainText(data.label);
    await expect(row(page, name)).toContainText(`Camera ${data.events[name].camera_id}`);
  }
});

test("48-CT5-83 type_filter_offers_suspected_camera_obstruction_and_queries_it @issue-1168", async ({ page }) => {
  const state = await open(page, []);
  await expectRows(page, []);
  await expect(typeChoice(page).locator("option[value='camera_obstruction']")).toHaveText(data.label);

  // stored episodes have no class_type, so the query must not ask for one
  state.history = mixed.map(event);
  for (const stored of state.history) state.current.set(stored.event_id, stored);
  await typeChoice(page).selectOption("camera_obstruction");
  await expectQuery(state, { event_type: "camera_obstruction", class_type: null });
  await expectRows(page, data.history);
});

test("48-CT5-84 obstruction_type_detector_camera_and_time_filters_apply_together @issue-1168", async ({ page }) => {
  const state = await open(page, mixed);
  await expectRows(page, mixed);
  await typeChoice(page).selectOption("camera_obstruction");
  await page.getByLabel("Detector", { exact: true }).selectOption("statistical");
  await page.getByLabel("Camera", { exact: true }).selectOption("7");
  await page.getByLabel("From", { exact: true }).fill(data.interval.from);
  await page.getByLabel("To", { exact: true }).fill(data.interval.to);
  await expectQuery(state, { event_type: "camera_obstruction", detector: "statistical", camera_id: "7" });
  const start = Date.parse(data.interval.start);
  const end = Date.parse(data.interval.end);
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return [query.get("start"), query.get("end")].map((value) => value && Date.parse(value));
  }).toEqual([start, end]);
  const matching = namesWhere((shown) => shown.event_type === "camera_obstruction" && shown.detector === "statistical" &&
    shown.camera_id === 7 && Date.parse(shown.event_time) >= start && Date.parse(shown.event_time) < end);
  expect(matching).toEqual(["agreed"]);
  await expectRows(page, matching);
  // obstruction has no rule detector
  await page.getByLabel("Detector", { exact: true }).selectOption("rule");
  await expectQuery(state, { event_type: "camera_obstruction", detector: "rule", camera_id: "7" });
  await expectRows(page, []);
});

test("48-CT5-85 timeline_shows_trackless_obstruction_without_a_track @issue-1168", async ({ page }) => {
  await open(page, data.history, "/#/timeline?range=6h");
  for (const name of data.history) {
    const line = page.locator(`[data-row='${idOf(name)}']`);
    await expect(line).toContainText(data.label);
    await expect(line).toContainText(`Camera ${data.events[name].camera_id}`);
    await expectNoMissingValue(line);
  }
  const line = page.locator(`[data-row='${idOf("agreed")}']`);
  await line.getByRole("button").first().click();
  await expect(line.locator(".row-open")).toBeVisible();
});

test("48-CT5-86 detail_shows_statistical_reason_and_observed_versus_expected_activity @issue-1168", async ({ page }) => {
  await open(page, ["agreed"]);
  await expectRows(page, ["agreed"]);
  await openDetail(page, "agreed");
  await expectEvidence(page, "agreed");
  await expect(field(page, "Event type")).toHaveText(data.label);
});

test("48-CT5-87 detail_separates_source_event_time_from_confirmation_time @issue-1168", async ({ page }) => {
  const names = ["agreed", "camera_9"];
  await open(page, names);
  await expectRows(page, names);
  for (const name of names) {
    const shown = data.events[name];
    await openDetail(page, name);
    expect(fullTime(shown.event_time)).not.toBe(fullTime(shown.attributes.confirmation_time));
    await expect(field(page, "Time")).toHaveText(fullTime(shown.event_time));
    await expect(field(page, "Confirmation time")).toHaveText(fullTime(shown.attributes.confirmation_time));
  }
});

test("48-CT5-88 list_row_and_detail_show_no_track_for_a_trackless_event @issue-1168", async ({ page }) => {
  await open(page, ["agreed"]);
  await expectRows(page, ["agreed"]);
  await expectNoMissingValue(row(page, "agreed"));
  await openDetail(page, "agreed");
  await expect(field(page, "Track")).toHaveText("No track");
  await expectNoMissingValue(detail(page).locator("dl"));
});

test("48-CT5-89 available_snapshot_and_clip_are_shown_for_obstruction @issue-1168", async ({ page }) => {
  const shown = data.events.agreed;
  await open(page, ["agreed"]);
  await expectRows(page, ["agreed"]);
  await openDetail(page, "agreed");
  const image = detail(page).getByRole("img", { name: "Event image", exact: true });
  await expect(image).toHaveAttribute("src", `${API}/${shown.image_path}`);
  await expect(detail(page).locator("video")).toHaveAttribute("src", `${API}/${shown.clip.path}`);
});

test("48-CT5-90 pending_incomplete_and_unavailable_media_never_hide_obstruction_metadata @issue-1168", async ({ page }) => {
  const names = Object.keys(data.media).filter((name) => data.media[name] !== "ready");
  await open(page, names);
  await expectRows(page, names);
  for (const name of names) {
    await openDetail(page, name);
    await expect(detail(page)).toContainText(data.media_texts[data.media[name]]);
    await expectEvidence(page, name);
  }
});

test("48-CT5-91 clip_window_outside_the_video_buffer_shows_no_video_with_metadata @issue-1168", async ({ page }) => {
  const shown = data.events.camera_7_outside_buffer;
  // confirmed after the clip window around event_time left the 600 s buffer
  expect(Date.parse(shown.attributes.confirmation_time) - Date.parse(shown.event_time)).toBeGreaterThan(600_000);
  await open(page, ["camera_7_outside_buffer"]);
  await expectRows(page, ["camera_7_outside_buffer"]);
  await openDetail(page, "camera_7_outside_buffer");
  await expect(detail(page)).toContainText(data.media_texts.unavailable);
  await expect(detail(page).locator("video")).toHaveCount(0);
  await expectEvidence(page, "camera_7_outside_buffer");
});

test("48-CT5-92 reviewed_obstruction_episodes_survive_reload @issue-1168", async ({ page }) => {
  const names = ["agreed", "camera_7_second", "camera_9"];
  await open(page, names);
  await expectRows(page, names);
  const reviewed = ["agreed", "camera_9"];
  for (const name of reviewed) {
    await openDetail(page, name);
    const saved = page.waitForRequest((request) => request.method() === "PUT" &&
      new URL(request.url()).pathname === `/events/${idOf(name)}/reviewed`);
    await markButton(page).click();
    await saved;
    await expect(detail(page)).toContainText("✓ Reviewed");
  }
  await page.reload();
  await expectRows(page, names);
  for (const name of reviewed) {
    await openDetail(page, name);
    await expect(detail(page)).toContainText("✓ Reviewed");
    await expect(markButton(page)).toHaveCount(0);
  }
  // the other episode on the same camera keeps its own state
  await openDetail(page, "camera_7_second");
  await expect(markButton(page)).toBeVisible();
});
