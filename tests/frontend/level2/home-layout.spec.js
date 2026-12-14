import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openPageCases } from "../helpers.js";

// The Home layout (#678, FR-035): list and evidence card side by side from
// 1061 px (5/12 and 7/12), the clip in view at 1440 x 900, the card sticky
// while the list scrolls, and stacked up to 1060 px. Found by .home .event-list
// and .home section, as the existing Home tests do. "Only one .home-grid rule
// set" is for review.
const layout = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/home-layout.json"), "utf8"));
const list = (page) => page.locator(".home .event-list");
const card = (page) => page.locator(".home section").first();

async function openHome(page, viewport, ids = layout.five_ready) {
  await page.setViewportSize(viewport);
  await openPageCases(page, "/#/", ids);
  await expect(list(page)).toBeVisible();
  await expect(card(page)).toBeVisible();
}

function sideBySide(listBox, cardBox) {
  return listBox.x + listBox.width <= cardBox.x + 1 && cardBox.y < listBox.y + listBox.height;
}

test("46-540 list_and_card_are_side_by_side_from_1061_px @issue-678", async ({ page }) => {
  await openHome(page, layout.clip_viewport);
  for (const width of [layout.clip_viewport.width, layout.wide_from]) {
    await page.setViewportSize({ width, height: layout.clip_viewport.height });
    const listBox = await list(page).boundingBox();
    const cardBox = await card(page).boundingBox();
    expect(sideBySide(listBox, cardBox), `side by side at ${width} px`).toBe(true);
    expect(Math.abs(listBox.width / cardBox.width - layout.ratio), `5/12 and 7/12 at ${width} px`)
      .toBeLessThanOrEqual(layout.ratio_tolerance);
  }
});

test("46-541 the_whole_clip_is_in_view_at_1440_x_900 @issue-678", async ({ page }) => {
  await openHome(page, layout.clip_viewport);
  const video = page.locator(".home video[controls]");
  await expect(video).toBeVisible();
  await expect(video).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

test("46-542 the_card_stays_in_view_while_the_list_scrolls @issue-678", async ({ page }) => {
  await openHome(page, layout.sticky_viewport, layout.all);
  // the last row at the bottom of the viewport, wherever the list scrolls
  await list(page).locator("li").last().evaluate((el) => el.scrollIntoView({ block: "end" }));
  await expect(card(page)).toBeInViewport();
});

// passes today: the card already stacks under the list
test("46-543 the_card_stacks_under_the_list_up_to_1060_px @issue-678", async ({ page }) => {
  await openHome(page, layout.clip_viewport);
  for (const width of layout.narrow_widths) {
    await page.setViewportSize({ width, height: layout.clip_viewport.height });
    const listBox = await list(page).boundingBox();
    const cardBox = await card(page).boundingBox();
    expect(cardBox.y, `card under the list at ${width} px`).toBeGreaterThanOrEqual(listBox.y + listBox.height - 1);
  }
});
