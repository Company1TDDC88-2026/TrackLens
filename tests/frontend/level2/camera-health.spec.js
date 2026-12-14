import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import {
  apiOfflineStatus, cameraEntry, cameraHealth, cssSelectors, expectAllDelivering, mockApi, publish, samples, statusEntries,
} from "../helpers.js";

// Per-camera delivery status from GET /health/cameras (#325, FR-049; the
// route is #324). The wording per reason is CT4's choice: the tests check the
// camera, the part that stopped and since when (a clock time or a duration).
// Since #837 the header shows one quiet entry per camera instead of the
// status pill, "Camera 1 · delivering" or "Camera 1 · not delivering", and
// every entry opens the System status panel.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/camera-health.json"), "utf8"));
const status = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/header-camera-status.json"), "utf8"));
const { texts } = status;
const cors = { "access-control-allow-origin": "*" };
const API = "http://127.0.0.1:8000";

async function openHome(page, cameras, before = async () => {}) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.cameras = Array.isArray(cameras) ? structuredClone(cameras) : cameraHealth(cameras);
  await before();
  await page.goto("/#/");
  return state;
}

// a failing GET /health (the database) or GET /health/cameras; routed after
// mockApi, so this answer wins
const failing = (page, route, { status: code, body }) => page.route(`${API}${route}`, (r) => r.fulfill({
  status: code, contentType: "application/json", headers: cors, body: JSON.stringify(body),
}));

const header = (page) => page.locator("header").first();
const statusPanel = (page) => page.getByRole("dialog", { name: "System status" });
const cameraNames = (page) => header(page).getByRole("button", { name: /^Camera \d+ ·/ });

async function openStatus(page, button) {
  await button.click();
  await expect(statusPanel(page)).toBeVisible();
  return statusPanel(page);
}

// one camera's part of the panel's text: from "Camera <id>" to the next camera
async function panelSection(panel, id) {
  await expect(panel).toContainText(new RegExp(`Camera ${id}\\b`));
  const text = await panel.innerText();
  const start = text.search(new RegExp(`Camera ${id}\\b`));
  const next = text.slice(start + 1).search(/Camera \d+\b/);
  return next < 0 ? text.slice(start) : text.slice(start, start + 1 + next);
}

// An entry's look: the colour and size of its text, and the fill, border and
// animation of every box or pseudo-element in it, with colours as [r, g, b,
// a] through a canvas (the tokens are oklch()), and the muted token and the
// body text size to compare.
const lookOf = (entry) => entry.evaluate((el) => {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  const rgba = (color) => {
    context.clearRect(0, 0, 1, 1);
    context.fillStyle = "rgba(0, 0, 0, 0)";
    context.fillStyle = color;
    context.fillRect(0, 0, 1, 1);
    return [...context.getImageData(0, 0, 1, 1).data];
  };
  const probe = document.createElement("span");
  probe.style.color = "var(--muted)";
  document.body.append(probe);
  const muted = rgba(getComputedStyle(probe).color);
  probe.remove();
  const sides = ["Top", "Right", "Bottom", "Left"];
  const parts = [];
  for (const node of [el, ...el.querySelectorAll("*")]) {
    for (const pseudo of [null, "::before", "::after"]) {
      const s = getComputedStyle(node, pseudo);
      if (pseudo && (s.content === "none" || s.content === "normal")) continue;
      parts.push({
        self: node === el && !pseudo,
        background: rgba(s.backgroundColor),
        border: sides.map((side) => (s[`border${side}Style`] === "none" ? 0 : parseFloat(s[`border${side}Width`]))),
        animation: s.animationName,
      });
    }
  }
  // the colour and size of every box that holds the entry's text
  const text = [el, ...el.querySelectorAll("*")]
    .filter((node) => [...node.childNodes].some((child) => child.nodeType === Node.TEXT_NODE && child.textContent.trim()))
    .map((node) => ({ color: rgba(getComputedStyle(node).color), size: parseFloat(getComputedStyle(node).fontSize) }));
  return { text, muted, bodySize: parseFloat(getComputedStyle(document.body).fontSize), parts };
});
const sameColour = (a, b) => a.every((channel, i) => Math.abs(channel - b[i]) <= 2);
const green = ([r, g, b]) => g > r && g > b;
const red = ([r, g, b]) => r > g && r > b;

