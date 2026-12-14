import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin, openEditor } from "../admin-helpers.js";

const fixture = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/man-down-save.json"),
  "utf8",
));

const field = (page, name) => page.getByRole("spinbutton", { name, exact: true });
const enabled = (page) => page.getByRole("checkbox", { name: "Enabled", exact: true });
const save = (page) => page.getByRole("button", { name: "Save rule", exact: true });
const status = (page) => page.getByRole("region", { name: "Rule editor", exact: true }).getByRole("status");

async function openManDownSave(page) {
  const state = await openAdmin(page, {
    man_down: fixture.camera_1,
    "2:man_down": fixture.camera_2,
  });
  await openEditor(page, "man_down");
  await expect(page.getByRole("heading", { name: /Man down/i })).toBeVisible();
  await page.getByRole("button", { name: /Advanced settings/i }).click();
  return state;
}

function draft(page) {
  return {
    enabled: enabled(page),
    lying_confirmation_duration: field(page, "Lying confirmation duration"),
    upright_ratio_threshold: field(page, "Upright ratio threshold"),
    lying_ratio_threshold: field(page, "Lying ratio threshold"),
    upright_confirmation_duration: field(page, "Upright confirmation duration"),
  };
}

test("46-124_man_down_save_sends_current_camera_values_and_prevents_duplicate_submits @issue-514", async ({ page }) => {
  const state = await openManDownSave(page);
  const values = draft(page);
  await values.lying_confirmation_duration.fill("18");
  await values.upright_ratio_threshold.fill("2.0");
  let release;
  state.hold.man_down = new Promise((resolve) => { release = resolve; });

  await save(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  await expect(save(page)).toBeDisabled();
  await expect(status(page)).toContainText("Saving");
  await save(page).click({ force: true });
  await expect.poll(() => state.puts.length).toBe(1);
  expect(state.puts[0]).toMatchObject({ type: "man_down", camera: 1 });
  expect(state.puts[0].body).toMatchObject({
    enabled: true,
    lying_confirmation_duration: 18,
    upright_ratio_threshold: 2,
    lying_ratio_threshold: 0.7,
    upright_confirmation_duration: 8,
  });

  release();
  await expect(status(page)).toContainText("saved", { ignoreCase: true });
});

test("46-125_man_down_save_shows_success_only_after_the_handler_succeeds @issue-514", async ({ page }) => {
  const state = await openManDownSave(page);
  let release;
  state.hold.man_down = new Promise((resolve) => { release = resolve; });

  await save(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  await expect(status(page)).not.toContainText("saved", { ignoreCase: true });
  await expect(status(page)).toContainText("Saving");

  release();
  await expect(status(page)).toHaveText(/saved/i);
});

test("46-126_man_down_save_shows_each_field_error_accessibly_and_keeps_the_draft @issue-514", async ({ page }) => {
  const state = await openManDownSave(page);
  const values = draft(page);
  await values.lying_confirmation_duration.fill("0");
  await values.upright_ratio_threshold.fill("-1");
  state.answer.man_down = { status: 422, body: fixture.validation_error };

  await save(page).click();
  await expect(status(page)).toContainText("not saved", { ignoreCase: true });
  for (const [control, message] of [
    [values.lying_confirmation_duration, fixture.validation_error.errors[0].message],
    [values.upright_ratio_threshold, fixture.validation_error.errors[1].message],
  ]) {
    await expect(control).toHaveValue(control === values.lying_confirmation_duration ? "0" : "-1");
    await expect(control).toHaveAttribute("aria-invalid", "true");
    const describedBy = await control.getAttribute("aria-describedby");
    expect(describedBy).toBeTruthy();
    await expect(page.locator(`#${describedBy.split(/\s+/)[0]}`)).toHaveText(message);
  }
});

test("46-127_man_down_save_preserves_the_draft_and_allows_retry_after_general_failure @issue-514", async ({ page }) => {
  const state = await openManDownSave(page);
  const values = draft(page);
  await values.lying_confirmation_duration.fill("18");
  state.answer.man_down = { status: 500, body: fixture.failure };

  await save(page).click();
  await expect(status(page)).toContainText("not saved", { ignoreCase: true });
  await expect(values.lying_confirmation_duration).toHaveValue("18");
  await expect(save(page)).toBeEnabled();

  await save(page).click();
  await expect.poll(() => state.puts.length).toBe(2);
  await expect(status(page)).toHaveText(/saved/i);
  await expect(values.lying_confirmation_duration).toHaveValue("18");
});

test("46-128_late_man_down_response_does_not_update_the_new_camera_or_saved_state @issue-514", async ({ page }) => {
  const state = await openManDownSave(page);
  let release;
  state.hold.man_down = new Promise((resolve) => { release = resolve; });

  await valuesForCamera(page, "18");
  await save(page).click();
  await expect.poll(() => state.puts.length).toBe(1);
  await page.getByRole("combobox", { name: "Camera", exact: true }).selectOption("2");
  const dialog = page.getByRole("alertdialog");
  await dialog.waitFor();
  await dialog.getByRole("button", { name: /Switch camera/i }).click();
  await expect(field(page, "Lying confirmation duration")).toHaveValue("20");

  release();
  await expect(field(page, "Lying confirmation duration")).toHaveValue("20");
  await expect(status(page)).not.toHaveText(/saved/i);
  expect(state.puts[0].camera).toBe(1);
});

async function valuesForCamera(page, lyingDuration) {
  await field(page, "Lying confirmation duration").fill(lyingDuration);
}
