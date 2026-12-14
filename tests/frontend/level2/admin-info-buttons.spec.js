import { expect, test } from "@playwright/test";
import { openAdmin, openEditor, rules } from "../admin-helpers.js";

const about = (page, heading) => page.getByRole("button", { name: `About ${heading}`, exact: true });

test("45-57 each_admin_heading_has_one_accessible_info_button @issue-424", async ({ page }) => {
  await openAdmin(page, {});

  for (const heading of ["Event", "Detector", "Mark cells as", "Grid resolution"]) {
    await expect(about(page, heading)).toHaveCount(1);
  }
  await openEditor(page, "long_dwell", "rule");
  await expect(about(page, "Long dwell time")).toHaveCount(1);
});

test("45-58_info_buttons_open_and_close_by_keyboard_or_pointer @issue-424", async ({ page }) => {
  await openAdmin(page, {});
  const event = about(page, "Event");

  await event.hover();
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toBeHidden();
  await event.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toBeHidden();

  await event.click();
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toBeVisible();
  await event.click();
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toBeHidden();
});

test("45-59_opening_an_explanation_keeps_admin_state_unchanged @issue-424", async ({ page }) => {
  const state = await openAdmin(page, { wrong_direction: rules.saved.wrong_direction });
  const selectedEvent = page.getByRole("radio", { name: "Wrong way", exact: true });
  const selectedDetector = page.getByRole("radio", { name: "Rule-based", exact: true });
  const selectedResolution = page.getByRole("combobox", { name: "Grid resolution", exact: true });
  const before = {
    event: await selectedEvent.isChecked(),
    detector: await selectedDetector.isChecked(),
    resolution: await selectedResolution.inputValue(),
  };

  await about(page, "Event").click();
  await page.keyboard.press("Escape");
  await about(page, "Detector").click();
  await expect(page.getByRole("region", { name: "About Event", exact: true })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "About Detector", exact: true })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /unsaved|changed/i })).toHaveCount(0);
  expect(await selectedEvent.isChecked()).toBe(before.event);
  expect(await selectedDetector.isChecked()).toBe(before.detector);
  expect(await selectedResolution.inputValue()).toBe(before.resolution);
  expect(state.puts).toEqual([]);
});

test("45-60_explanations_cover_each_admin_setting_concept @issue-424", async ({ page }) => {
  await openAdmin(page, {});

  await about(page, "Event").click();
  await expect(page.getByRole("region", { name: "About Event", exact: true }))
    .toContainText(/Wrong way|Forbidden zone|Long dwell/i);
  await expect(page.getByRole("region", { name: "About Event", exact: true }))
    .toContainText(/Wrong way/i);
  await expect(page.getByRole("region", { name: "About Event", exact: true }))
    .toContainText(/Forbidden zone/i);
  await expect(page.getByRole("region", { name: "About Event", exact: true }))
    .toContainText(/Long dwell/i);

  await page.keyboard.press("Escape");
  await about(page, "Detector").click();
  await expect(page.getByRole("region", { name: "About Detector", exact: true })).toContainText(/Rule-based/i);
  await expect(page.getByRole("region", { name: "About Detector", exact: true })).toContainText(/Statistical/i);

  await page.keyboard.press("Escape");
  await about(page, "Mark cells as").click();
  await expect(page.getByRole("region", { name: "About Mark cells as", exact: true }))
    .toContainText(/start|end|clear/i);
  await page.keyboard.press("Escape");
  await about(page, "Grid resolution").click();
  await expect(page.getByRole("region", { name: "About Grid resolution", exact: true }))
    .toContainText(/cell|clear/i);

  await openEditor(page, "long_dwell", "rule");
  await page.keyboard.press("Escape");
  await about(page, "Long dwell time").click();
  await expect(page.getByRole("region", { name: "About Long dwell time", exact: true }))
    .toContainText(/second|minute/i);
});

test("45-61_explanations_fit_a_phone_viewport_without_horizontal_scroll @issue-424", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await openAdmin(page, {});

  for (const heading of ["Event", "Detector", "Mark cells as", "Grid resolution"]) {
    await page.keyboard.press("Escape");
    await about(page, heading).click();
    await expect(page.getByRole("region", { name: `About ${heading}`, exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(375);
  }
  await openEditor(page, "long_dwell", "rule");
  await page.keyboard.press("Escape");
  await about(page, "Long dwell time").click();
  await expect(page.getByRole("region", { name: "About Long dwell time", exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});
