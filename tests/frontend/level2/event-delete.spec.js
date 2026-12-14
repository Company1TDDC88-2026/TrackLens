import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi } from "../helpers.js";

// Deleting one event from the Events page (#949, SC-013) with DELETE
// /events/{id}: "Delete event" in the detail panel, a confirmation inside the
// page (no browser dialog), the event gone after the 204, and "Not deleted:
// <reason>" by the button on failure, as "Mark as reviewed" does. The events
// are the fictional ones of the review tests.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-review.json"), "utf8"));
const eventUrl = (id) => `http://127.0.0.1:8000/events/${id}`;
const cors = { "access-control-allow-origin": "*" };
const QUESTION = "Delete this event? It cannot be undone.";

async function openEvents(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(data.history);
  for (const event of state.history) state.current.set(event.event_id, event);
  const dialogs = [];
  page.on("dialog", (dialog) => { dialogs.push(dialog.message()); dialog.dismiss(); });
  await page.goto("/#/events");
  await expectAllDelivering(page);
  return { state, dialogs };
}

const row = (page, id) => page.locator(`button[data-id='${id}']`);
const detail = (page) => page.locator("section.detail");
const deleteButton = (page) => detail(page).getByRole("button", { name: "Delete event", exact: true });
const confirmButton = (page) => detail(page).getByRole("button", { name: "Delete", exact: true });
const cancelButton = (page) => detail(page).getByRole("button", { name: "Cancel", exact: true });

async function openDetail(page, id) {
  await row(page, id).click();
  await expect(detail(page)).toBeVisible();
}

// the pending DELETE /events/{id} requests, answered by the test; other
// methods go on to the mock API
async function holdDeletes(page, state, id) {
  const pending = [];
  await page.route(eventUrl(id), (route) => {
    if (route.request().method() === "DELETE") pending.push(route);
    else route.fallback();
  });
  const reply = async (index, status, body) => {
    await expect.poll(() => pending.length).toBe(index + 1);
    if (status === 204) {
      // the API no longer lists the event
      state.history = state.history.filter((e) => e.event_id !== id);
      state.feed = state.feed.filter((e) => e.event_id !== id);
      state.current.delete(id);
      await pending[index].fulfill({ status, headers: cors });
    } else {
      await pending[index].fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
    }
  };
  return { pending, reply };
}

test("47-CT1-131 delete_asks_in_the_page_and_cancel_keeps_the_event @issue-949", async ({ page }) => {
  const { state, dialogs } = await openEvents(page);
  const [event, other] = data.history;
  const { pending } = await holdDeletes(page, state, event.event_id);
  await openDetail(page, event.event_id);

  await deleteButton(page).click();
  await expect(detail(page)).toContainText(QUESTION);
  await expect(confirmButton(page)).toBeVisible();
  await cancelButton(page).click();

  await expect(detail(page)).not.toContainText(QUESTION);
  await expect(row(page, event.event_id)).toBeVisible();
  await expect(row(page, other.event_id)).toBeVisible();
  await expect(deleteButton(page)).toBeVisible();
  expect(pending).toHaveLength(0);
  expect(dialogs).toEqual([]);
});

test("47-CT1-132 confirmed_delete_removes_the_event_and_closes_the_panel @issue-949", async ({ page }) => {
  const { state, dialogs } = await openEvents(page);
  const [event, other] = data.history;
  const { pending, reply } = await holdDeletes(page, state, event.event_id);
  await openDetail(page, event.event_id);

  await deleteButton(page).click();
  await confirmButton(page).click();
  await expect.poll(() => pending.length).toBe(1);
  expect(pending[0].request().method()).toBe("DELETE");
  // still listed until the API has answered
  await expect(row(page, event.event_id)).toBeVisible();
  await reply(0, 204);

  await expect(row(page, event.event_id)).toHaveCount(0);
  await expect(detail(page)).toHaveCount(0);
  await expect(row(page, other.event_id)).toBeVisible();
  expect(pending).toHaveLength(1);
  expect(dialogs).toEqual([]);
});

test("47-CT1-133 a_failed_delete_keeps_the_event_and_says_why @issue-949", async ({ page }) => {
  const { state } = await openEvents(page);
  const [event] = data.history;
  const { reply } = await holdDeletes(page, state, event.event_id);
  await openDetail(page, event.event_id);

  await deleteButton(page).click();
  await confirmButton(page).click();
  await reply(0, 503, data.error);
  await expect(detail(page)).toContainText("Not deleted: ");
  await expect(row(page, event.event_id)).toBeVisible();

  await deleteButton(page).click();
  await confirmButton(page).click();
  await reply(1, 404, data.not_found);
  await expect(detail(page)).toContainText("Not deleted: this event no longer exists");
  await expect(row(page, event.event_id)).toBeVisible();
});
