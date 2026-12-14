import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";

// One notification per rule event (#275, FR-114), also for events of the same
// track. Decided in the tester session: FR-114 applies over the unsigned
// grouping in data model 01 section 9.9.
const data = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/rule-notifications.json"), "utf8"));
const notifications = (page) => page.getByRole("button", { name: /New event/ });
const clock = (iso) => new Date(iso).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false });

async function openHome(page) {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
  return state;
}

async function expectNotification(page, event) {
  const notification = notifications(page).filter({ hasText: data.labels[event.event_type] });
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(`Camera ${event.camera_id}`);
  await expect(notification).toContainText(clock(event.event_time));
  await expect(notification.locator(`[title='${event.object_track_id}']`)).toHaveCount(1);
  return notification;
}

test("42-207 events_of_one_track_arriving_together_each_notify @issue-275", async ({ page }) => {
  const state = await openHome(page);
  for (const event of data.same_track) publish(state, event);
  await expect(notifications(page)).toHaveCount(2);
  for (const event of data.same_track) await expectNotification(page, event);
});

test("42-208 a_later_event_of_the_track_adds_a_notification @issue-275", async ({ page }) => {
  const state = await openHome(page);
  const [first, second] = data.same_track;
  publish(state, first);
  await expectNotification(page, first);
  publish(state, second);
  await expect(notifications(page)).toHaveCount(2);
  await expectNotification(page, first);
  await expectNotification(page, second);
});

test("42-209 manual_long_dwell_notifies_with_camera_track_time_and_type @issue-275", async ({ page }) => {
  const state = await openHome(page);
  publish(state, data.long_dwell);
  await expectNotification(page, data.long_dwell);
});

test("42-210 each_notification_opens_its_own_event @issue-275", async ({ page }) => {
  const state = await openHome(page);
  for (const event of data.same_track) publish(state, event);
  await expect(notifications(page)).toHaveCount(2);
  // the older notification opens its own event, not the newest
  const [first] = data.same_track;
  await notifications(page).filter({ hasText: data.labels[first.event_type] }).click();
  await expect(page.locator(`button[data-id='${first.event_id}']`)).toHaveAttribute("aria-expanded", "true");
});

// Potential tailgating (#644, FR-136) and statistical proximity (#645, FR-137)
// notifications. Proximity shows both tracks, the minimum distance and the
// percentile rank; tailgating shows the passage interval instead (#857, below).
// The expected texts are in the fixture's "text".
const { tailgating, proximity } = data;
const [wrongWay] = data.same_track;
const short = (id) => id.slice(0, 8);
const notificationOf = (page, event) => notifications(page).filter({ has: page.locator(`[title='${event.object_track_id}']`) });

async function openWith(page, events) {
  const state = await openHome(page);
  for (const event of events) publish(state, event);
  await expect(notifications(page)).toHaveCount(events.length);
}

async function expectPairNotification(page, event) {
  const notification = notificationOf(page, event);
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(data.labels[event.event_type]);
  await expect(notification).toContainText(`Camera ${event.camera_id}`);
  await expect(notification).toContainText(clock(event.event_time));
  // each track shortened, with the full id as its title and not as text
  const tracks = [event.object_track_id, event.related_track_id].filter(Boolean);
  // one track is "Track: a" (#644)
  await expect(notification).toContainText(`${tracks.length > 1 ? "Tracks" : "Track"}: ${tracks.map(short).join(", ")}`);
  for (const id of tracks) {
    await expect(notification.locator(`[title='${id}']`)).toContainText(short(id));
    await expect(notification).not.toContainText(id);
  }
  return notification;
}

async function expectUnchangedWrongWay(page) {
  const notification = notificationOf(page, wrongWay);
  await expect(notification).toHaveCount(1);
  await expect(notification).toContainText(data.labels.wrong_direction);
  await expect(notification).toContainText(`Camera ${wrongWay.camera_id}`);
  await expect(notification).toContainText(clock(wrongWay.event_time));
  await expect(notification.locator(`[title='${wrongWay.object_track_id}']`)).toHaveText(`track ${short(wrongWay.object_track_id)}`);
  for (const text of ["Tracks:", "Min distance", "Percentile rank", "Potential", "Statistical"]) {
    await expect(notification).not.toContainText(text);
  }
}

test("46-430_tailgating_notification_opens_its_event @issue-644", async ({ page }) => {
  await openWith(page, [wrongWay, tailgating.both]);
  await notifications(page).filter({ hasText: data.labels.tailgating }).click();
  await expect(page.locator(`button[data-id='${tailgating.both.event_id}']`)).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator(`button[data-id='${wrongWay.event_id}']`)).not.toHaveAttribute("aria-expanded", "true");
});

test("46-432_proximity_notification_shows_type_camera_time_tracks_distance_and_percentile_rank @issue-645", async ({ page }) => {
  await openWith(page, [proximity.all]);
  const notification = await expectPairNotification(page, proximity.all);
  await expect(notification).toContainText(data.text.proximity_all.min_distance);
  await expect(notification).toContainText(data.text.proximity_all.percentile_rank);
});

