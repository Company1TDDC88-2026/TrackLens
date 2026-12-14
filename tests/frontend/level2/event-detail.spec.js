import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi } from "../helpers.js";

// The Long dwell explanation (#267, FR-066) and the event image with the
// person's box (#329, FR-052, FR-041) in the Events detail view.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/event-detail.json"), "utf8"));
const initialGroups = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/gathering-initial-size.json"), "utf8"));
const API = "http://127.0.0.1:8000";

async function openEvents(page, events) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(events);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto("/#/events");
  await expectAllDelivering(page);
  return state;
}

const detail = (page) => page.locator("section.detail");
const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");

for (const source of ["frame", "track"]) {
  for (const scenario of initialGroups.matrix) {
    test(`48-CT4-99 test_48_ct4_99_initial_group_display [${source} ${scenario.name}] @issue-1190`, async ({ page }) => {
      const g = await import("../gathering-helpers.js");
      const event = structuredClone(g.gatheringCases.events[source]);
      event.anomaly.value = scenario.size;
      event.attributes.track_ids = Array.from(scenario.members, (name) => initialGroups.track_ids[name]);
      event.object_track_id = event.attributes.track_ids[0];
      await openEvents(page, [event]);
      for (let read = 0; read < 3; read += 1) {
        await openDetail(page, event.event_id);
        await expect(field(page, "Group size")).toHaveText(String(scenario.size));
        for (const id of event.attributes.track_ids) await expect(detail(page)).toContainText(id);
        await page.locator(`button[data-id='${event.event_id}']`).click();
        await expect(detail(page)).toHaveCount(0);
        if (read === 0) {
          await page.getByRole("link", { name: "Home", exact: true }).click();
          await page.getByRole("link", { name: /^Events(?: \d+)?$/ }).click();
        } else if (read === 1) {
          await page.reload();
        }
      }
    });
  }
}

async function openDetail(page, id) {
  await page.locator(`button[data-id='${id}']`).click();
  await expect(detail(page)).toBeVisible();
}

test("42-158 statistical_long_dwell_shows_reason_duration_and_detector @issue-267", async ({ page }) => {
  await openEvents(page, data.long_dwell);
  const event = data.long_dwell.find((e) => e.detector === "statistical");
  await openDetail(page, event.event_id);
  await expect(field(page, "Detector")).toHaveText("Statistical");
  await expect(field(page, "Reason")).toHaveText(event.anomaly.reason);
  await expect(field(page, "Duration")).toHaveText(data.durations[event.event_id]);
});

test("42-159 manual_long_dwell_shows_duration_and_detector @issue-267", async ({ page }) => {
  await openEvents(page, data.long_dwell);
  const short = data.long_dwell.find((e) => e.event_id === "dwell-manual-short");
  await openDetail(page, short.event_id);
  await expect(field(page, "Detector")).toHaveText("Rule-based");
  await expect(field(page, "Duration")).toHaveText(data.durations[short.event_id]);

  // a track flagged by both detectors: each event names its own detector
  const track = data.long_dwell.filter((e) => e.object_track_id === "fictional-track-both");
  expect(track).toHaveLength(2);
  for (const event of track) {
    await openDetail(page, event.event_id);
    await expect(field(page, "Detector")).toHaveText(event.detector === "rule" ? "Rule-based" : "Statistical");
    await expect(field(page, "Duration")).toHaveText(data.durations[event.event_id]);
  }
});

async function expectEventImage(page, event) {
  const image = detail(page).getByRole("img", { name: "Event image", exact: true });
  await expect(image).toBeVisible();
  await expect(image).toHaveAttribute("src", `${API}/${event.image_path}`);
  await expect.poll(() => image.evaluate((el) => el.complete && el.naturalWidth > 0)).toBeTruthy();
}

test("42-160 event_image_loads_from_image_path @issue-329", async ({ page }) => {
  await openEvents(page, [data.with_image]);
  await openDetail(page, data.with_image.event_id);
  await expectEventImage(page, data.with_image);
  // The image already contains the box; it must also load in a narrower view.
  await page.setViewportSize({ width: 480, height: 900 });
  await expectEventImage(page, data.with_image);
});

test("42-161 event_without_video_says_no_image @issue-329", async ({ page }) => {
  await openEvents(page, [data.no_image]);
  await openDetail(page, data.no_image.event_id);
  await expect(detail(page)).toContainText("No image");
  await expect(detail(page).getByRole("img", { name: "Event image", exact: true })).toHaveCount(0);
});

