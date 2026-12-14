import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { mockApi, pageEvent } from "../helpers.js";

// The review state on Home (#679, FR-047): each row shows "Not reviewed" or
// "✓ Reviewed" with the Events list's element and classes, its accessible
// name ends as on Events, the evidence card shows its event's state, and a
// review on Events reaches Home without a reload.
const review = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/home-review.json"), "utf8"));
const now = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/page-events.json"), "utf8")).now;

// Home with review's events; reviewed is {id: reviewed_at}
async function openHome(page, reviewed = review.reviewed) {
  await page.clock.setFixedTime(new Date(now));
  const state = await mockApi(page);
  state.history = review.events.map((id) => ({ ...pageEvent(id), reviewed_at: reviewed[id] ?? null }));
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/");
  await expect(page.locator(".home .event-list > li")).toHaveCount(review.events.length);
  return state;
}

const rows = (page) => page.locator(".home .event-list > li");
const row = (page, id) => rows(page).nth(review.events.indexOf(id));
const card = (page) => page.locator(".home section").first();
const isReviewed = (id, reviewed = review.reviewed) => Boolean(reviewed[id]);

test("46-544 home_rows_show_the_review_state_as_on_events @issue-679", async ({ page }) => {
  await openHome(page);
  for (const id of review.events) {
    const label = row(page, id).locator("span.event-review-state");
    await expect(label, id).toHaveCount(1);
    if (isReviewed(id)) {
      await expect(label).toHaveText(review.labels.reviewed);
      await expect(label).toHaveClass(/\breviewed\b/);
    } else {
      await expect(label).toHaveText(review.labels.not_reviewed);
      await expect(label).not.toHaveClass(/\breviewed\b/);
    }
  }
});

test("46-545 home_row_names_end_with_the_review_state @issue-679", async ({ page }) => {
  await openHome(page);
  for (const id of review.events) {
    const suffix = isReviewed(id) ? review.name_suffix.reviewed : review.name_suffix.not_reviewed;
    await expect(row(page, id).getByRole("button").first(), id).toHaveAccessibleName(new RegExp(`${suffix}$`));
  }
});

test("46-546 the_evidence_card_shows_its_events_review_state @issue-679", async ({ page }) => {
  // the latest event, which the card shows, reviewed
  await openHome(page);
  await expect(card(page)).toContainText(review.labels.reviewed);
  await expect(card(page)).not.toContainText(review.labels.not_reviewed);
});

test("46-547 a_review_on_events_reaches_home_without_a_reload @issue-679", async ({ page }) => {
  await openHome(page, {});
  const [latest] = review.events;
  await expect(card(page)).toContainText(review.labels.not_reviewed);
  await page.evaluate(() => { window.__sameDocument = true; });
  await page.getByRole("navigation").getByRole("link", { name: "Events", exact: true }).click();
  await page.locator(`[data-id='${latest}']`).click();
  await page.getByRole("button", { name: "Mark as reviewed", exact: true }).click();
  await expect(page.locator(`[data-id='${latest}']`)).toHaveAccessibleName(new RegExp(`${review.name_suffix.reviewed}$`));
  await page.getByRole("navigation").getByRole("link", { name: "Home", exact: true }).click();
  await expect(row(page, latest).locator("span.event-review-state")).toHaveText(review.labels.reviewed);
  await expect(card(page)).toContainText(review.labels.reviewed);
  expect(await page.evaluate(() => window.__sameDocument)).toBe(true);
});
