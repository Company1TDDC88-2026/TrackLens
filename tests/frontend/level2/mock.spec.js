import fs from "node:fs";
import path from "node:path";
import { root } from "../setup.js";
import { expect, test } from "@playwright/test";
import {
  apiOfflineStatus, expectAllDelivering, mockApi, playSelectedClip, publish, samples, pageEvent, openPageCases, expectEventDetails,
  expectTimelineIds, openTimelineRow,
} from "../helpers.js";

const coverage = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/coverage.json"), "utf8"));
const pageErrors = new WeakMap();

test.beforeEach(async ({ page }) => {
  const errors = [];
  pageErrors.set(page, errors);
  page.on("pageerror", (error) => errors.push(error.message));
});

test.afterEach(async ({ page }) => {
  expect(pageErrors.get(page)).toEqual([]);
});




test("41-200 Admin direct link and reload work without the API @issue-142", async ({ page }) => {
  await page.route("http://127.0.0.1:8000/**", (route) => route.abort());
  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin" })).toHaveAttribute("aria-current", "page");
  await expect(apiOfflineStatus(page)).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin" })).toHaveAttribute("aria-current", "page");
});

test("41-201 Admin navigation follows browser history @issue-142", async ({ page }) => {
  await mockApi(page);
  await page.goto("/#/");
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav.getByRole("link")).toHaveText(["Home", "Events", "Timeline", "Admin"]);
  await nav.getByRole("link", { name: "Admin" }).click();
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await nav.getByRole("link", { name: "Timeline" }).click();
  await expect(page.getByRole("button", { name: "7 days", exact: true })).toBeVisible();
  await page.goBack();
  await expect(nav.locator('[aria-current="page"]')).toHaveText("Admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await page.goBack();
  await expect(nav.locator('[aria-current="page"]')).toHaveText("Home");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toHaveCount(0);
  await page.goForward();
  await expect(nav.locator('[aria-current="page"]')).toHaveText("Admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
});

test("41-202 navigation is keyboard accessible on a narrow screen @issue-142", async ({ page }) => {
  await mockApi(page);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/#/");
  for (const name of ["Home", "Events", "Timeline", "Admin"]) {
    await page.keyboard.press("Tab");
    const link = page.getByRole("link", { name, exact: true });
    await expect(link).toBeFocused();
    await expect(link).toBeInViewport({ ratio: 1 });
    await expect(link).toHaveCSS("outline-style", "solid");
  }
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin" })).toHaveAttribute("aria-current", "page");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});

test("41-203 notifications received in Admin open the matching event @issue-142", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { name: "Wrong way configuration" })).toBeVisible();
  await expectAllDelivering(page);
  publish(state, samples.first);
  await expect(page.getByRole("link", { name: /Events/ })).toContainText("1");
  await page.getByRole("button", { name: /New event/ }).click();
  await expect(page.getByRole("link", { name: "Events", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(page.locator("[data-id='first']")).toHaveClass(/selected/);
  await expect(page.locator("section.detail")).toContainText("Video pending");
});

test("41-204 light theme keeps navigation and status text readable @issue-142", async ({ page }) => {
  async function expectReadable(locator) {
    await expect(locator).toBeVisible();
    const contrast = await locator.evaluate((element) => {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 1;
      const context = canvas.getContext("2d");
      function pixel(color) {
        context.clearRect(0, 0, 1, 1);
        context.fillStyle = color;
        context.fillRect(0, 0, 1, 1);
        return context.getImageData(0, 0, 1, 1).data;
      }
      function luminance(rgba) {
        const linear = [...rgba].slice(0, 3).map((value) => {
          const channel = value / 255;
          return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
        });
        return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
      }
      const foreground = luminance(pixel(getComputedStyle(element).color));
      let ancestor = element;
      let background;
      while (ancestor) {
        background = pixel(getComputedStyle(ancestor).backgroundColor);
        if (background[3] === 255) break;
        ancestor = ancestor.parentElement;
      }
      const backdrop = luminance(background);
      return (Math.max(foreground, backdrop) + 0.05) / (Math.min(foreground, backdrop) + 0.05);
    });
    expect(contrast).toBeGreaterThanOrEqual(4.5);
  }

  await page.route("http://127.0.0.1:8000/**", (route) => route.abort());
  await page.goto("/#/admin");
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  await expectReadable(page.getByRole("heading", { name: "Wrong way configuration" }));
  await expectReadable(page.getByText("Define which movements are forbidden for each camera."));
  await expectReadable(page.getByRole("link", { name: "Admin" }));
  await expectReadable(page.getByRole("link", { name: "Home" }));
  await expectReadable(apiOfflineStatus(page));

  await page.unroute("http://127.0.0.1:8000/**");
  const state = await mockApi(page);
  state.history.push(publish(state, samples.first));
  await page.goto("/#/");
  await expectReadable(page.locator(".pill.pending").first());
  await expectReadable(page.getByRole("button", { name: "Open in Events" }));
});

test("41-23 notification type, track identifier and event time @issue-118 @issue-161 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  publish(state, samples.first);
  const toast = page.getByRole("button", { name: /New event/ });
  await expect(toast).toContainText("Wrong way");
  await expect(toast.locator("[title]")).toHaveAttribute("title", samples.first.object_track_id);
  await expect(toast.locator(".time")).toHaveText("13:09");
});

test("41-24 clip preparation displays Video pending @issue-118 @issue-60 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  publish(state, samples.first);
  await page.getByRole("button", { name: /New event/ }).click();
  await expect(page.locator("[data-id='first']")).toContainText("Video pending");
  await expect(page.locator("section.detail")).toContainText("Video pending, preparing the clip");
});

test("41-25 selected clip becomes playable without reload @issue-118 @issue-61 @issue-65 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  const first = publish(state, samples.first);
  await page.locator(`[data-id='${first.event_id}']`).click();
  await expect(page.locator("section.detail")).toContainText("Video pending");
  state.current.set(first.event_id, { ...first, clip: samples.ready_clip });
  const video = await playSelectedClip(page);
  await expect(video).toHaveAttribute("src", /\/clips\/first\.mp4$/);
});

