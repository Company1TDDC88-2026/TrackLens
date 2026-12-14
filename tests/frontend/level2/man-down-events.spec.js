import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, playSelectedClip, publish } from "../helpers.js";

// Man down events in the existing event UI (#516, FR-154–FR-161): notification,
// details, media, filters and review. The fixtures follow the producer's
// event shape (events-api.json, #552) with event_type "man_down".
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/man-down-events.json"), "utf8"));
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };

async function open(page, route, events) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(events);
  state.reviewedAt = data.reviewed_at;
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  await expectAllDelivering(page);
  // a reload would clear this marker
  await page.evaluate(() => { window.notReloaded = true; });
  return state;
}

const notifications = (page) => page.getByRole("button", { name: /New event/ });
const row = (page, id) => page.locator(`button[data-id='${id}']`);
const detail = (page) => page.locator("section.detail");
const field = (page, name) => detail(page).locator("dt", { hasText: new RegExp(`^${name}$`) }).locator("+ dd");
const markButton = (page) => detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });
const typeChoice = (page) => page.getByLabel("Event type", { exact: true });
const clock = (iso) => new Date(iso).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false });
const fullTime = (iso) => new Date(iso).toLocaleString("en-GB", {
  timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});

async function openDetail(page, id) {
  await row(page, id).click();
  await expect(detail(page)).toBeVisible();
}

async function expectRows(page, expected) {
  await expect.poll(() => page.locator("button[data-id]").evaluateAll(
    (rows) => rows.map((element) => element.dataset.id).sort(),
  )).toEqual([...expected].sort());
}

async function chooseType(page, type) {
  await typeChoice(page).selectOption(type);
}

async function chooseCamera(page, id) {
  await page.getByLabel("Camera", { exact: true }).selectOption(String(id));
}

async function chooseInterval(page) {
  await page.getByLabel("From", { exact: true }).fill(data.interval.from);
  await page.getByLabel("To", { exact: true }).fill(data.interval.to);
}

// the newest GET /events after the filters were set
async function expectQuery(state, expected) {
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return query && Object.fromEntries(Object.keys(expected).map((key) => [key, query.get(key)]));
  }).toEqual(expected);
}

// the pending answers to PUT /events/{id}/reviewed, fulfilled by the test
async function holdReviews(page, id) {
  const pending = [];
  await page.route(`${API}/events/${id}/reviewed`, (route) => { pending.push(route); });
  const reply = async (index, status, body) => {
    await expect.poll(() => pending.length).toBe(index + 1);
    await pending[index].fulfill({ status, contentType: "application/json", headers: cors, body: JSON.stringify(body) });
  };
  return { pending, reply };
}

test("46-361_man_down_notification_shows_type_camera_track_and_time @issue-516", async ({ page }) => {
  const state = await open(page, "/#/", []);
  const [other, manDown] = data.same_track;
  publish(state, other);
  await expect(notifications(page).filter({ hasText: data.labels[other.event_type] })).toHaveCount(1);
  // another type for the same track was already notified; Man down still notifies
  publish(state, manDown);
  await expect(notifications(page)).toHaveCount(2);
  const notification = notifications(page).filter({ hasText: "Man down" });
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(`Camera ${manDown.camera_id}`);
  await expect(notification).toContainText(clock(manDown.event_time));
  await expect(notification.locator(`[title='${manDown.object_track_id}']`)).toHaveCount(1);
});

test("46-362_man_down_notification_opens_its_event @issue-516", async ({ page }) => {
  const state = await open(page, "/#/", []);
  const [other, manDown] = data.same_track;
  publish(state, other);
  publish(state, manDown);
  await expect(notifications(page)).toHaveCount(2);
  await notifications(page).filter({ hasText: "Man down" }).click();
  await expect(row(page, manDown.event_id)).toHaveAttribute("aria-expanded", "true");
  await expect(row(page, other.event_id)).not.toHaveAttribute("aria-expanded", "true");
  await expect(detail(page).getByRole("heading", { name: "Man down", exact: true })).toBeVisible();
});

test("46-363_man_down_detail_shows_fields_image_and_playable_clip @issue-516", async ({ page }) => {
  const event = data.ready;
  await open(page, "/#/events", [event]);
  await openDetail(page, event.event_id);
  await expect(detail(page).getByRole("heading", { name: "Man down", exact: true })).toBeVisible();
  await expect(field(page, "Camera")).toHaveText(`Camera ${event.camera_id}`);
  await expect(field(page, "Time")).toHaveText(fullTime(event.event_time));
  await expect(detail(page).locator("dd[title]")).toHaveAttribute("title", event.object_track_id);

  // the supplied paths, not names built from the event id
  const image = detail(page).getByRole("img", { name: "Event image", exact: true });
  await expect(image).toHaveAttribute("src", `${API}/${event.image_path}`);
  await expect.poll(() => image.evaluate((el) => el.complete && el.naturalWidth > 0)).toBeTruthy();
  const video = await playSelectedClip(page);
  await expect(video).toHaveAttribute("src", `${API}/${event.clip.path}`);
});

test("46-364_pending_man_down_clip_shows_video_pending_until_refreshed @issue-516", async ({ page }) => {
  const event = data.pending;
  const state = await open(page, "/#/events", [event]);
  await expect(row(page, event.event_id)).toContainText("Video pending");
  await openDetail(page, event.event_id);
  await expect(detail(page)).toContainText("Video pending");

  // the existing refresh updates the opened event once the clip is ready
  state.current.set(event.event_id, { ...structuredClone(event), clip: data.ready_clip });
  await expect(row(page, event.event_id)).not.toContainText("Video pending");
  await expect(detail(page)).not.toContainText("Video pending");
  const video = await playSelectedClip(page);
  await expect(video).toHaveAttribute("src", `${API}/${data.ready_clip.path}`);
  expect(await page.evaluate(() => window.notReloaded)).toBe(true);
});

