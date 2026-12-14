import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";

// #920 (FR-212, FR-214, FR-216, FR-217): High speed events on Events (test
// issue #958). Fixtures follow #901's event shape plus loaded_at. Vehicle and
// Human high_speed events reach the list and the filtered history; other
// types stay Human-only. The detail shows Class, Detector (Rule-based or
// Statistical), Reason (anomaly.reason, else the speed and threshold), Speed
// and Threshold as "<value> image units per second", Confirmation time as
// "<n> s", for statistics Baseline and Percentile, Time (event_time) and
// Processed (loaded_at). Media use the existing clip and image states and
// never hide these fields. The mocked API filters like the Query API.
// #904 (FR-213, FR-215): a High speed arrival notifies once with its type,
// camera, time and track, and the type filter always offers High speed, which
// combines with the camera, detector and time filters (test issue #967).
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/high-speed-events.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const event = (name) => structuredClone(data.events[name]);
const idOf = (name) => data.events[name].event_id;
const fullTime = (iso) => new Date(iso).toLocaleString("en-GB", {
  timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});
const units = (value) => `${value} ${data.unit}`;

async function open(page, names = data.history) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = names.map(event);
  state.reviewedAt = data.reviewed_at;
  for (const stored of state.history) state.current.set(stored.event_id, stored);
  await page.goto("/#/events");
  return state;
}

const row = (page, name) => page.locator(`button[data-id='${idOf(name)}']`);
const detail = (page) => page.locator("section.detail");
const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");
const markButton = (page) => detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });

async function expectRows(page, names) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((element) => element.dataset.id).sort(),
  )).toEqual(names.map(idOf).sort());
}

async function openDetail(page, name) {
  await row(page, name).click();
  await expect(detail(page).getByRole("heading", { name: "High speed", exact: true })).toBeVisible();
}

async function expectEvidence(page, name) {
  const shown = data.events[name];
  await expect(field(page, "Class")).toHaveText(shown.class_type);
  await expect(field(page, "Detector")).toHaveText(data.labels[shown.detector]);
  await expect(field(page, "Speed")).toHaveText(units(shown.attributes.speed));
  await expect(field(page, "Threshold")).toHaveText(units(shown.attributes.threshold));
  await expect(field(page, "Confirmation time")).toHaveText(`${shown.attributes.confirmation_time} s`);
  await expect(field(page, "Reason")).toBeVisible();
}

test("47-CT5-60 rule_vehicle_and_statistical_human_events_reach_the_event_list @issue-920", async ({ page }) => {
  const state = await open(page);
  await expectRows(page, data.history);
  publish(state, event("arriving_camera_7"));
  await expectRows(page, [...data.history, "arriving_camera_7"]);
  for (const name of [...data.history, "arriving_camera_7"]) {
    await expect(row(page, name)).toContainText("High speed");
  }
});

test("47-CT5-61 rule_detail_shows_class_detector_reason_speed_threshold_and_confirmation_time @issue-920", async ({ page }) => {
  await open(page, ["rule_vehicle"]);
  await expectRows(page, ["rule_vehicle"]);
  await openDetail(page, "rule_vehicle");
  await expectEvidence(page, "rule_vehicle");
  const { speed, threshold } = data.events.rule_vehicle.attributes;
  await expect(field(page, "Reason")).toContainText(String(speed));
  await expect(field(page, "Reason")).toContainText(String(threshold));
  await expect(detail(page).locator("dd[title]")).toHaveAttribute("title", data.events.rule_vehicle.object_track_id);
  // a rule event has no baseline evidence
  await expect(detail(page).locator("dt", { hasText: /^(Baseline|Percentile)$/ })).toHaveCount(0);
});

test("47-CT5-62 statistical_detail_adds_baseline_and_percentile_evidence @issue-920", async ({ page }) => {
  await open(page, ["statistical_vehicle"]);
  await expectRows(page, ["statistical_vehicle"]);
  await openDetail(page, "statistical_vehicle");
  await expectEvidence(page, "statistical_vehicle");
  const shown = data.events.statistical_vehicle;
  await expect(field(page, "Reason")).toHaveText(shown.anomaly.reason);
  await expect(field(page, "Baseline")).toHaveText(shown.attributes.baseline_id);
  await expect(field(page, "Percentile")).toContainText(String(shown.attributes.percentile));
  await expect(detail(page).locator("dd[title]")).toHaveAttribute("title", shown.object_track_id);
});

