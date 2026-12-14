import fs from "node:fs";
import { expect, test } from "@playwright/test";
import { expectAllDelivering, playSelectedClip } from "../helpers.js";

test("41-32 running stack delivers hallway events, playable clips and session retention @issue-118 @issue-121 @issue-63", async ({ page }) => {
  // two minutes beyond the replay: 60 s on merge, 600 s in the nightly suite (#661)
  test.setTimeout((120 + Number(process.env.TRACKLENS_REPLAY_S ?? 60)) * 1000);
  const observedPath = process.env.TRACKLENS_UI_OBSERVED;
  const clips = {};
  await page.addInitScript(() => {
    window.__eventSeen = {};
    // NFR-002: a clip is playable when its video fires loadeddata (readyState 2),
    // timed by the event itself, not by when a poll notices it (#535)
    window.__clipReady = {};
    document.addEventListener("loadeddata", (e) => {
      window.__clipReady[e.target.currentSrc] ??= Date.now();
    }, true);
    const scan = () => {
      for (const row of document.querySelectorAll("[data-id]")) {
        window.__eventSeen[row.getAttribute("data-id")] ??= Date.now();
      }
    };
    addEventListener("DOMContentLoaded", () => {
      scan();
      new MutationObserver(scan).observe(document.body, { childList: true, attributes: true, subtree: true });
    });
  });
  const save = async () => fs.writeFileSync(observedPath, JSON.stringify({
    notifications: await page.evaluate(() => window.__eventSeen), clip_available: clips,
  }, null, 2));
  try {
    await page.goto("/#/events");
    await expectAllDelivering(page);
    fs.writeFileSync(process.env.TRACKLENS_BROWSER_READY, "ready\n");
    // the replay plan is written once the browser is ready (#414)
    await expect.poll(() => fs.existsSync(process.env.TRACKLENS_REPLAY_PLAN), { timeout: 30_000, intervals: [100] }).toBeTruthy();
    const plan = JSON.parse(fs.readFileSync(process.env.TRACKLENS_REPLAY_PLAN, "utf8"));
    for (const id of plan.human_event_ids) {
      const row = page.locator(`[data-id='${id}']`);
      await expect(row).toBeVisible({ timeout: 90_000 });
      await row.click();
      const video = page.locator("section.detail video[controls]");
      await expect(video).toBeVisible({ timeout: 30_000 });
      const src = await video.evaluate((el) => el.src);
      const clipReady = () => page.evaluate((s) => window.__clipReady[s], src);
      await expect.poll(clipReady, { timeout: 15_000, intervals: [100] }).toBeTruthy();
      clips[id] = await clipReady();
      await playSelectedClip(page);
      await save();
    }
    await expect.poll(() => fs.existsSync(process.env.TRACKLENS_REPLAY_DONE), { timeout: 90_000, intervals: [500] }).toBeTruthy();
    await expect(page.locator("[data-id]")).toHaveCount(plan.human_event_ids.length);
    await page.getByRole("link", { name: "Home" }).click();
    await page.getByRole("link", { name: /Events/ }).click();
    await expect(page.locator("[data-id]")).toHaveCount(plan.human_event_ids.length);
    await page.locator(`[data-id='${plan.human_event_ids[0]}']`).click();
    await playSelectedClip(page);
  } finally {
    await save();
  }
});
