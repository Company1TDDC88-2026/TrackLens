import { expect, test } from "@playwright/test";
import { HEADINGS, openAdmin, openEditor, rules, saveButton, saveStatus } from "../admin-helpers.js";

// The manual Long dwell editor (#273, FR-103, FR-106, FR-068) with GET and PUT
// /cameras/{id}/rules/long_dwell and max_seconds (ADR 0016). The UI checks
// minutes and seconds before saving; a message is shown at the field
// (aria-invalid with the message as its description) and the input is kept.
const data = rules.long_dwell;
const minutes = (page) => page.getByRole("spinbutton", { name: "Minutes", exact: true });
const seconds = (page) => page.getByRole("spinbutton", { name: "Seconds", exact: true });

async function openLongDwell(page, saved = {}) {
  const state = await openAdmin(page, saved);
  await openEditor(page, "long_dwell", "rule");
  await expect(page.getByRole("heading", { name: HEADINGS.long_dwell, exact: true })).toBeVisible();
  return state;
}

async function enter(page, { minutes: m, seconds: s }) {
  await minutes(page).fill(m);
  await seconds(page).fill(s);
}

async function expectInvalid(field) {
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription(/\S/);
}

test("42-185 long_dwell_rule_based_and_statistical_open_their_editors @issue-273", async ({ page }) => {
  await openLongDwell(page);
  await expect(minutes(page)).toBeVisible();
  await expect(seconds(page)).toBeVisible();
  await openEditor(page, "long_dwell", "statistical");
  await expect(page.getByRole("heading", { name: HEADINGS.statistical, exact: true })).toBeVisible();
  await expect(minutes(page)).toHaveCount(0);
});

test("42-186 save_sends_max_seconds_only @issue-273", async ({ page }) => {
  const state = await openLongDwell(page);
  await enter(page, data.valid);
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts).toEqual([
    { type: "long_dwell", camera: rules.camera_id, body: { max_seconds: data.valid.max_seconds } },
  ]);
});

test("42-187 reopening_converts_max_seconds_to_minutes_and_seconds @issue-273", async ({ page }) => {
  await openLongDwell(page, { long_dwell: rules.saved.long_dwell });
  await expect(minutes(page)).toHaveValue(data.saved_fields.minutes);
  await expect(seconds(page)).toHaveValue(data.saved_fields.seconds);
});

test("42-187 nothing_saved_leaves_the_fields_empty @issue-273", async ({ page }) => {
  const state = await openLongDwell(page, {});
  await expect.poll(() => state.gets.filter((g) => g.type === "long_dwell").length).toBeGreaterThan(0);
  await expect(minutes(page)).toHaveValue("");
  await expect(seconds(page)).toHaveValue("");
});

for (const input of data.invalid) {
  test(`42-188 invalid_time_is_shown_at_the_field_and_not_saved @issue-273 (${input.minutes} min ${input.seconds} s)`, async ({ page }) => {
    const state = await openLongDwell(page);
    await enter(page, input);
    await saveButton(page).click();
    if (input.field) {
      await expectInvalid(page.getByRole("spinbutton", { name: input.field, exact: true }));
    } else {
      // a total outside 1 to 600 s: either field may carry the message
      await expect(page.locator("[aria-invalid='true']")).not.toHaveCount(0);
      await expectInvalid(page.locator("[aria-invalid='true']").first());
    }
    await expect(minutes(page)).toHaveValue(input.minutes);
    await expect(seconds(page)).toHaveValue(input.seconds);
    await expect(page.getByText("Rule saved.", { exact: true })).toHaveCount(0);
    expect(state.puts).toEqual([]);
  });
}

test("42-189 ten_minutes_is_saved_with_its_warning @issue-273", async ({ page }) => {
  const state = await openLongDwell(page);
  await enter(page, data.limit);
  state.answer.long_dwell = { status: 200, body: {
    version: "v1", camera_id: rules.camera_id, max_seconds: data.limit.max_seconds, warnings: [rules.warning],
  } };
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts.map((put) => put.body)).toEqual([{ max_seconds: data.limit.max_seconds }]);
  await expect(page.getByText(rules.warning)).toBeVisible();
});

test("42-190 a_rejected_save_shows_the_api_message_at_the_field @issue-273", async ({ page }) => {
  const state = await openLongDwell(page);
  await enter(page, data.valid);
  state.answer.long_dwell = { status: 422, body: rules.errors.long_dwell };
  await saveButton(page).click();
  const message = rules.errors.long_dwell.errors[0].message;
  const invalid = page.locator("[aria-invalid='true']");
  await expect(invalid).not.toHaveCount(0);
  await expect(invalid.first()).toHaveAccessibleDescription(new RegExp(message));
  await expect(minutes(page)).toHaveValue(data.valid.minutes);
  await expect(seconds(page)).toHaveValue(data.valid.seconds);
  await expect(page.getByText("Rule saved.", { exact: true })).toHaveCount(0);
});

for (const input of data.empty_as_zero) {
  test(`43-3 an_empty_field_counts_as_zero @issue-273 (${input.minutes || "empty"} min ${input.seconds || "empty"} s)`, async ({ page }) => {
    const state = await openLongDwell(page);
    await enter(page, input);
    await saveButton(page).click();
    await expect(saveStatus(page)).toHaveText("Rule saved.");
    expect(state.puts.map((put) => put.body)).toEqual([{ max_seconds: input.max_seconds }]);
  });
}
