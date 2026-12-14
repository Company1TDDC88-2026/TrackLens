import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin, openEditor, pill, saveButton, saveStatus } from "../admin-helpers.js";

// #1292 removes Statistical Tailgating (FR-135 and US-021 retired on
// 3 December 2026): Admin's Tailgating has no Statistical view and never asks
// /cameras/{id}/rules/proximity or the proximity baseline routes, also when a
// proximity.json is still saved. The rule-based editor loads and saves as before.
const fixture = JSON.parse(fs.readFileSync(
  path.join(root, "tests/data/mocks_data/ui/tailgating-no-statistical.json"),
  "utf8",
));

test("49-CT2-19 tailgating_has_no_statistical_view_and_saves_the_rule @issue-1292", async ({ page }) => {
  const requested = [];
  page.on("request", (request) => requested.push(new URL(request.url()).pathname));
  const state = await openAdmin(page, { tailgating: fixture.tailgating, proximity: fixture.proximity });

  await pill(page, "Tailgating").check();
  // rule-based only, as Forbidden zone: no Statistical choice
  const statistical = pill(page, "Statistical");
  if (await statistical.count()) await expect(statistical).toBeDisabled();
  await openEditor(page, "tailgating");
  await expect(page.getByRole("heading", { name: "Tailgating configuration", exact: true })).toBeVisible();
  const enabled = page.getByRole("checkbox", { name: "Enabled", exact: true });
  await expect(enabled).toBeChecked();

  await enabled.uncheck();
  await saveButton(page).click();
  await expect(saveStatus(page)).toHaveText("Rule saved.");
  expect(state.puts.map(({ type, camera }) => ({ type, camera }))).toEqual([
    { type: "tailgating", camera: fixture.tailgating.camera_id },
  ]);
  expect(state.puts[0].body.enabled).toBe(false);
  expect(requested.filter((url) => fixture.forbidden.some((part) => url.includes(part)))).toEqual([]);
});