test("41-26 notifications and playable clips remain accessible for the session @issue-118 @issue-121 @issue-63 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  state.history = [{ ...structuredClone(samples.first), clip: samples.ready_clip }, structuredClone(samples.second)];
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expect(page.locator("[data-id]")).toHaveCount(2);
  await page.getByRole("link", { name: "Home" }).click();
  await page.getByRole("link", { name: /Timeline/ }).click();
  await page.getByRole("link", { name: /Events/ }).click();
  for (const event of state.history) {
    await page.locator(`[data-id='${event.event_id}']`).click();
    const video = await playSelectedClip(page);
    await expect(video).toHaveAttribute("src", new RegExp(`/${event.clip.path}$`));
  }
  await expect(page.locator("[data-id]")).toHaveCount(2);
});

test("41-27 a late event is announced despite its older event time @issue-118 @issue-64", async ({ page }) => {
  const state = await mockApi(page);
  state.history.push(samples.second);
  state.current.set(samples.second.event_id, samples.second);
  await page.goto("/#/events");
  await expect(page.locator("[data-id='second']")).toBeVisible();
  publish(state, samples.late);
  await expect(page.getByRole("button", { name: /New event/ })).toBeVisible();
  await expect(page.locator("[data-id='late']")).toBeVisible();
  await expect(page.locator("[data-id]")).toHaveCount(2);
});

test("41-140 pending_label_disappears_when_clip_becomes_ready @issue-60 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  const event = publish(state, samples.first);
  const row = page.locator(`[data-id='${event.event_id}']`);
  await expect(row).toContainText("Video pending");
  await row.click();
  await expect(page.locator("section.detail")).toContainText("Video pending");
  state.current.set(event.event_id, { ...event, clip: samples.ready_clip });
  await expect(row).not.toContainText("Video pending");
  await expect(page.locator("section.detail")).not.toContainText("Video pending");
  await expect(page.locator("section.detail video[controls]")).toHaveAttribute("src", /\/clips\/first\.mp4$/);
});

