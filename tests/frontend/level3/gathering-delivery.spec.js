import fs from "node:fs";
import { expect, test } from "@playwright/test";

// Invoked only by #889's Python service wrapper. No API/feed route is mocked.
test("47-CT4-198 producer_delivery_reaches_ui @issue-889", async ({ page }) => {
  const expectedFile = process.env.TRACKLENS_GATHERING_EXPECTED;
  test.skip(!expectedFile, "Driven by the Gathering Python integration wrapper");
  const event = JSON.parse(fs.readFileSync(expectedFile, "utf8"));
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("requestfailed", (request) => {
    if (!/ERR_ABORTED/.test(request.failure()?.errorText ?? "")) errors.push(request.url());
  });
  try {
    const feedReady = page.waitForResponse((response) => new URL(response.url()).pathname === "/events/feed" && response.status() === 200);
    await page.goto("/#/");
    await feedReady;
    await expect(page.getByRole("link", { name: "Home", exact: true })).toBeVisible();
    fs.writeFileSync(process.env.TRACKLENS_GATHERING_READY, "ready\n");
    const toast = page.getByRole("button", { name: /New event/ }).filter({ hasText: `Camera ${event.camera_id}` });
    await expect(toast).toContainText("Gathering");
    await toast.click();
    const detail = page.locator("section.detail");
    await expect(detail.getByRole("heading", { name: "Gathering", exact: true })).toBeVisible();
    for (const id of event.attributes.track_ids) await expect(detail).toContainText(id);
    await expect(detail).toContainText(event.anomaly.baseline_id);
    await expect(detail.locator("dt", { hasText: /^Track( ID)?$/i })).toHaveCount(0);
    await expect(page.locator(`button[data-id='${event.event_id}']`)).toBeVisible();
  } finally {
    if (errors.length) throw new Error(`HARNESS: ${JSON.stringify(errors)}`);
  }
});
