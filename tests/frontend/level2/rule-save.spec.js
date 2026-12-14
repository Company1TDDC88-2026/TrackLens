import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { fixture, installGridFixture, cells } from "../grid-helpers.js";

const scenario = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/rule-save.json"), "utf8"));
installGridFixture({ ...fixture, camera_id: scenario.camera_id });
// the per-type route of ADR 0016 section 4 (#386)
const url = `http://127.0.0.1:8000/cameras/${scenario.camera_id}/rules/wrong_direction`;

async function selectRule(page) {
  const rule = scenario.rule;
  await page.getByRole("combobox", { name: "Grid resolution" }).selectOption(`${rule.grid_resolution.rows}x${rule.grid_resolution.columns}`);
  for (const [mode, positions] of [["A (start)", rule.source_cells], ["B (end)", rule.destination_cells]]) {
    await page.getByRole("radio", { name: mode, exact: true }).check();
    for (const position of positions) {
      await cells(page).nth(position.row * rule.grid_resolution.columns + position.column).getByRole("button").click();
    }
  }
}

test("41-270 admin_save_request @issue-183", async ({ page }) => {
  const requests = [];
  await page.route(url, async (route) => {
    requests.push(route.request());
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...scenario.saved, warnings: [] }) });
  });
  await selectRule(page);
  expect(requests).toHaveLength(0);
  await page.getByRole("button", { name: "Save rule", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("Rule saved.");
  expect(requests).toHaveLength(1);
  expect(requests[0].url()).toBe(url);
  expect(requests[0].method()).toBe("PUT");
  expect(requests[0].headers()["content-type"]).toBe("application/json");
  expect(requests[0].postDataJSON()).toEqual(scenario.rule);
});

test("41-271 admin_save_feedback @issue-183", async ({ page }) => {
  const pending = [];
  await page.route(url, (route) => { pending.push(route); });
  await selectRule(page);
  const button = page.getByRole("button", { name: "Save rule", exact: true });
  const status = page.getByRole("status");
  const reply = async (index, code, body) => {
    await expect.poll(() => pending.length).toBe(index + 1);
    await pending[index].fulfill({ status: code, contentType: "application/json", body: JSON.stringify(body) });
  };
  await button.click();
  await expect(status).toHaveText("Saving…");
  await expect(button).toBeDisabled();
  await reply(0, 200, { ...scenario.saved, warnings: [] });
  await expect(status).toHaveText("Rule saved.");
  await expect(button).toBeEnabled();
  await cells(page).nth(scenario.edit_index).getByRole("button").click();
  await expect(status).toBeEmpty();
  expect(pending).toHaveLength(1);

  await button.click();
  await reply(1, 500, scenario.error);
  await expect(status).toContainText(`Rule not saved: ${scenario.error.detail}`);
  await expect(button).toBeEnabled();

  // An answer for an older draft cannot confirm the newly edited selection.
  await button.click();
  await expect(status).toHaveText("Saving…");
  await page.getByRole("radio", { name: "Clear", exact: true }).check();
  await cells(page).nth(scenario.edit_index).getByRole("button").click();
  await expect(status).toBeEmpty();
  await reply(2, 200, { ...scenario.saved, warnings: [] });
  // Fetch completion includes React's handling of the response before checking.
  await page.waitForLoadState("networkidle");
  await expect(status).toBeEmpty();
  expect(pending).toHaveLength(3);
});
