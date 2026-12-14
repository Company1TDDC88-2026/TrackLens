import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { mockApi, pageEvent } from "../helpers.js";

// Home rows (#682, FR-035): each row names its detector ("Rule-based" or
// "Statistical"), track ids in Events' short form with the full id in a
// title, both tracks of a pair event, and when() times with the full time in
// a title. The card uses the short id too. Accessible names do not change
// here (#679 adds the review state at their end). Short ids are checked for
// 36-character ids only, since Events keeps ids of 20 characters or less.
const rowsData = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/home-rows.json"), "utf8"));
const rows = (page) => page.locator(".home .event-list > li");
const card = (page) => page.locator(".home section").first();
const escaped = (text) => text.replaceAll(/[.*+?^${}()|[\]\\]/g, "\\$&");

async function openHome(page, route = "/#/") {
  await page.clock.setFixedTime(new Date(rowsData.now));
  const state = await mockApi(page);
  state.history = rowsData.events.map(({ short, when, ...fields }) => ({ ...pageEvent("recent"), ...fields }));
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  if (route === "/#/") await expect(rows(page)).toHaveCount(rowsData.events.length);
}

// api.js fullTime, in the browser's own locale data
const fullTime = (page, iso) => page.evaluate((time) => new Date(time).toLocaleString([], {
  weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
}), iso);

test("46-566 each_home_row_names_its_detector @issue-682", async ({ page }) => {
  await openHome(page);
  for (const [i, event] of rowsData.events.entries()) {
    const name = rowsData.detectors[event.detector];
    const other = Object.values(rowsData.detectors).find((text) => text !== name);
    await expect(rows(page).nth(i), event.event_id).toContainText(name);
    await expect(rows(page).nth(i), event.event_id).not.toContainText(other);
  }
});

test("46-567 home_rows_show_short_track_ids_with_the_full_id_in_a_title @issue-682", async ({ page }) => {
  await openHome(page);
  for (const [i, event] of rowsData.events.entries()) {
    const row = rows(page).nth(i);
    await expect(row, event.event_id).toContainText(event.short);
    await expect(row.locator(`[title*='${event.object_track_id}']`).first(), event.event_id).toBeAttached();
    await expect(row, event.event_id).not.toContainText(event.object_track_id);
  }
});

test("46-568 the_evidence_card_shows_the_short_track_id @issue-682", async ({ page }) => {
  await openHome(page);
  const [latest] = rowsData.events;
  await expect(card(page)).toContainText(latest.short);
  await expect(card(page).locator(`[title*='${latest.object_track_id}']`).first()).toBeAttached();
  await expect(card(page)).not.toContainText(latest.object_track_id);
});

test("46-569 a_pair_event_row_shows_both_tracks @issue-682", async ({ page }) => {
  await openHome(page);
  const i = rowsData.events.findIndex((event) => event.related_track_id);
  const pair = rowsData.events[i];
  await expect(rows(page).nth(i)).toContainText(rowsData.pair_text);
  for (const id of [pair.object_track_id, pair.related_track_id]) {
    await expect(rows(page).nth(i).locator(`[title*='${id}']`).first(), id).toBeAttached();
  }
});

test("46-570 home_rows_show_the_short_time_with_the_full_time_in_a_title @issue-682", async ({ page }) => {
  await openHome(page);
  for (const [i, event] of rowsData.events.entries()) {
    const row = rows(page).nth(i);
    const full = await fullTime(page, event.event_time);
    await expect(row, event.event_id).toContainText(event.when);
    await expect(row.locator(`[title='${full}']`).first(), event.event_id).toBeAttached();
    await expect(row, event.event_id).not.toContainText(full);
  }
});

test("46-571 home_and_events_show_the_same_short_track_id @issue-682", async ({ page }) => {
  const [latest] = rowsData.events;
  await openHome(page, "/#/events");
  await expect(page.locator(`[data-id='${latest.event_id}']`)).toContainText(latest.short);
  await page.getByRole("navigation").getByRole("link", { name: "Home", exact: true }).click();
  await expect(rows(page).first()).toContainText(latest.short);
});

// passes today: #682 keeps the accessible names (#679 adds the review state at the end)
test("46-572 home_row_names_stay_type_time_and_camera @issue-682", async ({ page }) => {
  await openHome(page);
  for (const [i, event] of rowsData.events.entries()) {
    const label = event.event_type === "wrong_direction" ? "Wrong way" : "Tailgating";
    const name = new RegExp(`^${escaped(`${label}, ${event.when}, Camera ${event.camera_id}`)}`);
    await expect(rows(page).nth(i).getByRole("button").first(), event.event_id).toHaveAccessibleName(name);
  }
});
