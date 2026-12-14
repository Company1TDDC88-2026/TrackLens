import { expect, test } from "@playwright/test";
import { bundle, bundleGuards } from "../readiness-admin-helpers.js";
import { expectAllDelivering, mockApi, publish } from "../helpers.js";
import { data, label, type } from "../scatter-helpers.js";

const row = (page, item) => page.locator(`button[data-id='${item.event_id}']`);
const detail = (page) => page.locator("section.detail");
const notifications = (page) => page.getByRole("button", { name: /New event/ });
const time = (iso) => new Date(iso).toLocaleTimeString("en-GB", {
  timeZone: "UTC", hour: "2-digit", minute: "2-digit", hour12: false,
});
const available = { ...data.event, ...data.available };
const otherType = { ...data.event, ...data.wrong_type };

async function open(page, events, route = "/#/events") {
  await page.clock.setFixedTime(new Date(data.now));
  const state = await mockApi(page);
  state.history = structuredClone(events);
  for (const event of state.history) state.current.set(event.event_id, event);
  await page.goto(route);
  await expectAllDelivering(page);
  return state;
}

// Exactly one Scatter label/selector.
async function requireScatter(locator, description) {
  await expect(locator, description).toHaveCount(1, { timeout: 1_000 });
}

test("48-CT4-51 test_48_ct4_51_notification_shows_camera_and_event_time @issue-1139", async ({ page }) => {
  const state = await open(page, [], "/#/");
  publish(state, otherType);
  await expect(notifications(page).filter({ hasText: "Wrong way" })).toHaveCount(1);
  publish(state, data.event);
  await expect(notifications(page)).toHaveCount(2);
  const toast = notifications(page).filter({ hasText: label });
  await requireScatter(toast, "#1139 Scatter notification label is absent");
  await expect(toast).toContainText(`Camera ${data.event.camera_id}`);
  await expect(toast).toContainText(time(data.event.event_time));
  await expect(toast).not.toContainText(time(data.event.loaded_at));
});

test("48-CT4-52 test_48_ct4_52_details_show_group_evidence_and_media_state @issue-1139", async ({ page }) => {
  await open(page, [data.event, available]);
  for (const event of [data.event, available]) {
    await row(page, event).click();
    await expect(detail(page)).toBeVisible();
    await requireScatter(detail(page).getByText(label, { exact: true }).first(), "#1139 Scatter detail label is absent");
    if (event.image_path) {
      await expect(detail(page).getByRole("img", { name: "Event image" })).toHaveAttribute("src", new RegExp(event.image_path));
      await expect(detail(page).locator("video")).toHaveAttribute("src", new RegExp(event.clip.path));
    } else {
      await expect(detail(page)).toContainText("No video for this event");
      await expect(detail(page)).toContainText("No image");
      await expect(detail(page).getByText(/video pending|preparing the clip/i)).toHaveCount(0);
    }
    const legacy = detail(page).locator("dt").filter({ hasText: /^Track$/ });
    await expect(legacy, "#1139 Scatter is a group event").toHaveCount(0, { timeout: 1_000 });
    await expect(detail(page)).toContainText(/group/i);
    await expect(detail(page)).not.toContainText(/\btrack:\s*00000000/i);
    await expect(detail(page)).toContainText(/(?:location|origin)/i);
    await expect(detail(page)).toContainText(/0\.5.*0\.5/);
    await expect(detail(page)).toContainText(/(?:group of|tracks?[:\s]+)\s*3\b/i);
    await expect(detail(page)).toContainText(/95(?:\.0)?%|0\.95/);
    await expect(detail(page)).toContainText(data.event.anomaly.baseline_id);
    for (const id of event.attributes.track_ids) {
      // The full ids may be shown directly or retained in accessible titles.
      const member = detail(page).getByText(id, { exact: true }).or(detail(page).getByTitle(id));
      await expect(member.first()).toBeVisible();
    }
  }
});