// the dot: the one coloured box or pseudo-element inside the entry
async function expectDot(entry, colour) {
  const { parts } = await lookOf(entry);
  const coloured = parts.filter((part) => !part.self && part.background[3] > 0);
  expect(coloured, "one coloured dot").toHaveLength(1);
  expect(colour(coloured[0].background), `dot colour ${coloured[0].background}`).toBe(true);
}

test("42-163 all_cameras_delivering_shows_no_camera_warning @issue-325 @issue-837", async ({ page }) => {
  // the old video-only indicator is replaced, so its failure is no warning;
  // routed after mockApi, so this answer wins
  let polls = 0;
  await openHome(page, "all_ok", () => {
    page.on("request", (request) => {
      if (new URL(request.url()).pathname === "/health/cameras") polls += 1;
    });
    return page.route(`${API}/health/video`, (route) => route.fulfill({
      status: 503, contentType: "application/json", headers: cors, body: JSON.stringify(data.video_health_down),
    }));
  });
  for (const camera of data.all_ok) await expect(cameraEntry(page, camera.camera_id)).toBeVisible();
  // a second poll means the first has finished, so /health/video would have been asked
  await expect.poll(() => polls, { intervals: [100] }).toBeGreaterThanOrEqual(2);
  for (const camera of data.all_ok) await expect(cameraEntry(page, camera.camera_id)).toBeVisible();
  await expect(statusEntries(page)).toHaveCount(data.all_ok.length);
  await expect(header(page).getByRole("button", { name: /not delivering|offline/ })).toHaveCount(0);
});

test("42-164 stopped_metadata_names_the_camera_part_and_time @issue-325 @issue-837", async ({ page }) => {
  await openHome(page, "metadata_stopped");
  const entry = cameraEntry(page, 2, false);
  await expect(entry).toBeVisible();
  await expect(cameraEntry(page, 1)).toBeVisible();
  await expect(cameraEntry(page, 1, false)).toHaveCount(0);
  const panel = await openStatus(page, entry);
  const section = await panelSection(panel, 2);
  expect(section).toMatch(/metadata/i);
  // since 11:58, two minutes before now
  expect(section).toMatch(/11:58|2 min/);
});

test("42-165 stopped_video_names_the_camera_part_and_time @issue-325 @issue-837", async ({ page }) => {
  await openHome(page, "video_stopped");
  const entry = cameraEntry(page, 2, false);
  await expect(entry).toBeVisible();
  await expect(cameraEntry(page, 1)).toBeVisible();
  await expect(cameraEntry(page, 1, false)).toHaveCount(0);
  const panel = await openStatus(page, entry);
  const section = await panelSection(panel, 2);
  expect(section).toMatch(/video/i);
  // age_s 90: since 11:58:30, about a minute and a half before now
  expect(section).toMatch(/11:58|1 min|90 s/);
});

test("42-166 api_offline_shows_no_camera_warning @issue-325 @issue-837", async ({ page }) => {
  await page.clock.setFixedTime(new Date(data.now));
  await page.route(`${API}/**`, (route) => route.abort("connectionrefused"));
  await page.goto("/#/");
  await expect(apiOfflineStatus(page)).toBeVisible();
  await expect(statusEntries(page)).toHaveText([texts.api_offline]);
  await expect(cameraNames(page)).toHaveCount(0);
});

test("42-167 the_warning_goes_once_the_camera_delivers @issue-325 @issue-837", async ({ page }) => {
  const state = await openHome(page, "metadata_stopped");
  await expect(cameraEntry(page, 2, false)).toBeVisible();
  state.cameras = cameraHealth("all_ok");
  await expect(cameraEntry(page, 2)).toBeVisible({ timeout: 10_000 });
  await expect(cameraEntry(page, 2, false)).toHaveCount(0);
});

