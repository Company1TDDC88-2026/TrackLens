import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { mockApi } from "../helpers.js";

const fixture = path.join(root, "tests/data/mocks_data/ui");
const data = JSON.parse(fs.readFileSync(path.join(fixture, "testing-sessions.json"), "utf8"));
const csv = fs.readFileSync(path.join(fixture, "testing-session.csv"), "utf8");
const API = "http://127.0.0.1:8000";
const cors = { "access-control-allow-origin": "*" };
const name = (id) => `Test ${id}`;
const openRun = (page, id) => page.getByText(name(id), { exact: true });
const download = (page) => page.getByRole("link", { name: "Download CSV", exact: true });
const deleteTest = (scope) => scope.getByRole("button", { name: "Delete test", exact: true });
const testingLink = (page) => page.getByRole("navigation").getByRole("link", { name: "Testing", exact: true });

function makeStore(enabled = true) {
  return { enabled, active: null, completed: [], events: new Map(), downloads: [], deletes: [] };
}

async function installApi(page, store) {
  await mockApi(page);
  await page.route(`${API}/features/testing`, (route) =>
    route.fulfill({ headers: cors, json: { enabled: store.enabled } }),
  );
  await page.route(`${API}/test-sessions**`, async (route) => {
    const { pathname } = new URL(route.request().url());
    const [, , number, action] = pathname.split("/");
    const id = Number(number);
    const session = store.completed.find((run) => run.id === id);
    const answer = (json) => route.fulfill({ headers: cors, json });
    if (route.request().method() === "DELETE") {
      store.deletes.push(id);
      await store.holdDelete;
      if (store.deleteError) return route.fulfill({ headers: cors, status: 503, json: { detail: store.deleteError } });
      if (!session) return route.fulfill({ headers: cors, status: 404, json: { detail: "No such test" } });
      store.completed = store.completed.filter((run) => run.id !== id);
      store.events.delete(id);
      return route.fulfill({ headers: cors, status: 204 });
    }
    if (action === "export.csv" && session) {
      store.downloads.push(id);
      return route.fulfill({ body: csv, headers: { ...cors,
        "content-type": "text/csv; charset=utf-8",
        "content-disposition": `attachment; filename="test-${id}.csv"` } });
    }
    if (action === "end" && store.active?.id === id) {
      const finished = { ...store.active, ended_at: data.ended_at,
        end_seq: store.active.start_seq + store.events.get(id).length };
      store.completed.unshift({ ...finished, detection_count: store.events.get(id).length });
      store.active = null;
      return answer(finished);
    }
    if (session) return answer({ session, events: store.events.get(id) });
    if (route.request().method() === "GET" && !number) {
      return answer({ active: store.active, completed: store.completed });
    }
    if (number) return route.fulfill({ headers: cors, status: 404, json: { detail: "No such test" } });
    const nextId = store.completed.length + 1;
    store.active = { id: nextId, started_at: data.started_at, ended_at: null,
      start_seq: store.completed[0]?.end_seq ?? 0, end_seq: null };
    store.events.set(nextId, []);
    return answer(store.active);
  });
}

async function openTesting(page) {
  await page.goto("/#/");
  await testingLink(page).click();
  await expect(page.getByRole("heading", { name: "Testing", exact: true })).toBeVisible();
}

