import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectTimelineIds, openPageCases, pageEvent, publish } from "../helpers.js";

// One name per event type and detector (#670, FR-103): wrong_direction is
// "Wrong way" on every page, through the shared eventLabel, and the Admin
// heading is "Wrong way configuration". The rule detector is "Rule-based" in
// the Events filter and detail. Stored and API values (wrong_direction, rule)
// stay. The other tests that name these were renamed with #670.
const detail = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-detail.json"), "utf8"));
const OLD_NAMES = /Wrong direction|Manual/;
const ruleEvent = detail.long_dwell.find((event) => event.detector === "rule");

const appText = (page) => page.locator("#root").evaluate((el) => [
  el.textContent,
  ...[...el.querySelectorAll("[aria-label], [title]")].map((node) => `${node.getAttribute("aria-label") ?? ""} ${node.getAttribute("title") ?? ""}`),
].join(" "));

async function expectNoOldNames(page, where) {
  await expect.poll(() => appText(page), { message: `old names on ${where}` }).not.toMatch(OLD_NAMES);
}

test("46-484 wrong_way_is_shown_on_home_events_timeline_and_admin @issue-670", async ({ page }) => {
  const state = await openPageCases(page, "/#/", ["recent", "older"]);
  // Home: the latest event and its row
  await expect(page.getByRole("heading", { name: "Wrong way", exact: true })).toBeVisible();
  await expect(page.locator(".home .event-list")).toContainText("Wrong way");
  // a notification
  publish(state, { ...pageEvent("recent"), event_id: "names-notification" });
  await expect(page.getByRole("button", { name: /New event/ })).toContainText("Wrong way");

  await page.goto("/#/events");
  await expect(page.locator("[data-id='recent']")).toContainText("Wrong way");
  await page.locator("[data-id='recent']").click();
  await expect(page.locator("section.detail").getByRole("heading", { name: "Wrong way", exact: true })).toBeVisible();
  const type = page.getByLabel("Event type", { exact: true });
  await expect(type.locator("option[value='wrong_direction']")).toHaveText("Wrong way");
  // the API value stays wrong_direction
  await type.selectOption({ label: "Wrong way" });
  await expect.poll(() => state.queries.at(-1)?.get("event_type")).toBe("wrong_direction");

  await page.goto("/#/timeline?range=6h");
  await expectTimelineIds(page, ["recent", "older", "names-notification"]);
  await expect(page.locator("[data-row='recent']")).toContainText("Wrong way");

  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
});

test("46-485 no_old_names_on_any_page @issue-670", async ({ page }) => {
  const state = await openPageCases(page, "/#/", ["recent", "older"]);
  publish(state, { ...pageEvent("recent"), event_id: "names-notification" });
  await expect(page.getByRole("button", { name: /New event/ })).toHaveCount(1);
  await expectNoOldNames(page, "Home with a notification");

  // Events with a rule-based Long dwell open and the Detector filter shown
  publish(state, ruleEvent);
  await page.goto("/#/events");
  await page.locator(`[data-id='${ruleEvent.event_id}']`).click();
  await expect(page.locator("section.detail")).toBeVisible();
  await page.getByLabel("Event type", { exact: true }).selectOption("long_dwell");
  await expect(page.getByLabel("Detector", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Detector", { exact: true }).locator("option[value='rule']")).toHaveText("Rule-based");
  await expectNoOldNames(page, "Events");

  await page.goto("/#/timeline?range=6h");
  await expectTimelineIds(page, ["recent", "older", "names-notification", ruleEvent.event_id]);
  await expectNoOldNames(page, "Timeline");

  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
  await expectNoOldNames(page, "Admin");
});