// #600 (FR-141): the frames entry beside metadata and video. Camera 2's frame
// stream stopped while its tracks still arrive; camera 1 has no frame topic
// (frames null). The texts are REASON and EFFECT in App.jsx, given by #600.
test("46-352 stopped_frames_show_their_own_line @issue-600 @issue-837", async ({ page }) => {
  await openHome(page, "frames_stopped");
  const entry = cameraEntry(page, 2, false);
  await expect(entry).toBeVisible();
  await expect(cameraEntry(page, 1)).toBeVisible();
  await expect(cameraEntry(page, 1, false)).toHaveCount(0);
  const panel = await openStatus(page, entry);
  const section = await panelSection(panel, 2);
  expect(section).toContain("no frames for 5 s");
  expect(section).toContain("Man down does not run on this camera");
  // the track metadata is still delivering, so it is not reported as stopped
  expect(section).not.toMatch(/Metadata stopped/);
  expect(section).toContain(texts.metadata_delivering);
  expect(await panelSection(panel, 1)).toContain(texts.metadata_delivering);
});

// #837: one entry per camera on every page, in camera_id order, from the
// shell's /health/cameras polling.
test("47-CT1-81 the_header_shows_one_entry_per_camera_on_every_page @issue-837", async ({ page }) => {
  await openHome(page, "all_ok");
  const names = data.all_ok.map((camera) => `Camera ${camera.camera_id} · delivering`);
  for (const link of ["Home", "Events", "Timeline", "Admin"]) {
    await page.getByRole("navigation").getByRole("link", { name: link, exact: true }).click();
    await expect(statusEntries(page), link).toHaveText(names);
  }
});

test("47-CT1-82 a_stopped_camera_reads_not_delivering_and_the_others_delivering @issue-837", async ({ page }) => {
  const state = await openHome(page, "all_ok");
  for (const name of ["metadata_stopped", "video_stopped", "frames_stopped"]) {
    state.cameras = cameraHealth(name);
    await page.reload();
    await expect(statusEntries(page), name).toHaveText(["Camera 1 · delivering", "Camera 2 · not delivering"]);
  }
});

test("47-CT1-83 entries_are_small_muted_text_with_no_border_or_fill @issue-837", async ({ page }) => {
  await openHome(page, "metadata_stopped", () => failing(page, "/health", status.database_down));
  await expect(statusEntries(page)).toHaveCount(3);
  for (const entry of await statusEntries(page).all()) {
    const name = await entry.innerText();
    const look = await lookOf(entry);
    const own = look.parts.find((part) => part.self);
    expect(own.background[3], `${name}: no fill`).toBe(0);
    expect(own.border, `${name}: no border`).toEqual([0, 0, 0, 0]);
    expect(look.text.length, `${name}: has text`).toBeGreaterThan(0);
    for (const { color, size } of look.text) {
      expect(size, `${name}: smaller than body text`).toBeLessThan(look.bodySize);
      expect(sameColour(color, look.muted), `${name}: muted text ${color}, muted ${look.muted}`).toBe(true);
    }
  }
});

test("47-CT1-84 only_the_dot_is_coloured_and_nothing_pulses @issue-837", async ({ page }) => {
  await openHome(page, "metadata_stopped");
  await expectDot(cameraEntry(page, 1), green);
  await expectDot(cameraEntry(page, 2, false), red);
  for (const entry of await statusEntries(page).all()) {
    const { parts } = await lookOf(entry);
    expect(parts.map((part) => part.animation).filter((name) => name !== "none"), "no animation").toEqual([]);
  }
});

test("47-CT1-85 database_and_camera_status_problems_come_before_the_cameras @issue-837", async ({ page }) => {
  await openHome(page, "all_ok", () => failing(page, "/health", status.database_down));
  await expect(statusEntries(page)).toHaveText([texts.database_offline, "Camera 1 · delivering", "Camera 2 · delivering"]);
  await expectDot(statusEntries(page).first(), red);

  await page.unroute(`${API}/health`); // only the failing /health route uses this pattern
  await failing(page, "/health/cameras", status.camera_status_down);
  await page.reload();
  await expect(statusEntries(page).first()).toHaveText(texts.camera_status_offline);
  await expectDot(statusEntries(page).first(), red);
});

