import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectEventDetails, openPageCases, pageEvent, publish } from "../helpers.js";

// Selecting a Home row shows its evidence in the card (#683, FR-035): the
// row is pressed (aria-pressed, class selected), the page stays on Home, the
// newest event is selected until the operator chooses, the choice survives
// arrivals and leaving the five rows, and "Open in Events" opens the selected
// event. The track is found as text or in a title, since #682 shortens it.
const cases = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/home-evidence.json"), "utf8"));
const rowButton = (page, index) => page.locator(".home .event-list > li").nth(index).getByRole("button").first();
const card = (page) => page.locator(".home section").first();

async function expectSelected(page, index, count) {
  for (let i = 0; i < count; i++) {
    const button = rowButton(page, i);
    if (i === index) {
      await expect(button, `row ${i}`).toHaveAttribute("aria-pressed", "true");
      await expect(button).toHaveClass(/\bselected\b/);
    } else {
      await expect(button, `row ${i}`).toHaveAttribute("aria-pressed", "false");
    }
  }
}

async function expectCard(page, id) {
  const event = pageEvent(id);
  await expect(card(page)).toContainText(cases.event_label);
  await expect(card(page)).toContainText(`Camera ${event.camera_id}`);
  const track = event.object_track_id;
  await expect(card(page).getByText(track).or(card(page).locator(`[title*='${track}']`)).first()).toBeAttached();
  await expect(card(page).locator("video[controls]")).toHaveAttribute("src", `http://127.0.0.1:8000/${event.clip.path}`);
}

test("46-548 a_row_is_selected_by_click_enter_or_space_on_home @issue-683", async ({ page }) => {
  await openPageCases(page, "/#/", cases.five);
  await rowButton(page, 1).click();
  await expect(page).toHaveURL(/#\/$/);
  await expectSelected(page, 1, cases.five.length);
  await rowButton(page, 2).focus();
  await page.keyboard.press("Enter");
  await expectSelected(page, 2, cases.five.length);
  await rowButton(page, 3).focus();
  await page.keyboard.press("Space");
  await expectSelected(page, 3, cases.five.length);
  await expect(page).toHaveURL(/#\/$/);
});

test("46-549 the_card_shows_the_selected_event @issue-683", async ({ page }) => {
  await openPageCases(page, "/#/", cases.five);
  for (const index of [1, 4, 0]) {
    await rowButton(page, index).click();
    await expectCard(page, cases.five[index]);
  }
});

test("46-550 the_newest_event_is_selected_until_the_operator_chooses @issue-683", async ({ page }) => {
  const state = await openPageCases(page, "/#/", cases.four);
  await expectSelected(page, 0, cases.four.length);
  await expectCard(page, cases.four[0]);
  publish(state, pageEvent(cases.first_arrival));
  await expect(page.locator(".home .event-list > li")).toHaveCount(cases.five.length);
  await expectSelected(page, 0, cases.five.length);
  await expectCard(page, cases.first_arrival);
});

test("46-551 the_operators_choice_is_kept_when_events_arrive @issue-683", async ({ page }) => {
  const state = await openPageCases(page, "/#/", cases.five);
  const chosen = cases.five[2];
  await rowButton(page, 2).click();
  publish(state, pageEvent(cases.arrival));
  await expect(page.locator(".home .event-list > li").first()).toContainText(`Camera ${pageEvent(cases.arrival).camera_id}`);
  await expect(page.locator(".home .event-list > li").nth(3).getByRole("button").first()).toHaveAttribute("aria-pressed", "true");
  await expectCard(page, chosen);
});

test("46-552 the_card_keeps_a_selection_that_leaves_the_five_rows @issue-683", async ({ page }) => {
  const state = await openPageCases(page, "/#/", cases.five);
  const last = cases.five.at(-1);
  await rowButton(page, cases.five.length - 1).click();
  publish(state, pageEvent(cases.arrival));
  await expect(page.locator(".home .event-list > li").first()).toContainText(`Camera ${pageEvent(cases.arrival).camera_id}`);
  await expect(page.locator(".home .event-list")).not.toContainText(`Camera ${pageEvent(last).camera_id}`);
  await expectCard(page, last);
});

test("46-553 open_in_events_opens_the_selected_event @issue-683", async ({ page }) => {
  await openPageCases(page, "/#/", cases.five);
  await rowButton(page, 1).click();
  await page.getByRole("button", { name: "Open in Events", exact: true }).click();
  await expectEventDetails(page, pageEvent(cases.five[1]));
});

test("46-554 the_card_is_titled_event_evidence @issue-683", async ({ page }) => {
  await openPageCases(page, "/#/", cases.five);
  await expect(card(page).getByText(cases.card_title, { exact: true })).toBeVisible();
});