test("46-433_percentile_rank_shows_one_decimal @issue-645", async ({ page }) => {
  await openWith(page, [proximity.rank_small, proximity.rank_round]);
  await expect(await expectPairNotification(page, proximity.rank_small)).toContainText(data.text.proximity_rank_small.percentile_rank);
  await expect(await expectPairNotification(page, proximity.rank_round)).toContainText(data.text.proximity_rank_round.percentile_rank);
});

test("46-434_proximity_without_min_distance_shows_no_distance_line @issue-645", async ({ page }) => {
  await openWith(page, [proximity.no_distance]);
  const notification = await expectPairNotification(page, proximity.no_distance);
  await expect(notification).toContainText(data.text.proximity_no_distance.percentile_rank);
  await expect(notification).not.toContainText(/distance/i);
});

test("46-435_proximity_without_percentile_rank_shows_no_rank_line @issue-645", async ({ page }) => {
  await openWith(page, [proximity.no_rank]);
  const notification = await expectPairNotification(page, proximity.no_rank);
  await expect(notification).toContainText(data.text.proximity_no_rank.min_distance);
  await expect(notification).not.toContainText(/percentile|rank|%/i);
});

// Passage tailgating (#857, FR-136): the notification shows the camera, the
// follower's passage time and "Interval: <s> s" with one decimal from
// attributes.time_difference_s, and no longer the minimum distance or a second
// track. An old event without time_difference_s shows no interval. The
// follower's track is not required, so a notification is found by its type
// and time.
test.describe("Passage tailgating notification #857", () => {
  const failures = new WeakMap();
  test.beforeEach(async ({ page }) => {
    const errors = [];
    failures.set(page, errors);
    page.on("pageerror", (e) => errors.push(e.message));
  });
  // a runtime error fails the test
  test.afterEach(async ({ page }) => {
    expect(failures.get(page)).toEqual([]);
  });

  const tailgatingAt = (page, event) =>
    notifications(page).filter({ hasText: data.labels.tailgating }).filter({ hasText: clock(event.event_time) });

  async function expectTailgating(page, event) {
    const notification = tailgatingAt(page, event);
    await expect(notification).toHaveCount(1);
    await expect(notification).toContainText(`Camera ${event.camera_id}`);
    return notification;
  }

  test("47-CT2-114 passage_notification_shows_camera_time_and_interval @issue-857", async ({ page }) => {
    await openWith(page, [tailgating.passage]);
    const notification = await expectTailgating(page, tailgating.passage);
    await expect(notification).toContainText(data.text.tailgating_passage.interval);
  });

  test("47-CT2-115 interval_shows_one_decimal @issue-857", async ({ page }) => {
    await openWith(page, [tailgating.passage_whole, tailgating.passage_rounded]);
    await expect(await expectTailgating(page, tailgating.passage_whole)).toContainText(data.text.tailgating_passage_whole.interval);
    await expect(await expectTailgating(page, tailgating.passage_rounded)).toContainText(data.text.tailgating_passage_rounded.interval);
  });

  test("47-CT2-116 passage_notification_shows_no_min_distance_or_leader @issue-857", async ({ page }) => {
    const event = tailgating.passage;
    await openWith(page, [event]);
    const notification = await expectTailgating(page, event);
    await expect(notification).toContainText(data.text.tailgating_passage.interval);
    await expect(notification).not.toContainText(/distance/i);
    await expect(notification).not.toContainText("Tracks:");
    await expect(notification).not.toContainText(short(event.attributes.leader_track_id));
    await expect(notification.locator(`[title='${event.attributes.leader_track_id}']`)).toHaveCount(0);
  });

  test("47-CT2-117 old_tailgating_event_shows_no_interval_and_no_error @issue-857", async ({ page }) => {
    // stored before #857: a related track and min_distance, no time_difference_s
    const event = tailgating.both;
    await openWith(page, [event]);
    const notification = await expectTailgating(page, event);
    await expect(notification).not.toContainText(/interval/i);
    await expect(notification).not.toContainText(/distance/i);
    await expect(notification).not.toContainText("Tracks:");
    await expect(notification).not.toContainText(short(event.related_track_id));
    await expect(notification.locator(`[title='${event.related_track_id}']`)).toHaveCount(0);
  });

  test("47-CT2-118 proximity_and_wrong_way_unchanged_beside_passage_tailgating @issue-857", async ({ page }) => {
    await openWith(page, [wrongWay, tailgating.passage, proximity.all]);
    const proximityNotification = await expectPairNotification(page, proximity.all);
    await expect(proximityNotification).toContainText(data.text.proximity_all.min_distance);
    await expect(proximityNotification).toContainText(data.text.proximity_all.percentile_rank);
    await expect(proximityNotification).not.toContainText(/interval/i);
    const tailgatingNotification = await expectTailgating(page, tailgating.passage);
    await expect(tailgatingNotification).toContainText(data.text.tailgating_passage.interval);
    await expect(tailgatingNotification).not.toContainText(/percentile|rank/i);
    await expectUnchangedWrongWay(page);
  });
});
