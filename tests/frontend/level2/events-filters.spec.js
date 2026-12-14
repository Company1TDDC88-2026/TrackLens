import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";

// Filters on the Events page (#294, FR-036–040) and the detector choice
// (#268, FR-067), for every event type since #905. The mocked GET /events filters like the Query API, so
// a shown event can only come from a filtered query or a correct local filter.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-filters.json"), "utf8"));
const history = data.history;
const ids = (predicate) => history.filter(predicate).map((event) => event.event_id);
const all = ids(() => true);

async function openEvents(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(history);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  await expectRows(page, all);
  return state;
}

async function expectRows(page, expected) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((row) => row.dataset.id).sort(),
  )).toEqual([...expected].sort());
}

// A select is set by option value or label, a text or date input is filled.
async function setFilter(page, name, values) {
  const control = page.getByLabel(name, { exact: true });
  await expect(control).toBeVisible();
  if (await control.evaluate((el) => el.tagName === "SELECT")) {
    const options = await control.locator("option").evaluateAll((list) => list.map((o) => [o.value, o.textContent.trim()]));
    const option = options.find(([value, label]) => values.includes(value) || values.includes(label));
    expect(option, `${name} offers one of ${values}`).toBeTruthy();
    await control.selectOption(option[0]);
  } else {
    await control.fill(values[0]);
  }
}

const camera = (page, id) => setFilter(page, "Camera", [String(id), `Camera ${id}`]);
const LABELS = { wrong_direction: "Wrong way", forbidden_zone: "Forbidden zone", long_dwell: "Long dwell" };
const eventType = (page, type) => setFilter(page, "Event type", [type, LABELS[type]]);
const DETECTORS = { all: "All", statistical: "Statistical", rule: "Rule-based" };
const detector = (page, value) => setFilter(page, "Detector", [DETECTORS[value]]);

// the newest GET /events after the filters were set
const lastQuery = (state) => state.queries.at(-1);
async function expectQuery(state, expected) {
  await expect.poll(() => {
    const query = lastQuery(state);
    return query && Object.fromEntries(Object.keys(expected).map((key) => [key, query.get(key)]));
  }).toEqual(expected);
}

test("42-144 camera_filter_shows_only_that_camera @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 2);
  await expectQuery(state, { camera_id: "2" });
  await expectRows(page, ids((e) => e.camera_id === 2));
});

test("42-145 event_type_filter_shows_only_that_type @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await eventType(page, "forbidden_zone");
  await expectQuery(state, { event_type: "forbidden_zone" });
  await expectRows(page, ids((e) => e.event_type === "forbidden_zone"));
});

test("42-146 time_interval_filter_sends_start_and_end @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await setFilter(page, "From", [data.interval.from]);
  await setFilter(page, "To", [data.interval.to]);
  // start inclusive, end exclusive, as the API defines them
  await expect.poll(() => {
    const query = lastQuery(state);
    return query && [query.get("start"), query.get("end")].map((value) => value && Date.parse(value));
  }).toEqual([Date.parse(data.interval.start), Date.parse(data.interval.end)]);
  const start = Date.parse(data.interval.start);
  const end = Date.parse(data.interval.end);
  await expectRows(page, ids((e) => Date.parse(e.event_time) >= start && Date.parse(e.event_time) < end));
});

test("42-147 combined_filters_show_only_events_matching_all @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 2);
  await eventType(page, "long_dwell");
  await expectQuery(state, { camera_id: "2", event_type: "long_dwell" });
  await expectRows(page, ids((e) => e.camera_id === 2 && e.event_type === "long_dwell"));
  // no match: an empty list, not an error
  await setFilter(page, "From", [data.interval.from]);
  await setFilter(page, "To", [data.interval.to]);
  await expectRows(page, []);
  await expectAllDelivering(page);
});

test("42-148 clear_filters_shows_every_event_and_notifications_continue @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 1);
  await expectRows(page, ids((e) => e.camera_id === 1));
  const other = publish(state, data.arrivals.other);
  // a filtered-out arrival still raises its notification
  await expect(page.getByRole("button", { name: /New event/ })).toContainText("Forbidden zone");
  await page.getByRole("button", { name: "Clear filters", exact: true }).click();
  await expectRows(page, [...all, other.event_id]);
  await expect(page.getByLabel("Camera", { exact: true })).not.toHaveValue("1");
});

test("42-149 arrivals_while_filtered_follow_the_filters @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 1);
  await expectRows(page, ids((e) => e.camera_id === 1));
  const matching = publish(state, data.arrivals.matching);
  publish(state, data.arrivals.other);
  await expectRows(page, [...ids((e) => e.camera_id === 1), matching.event_id]);
  await expect(page.locator(`button[data-id='${data.arrivals.other.event_id}']`)).toHaveCount(0);
});