test("47-CT1-86 an_unreachable_api_gives_one_unknown_entry_and_no_cameras @issue-837", async ({ page }) => {
  const state = await openHome(page, "metadata_stopped");
  await expect(cameraEntry(page, 2, false)).toBeVisible();
  // only this handler is removed again, not mockApi's
  const offline = (route) => route.abort("connectionrefused");
  await page.route(`${API}/**`, offline);
  await expect(statusEntries(page)).toHaveText([texts.api_offline], { timeout: 10_000 });
  await expect(cameraNames(page)).toHaveCount(0);
  await expect(header(page).getByRole("button", { name: "API offline", exact: true })).toHaveCount(0);
  // the cameras come back with the API
  await page.unroute(`${API}/**`, offline);
  state.cameras = cameraHealth("all_ok");
  await expect(statusEntries(page)).toHaveText(["Camera 1 · delivering", "Camera 2 · delivering"], { timeout: 10_000 });
});

test("47-CT1-87 pressing_any_entry_opens_the_system_status_panel @issue-837", async ({ page }) => {
  await openHome(page, "metadata_stopped", () => failing(page, "/health", status.database_down));
  await expect(statusEntries(page)).toHaveCount(3);
  for (const index of [0, 1, 2]) {
    await page.reload();
    const entry = statusEntries(page).nth(index);
    await expect(statusPanel(page)).toHaveCount(0);
    const panel = await openStatus(page, entry);
    await expect(panel, `opened by entry ${index}`).toContainText("Camera 1");
    await expect(panel).toContainText("Camera 2");
  }
});

// The panel closes on a click outside it and the entries, and on Esc; a click
// inside it keeps it open.
test("48-CT1-1 a_click_outside_or_esc_closes_the_system_status_panel @issue-837", async ({ page }) => {
  await openHome(page, "metadata_stopped");
  const panel = await openStatus(page, cameraEntry(page, 2, false));
  await panel.click();
  await expect(panel).toBeVisible();
  await page.locator("main").click({ position: { x: 5, y: 5 } });
  await expect(statusPanel(page)).toHaveCount(0);
  await openStatus(page, cameraEntry(page, 1));
  await page.keyboard.press("Escape");
  await expect(statusPanel(page)).toHaveCount(0);
});

// stoppedParts' reason texts for the parts that stopped, and "Metadata
// delivering.", "Frames delivering." and "Video delivering." for the others
test("47-CT1-88 the_panel_shows_each_cameras_stopped_and_delivering_parts @issue-837", async ({ page }) => {
  await openHome(page, status.all_parts);
  const panel = await openStatus(page, cameraEntry(page, 2, false));
  const first = await panelSection(panel, 1);
  for (const text of [texts.metadata_delivering, texts.frames_delivering, texts.video_delivering]) {
    expect(first, `camera 1: ${text}`).toContain(text);
  }
  expect(first).not.toMatch(/stopped/i);
  const second = await panelSection(panel, 2);
  for (const text of status.camera_2_stopped_texts) expect(second, `camera 2: ${text}`).toContain(text);
  expect(second).toContain(texts.frames_delivering);
  expect(second).not.toContain(texts.metadata_delivering);
  expect(second).not.toContain(texts.video_delivering);
});

// no pill text in any state, and no .live styles left
test("47-CT1-89 no_pill_text_or_live_styles_are_left @issue-837", async ({ page }) => {
  const state = await openHome(page, "all_ok", () => failing(page, "/health", status.database_down));
  for (const name of ["all_ok", "metadata_stopped"]) {
    state.cameras = cameraHealth(name);
    await page.reload();
    await expect(statusEntries(page).first()).toHaveText(texts.database_offline);
    await expect(header(page), name).not.toContainText(texts.old_pill);
    await expect(header(page).getByRole("button", { name: /,|^Camera \d+ not delivering/ }), name).toHaveCount(0);
  }
  expect(await cssSelectors(page, "\\.live(?![\\w-])")).toEqual([]);
});

