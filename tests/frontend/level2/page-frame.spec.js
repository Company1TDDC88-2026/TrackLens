import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { cssSelectors, expectAllDelivering, headerStatus, mockApi } from "../helpers.js";

// The shared page frame (#698, FR-020, FR-103): a one-row header above
// 900 px, two rows at 900 px and below, each page directly under the header
// with one border line between them, and no "TrackLens / ..." labels. The
// header's behaviour is covered by the existing navigation and status tests.
const frame = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/page-frame.json"), "utf8"));

async function open(page, route = "/#/") {
  await mockApi(page);
  await page.goto(route);
  await expectAllDelivering(page);
}

const header = (page) => page.locator("header").first();
const parts = (page) => ({
  brand: header(page).getByRole("heading", { name: "TrackLens", exact: true }),
  navigation: page.getByRole("navigation"),
  status: headerStatus(page),
});
const centre = (box) => box.y + box.height / 2;

async function boxes(page) {
  const found = {};
  for (const [name, locator] of Object.entries(parts(page))) found[name] = await locator.boundingBox();
  return found;
}

test("46-536 the_header_is_one_row_on_wide_screens @issue-698", async ({ page }) => {
  await page.setViewportSize(frame.wide);
  await open(page);
  const { brand, navigation, status } = await boxes(page);
  expect(Math.abs(centre(navigation) - centre(brand))).toBeLessThanOrEqual(frame.centre_tolerance_px);
  expect(Math.abs(centre(status) - centre(brand))).toBeLessThanOrEqual(frame.centre_tolerance_px);
  // brand, then the navigation, then the status on the right
  expect(brand.x + brand.width).toBeLessThanOrEqual(navigation.x);
  expect(navigation.x + navigation.width).toBeLessThanOrEqual(status.x);
});

// passes today: the header already has two rows
test("46-537 the_header_has_two_rows_at_900_px_and_below @issue-698", async ({ page }) => {
  for (const viewport of frame.narrow) {
    await page.setViewportSize(viewport);
    await open(page);
    const { brand, navigation, status } = await boxes(page);
    expect(navigation.y, `navigation below the brand at ${viewport.width} px`)
      .toBeGreaterThanOrEqual(brand.y + brand.height - frame.centre_tolerance_px);
    await expect(parts(page).status).toBeInViewport();
    expect(status).not.toBeNull();
    const sideways = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(sideways, `no sideways scroll at ${viewport.width} px`).toBe(false);
  }
});

test("46-538 each_page_starts_directly_under_the_header_with_one_line @issue-698", async ({ page }) => {
  await page.setViewportSize(frame.wide);
  await open(page);
  for (const { route, title } of frame.pages) {
    await page.goto(route);
    await expect(page.getByRole("heading", { name: title, exact: true }).first()).toBeVisible();
    const { gap, lines } = await page.evaluate(() => {
      const head = document.querySelector("header").getBoundingClientRect();
      const main = document.querySelector("main");
      const top = main.getBoundingClientRect().top;
      // the border lines at the seam: the header's bottom one, and the top
      // ones of the page's elements that start at the seam
      const width = (el, side) => parseFloat(getComputedStyle(el)[`border${side}Width`]) || 0;
      let count = width(document.querySelector("header"), "Bottom") > 0 ? 1 : 0;
      const atSeam = [main, ...main.querySelectorAll("*")].filter((el) => {
        const box = el.getBoundingClientRect();
        return box.height > 0 && Math.abs(box.top - head.bottom) <= 1;
      });
      if (atSeam.some((el) => width(el, "Top") > 0)) count += 1;
      return { gap: top - head.bottom, lines: count };
    });
    expect(gap, `gap under the header on ${route}`).toBeLessThanOrEqual(frame.gap_tolerance_px);
    expect(lines, `border lines between header and page on ${route}`).toBe(1);
  }
});

test("46-539 pages_have_no_tracklens_labels_and_keep_their_titles @issue-698", async ({ page }) => {
  await page.setViewportSize(frame.wide);
  await open(page);
  const label = new RegExp(frame.label_pattern, "i");
  for (const { route, title } of frame.pages) {
    await page.goto(route);
    await expect(page.getByRole("heading", { name: title, exact: true }).first()).toBeVisible();
    await expect(page.locator("main").getByText(label), `label on ${route}`).toHaveCount(0);
  }
});

// #837: no "Events in monitored areas" under the Home, Events and Timeline
// titles, and no .page-description styles left; the titles stay.
const status = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/header-camera-status.json"), "utf8"));

test("47-CT1-91 pages_have_no_monitored_areas_description_and_keep_their_titles @issue-837", async ({ page }) => {
  await open(page);
  for (const { route, title } of frame.pages.filter((p) => p.route !== "/#/admin")) {
    await page.goto(route);
    await expect(page.getByRole("heading", { name: title, exact: true }).first()).toBeVisible();
    await expect(page.locator("main"), route).not.toContainText(status.texts.description);
  }
  expect(await cssSelectors(page, "\\.page-description(?![\\w-])")).toEqual([]);
});