test("47-CT5-63 detail_separates_event_time_from_processing_time @issue-920", async ({ page }) => {
  await open(page, ["rule_vehicle", "statistical_vehicle"]);
  await expectRows(page, ["rule_vehicle", "statistical_vehicle"]);
  for (const name of ["rule_vehicle", "statistical_vehicle"]) {
    const shown = data.events[name];
    await openDetail(page, name);
    expect(fullTime(shown.event_time)).not.toBe(fullTime(shown.loaded_at));
    await expect(field(page, "Time")).toHaveText(fullTime(shown.event_time));
    await expect(field(page, "Processed")).toHaveText(fullTime(shown.loaded_at));
  }
});

test("47-CT5-64 media_status_never_hides_high_speed_metadata @issue-920", async ({ page }) => {
  const names = Object.keys(data.media);
  await open(page, names);
  await expectRows(page, names);
  for (const [name, status] of Object.entries(data.media)) {
    const shown = data.events[name];
    await openDetail(page, name);
    await expectEvidence(page, name);
    if (status === "ready") {
      const image = detail(page).getByRole("img", { name: "Event image", exact: true });
      await expect(image).toHaveAttribute("src", `${API}/${shown.image_path}`);
      await expect(detail(page).locator("video")).toHaveAttribute("src", `${API}/${shown.clip.path}`);
    } else {
      await expect(detail(page)).toContainText(data.media_texts[status]);
    }
  }
});

test("47-CT5-65 two_episodes_of_one_track_stay_separate_rows @issue-920", async ({ page }) => {
  const state = await open(page, ["rule_vehicle", "statistical_vehicle"]);
  await expectRows(page, ["rule_vehicle", "statistical_vehicle"]);
  // the second episode of the same frame track arrives through the feed
  publish(state, event("rule_vehicle_second"));
  const names = ["rule_vehicle", "rule_vehicle_second", "statistical_vehicle"];
  await expectRows(page, names);
  for (const name of names) {
    await openDetail(page, name);
    await expect(field(page, "Speed")).toHaveText(units(data.events[name].attributes.speed));
  }
});

test("47-CT5-66 reviewed_state_survives_page_reload @issue-920", async ({ page }) => {
  await open(page);
  await expectRows(page, data.history);
  const reviewed = ["rule_vehicle", "statistical_human"];
  for (const name of reviewed) {
    await openDetail(page, name);
    await markButton(page).click();
    await expect(detail(page)).toContainText("✓ Reviewed");
  }
  await page.reload();
  await expectRows(page, data.history);
  for (const name of reviewed) {
    await openDetail(page, name);
    await expect(detail(page)).toContainText("✓ Reviewed");
    await expect(markButton(page)).toHaveCount(0);
  }
  await openDetail(page, "rule_vehicle_camera_9");
  await expect(markButton(page)).toBeVisible();
});

test("47-CT5-67 camera_filter_isolates_high_speed_events_including_vehicles @issue-920", async ({ page }) => {
  const state = await open(page);
  await expectRows(page, data.history);
  await page.getByLabel("Camera", { exact: true }).selectOption("9");
  await expect.poll(() => state.queries.at(-1)?.get("camera_id")).toBe("9");
  const camera9 = data.history.filter((name) => data.events[name].camera_id === 9);
  await expectRows(page, camera9);
  // a new camera 7 event does not join the camera 9 view
  publish(state, event("arriving_camera_7"));
  await expectRows(page, camera9);
});

const notifications = (page) => page.getByRole("button", { name: /New event/ });
const typeChoice = (page) => page.getByLabel("Event type", { exact: true });
const clock = (iso) => new Date(iso).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false });
const mixed = [...data.history, ...data.other_types];
const start = Date.parse(data.interval.start);
const end = Date.parse(data.interval.end);
const namesWhere = (keep) => mixed.filter((name) => keep(data.events[name]));

// the newest GET /events after the filters were set
async function expectQuery(state, expected) {
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return query && Object.fromEntries(Object.keys(expected).map((key) => [key, query.get(key)]));
  }).toEqual(expected);
}

// on Home, after the first poll took the feed cursor, so a published event is new
async function openLive(page, names) {
  const state = await open(page, names);
  await page.goto("/#/");
  await expectAllDelivering(page);
  return state;
}

async function chooseInterval(page) {
  await page.getByLabel("From", { exact: true }).fill(data.interval.from);
  await page.getByLabel("To", { exact: true }).fill(data.interval.to);
}

