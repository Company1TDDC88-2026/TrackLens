import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { mockApi } from "../helpers.js";

// The detector for every event type on Events (#905, FR-067): the Detector
// filter with any event type, the row's muted line and accessible name, and the
// detail's Detector field. The mocked GET /events filters like the Query API.
// The page is ready when its rows are shown, not by the header status (#837).
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-detector.json"), "utf8"));
const ids = (predicate) => data.history.filter(predicate).map((event) => event.event_id);
const all = ids(() => true);
const DETECTORS = { all: "All", statistical: "Statistical", rule: "Rule-based" };
const TYPES = { wrong_direction: "Wrong way", forbidden_zone: "Forbidden zone", long_dwell: "Long dwell" };

async function openEvents(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(data.history);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expectRows(page, all);
  return state;
}

async function expectRows(page, expected) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((row) => row.dataset.id).sort(),
  )).toEqual([...expected].sort());
}

const choose = (page, name, label) => page.getByLabel(name, { exact: true }).selectOption({ label });
const eventType = (page, type) => choose(page, "Event type", TYPES[type]);
const detector = (page, value) => choose(page, "Detector", DETECTORS[value]);
const row = (page, id) => page.locator(`button[data-id='${id}']`);

// High speed has its own query for any class (#920), so read the Human one.
async function expectQuery(state, expected) {
  await expect.poll(() => {
    const query = state.queries.findLast((q) => q.get("class_type") === "Human");
    return query && Object.fromEntries(Object.keys(expected).map((key) => [key, query.get(key)]));
  }).toEqual(expected);
}

test("47-CT1-96 a_detector_with_wrong_way_sends_detector_and_filters @issue-905", async ({ page }) => {
  const state = await openEvents(page);
  await eventType(page, "wrong_direction");
  for (const value of ["statistical", "rule"]) {
    await detector(page, value);
    await expectQuery(state, { event_type: "wrong_direction", detector: value });
    await expectRows(page, ids((e) => e.event_type === "wrong_direction" && e.detector === value));
  }
  await detector(page, "all");
  await expectQuery(state, { event_type: "wrong_direction", detector: null });
  await expectRows(page, ids((e) => e.event_type === "wrong_direction"));
});

test("47-CT1-97 a_detector_with_all_event_types_filters_every_type @issue-905", async ({ page }) => {
  const state = await openEvents(page);
  for (const value of ["rule", "statistical"]) {
    await detector(page, value);
    await expectQuery(state, { event_type: null, detector: value });
    // a null detector matches only All
    await expectRows(page, ids((e) => e.detector === value));
  }
  await detector(page, "all");
  await expectRows(page, all);
});

test("47-CT1-98 the_row_line_shows_camera_zone_and_detector @issue-905", async ({ page }) => {
  await openEvents(page);
  for (const [id, line] of Object.entries(data.lines)) {
    // with a null detector: no detector text and no extra separator
    await expect(row(page, id).locator(".event-location .muted"), id).toHaveText(line);
  }
});

test("47-CT1-99 the_row_name_has_the_detector_before_the_review_state @issue-905", async ({ page }) => {
  await openEvents(page);
  const escape = (text) => text.replaceAll(/[.*+?^${}()|[\]\\]/g, "\\$&");
  for (const [id, [type, end]] of Object.entries(data.names)) {
    await expect(row(page, id), id).toHaveAccessibleName(new RegExp(`^${escape(type)}, .+, ${escape(end)}$`));
  }
});

test("47-CT1-100 the_detail_shows_the_detector_for_every_event_type @issue-905", async ({ page }) => {
  await openEvents(page);
  const detail = page.locator("section.detail");
  const field = (name) => detail.locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");
  for (const [id, label] of [["wrong-rule", "Rule-based"], ["wrong-stat", "Statistical"], ["zone-rule", "Rule-based"]]) {
    await row(page, id).click();
    await expect(row(page, id)).toHaveAttribute("aria-expanded", "true");
    await expect(field("Detector"), id).toHaveText(label);
  }
  await row(page, "wrong-null").click();
  await expect(row(page, "wrong-null")).toHaveAttribute("aria-expanded", "true");
  await expect(detail.locator("dt", { hasText: /^Detector$/ })).toHaveCount(0);
});
