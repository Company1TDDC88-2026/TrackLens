import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "./setup.js";
import { cameraSnapshotUrl } from "./helpers.js";

const fixturePath = path.join(root, "tests/data/mocks_data/ui");
export const fixture = JSON.parse(fs.readFileSync(path.join(fixturePath, "grid.json"), "utf8"));
const pageState = new WeakMap();

export function installGridFixture(configuration = fixture) {
  const snapshotUrl = cameraSnapshotUrl(configuration.camera_id);
  test.beforeEach(async ({ page }, testInfo) => {
    const state = { errors: [], unexpectedRequests: [], snapshotRequests: [] };
    pageState.set(page, state);
    page.on("pageerror", (error) => state.errors.push(error.message));
    const uiOrigin = new URL(testInfo.project.use.baseURL).origin;
    await page.route("**/*", (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== uiOrigin && url.href !== snapshotUrl) {
        state.unexpectedRequests.push(url.href);
        return route.abort();
      }
      return route.continue();
    });
    await page.route("**/__grid_fixture", (route) => route.fulfill({
      contentType: "text/html", path: path.join(root, "tests/frontend/grid-harness.html"),
    }));
    await page.route("**/__grid_data", (route) => route.fulfill({
      contentType: "application/json", body: JSON.stringify({ ...configuration, snapshot_url: snapshotUrl }),
    }));
    // no saved rule (ADR 0016): once Admin reads it (#295), the harness opens
    // the same empty editor as before
    await page.route(new RegExp(`/cameras/${configuration.camera_id}/rules/[a-z_]+$`), (route) => (
      route.request().method() === "GET"
        ? route.fulfill({ status: 404, contentType: "application/json", headers: { "access-control-allow-origin": "*" },
          body: JSON.stringify({ error: "not_found" }) })
        : route.fallback()
    ));
    await page.route(snapshotUrl, (route) => {
      state.snapshotRequests.push(route.request().method());
      return route.fulfill({
        contentType: "image/jpeg", path: path.join(fixturePath, fixture.image.filename),
        headers: { "access-control-allow-origin": "*" },
      });
    });
    await page.goto("/__grid_fixture");
    await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
    // Decode the mocked bytes independently: a broken image fixture is a setup error.
    const dimensions = await page.evaluate(async (url) => {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`Snapshot fixture returned ${response.status}`);
      const image = new Image();
      const objectUrl = URL.createObjectURL(await response.blob());
      try {
        image.src = objectUrl;
        await image.decode();
        return { width: image.naturalWidth, height: image.naturalHeight, contentType: response.headers.get("content-type") };
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
    }, snapshotUrl);
    expect(dimensions).toEqual({ width: fixture.image.width, height: fixture.image.height, contentType: "image/jpeg" });
  });

  test.afterEach(async ({ page }) => {
    const state = pageState.get(page);
    if (state.errors.length || state.unexpectedRequests.length || state.snapshotRequests.some((method) => method !== "GET")) {
      test.fail(false, "Runtime/network errors are not accepted grid TDD failures");
    }
    expect(state.errors).toEqual([]);
    expect(state.unexpectedRequests).toEqual([]);
    expect(state.snapshotRequests.every((method) => method === "GET")).toBeTruthy();
  });

}
export function missingFeature(issue, page) {
  // Checked before test.fail, which would otherwise hide this mistake as an expected failure.
  if (!page) throw new Error(`missingFeature(${issue}) needs the test's page as its second argument`);
  const expectFailure = process.env.TRACKLENS_RUN_TDD_FAILURES !== "1";
  test.fail(expectFailure, `#${issue} not implemented yet`);
  // Fail fast instead of waiting the full action timeout for UI that is not built yet.
  if (expectFailure) page.setDefaultTimeout(3_000);
}

export const grid = (page) => page.getByRole("grid", { name: "Direction grid", exact: true });
export const cells = (page) => grid(page).getByRole("gridcell");
export async function expectSnapshotRequested(page) {
  // The setup probe alone cannot establish that rendering requests the API image.
  await expect.poll(() => pageState.get(page).snapshotRequests.length).toBeGreaterThanOrEqual(2);
}