// Home has no status strip of its own and asks for none: the shell's polls
// stay at least min_gap_ms apart, also after Home mounts again. Passes today.
test("47-CT1-90 home_shows_no_camera_status_of_its_own @issue-837", async ({ page }) => {
  const times = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/health/cameras") times.push(Date.now());
  });
  const state = await mockApi(page);
  state.cameras = cameraHealth("metadata_stopped");
  await page.goto("/#/");
  await expect(header(page)).toContainText("Camera 2");
  await page.getByRole("navigation").getByRole("link", { name: "Events", exact: true }).click();
  await page.getByRole("navigation").getByRole("link", { name: "Home", exact: true }).click();
  await expect(page.locator("main")).not.toContainText(/delivering|Camera status|API offline/);
  await page.waitForTimeout(status.watch_ms);
  expect(times.length).toBeGreaterThanOrEqual(2);
  for (let i = 1; i < times.length; i++) {
    expect(times[i] - times[i - 1], `gap before request ${i}`).toBeGreaterThanOrEqual(status.min_gap_ms);
  }
});

// Unchanged by #837 (pass today): "No update for …" once the API stops
// answering; the polling interval; the unseen-events badge. The word shown
// while updates arrive is not checked: #698 already changed it.
test("47-CT1-92 live_and_no_update_are_unchanged @issue-837", async ({ page }) => {
  await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  await expect(header(page).getByText(/^No update for/)).toHaveCount(0);
  await page.route(`${API}/**`, (route) => route.abort("connectionrefused"));
  await expect(header(page).getByText(/^No update for \d+ s$/)).toBeVisible({ timeout: status.stale_timeout_ms });
});

test("47-CT1-93 the_health_polling_interval_is_unchanged @issue-837", async ({ page }) => {
  const times = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/health/cameras") times.push(Date.now());
  });
  await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  await page.waitForTimeout(status.watch_ms);
  expect(times.length).toBeGreaterThanOrEqual(2);
  for (let i = 1; i < times.length; i++) {
    const gap = times[i] - times[i - 1];
    expect(gap, `gap before request ${i}`).toBeGreaterThanOrEqual(status.min_gap_ms);
    expect(gap, `gap before request ${i}`).toBeLessThanOrEqual(status.max_gap_ms);
  }
});

test("47-CT1-94 the_unseen_events_badge_is_unchanged @issue-837", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  const events = page.getByRole("navigation").getByRole("link", { name: /^Events/ });
  publish(state, samples.first);
  publish(state, samples.second);
  await expect(events.locator(".badge")).toHaveText("2");
  await events.click();
  await expect(events.locator(".badge")).toHaveCount(0);
});

// 41-150's narrow screen: four cameras' entries wrap inside the viewport
test("47-CT1-95 at_375_px_the_entries_wrap_without_sideways_scroll @issue-837", async ({ page }) => {
  await page.setViewportSize(status.narrow);
  await openHome(page, status.many_cameras);
  await expect(cameraNames(page)).toHaveCount(status.many_cameras.length);
  for (const route of ["/#/", "/#/events", "/#/admin"]) {
    await page.goto(route);
    await expect(cameraNames(page)).toHaveCount(status.many_cameras.length);
    const boxes = [];
    for (const entry of await cameraNames(page).all()) boxes.push(await entry.boundingBox());
    for (const box of boxes) {
      expect(box.x, `entry inside the viewport on ${route}`).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width, `entry inside the viewport on ${route}`).toBeLessThanOrEqual(status.narrow.width);
    }
    expect(new Set(boxes.map((box) => Math.round(box.y))).size, `entries wrap on ${route}`).toBeGreaterThan(1);
    const sideways = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(sideways, `no sideways scroll on ${route}`).toBe(false);
  }
});
