import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi } from "../helpers.js";

// Marking an event as reviewed (#265, FR-045) and showing the reviewed state
// (#266, FR-046, FR-047), with PUT /events/{id}/reviewed from #264. The UI
// follows the agreed proposal: reviewed only after the 200, "Saving…" while
// pending, a message by the button on failure, and "✓ Reviewed" or "Not
// reviewed" as text in each row.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-review.json"), "utf8"));
const reviewUrl = (id) => `http://127.0.0.1:8000/events/${id}/reviewed`;
const cors = { "access-control-allow-origin": "*" };

async function openEvents(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(data.history);
  state.reviewedAt = data.reviewed_at;
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  // a reload would clear this marker
  await page.evaluate(() => { window.notReloaded = true; });
  return state;
}

const row = (page, id) => page.locator(`button[data-id='${id}']`);
const detail = (page) => page.locator("section.detail");
const markButton = (page) => detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });

async function openDetail(page, id) {
  await row(page, id).click();
  await expect(detail(page)).toBeVisible();
}

// the pending answers to PUT /events/{id}/reviewed, fulfilled by the test
async function holdReviews(page, id) {
  const pending = [];
  await page.route(reviewUrl(id), (route) => { pending.push(route); });
  const reply = async (index, status, body) => {
    await expect.poll(() => pending.length).toBe(index + 1);
    await pending[index].fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  };
  return { pending, reply };
}

const reviewed = (event, at) => ({ ...structuredClone(event), reviewed_at: at });

test("42-153 mark_as_reviewed_sends_one_put_and_shows_the_answer @issue-265", async ({ page }) => {
  await openEvents(page);
  const [event] = data.history;
  const { pending, reply } = await holdReviews(page, event.event_id);
  await openDetail(page, event.event_id);
  await markButton(page).click();
  await expect(detail(page)).toContainText("Saving…");
  await expect.poll(() => pending.length).toBe(1);
  const request = pending[0].request();
  expect(request.method()).toBe("PUT");
  expect(request.postData() ?? "").toBe("");
  // not reviewed before the API has answered
  await expect(row(page, event.event_id)).toContainText("Not reviewed");
  await reply(0, 200, reviewed(event, data.reviewed_at));
  await expect(row(page, event.event_id)).toContainText("✓ Reviewed");
  await expect(markButton(page)).toHaveCount(0);
  expect(pending).toHaveLength(1);
});

test("42-154 a_failed_mark_keeps_the_event_unreviewed_and_can_be_retried @issue-265", async ({ page }) => {
  await openEvents(page);
  const [event] = data.history;
  const { reply } = await holdReviews(page, event.event_id);
  await openDetail(page, event.event_id);

  await markButton(page).click();
  await reply(0, 503, data.error);
  await expect(detail(page)).toContainText(/not saved|could not|failed/i);
  await expect(row(page, event.event_id)).toContainText("Not reviewed");
  await expect(markButton(page)).toBeEnabled();

  await markButton(page).click();
  await reply(1, 404, data.not_found);
  await expect(detail(page)).toContainText(/does not exist|not found|no longer exists/i);
  await expect(row(page, event.event_id)).toContainText("Not reviewed");

  await markButton(page).click();
  await reply(2, 200, reviewed(event, data.reviewed_at));
  await expect(row(page, event.event_id)).toContainText("✓ Reviewed");
});

test("42-155 a_reviewed_event_offers_no_mark @issue-265", async ({ page }) => {
  await openEvents(page);
  const event = data.history.find((e) => e.reviewed_at);
  const unmarked = data.history.find((e) => !e.reviewed_at);
  // the button exists for an unreviewed event, so its absence below is meaningful
  await openDetail(page, unmarked.event_id);
  await expect(markButton(page)).toBeVisible();
  await row(page, event.event_id).click();
  await expect(detail(page)).toContainText("Reviewed");
  await expect(markButton(page)).toHaveCount(0);
});

test("42-156 every_row_shows_its_reviewed_state_as_text @issue-266", async ({ page }) => {
  await openEvents(page);
  for (const event of data.history) {
    if (event.reviewed_at) {
      await expect(row(page, event.event_id)).toContainText("✓ Reviewed");
    } else {
      await expect(row(page, event.event_id)).toContainText("Not reviewed");
      await expect(row(page, event.event_id)).not.toContainText("✓");
    }
  }
});

test("42-157 marking_updates_the_row_without_a_reload @issue-266", async ({ page }) => {
  await openEvents(page);
  const [event] = data.history;
  await expect(row(page, event.event_id)).toContainText("Not reviewed");
  await openDetail(page, event.event_id);
  await markButton(page).click();
  await expect(row(page, event.event_id)).toContainText("✓ Reviewed");
  expect(await page.evaluate(() => window.notReloaded)).toBe(true);
});
