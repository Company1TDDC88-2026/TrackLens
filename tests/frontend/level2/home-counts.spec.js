import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { mockApi, pageEvent } from "../helpers.js";

// The Home count line (#680, FR-035): one line "Today N · Yesterday N · Not
// reviewed N" instead of "Available" and "loaded events". Today and Yesterday
// count by local date, Not reviewed counts every loaded event. With no event
// today the line names the last event's time in the when() format. Timeline
// keeps its own "Available" line. The line is found by its exact text, in any
// element.
const counts = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/home-counts.json"), "utf8"));

// fictional events from page-events.json's "recent", one per fixture entry
function events(entries) {
  return entries.map(({ time, reviewed_at }, i) => ({
    ...pageEvent("recent"),
    event_id: `count-${i}`,
    object_track_id: `fictional-track-count-${i}`,
    camera_id: 1 + (i % 2),
    event_time: time,
    reviewed_at,
  }));
}

async function openHome(page, entries, route = "/#/") {
  await page.clock.setFixedTime(new Date(counts.now));
  const state = await mockApi(page);
  state.history = events(entries);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  if (route === "/#/") await expect(page.locator(".home .event-list > li")).toHaveCount(Math.min(entries.length, 5));
  return state;
}

const line = (page, text) => page.locator(".home").getByText(text, { exact: true });

test("46-555 home_shows_one_line_with_today_yesterday_and_not_reviewed @issue-680", async ({ page }) => {
  await openHome(page, counts.counts.events);
  await expect(line(page, counts.counts.line)).toBeVisible();
  await expect(page.locator(".home")).not.toContainText("loaded");
});

test("46-556 not_reviewed_counts_every_loaded_event_whatever_its_date @issue-680", async ({ page }) => {
  await openHome(page, counts.all_reviewed_today.events);
  await expect(line(page, counts.all_reviewed_today.line)).toBeVisible();
});

test.describe("in a timezone ahead of UTC", () => {
  test.use({ timezoneId: counts.local_date.timezone });

  test("46-557 today_and_yesterday_count_by_local_date @issue-680", async ({ page }) => {
    await openHome(page, counts.local_date.events);
    await expect(line(page, counts.local_date.line)).toBeVisible();
  });
});

test("46-558 with_no_event_today_the_line_names_the_last_event @issue-680", async ({ page }) => {
  await openHome(page, counts.no_today.events);
  await expect(line(page, counts.no_today.line)).toBeVisible();
});

test("46-559 home_has_no_available_line @issue-680", async ({ page }) => {
  await openHome(page, counts.counts.events);
  await expect(page.locator("main")).not.toContainText(counts.available);
});

// passes today: guards Timeline's own line while Home loses it
test("46-560 timeline_keeps_its_available_line @issue-680", async ({ page }) => {
  await openHome(page, counts.counts.events, "/#/timeline?range=6h");
  await expect(page.locator("main")).toContainText(counts.available);
});
