import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root } from "./setup.js";
import { expectAllDelivering, mockApi, publish } from "./helpers.js";

export const gatheringCases = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/gathering-events.json"), "utf8"));
export const detail = (page) => page.locator("section.detail");
export const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`, "i") }).locator("+ dd");
export const eventRow = (page, event) => page.locator(`button[data-id='${event.event_id}']`);

export async function openGatheringEvents(page, names = ["frame", "track"], route = "/#/events") {
  await page.clock.setFixedTime(new Date(gatheringCases.now));
  const state = await mockApi(page);
  state.history = names.map((name) => structuredClone(gatheringCases.events[name]));
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  await expectAllDelivering(page);
  // A functioning page and API are prerequisites, outside expected failure.
  await expect(page.getByRole("link", { name: "Home", exact: true })).toBeVisible();
  return state;
}

export async function expectGroupEvidence(page, event) {
  await expect(detail(page).getByRole("heading", { name: "Gathering", exact: true })).toBeVisible();
  await expect(field(page, "Group size")).toContainText(String(event.anomaly.value));
  await expect(field(page, "Percentile( rank)?")).toContainText(String(event.anomaly.percentile_rank * 100));
  await expect(field(page, "Baseline")).toContainText(event.anomaly.baseline_id);
  for (const id of event.attributes.track_ids) await expect(detail(page)).toContainText(id);
  // A representative id must not occupy the single-person Track field.
  await expect(detail(page).locator("dt", { hasText: /^Track( ID)?$/i })).toHaveCount(0);
  // Normalized group location is shown as evidence, never a representative box.
  for (const value of Object.values(event.bounding_box)) await expect(field(page, "Location|Bounding box")).toContainText(String(value));
}

export { publish };
