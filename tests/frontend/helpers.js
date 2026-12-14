import fs from "node:fs";
import path from "node:path";
import { expect } from "@playwright/test";
import { root, mockVideo } from "./setup.js";

const eventImage = path.join(root, "tests/data/mocks_data/ui/fictional-camera.jpg");

export const samples = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/events.json"), "utf8"));

// The Query API's camera still (#173, AD-15), which Admin shows by default.
export function cameraSnapshotUrl(cameraId) {
  return `http://127.0.0.1:8000/cameras/${cameraId}/snapshot`;
}

const health = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/camera-health.json"), "utf8"));
export const cameraHealth = (name) => structuredClone(health[name]);

// The header's status (#837, FR-049): one entry per camera from GET
// /health/cameras, "Camera 1 · delivering" or "Camera 1 · not delivering",
// after "Database offline" or "Camera status offline" when those fail, or
// only "Camera status unknown: API offline" when the API is unreachable.
// Each entry is a button that opens the System status panel.
const header = (page) => page.locator("header").first();
export const cameraEntry = (page, id, delivering = true) => header(page).getByRole("button", {
  name: `Camera ${id} · ${delivering ? "delivering" : "not delivering"}`, exact: true,
});
const STATUS_ENTRY =/^(Camera \d+ · (not )?delivering|Database offline|Camera status offline|Camera status unknown: API offline)$/;
export const statusEntries = (page) => header(page).getByRole("button", { name: STATUS_ENTRY });

// where the status starts in the header: its first entry
export const headerStatus = (page) => statusEntries(page).first();

// The first polls are in and nothing is wrong: every camera delivers.
export async function expectAllDelivering(page) {
  const delivering = header(page).getByRole("button", { name: /^Camera \d+ · delivering$/ });
  await expect(delivering.first()).toBeVisible();
  await expect(statusEntries(page).filter({ hasNotText: /· delivering$/ })).toHaveCount(0);
}

// The selectors of the page's style rules that match pattern, a RegExp
// source: no rule left means the styles are gone (#837).
export const cssSelectors = (page, pattern) => page.evaluate((source) => {
  const found = [];
  const walk = (list) => {
    for (const rule of list) {
      if (rule.selectorText && new RegExp(source).test(rule.selectorText)) found.push(rule.selectorText);
      if (rule.cssRules) walk(rule.cssRules);
    }
  };
  for (const sheet of document.styleSheets) {
    try {
      walk(sheet.cssRules);
    } catch {
      // another origin's sheet cannot be read, and is not the app's
    }
  }
  return found;
}, pattern);

// The API is unreachable: "Camera status unknown: API offline" (#837).
export const apiOfflineStatus = (page) => header(page).getByRole("button", { name: "Camera status unknown: API offline", exact: true });

// The Query API's event filters (AD-10): start is inclusive, end exclusive.
function matches(event, params) {
  for (const key of ["camera_id", "event_type", "detector", "class_type"]) {
    if (params.has(key) && String(event[key]) !== params.get(key)) return false;
  }
  const time = Date.parse(event.event_time);
  if (params.has("start") && time < Date.parse(params.get("start"))) return false;
  if (params.has("end") && time >= Date.parse(params.get("end"))) return false;
  return true;
}

// state.queries keeps the search parameters of every GET /events.
// state.cameras is the GET /health/cameras list (#324).
// state.reviewedAt is what PUT /events/{id}/reviewed records (#264).
export async function mockApi(page) {
  const state = {
    history: [], feed: [], current: new Map(), queries: [],
    cameras: cameraHealth("all_ok"), reviewedAt: health.reviewed_at,
  };
  await page.route("http://127.0.0.1:8000/**", async (route) => {
    const url = new URL(route.request().url());
    let result;
    if (url.pathname === "/health" || url.pathname === "/health/video") {
      result = { status: "ok" };
    } else if (url.pathname === "/health/cameras") {
      result = state.cameras;
    } else if (url.pathname === "/events/feed/cursor") {
      result = { cursor: state.feed.length };
    } else if (url.pathname === "/events/feed") {
      const after = Number(url.searchParams.get("after") ?? 0);
      result = { events: state.feed.slice(after).filter((e) => matches(e, url.searchParams)), cursor: state.feed.length };
    } else if (url.pathname === "/events") {
      state.queries.push(url.searchParams);
      result = { events: state.history.filter((e) => matches(e, url.searchParams)) };
    } else if (/^\/events\/[^/]+\/reviewed$/.test(url.pathname) && route.request().method() === "PUT") {
      const event = state.current.get(url.pathname.split("/")[2]);
      if (event) event.reviewed_at ??= state.reviewedAt;
      result = event;
    } else if (url.pathname.startsWith("/events/")) {
      result = state.current.get(url.pathname.slice(8));
    } else if (url.pathname.startsWith("/clips/") && url.pathname.endsWith(".jpg")) {
      // an event image (#328)
      await route.fulfill({ status: 200, contentType: "image/jpeg", path: eventImage,
        headers: { "access-control-allow-origin": "*" } });
      return;
    } else if (url.pathname.startsWith("/clips/")) {
      await route.fulfill({ status: 200, contentType: "video/mp4", path: mockVideo,
        headers: { "access-control-allow-origin": "*" } });
      return;
    }
    await route.fulfill({ status: result ? 200 : 404, contentType: "application/json",
      headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(result ?? {}) });
  });
  return state;
}

export function publish(state, sample) {
  const event = structuredClone(sample);
  state.feed.push(event);
  state.current.set(event.event_id, event);
  return event;
}

export async function playSelectedClip(page, video = page.locator("section.detail video[controls]")) {
  await expect(video).toBeVisible();
  await expect.poll(() => video.evaluate((el) => el.readyState)).toBeGreaterThanOrEqual(2);
  await video.focus();
  await video.press("Space");
  await expect.poll(() => video.evaluate((el) => !el.paused && el.currentTime > 0.2)).toBeTruthy();
  return video;
}

const pageCases = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/page-events.json"), "utf8"));
export const pageEvent = (id) => structuredClone(pageCases.events.find((event) => event.event_id === id));

export async function openPageCases(page, route, ids) {
  await page.clock.setFixedTime(new Date(pageCases.now));
  await page.emulateMedia({ reducedMotion: "reduce" });
  const state = await mockApi(page);
  state.history = ids.map(pageEvent);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  await expectAllDelivering(page);
  return state;
}

export async function expectEventDetails(page, event) {
  const detail = page.locator("section.detail");
  await expect(detail.getByRole("heading", { name: "Wrong way", exact: true })).toBeVisible();
  await expect(detail.locator("dt", { hasText: /^Camera$/ }).locator("+ dd")).toHaveText(`Camera ${event.camera_id}`);
  const timestamp = new Date(event.event_time).toLocaleString("en-GB", {
    timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  });
  await expect(detail.locator("dt", { hasText: /^Time$/ }).locator("+ dd")).toHaveText(timestamp);
  await expect(detail.locator("dd[title]")).toHaveAttribute("title", event.object_track_id);
}

export async function expectTimelineIds(page, ids) {
  await expect(page.locator("[data-row]")).toHaveCount(ids.length);
  for (const id of ids) await expect(page.locator(`[data-row='${id}']`)).toBeVisible();
}

export async function openTimelineRow(page, id) {
  const row = page.locator(`[data-row='${id}']`);
  await row.getByRole("button").first().click();
  await expect(row.locator(".row-open")).toBeVisible();
  return row;
}