test("42-150 detector_choice_is_shown_for_every_event_type @issue-268 @issue-905", async ({ page }) => {
  await openEvents(page);
  const choice = page.getByLabel("Detector", { exact: true });
  // with "All event types" and every type
  await expect(choice).toBeVisible();
  for (const type of ["wrong_direction", "forbidden_zone", "long_dwell"]) {
    await eventType(page, type);
    await expect(choice, type).toBeVisible();
    await expect(choice.locator("option"), type).toHaveText(["All", "Statistical", "Rule-based"]);
  }
});

test("42-151 statistical_and_manual_send_the_detector @issue-268", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 2);
  await eventType(page, "long_dwell");
  await detector(page, "statistical");
  await expectQuery(state, { camera_id: "2", event_type: "long_dwell", detector: "statistical" });
  await expectRows(page, ids((e) => e.camera_id === 2 && e.event_type === "long_dwell" && e.detector === "statistical"));
  await detector(page, "rule");
  await expectQuery(state, { camera_id: "2", event_type: "long_dwell", detector: "rule" });
  await expectRows(page, ids((e) => e.camera_id === 2 && e.event_type === "long_dwell" && e.detector === "rule"));
});

test("42-152 a_type_change_keeps_the_detector_and_clear_drops_it @issue-268 @issue-905", async ({ page }) => {
  const state = await openEvents(page);
  const choice = page.getByLabel("Detector", { exact: true });
  await eventType(page, "long_dwell");
  await detector(page, "statistical");
  await expectRows(page, ids((e) => e.event_type === "long_dwell" && e.detector === "statistical"));
  await detector(page, "all");
  await expectQuery(state, { event_type: "long_dwell", detector: null });
  await expectRows(page, ids((e) => e.event_type === "long_dwell"));

  // changing the event type keeps the detector choice
  await detector(page, "rule");
  await eventType(page, "wrong_direction");
  await expectQuery(state, { event_type: "wrong_direction", detector: "rule" });
  await expect(choice.locator("option:checked")).toHaveText("Rule-based");
  await expectRows(page, ids((e) => e.event_type === "wrong_direction" && e.detector === "rule"));

  const before = state.queries.length;
  await page.getByRole("button", { name: "Clear filters", exact: true }).click();
  await expectRows(page, all);
  // Clear filters resets the choice to All, and no later query keeps it
  await expect(choice).toBeVisible();
  await expect(choice.locator("option:checked")).toHaveText("All");
  expect(state.queries.slice(before).map((query) => query.get("detector"))).not.toContain("rule");
});

test("filtered history includes matches absent from initial load @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  const historical = data.arrivals.other;
  state.history.push(structuredClone(historical));
  state.current.set(historical.event_id, historical);
  await camera(page, historical.camera_id);
  await expectRows(page, [...ids((e) => e.camera_id === historical.camera_id), historical.event_id]);
});

test("a filtered-out notification still opens its event @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await camera(page, 1);
  const other = publish(state, data.arrivals.other);
  await page.getByRole("button", { name: /New event/ }).click();
  await expect(page.locator(`button[data-id='${other.event_id}']`)).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByLabel("Camera", { exact: true })).toHaveValue("");
});

test("an invalid interval shows validation without querying history @issue-294", async ({ page }) => {
  const state = await openEvents(page);
  await setFilter(page, "From", [data.interval.to]);
  await expect.poll(() => lastQuery(state)?.has("start")).toBe(true);
  const before = state.queries.length;
  await setFilter(page, "To", [data.interval.from]);
  await expect(page.getByRole("alert")).toContainText("From earlier than To");
  expect(state.queries.length).toBe(before);
});

test("mobile filters can collapse without clearing the selection @issue-294", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openEvents(page);
  const toggle = page.getByRole("button", { name: /^Filters/ });
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByLabel("Camera", { exact: true })).toBeHidden();
  await toggle.click();
  await camera(page, 2);
  await expectRows(page, ids((e) => e.camera_id === 2));
  await toggle.click();
  await expect(page.getByLabel("Camera", { exact: true })).toBeHidden();
  await expectRows(page, ids((e) => e.camera_id === 2));
  await page.getByRole("button", { name: "Clear filters", exact: true }).click();
  await expectRows(page, all);
  await page.setViewportSize({ width: 1280, height: 900 });
  await expect(page.getByLabel("Camera", { exact: true })).toBeVisible();
});