test("41-141 selecting_each_notification_plays_its_corresponding_clip @issue-61 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  state.history = [{ ...structuredClone(samples.first), clip: samples.ready_clip }, structuredClone(samples.second)];
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expect(page.locator("[data-id]")).toHaveCount(2);
  for (const event of state.history) {
    await page.locator(`[data-id='${event.event_id}']`).click();
    const video = await playSelectedClip(page);
    await expect(video).toHaveAttribute("src", `http://127.0.0.1:8000/${event.clip.path}`);
  }
});

test("41-142 partial_clip_displays_incomplete_coverage_label @issue-62 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  const event = { ...structuredClone(samples.first), clip: coverage.partial };
  state.history.push(event);
  state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expect(page.locator("[data-id='first']")).toContainText(/incomplete/i);
  await page.locator("[data-id='first']").click();
  await expect(page.locator("section.detail")).toContainText(/Incomplete: less than 5 s of video before the event/i);
  await expect(page.locator("section.detail video[controls]")).toBeVisible();
});

test("41-143 complete_clip_has_no_incomplete_coverage_label @issue-62 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  const event = { ...structuredClone(samples.first), clip: coverage.complete };
  state.history.push(event);
  state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expect(page.locator("[data-id='first']")).toBeVisible();
  await page.locator("[data-id='first']").click();
  await expect(page.locator("section.detail video[controls]")).toBeVisible();
  await expect(page.locator("[data-id='first']")).not.toContainText(/incomplete/i);
  await expect(page.locator("section.detail")).not.toContainText(/incomplete/i);
});

test("41-144 new_notifications_preserve_existing_events_and_clips @issue-63 @issue-162", async ({ page }) => {
  const state = await mockApi(page);
  state.history = [{ ...structuredClone(samples.first), clip: samples.ready_clip }];
  state.current.set(samples.first.event_id, state.history[0]);
  await page.goto("/#/events");
  await expect(page.locator("[data-id='first']")).toBeVisible();
  publish(state, samples.second);
  await expect(page.locator("[data-id]")).toHaveCount(2);
  for (const event of [state.history[0], samples.second]) {
    await page.locator(`[data-id='${event.event_id}']`).click();
    const video = await playSelectedClip(page);
    await expect(video).toHaveAttribute("src", `http://127.0.0.1:8000/${event.clip.path}`);
  }
});

test("41-145 page_reload_preserves_session_events_and_clips @issue-63", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  const first = publish(state, { ...structuredClone(samples.first), clip: samples.ready_clip });
  const second = publish(state, samples.second);
  // The mocked store retains arrivals independently of browser state.
  state.history.push(first, second);
  await expect(page.locator("[data-id]")).toHaveCount(2);
  await page.reload();
  await expect(page.locator("[data-id]")).toHaveCount(2);
  for (const event of state.history) {
    await page.locator(`[data-id='${event.event_id}']`).click();
    const video = await playSelectedClip(page);
    await expect(video).toHaveAttribute("src", `http://127.0.0.1:8000/${event.clip.path}`);
  }
});

test("41-207 home_pending_clip @issue-161", async ({ page }) => {
  await openPageCases(page, "/#/", ["pending"]);
  await expect(page.locator(".home section")).toContainText("Video pending");
});