test("Testing stays out of the default navigation and Events remains accessible @issue-1096", async ({ page }) => {
  await installApi(page, makeStore(false));
  await page.goto("/#/testing");
  await expect(page.getByRole("heading", { name: "Event overview", exact: true })).toBeVisible();
  await expect(testingLink(page)).toHaveCount(0);
  await page.getByRole("navigation").getByRole("link", { name: "Events", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Events", exact: true })).toBeVisible();
});

test("48-CT1-69 testing_recovers_an_active_run_and_lists_completed_runs @issue-1096", async ({ page, browser }) => {
  const store = makeStore();
  await installApi(page, store);
  await openTesting(page);
  const start = page.getByRole("button", { name: "Start test", exact: true });
  const end = page.getByRole("button", { name: "End test", exact: true });
  await expect(end).toBeDisabled();
  await start.click();
  await expect(end).toBeEnabled();
  await expect(page.getByText("Once everyone has left the camera view, wait about one minute before pressing End test.")).toBeVisible();
  await page.reload();
  await expect(end).toBeEnabled();
  await expect(start).toBeDisabled();

  const other = await browser.newPage();
  try {
    await installApi(other, store);
    await other.goto(new URL("/#/testing", page.url()).href);
    await expect(other.getByRole("status").filter({ hasText: "Test 1 in progress" })).toBeVisible();
    await other.getByRole("button", { name: "End test", exact: true }).click();
    await expect(openRun(other, 1)).toBeVisible();
  } finally {
    await other.close();
  }

  await page.reload();
  await expect(openRun(page, 1)).toBeVisible();
  await expect(page.getByText("0 detections", { exact: true })).toBeVisible();
  await expect(download(page)).toHaveCount(0);
  await openRun(page, 1).click();
  await expect(page.getByText("No detections registered during this test.")).toBeVisible();

  await start.click();
  await expect(end).toBeEnabled();
  store.events.set(2, data.events);
  await end.click();
  await expect(page.locator("summary strong")).toHaveText(["Test 2", "Test 1"]);
  await expect(page.getByRole("table")).toHaveCount(0);
  await openRun(page, 2).click();
  const table = page.getByRole("table");
  await expect(table.getByRole("row").nth(1)).toContainText(/Gathering.*Camera 1.*Frame.*Statistical/);
  await expect(table.getByRole("row").nth(2)).toContainText(/Gathering.*Camera 2.*Track.*Statistical/);
  await expect(table.getByRole("row").nth(3)).toContainText(/Wrong way.*Camera 2.*Unknown.*Unknown/);
});

test("48-CT1-83 download_csv_targets_the_selected_run_and_leaves_it_open @issue-1107", async ({ page }) => {
  const store = makeStore();
  store.completed = [{ id: 4, started_at: data.started_at, ended_at: data.ended_at,
    start_seq: 10, end_seq: 13, detection_count: data.events.length }];
  store.events.set(4, data.events);
  await installApi(page, store);
  await openTesting(page);

  await expect(download(page)).toHaveCount(0);
  await openRun(page, 4).click();
  const file = page.waitForEvent("download");
  await download(page).click();
  expect((await file).suggestedFilename()).toBe("test-4.csv");
  expect(store.downloads).toEqual([4]);
  await expect(page.getByRole("table")).toBeVisible();
  await openRun(page, 4).click();
  await expect(download(page)).toHaveCount(0);
});

function storeWithCompletedRuns() {
  const store = makeStore();
  store.completed = [2, 1].map((id) => ({
    id, started_at: data.started_at, ended_at: data.ended_at,
    start_seq: id - 1, end_seq: id, detection_count: 1,
  }));
  store.events.set(1, [data.events[0]]);
  store.events.set(2, [data.events[1]]);
  store.active = { id: 3, started_at: data.started_at, ended_at: null, start_seq: 2, end_seq: null };
  return store;
}

test("cancel keeps the selected run and confirmed deletion persists across browsers @issue-1096", async ({ page, browser }) => {
  const store = storeWithCompletedRuns();
  await installApi(page, store);
  await openTesting(page);
  await expect(page.getByText("Test 3 in progress")).toBeVisible();
  await expect(deleteTest(page)).toHaveCount(0);
  await openRun(page, 1).click();
  await expect(download(page)).toBeVisible();
  const dialog = page.getByRole("alertdialog", { name: "Delete Test 1?" });

  await deleteTest(page).click();
  await expect(dialog).toContainText("This permanently removes the test session and its CSV download. Its detections and clips will still be available in Events.");
  const cancel = dialog.getByRole("button", { name: "Cancel", exact: true });
  await expect(cancel).toBeFocused();
  await cancel.click();
  await expect(openRun(page, 1)).toBeVisible();
  expect(store.deletes).toEqual([]);

  await deleteTest(page).click();
  await deleteTest(dialog).click();
  await expect(page.getByText("Test 1 deleted.", { exact: true })).toBeVisible();
  await expect(openRun(page, 1)).toHaveCount(0);
  expect(store.deletes).toEqual([1]);
  await openRun(page, 2).click();
  await expect(page.getByRole("cell", { name: "Track", exact: true })).toBeVisible();
  const file = page.waitForEvent("download");
  await download(page).click();
  expect((await file).suggestedFilename()).toBe("test-2.csv");

  await page.reload();
  await expect(openRun(page, 2)).toBeVisible();
  await expect(openRun(page, 1)).toHaveCount(0);
  const other = await browser.newPage();
  try {
    await installApi(other, store);
    await other.goto(new URL("/#/testing", page.url()).href);
    await expect(openRun(other, 2)).toBeVisible();
    await expect(openRun(other, 1)).toHaveCount(0);
    await expect(other.getByText("Test 3 in progress")).toBeVisible();
  } finally {
    await other.close();
  }
});

test("a pending delete is disabled and a failed request can be retried @issue-1096", async ({ page }) => {
  const store = storeWithCompletedRuns();
  let releaseDelete;
  store.holdDelete = new Promise((resolve) => { releaseDelete = resolve; });
  store.deleteError = "Database temporarily unavailable";
  await installApi(page, store);
  await openTesting(page);
  await openRun(page, 1).click();
  await deleteTest(page).click();
  await deleteTest(page.getByRole("alertdialog")).click();
  try {
    await expect.poll(() => store.deletes.length).toBe(1);
    await expect(page.getByRole("button", { name: "Deleting…" })).toBeDisabled();
    await expect(openRun(page, 1)).toBeVisible();
  } finally {
    releaseDelete();
  }
  await expect(page.getByRole("alert")).toContainText("Database temporarily unavailable");
  await expect(openRun(page, 1)).toBeVisible();
  await expect(deleteTest(page)).toBeEnabled();
  store.deleteError = null;
  await deleteTest(page).click();
  await deleteTest(page.getByRole("alertdialog")).click();
  await expect(openRun(page, 1)).toHaveCount(0);
  expect(store.deletes).toEqual([1, 1]);
});

test("an already deleted run refreshes the list and reports the removal @issue-1096", async ({ page }) => {
  const store = storeWithCompletedRuns();
  await installApi(page, store);
  await openTesting(page);
  await openRun(page, 1).click();
  await deleteTest(page).click();
  store.completed = store.completed.filter(({ id }) => id !== 1);
  const refresh = page.waitForResponse((response) =>
    response.url() === `${API}/test-sessions` && response.request().method() === "GET",
  );
  await deleteTest(page.getByRole("alertdialog")).click();
  expect((await refresh).ok()).toBe(true);
  await expect(page.getByText("Test 1 has already been deleted.", { exact: true })).toBeVisible();
  await expect(openRun(page, 1)).toHaveCount(0);
  await expect(openRun(page, 2)).toBeVisible();
});