test("46-365_man_down_filter_choice_exists_with_an_empty_collection @issue-516", async ({ page }) => {
  const state = await open(page, "/#/events", []);
  await expectRows(page, []);
  await expect(typeChoice(page).locator("option[value='man_down']")).toHaveText("Man down");

  // stored Man down events are found through the filter's query
  state.history = structuredClone(data.man_down_history);
  for (const event of state.history) state.current.set(event.event_id, event);
  await chooseType(page, "man_down");
  await expectQuery(state, { event_type: "man_down" });
  await expectRows(page, data.man_down_history.map((event) => event.event_id));
});

test("46-366_man_down_camera_and_time_filters_intersect_history_and_arrivals @issue-516", async ({ page }) => {
  const state = await open(page, "/#/events", data.history);
  await expectRows(page, data.history.map((event) => event.event_id));
  // stored, but not in the initially loaded collection
  for (const event of structuredClone(data.man_down_history)) {
    state.history.push(event);
    state.current.set(event.event_id, event);
  }
  await chooseType(page, "man_down");
  await chooseCamera(page, 1);
  await chooseInterval(page);
  await expectQuery(state, { event_type: "man_down", camera_id: "1" });
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return [query.get("start"), query.get("end")].map((value) => value && Date.parse(value));
  }).toEqual([Date.parse(data.interval.start), Date.parse(data.interval.end)]);
  const start = Date.parse(data.interval.start);
  const end = Date.parse(data.interval.end);
  const matching = (event) => event.event_type === "man_down" && event.camera_id === 1 &&
    Date.parse(event.event_time) >= start && Date.parse(event.event_time) < end;
  const expected = [...data.history, ...data.man_down_history].filter(matching).map((event) => event.event_id);
  expect(expected.length).toBeGreaterThan(0);
  await expectRows(page, expected);

  // newly arriving events follow the same filters
  const { matching: match, other_camera: otherCamera, other_type: otherType } = data.arrivals;
  publish(state, otherCamera);
  publish(state, otherType);
  publish(state, match);
  await expectRows(page, [...expected, match.event_id]);
  await expect(row(page, otherCamera.event_id)).toHaveCount(0);
  await expect(row(page, otherType.event_id)).toHaveCount(0);
});

test("46-367_existing_event_type_choices_remain_with_man_down @issue-516 @issue-905", async ({ page }) => {
  // since #905 the Detector choice stays visible for every type, Man down too
  await open(page, "/#/events", [...data.history, ...data.man_down_history]);
  const options = await typeChoice(page).locator("option").evaluateAll(
    (list) => list.map((option) => option.value).filter(Boolean),
  );
  for (const type of ["wrong_direction", "forbidden_zone", "long_dwell", "man_down"]) {
    expect(options.filter((value) => value === type), `${type} offered once`).toHaveLength(1);
  }
  await chooseType(page, "long_dwell");
  await expect(page.getByLabel("Detector", { exact: true })).toBeVisible();
  await chooseType(page, "man_down");
  await expect(page.getByLabel("Detector", { exact: true })).toBeVisible();
  await expectRows(page, data.man_down_history.map((event) => event.event_id));
});

test("46-368_marking_man_down_reviewed_uses_the_existing_route @issue-516", async ({ page }) => {
  const event = data.unreviewed;
  await open(page, "/#/events", [event]);
  const { pending, reply } = await holdReviews(page, event.event_id);
  await openDetail(page, event.event_id);
  await markButton(page).click();
  await expect.poll(() => pending.length).toBe(1);
  const request = pending[0].request();
  expect(request.method()).toBe("PUT");
  expect(request.postData() ?? "").toBe("");
  // not reviewed before the API has answered
  await expect(row(page, event.event_id)).toContainText("Not reviewed");
  await reply(0, 200, { ...structuredClone(event), reviewed_at: data.reviewed_at });
  await expect(row(page, event.event_id)).toContainText("✓ Reviewed");
  await expect(markButton(page)).toHaveCount(0);
  expect(pending).toHaveLength(1);
  expect(await page.evaluate(() => window.notReloaded)).toBe(true);
});

test("46-369_failed_man_down_review_can_be_retried_and_reviewed_shows_no_mark @issue-516", async ({ page }) => {
  const event = data.unreviewed;
  await open(page, "/#/events", [event, data.reviewed]);
  const { reply } = await holdReviews(page, event.event_id);
  await openDetail(page, event.event_id);
  await markButton(page).click();
  await reply(0, 503, data.error);
  await expect(detail(page)).toContainText(/not saved|could not|failed/i);
  await expect(row(page, event.event_id)).toContainText("Not reviewed");
  await expect(markButton(page)).toBeEnabled();

  await markButton(page).click();
  await reply(1, 200, { ...structuredClone(event), reviewed_at: data.reviewed_at });
  await expect(row(page, event.event_id)).toContainText("✓ Reviewed");

  // an event already marked reviewed shows it and offers no mark
  await expect(row(page, data.reviewed.event_id)).toContainText("✓ Reviewed");
  await openDetail(page, data.reviewed.event_id);
  await expect(detail(page)).toContainText("Reviewed");
  await expect(markButton(page)).toHaveCount(0);
});