test("41-208 home_plays_matching_clip @issue-161", async ({ page }) => {
  const state = await openPageCases(page, "/#/", ["older"]);
  let video = await playSelectedClip(page, page.locator(".home video[controls]"));
  await expect(video).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("older").clip.path}`);
  publish(state, pageEvent("recent"));
  await expect(page.locator(".home video[controls]")).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("recent").clip.path}`);
  video = await playSelectedClip(page, page.locator(".home video[controls]"));
  await expect(video).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("recent").clip.path}`);
});


test("41-209 home_partial_clip_indication @issue-161", async ({ page }) => {
  await openPageCases(page, "/#/", ["partial"]);
  await expect(page.locator(".home section")).toContainText(/incomplete/i);
  await expect(page.locator(".home .event-list")).toContainText(/incomplete/i);
  await playSelectedClip(page, page.locator(".home video[controls]"));
});


// Open a Home row's event in Events: a click opens it, or, since #683, selects
// it on Home, and "Open in Events" opens it.
async function openHomeRowInEvents(page, name) {
  const row = page.locator(".home .event-list").getByRole("button", { name });
  await row.click();
  const inEvents = () => /#\/events/.test(page.url());
  await expect.poll(async () => inEvents() || (await row.getAttribute("aria-pressed")) === "true").toBe(true);
  if (!inEvents()) await page.getByRole("button", { name: "Open in Events", exact: true }).click();
}

test("41-210 home_retains_events_after_arrival_and_handoff @issue-161", async ({ page }) => {
  const state = await openPageCases(page, "/#/", ["older"]);
  publish(state, pageEvent("recent"));
  await expect(page.locator(".home .event-list > li")).toHaveCount(2);
  await openHomeRowInEvents(page, /Camera 2(, (not )?reviewed)?$/);
  await expectEventDetails(page, pageEvent("older"));
  await expect(await playSelectedClip(page)).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("older").clip.path}`);
  await page.getByRole("navigation").getByRole("link", { name: "Home", exact: true }).click();
  await page.getByRole("button", { name: "Open in Events", exact: true }).click();
  await expectEventDetails(page, pageEvent("recent"));
  await expect(page.locator("[data-id]")).toHaveCount(2);
});

test("41-211 events_displays_supplied_history_and_arrivals @issue-162", async ({ page }) => {
  const ids = ["recent", "older", "day", "week", "outside", "pending", "partial"];
  const state = await openPageCases(page, "/#/events", ids.slice(1));
  await expect(page.locator("[data-id]")).toHaveCount(ids.length - 1);
  publish(state, pageEvent("recent"));
  await expect(page.locator("[data-id]")).toHaveCount(ids.length);
  for (const id of ids) await expect(page.locator(`[data-id='${id}']`)).toBeVisible();
});


test("41-212 events_selection_shows_matching_metadata @issue-162", async ({ page }) => {
  await openPageCases(page, "/#/events", ["recent", "older"]);
  await expect(page.locator(".events-page video")).toHaveCount(0);
  await expect(page.locator("section.detail")).toHaveCount(0);
  for (const id of ["older", "recent"]) {
    await page.locator(`[data-id='${id}']`).click();
    await expectEventDetails(page, pageEvent(id));
    const row = page.locator(`[data-id='${id}']`);
    await expect(row).toHaveAttribute("aria-expanded", "true");
    await expect(row.locator("..").locator("section.detail")).toBeVisible();
    await expect(page.locator("section.detail dd[title]")).toContainText(pageEvent(id).object_track_id);
  }
  await page.setViewportSize({ width: 360, height: 800 });
  const older = page.locator("[data-id='older']");
  await page.locator("[data-id='recent']").focus();
  await page.keyboard.press("ArrowDown");
  await expect(older).toBeFocused();
  await page.keyboard.press("Enter");
  await expectEventDetails(page, pageEvent("older"));
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  await expect(older).toHaveCSS("outline-style", "solid");
  await page.keyboard.press("Enter");
  await expect(older).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator(".events-page video")).toHaveCount(0);
  await expect(page.locator("section.detail")).toHaveCount(0);
  await older.click();
  await expectEventDetails(page, pageEvent("older"));
});