// #1231: the notification, list row and detail say whether
// speed or group size triggered the event, and never "Group of <speed>".
test("49-CT4-9 test_49_ct4_9_scatter_notification_shows_what_triggered_it @issue-1231", async ({ page }) => {
  const state = await open(page, [], "/#/");
  for (const { expected, ...fields } of [data.speed_triggered, data.size_triggered]) {
    const event = { ...data.event, ...fields };
    publish(state, event);
    const toast = notifications(page).filter({ hasText: expected });
    await expect(toast).toHaveCount(1);
    await expect(toast).not.toContainText("Group of 2.5");
    await toast.click();
    await expect(detail(page)).toContainText(expected);
    await expect(row(page, event)).toContainText(expected);
  }
});

test("48-CT4-53 test_48_ct4_53_scatter_filter_intersects_active_filters @issue-1139", async ({ page }) => {
  const state = await open(page, [data.event, available, { ...data.event, ...data.camera_2 }, otherType]);
  await expect(row(page, otherType)).toBeVisible();
  const typeSelect = page.getByLabel("Event type", { exact: true });
  await expect(typeSelect).toBeVisible();
  await requireScatter(typeSelect.locator(`option[value='${type}']`), "#1139 Scatter filter option is absent");
  await typeSelect.selectOption(type);
  await page.getByLabel("Camera", { exact: true }).selectOption(String(data.event.camera_id));
  await page.getByLabel("From", { exact: true }).fill(data.interval.from);
  await page.getByLabel("To", { exact: true }).fill(data.interval.to);
  await expect.poll(() => {
    const query = state.queries.at(-1);
    return [query?.get("event_type"), query?.get("camera_id"), Date.parse(query?.get("start")), Date.parse(query?.get("end"))];
  }).toEqual([type, String(data.event.camera_id), Date.parse(`${data.interval.from}Z`), Date.parse(`${data.interval.to}Z`)]);
  await expect(page.locator("button[data-id]")).toHaveCount(1);
  await expect(row(page, data.event)).toBeVisible();
});

test("48-CT4-54 test_48_ct4_54_review_survives_reload @issue-1139", async ({ page }) => {
  const state = await open(page, [data.event]);
  await row(page, data.event).click();
  const button = detail(page).getByRole("button", { name: "Mark as reviewed", exact: true });
  await expect(button).toBeEnabled();
  const sent = page.waitForRequest((request) => request.method() === "PUT" &&
    new URL(request.url()).pathname === `/events/${data.event.event_id}/reviewed`);
  await button.click();
  expect((await sent).postData() ?? "").toBe("");
  await expect(row(page, data.event)).toContainText("✓ Reviewed");
  expect(state.current.get(data.event.event_id).reviewed_at).toBe(state.reviewedAt);
  await page.reload();
  await expect(row(page, data.event)).toContainText("✓ Reviewed");
  await row(page, data.event).click();
  await expect(button).toHaveCount(0);
});

test.describe("Bundle C frame event detail", () => {
  bundleGuards(test);
  for (const media of [true, false]) {
    test(`48-CT4-161 test_48_ct4_161_scatter_detail_shows_frame_members_and_media (${media ? "available" : "absent"}) @issue-1222`, async ({ page }) => {
      const event = { ...structuredClone(data.event), ...(media ? structuredClone(data.available) : {}), attributes: {
        ...data.event.attributes, track_ids: bundle.frame_track_ids,
      } };
      await open(page, [event]);
      await row(page, event).click();
      const pane = detail(page);
      await expect(pane).toContainText(/(?:location|origin)/i);
      await expect(pane).toContainText(new RegExp(`${event.attributes.origin[0]}.*${event.attributes.origin[1]}`));
      await expect(pane).toContainText(new RegExp(`Group of ${event.attributes.track_ids.length}\\b`, "i"));
      await expect(pane).toContainText(`${event.anomaly.percentile_rank * 100}%`);
      await expect(pane).toContainText(event.anomaly.baseline_id);
      for (const id of event.attributes.track_ids) {
        await expect(pane.getByText(id, { exact: true }).or(pane.getByTitle(id)).first()).toBeVisible();
      }
      if (media) {
        await expect(pane.getByRole("img", { name: "Event image" })).toHaveAttribute("src", new RegExp(event.image_path));
        await expect(pane.locator("video")).toHaveAttribute("src", new RegExp(event.clip.path));
      } else {
        await expect(pane).toContainText("No video for this event");
        await expect(pane).toContainText("No image");
      }
    });
  }
});