test("47-CT5-152 vehicle_high_speed_notification_shows_type_camera_time_and_track @issue-904", async ({ page }) => {
  const state = await openLive(page, []);
  const shown = publish(state, event("arriving_camera_7"));
  const notification = notifications(page).filter({ hasText: "High speed" });
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(`Camera ${shown.camera_id}`);
  await expect(notification).toContainText(clock(shown.event_time));
  await expect(notification.locator(`[title='${shown.object_track_id}']`)).toHaveCount(1);
});

test("47-CT5-153 high_speed_notification_opens_its_event @issue-904", async ({ page }) => {
  const state = await openLive(page, ["rule_vehicle"]);
  publish(state, event("arriving_camera_7"));
  await notifications(page).filter({ hasText: "High speed" }).click();
  await expect(row(page, "arriving_camera_7")).toHaveAttribute("aria-expanded", "true");
  await expect(row(page, "rule_vehicle")).not.toHaveAttribute("aria-expanded", "true");
  await expect(detail(page).getByRole("heading", { name: "High speed", exact: true })).toBeVisible();
  await expect(detail(page).locator("dd[title]")).toHaveAttribute("title", data.events.arriving_camera_7.object_track_id);
});

test("47-CT5-154 a_repeated_high_speed_event_id_is_retained_and_notified_once @issue-904", async ({ page }) => {
  const state = await openLive(page, []);
  publish(state, event("arriving_camera_7"));
  await expect(notifications(page)).toHaveCount(1);
  // the same event_id delivered again is not a new event
  publish(state, event("arriving_camera_7"));
  publish(state, event("rule_vehicle_camera_9"));
  await expect(notifications(page)).toHaveCount(2);
  await expect(notifications(page).filter({ hasText: "Camera 7" })).toHaveCount(1);
  await page.goto("/#/events");
  await expectRows(page, ["arriving_camera_7", "rule_vehicle_camera_9"]);
});

test("47-CT5-155 high_speed_filter_choice_exists_with_an_empty_collection @issue-904", async ({ page }) => {
  const state = await open(page, []);
  await expectRows(page, []);
  await expect(typeChoice(page).locator("option[value='high_speed']")).toHaveText("High speed");

  // stored High speed events of any class are found through the filter's query
  state.history = mixed.map(event);
  for (const stored of state.history) state.current.set(stored.event_id, stored);
  await typeChoice(page).selectOption("high_speed");
  await expectQuery(state, { event_type: "high_speed", class_type: null });
  await expectRows(page, data.history);
});

test("47-CT5-156 high_speed_and_camera_filters_show_only_events_matching_both @issue-904", async ({ page }) => {
  const state = await open(page, mixed);
  await expectRows(page, mixed);
  await typeChoice(page).selectOption("high_speed");
  await page.getByLabel("Camera", { exact: true }).selectOption("7");
  await expectQuery(state, { event_type: "high_speed", camera_id: "7" });
  const matching = namesWhere((shown) => shown.event_type === "high_speed" && shown.camera_id === 7);
  await expectRows(page, matching);
  // a new Vehicle on camera 7 joins the view
  publish(state, event("arriving_camera_7"));
  await expectRows(page, [...matching, "arriving_camera_7"]);
});

test("47-CT5-157 high_speed_with_detector_and_time_filters_show_only_events_matching_all @issue-904", async ({ page }) => {
  const state = await open(page, mixed);
  await expectRows(page, mixed);
  await typeChoice(page).selectOption("high_speed");
  await page.getByLabel("Detector", { exact: true }).selectOption("rule");
  await chooseInterval(page);
  await expectQuery(state, { event_type: "high_speed", detector: "rule" });
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return [query.get("start"), query.get("end")].map((value) => value && Date.parse(value));
  }).toEqual([start, end]);
  await expectRows(page, namesWhere((shown) => shown.event_type === "high_speed" && shown.detector === "rule" &&
    Date.parse(shown.event_time) >= start && Date.parse(shown.event_time) < end));
});

test("47-CT5-158 clearing_the_high_speed_choice_restores_the_combined_result @issue-904", async ({ page }) => {
  await open(page, mixed);
  await expectRows(page, mixed);
  await page.getByLabel("Camera", { exact: true }).selectOption("9");
  await page.getByLabel("Detector", { exact: true }).selectOption("rule");
  const combined = namesWhere((shown) => shown.camera_id === 9 && shown.detector === "rule");
  await expectRows(page, combined);
  await typeChoice(page).selectOption("high_speed");
  await expectRows(page, combined.filter((name) => data.events[name].event_type === "high_speed"));
  // back to all types: camera and detector stay, and the earlier rows return
  await typeChoice(page).selectOption("");
  await expect(page.getByLabel("Camera", { exact: true })).toHaveValue("9");
  await expectRows(page, combined);
});