test("41-213 events_handoffs_select_matching_event @issue-162", async ({ page }) => {
  const state = await openPageCases(page, "/#/", ["recent", "older"]);
  await openHomeRowInEvents(page, /Camera 2(, (not )?reviewed)?$/);
  await expectEventDetails(page, pageEvent("older"));
  await page.getByRole("navigation").getByRole("link", { name: "Home", exact: true }).click();
  publish(state, pageEvent("partial"));
  await page.getByRole("button", { name: /New event/ }).click();
  await expectEventDetails(page, pageEvent("partial"));
  await expect(await playSelectedClip(page)).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("partial").clip.path}`);
});

test("41-214 timeline_filters_by_event_time @issue-163", async ({ page }) => {
  const state = await openPageCases(page, "/#/timeline?range=1h", ["recent", "older", "day", "week", "outside"]);
  // The mock deliberately returns all history; the page must apply its interval.
  await expectTimelineIds(page, ["recent"]);
  await expect(page.getByRole("button", { name: "1 h", exact: true })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: /Events in selected range/ })).toBeVisible();
  for (const [label, ids] of [
    ["6 h", ["recent", "older"]],
    ["24 h", ["recent", "older", "day"]],
    ["7 days", ["recent", "older", "day", "week"]],
    ["1 h", ["recent"]],
  ]) {
    await page.getByRole("button", { name: label, exact: true }).click();
    await expect(page.getByRole("button", { name: label, exact: true })).toHaveAttribute("aria-pressed", "true");
    await expectTimelineIds(page, ids);
  }
  publish(state, pageEvent("outside"));
  await expect(page.getByRole("button", { name: /New event/ })).toBeVisible();
  await expectTimelineIds(page, ["recent"]);
  publish(state, pageEvent("pending"));
  await expectTimelineIds(page, ["recent", "pending"]);
});


test("41-215 timeline_merges_history_and_live_by_identity @issue-163", async ({ page }) => {
  const state = await openPageCases(page, "/#/timeline?range=1h", ["pending"]);
  let row = await openTimelineRow(page, "pending");
  await expect(row).toContainText("Video pending");
  // App's history/live collection polls the updated detail while Timeline retains old history.
  const event = pageEvent("pending");
  event.clip = pageEvent("recent").clip;
  state.current.set(event.event_id, event);
  await expect(page.locator("[data-row='pending']")).toHaveCount(1);
  await expect(row).not.toContainText("Video pending");
  await expect(await playSelectedClip(page, row.locator("video[controls]"))).toHaveAttribute("src", `http://127.0.0.1:8000/${event.clip.path}`);
});


test("41-216 timeline_opens_matching_event_details @issue-163", async ({ page }) => {
  await openPageCases(page, "/#/timeline?range=6h", ["recent", "older"]);
  const row = await openTimelineRow(page, "older");
  await expect(row).toContainText("Camera 2");
  await expect(row.getByRole("button").first()).toHaveAttribute("aria-expanded", "true");
  await row.getByRole("button", { name: "Open in Events", exact: true }).click();
  await expectEventDetails(page, pageEvent("older"));
});


test("41-217 timeline_inline_clip_states_and_playback @issue-163", async ({ page }) => {
  await openPageCases(page, "/#/timeline?range=1h", ["pending", "partial", "recent"]);
  const pending = await openTimelineRow(page, "pending");
  await expect(pending.locator(".row-open")).toContainText("Video pending");
  for (const id of ["partial", "recent"]) {
    const row = await openTimelineRow(page, id);
    if (id === "partial") await expect(row.locator(".row-open")).toContainText(/incomplete/i);
    else await expect(row.locator(".row-open")).not.toContainText(/incomplete/i);
    await expect(await playSelectedClip(page, row.locator("video[controls]"))).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent(id).clip.path}`);
  }
});


test("41-218 timeline_narrowing_preserves_retained_events @issue-163", async ({ page }) => {
  const state = await openPageCases(page, "/#/timeline?range=6h", ["recent", "older"]);
  publish(state, pageEvent("partial"));
  await expectTimelineIds(page, ["recent", "older", "partial"]);
  await page.getByRole("button", { name: "1 h", exact: true }).click();
  await expectTimelineIds(page, ["recent", "partial"]);
  await page.getByRole("button", { name: "6 h", exact: true }).click();
  const row = await openTimelineRow(page, "older");
  await expect(await playSelectedClip(page, row.locator("video[controls]"))).toHaveAttribute("src", `http://127.0.0.1:8000/${pageEvent("older").clip.path}`);
  await row.getByRole("button", { name: "Open in Events", exact: true }).click();
  await expectEventDetails(page, pageEvent("older"));
  await expect(page.locator("[data-id]")).toHaveCount(3);
});