test("42-162 image_appears_without_a_reload_once_it_exists @issue-329", async ({ page }) => {
  const state = await openEvents(page, [data.image_later]);
  await page.evaluate(() => { window.notReloaded = true; });
  await openDetail(page, data.image_later.event_id);
  await expect(detail(page).getByRole("img", { name: "Event image", exact: true })).toHaveCount(0);
  // the clip is already ready, so only a re-fetch for the image can find it
  const withImage = { ...structuredClone(data.image_later), image_path: data.image_later_path };
  state.current.set(withImage.event_id, withImage);
  await expect(detail(page).getByRole("img", { name: "Event image", exact: true }))
    .toHaveAttribute("src", `${API}/${data.image_later_path}`, { timeout: 10_000 });
  expect(await page.evaluate(() => window.notReloaded)).toBe(true);
});

test.describe("Gathering event review #889", () => {
  // Common producer examples are shared with Python delivery tests.
  let g;
  test.beforeAll(async () => { g = await import("../gathering-helpers.js"); });
  // Register guards synchronously, so unexpected runtime failures cannot
  // accidentally count as an expected missing-feature assertion.
  const failures = new WeakMap();
  test.beforeEach(async ({ page }) => {
    const errors = [];
    failures.set(page, errors);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("requestfailed", (r) => { if (!/ERR_ABORTED/.test(r.failure()?.errorText ?? "")) errors.push(r.url()); });
  });
  test.afterEach(async ({ page }, info) => {
    const errors = failures.get(page);
    if (errors.length || info.status === "timedOut" || info.errors.some((e) => /Malformed value|strict mode violation|TypeError|ReferenceError|ENOENT/.test(e.message ?? ""))) test.fail(false, "Runtime/network/setup failures are not #889 TDD failures");
    expect(errors).toEqual([]);
  });

  test("47-CT4-149 test_47_ct4_149_unique_event_notifications @issue-889", async ({ page }) => {
    const state = await g.openGatheringEvents(page, [], "/#/");
    for (const name of ["frame", "track"]) {
      const event = g.gatheringCases.events[name];
      g.publish(state, event);
      const notification = page.getByRole("button", { name: /New event/ }).filter({ hasText: `Camera ${event.camera_id}` });
      await expect(notification.filter({ hasText: "Gathering" })).toHaveCount(1);
      await expect(notification).toContainText(`Group of ${event.anomaly.value}`);
      await expect(notification).not.toContainText(`track ${event.object_track_id.slice(0, 8)}`);
      await expect(notification).toContainText(new Date(event.event_time).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false }));
    }
    g.publish(state, g.gatheringCases.events.frame);
    await expect(page.getByRole("button", { name: /New event/ })).toHaveCount(2);
  });

  test("47-CT4-150 test_47_ct4_150_group_event_details @issue-889", async ({ page }) => {
    await g.openGatheringEvents(page);
    for (const name of ["frame", "track"]) {
      const event = g.gatheringCases.events[name];
      await g.eventRow(page, event).click();
      await expect(g.eventRow(page, event)).toContainText(`Group of ${event.anomaly.value}`);
      await g.expectGroupEvidence(page, event);
    }
  });

  test("47-CT4-151 test_47_ct4_151_details_without_media @issue-889", async ({ page }) => {
    const names = ["pending", "partial", "unavailable", "ready"];
    await g.openGatheringEvents(page, names);
    for (const name of names) {
      const event = g.gatheringCases.events[name];
      await g.eventRow(page, event).click();
      await g.expectGroupEvidence(page, event);
      if (name === "ready") {
        await expect(g.detail(page).getByRole("img", { name: "Event image", exact: true })).toHaveAttribute("src", new RegExp(`${event.image_path}$`));
        await expect(g.detail(page).locator("video")).toHaveAttribute("src", new RegExp(`${event.clip.path}$`));
      } else {
        await expect(g.detail(page)).toContainText(g.gatheringCases.media_text[name]);
      }
    }
  });

  test("47-CT4-152 test_47_ct4_152_combined_event_filters @issue-889", async ({ page }) => {
    const state = await g.openGatheringEvents(page, ["wrong_way"]);
    await expect(g.eventRow(page, g.gatheringCases.events.wrong_way)).toBeVisible();
    const event = g.gatheringCases.events.frame;
    // Operators must be able to query Gathering before any such event has
    // arrived in the limited loaded history, so its filter is registered.
    const type = page.getByLabel("Event type", { exact: true });
    await expect(type.locator("option[value='gathering']")).toHaveCount(1);
    await expect(type.locator("option[value='gathering']")).toHaveText("Gathering");
    state.history.push(...["frame", "track", "outside"].map((name) => structuredClone(g.gatheringCases.events[name])));
    for (const item of state.history) state.current.set(item.event_id, item);
    const filters = page.getByRole("button", { name: /^Filters/ });
    if (!(await page.getByLabel("Camera", { exact: true }).isVisible())) await filters.click();
    await page.getByLabel("Camera", { exact: true }).selectOption(String(event.camera_id));
    await page.getByLabel("Event type", { exact: true }).selectOption({ label: "Gathering" });
    await page.getByLabel("Detector", { exact: true }).selectOption("statistical");
    await page.getByLabel("From", { exact: true }).fill(g.gatheringCases.interval.from);
    await page.getByLabel("To", { exact: true }).fill(g.gatheringCases.interval.to);
    await expect.poll(() => state.queries.some((q) => q.get("camera_id") === String(event.camera_id) && q.get("event_type") === "gathering" && q.get("detector") === "statistical" && q.has("start") && q.has("end"))).toBeTruthy();
    await expect(page.locator("button[data-id]")).toHaveCount(1);
    await expect(g.eventRow(page, event)).toBeVisible();
  });

  test("47-CT4-153 test_47_ct4_153_independent_event_types @issue-889", async ({ page }) => {
    await g.openGatheringEvents(page, ["frame", "wrong_way"], "/#/events");
    const other = g.gatheringCases.events.wrong_way;
    await g.eventRow(page, other).click();
    await expect(g.detail(page).getByRole("heading", { name: "Wrong way", exact: true })).toBeVisible();
    await g.detail(page).getByRole("button", { name: "Mark as reviewed", exact: true }).click();
    await expect(g.detail(page)).toContainText("Reviewed");
    const event = g.gatheringCases.events.frame;
    await g.eventRow(page, event).click();
    await expect(g.detail(page).getByRole("heading", { name: "Gathering", exact: true })).toBeVisible();
    await expect(g.detail(page).getByRole("button", { name: "Mark as reviewed", exact: true })).toBeVisible();
    await page.reload();
    await g.eventRow(page, other).click();
    await expect(g.detail(page)).toContainText("Reviewed");
  });

  test("47-CT4-154 test_47_ct4_154_notification_opens_own_event @issue-889", async ({ page }) => {
    const state = await g.openGatheringEvents(page, [], "/#/");
    for (const name of ["frame", "track"]) g.publish(state, g.gatheringCases.events[name]);
    for (const name of ["frame", "track"]) {
      const event = g.gatheringCases.events[name];
      const notification = page.getByRole("button", { name: /New event/ }).filter({ hasText: `Camera ${event.camera_id}` });
      await expect(notification).toContainText("Gathering");
      const home = page.getByRole("list", { name: "Recent events" }).getByRole("button").filter({ hasText: `Camera ${event.camera_id}` });
      await expect(home).toContainText(`Group of ${event.anomaly.value}`);
      await expect(home).not.toContainText("Track ");
      await notification.click();
      await expect(g.detail(page).getByRole("heading", { name: "Gathering", exact: true })).toBeVisible();
      await expect(g.eventRow(page, event)).toHaveClass(/selected/);
      await page.getByRole("link", { name: "Home", exact: true }).click();
    }
    await page.getByRole("link", { name: "Timeline", exact: true }).click();
    for (const name of ["frame", "track"]) {
      const event = g.gatheringCases.events[name];
      const row = page.locator(`[data-row='${event.event_id}']`);
      await expect(row).toContainText(`Group of ${event.anomaly.value}`);
      await expect(row).not.toContainText("Track ");
    }
  });

  test("48-CT4-12 test_48_ct4_12_gathering_growth_reopens_one_event_with_persisted_maximum @issue-1006", async ({ page }) => {
    const update = JSON.parse(fs.readFileSync(
      path.join(root, "tests/data/mocks_data/ui/gathering-growth.json"), "utf8",
    ));
    const first = structuredClone(g.gatheringCases.events.frame);
    const maximum = update.largest_confirmed_group;
    const larger = { ...first, attributes: { ...first.attributes, ...update } };
    const state = await g.openGatheringEvents(page, [], "/#/");
    const notifications = page.getByRole("button", { name: /New event/ }).filter({ hasText: "Gathering" });
    g.publish(state, first);
    await expect(notifications).toHaveCount(1);
    const delivered = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return url.pathname === "/events/feed" && url.searchParams.get("after") === "1";
    });
    g.publish(state, larger);
    await delivered;
    await expect(notifications).toHaveCount(1);
    state.history = [larger, structuredClone(g.gatheringCases.events.track)];

    await page.getByRole("link", { name: /^Events(?: \d+)?$/ }).click();
    await g.eventRow(page, first).click();
    await expect(g.detail(page).getByRole("heading", { name: "Gathering", exact: true })).toBeVisible();
    test.fail(!process.env.CT4_RUN_UNMARKED, "#1006 largest confirmed group detail not implemented yet");
    const maximumSize = g.field(page, "Largest confirmed group size");
    await expect(maximumSize).toHaveText(String(maximum.size));
    await expect(g.field(page, "(Initial )?Group size")).toHaveText(String(first.anomaly.value));
    await page.reload();
    await g.eventRow(page, first).click();
    await expect(maximumSize).toHaveText(String(maximum.size));
    const older = g.gatheringCases.events.track;
    await g.eventRow(page, older).click();
    await expect(maximumSize).toHaveCount(0);
    await expect(g.field(page, "(Initial )?Group size")).toHaveText(String(older.anomaly.value));
  });
});
