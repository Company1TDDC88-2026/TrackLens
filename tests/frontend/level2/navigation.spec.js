import fs from "node:fs";
import path from "node:path";
import { root } from "../setup.js";
import { expect, test } from "@playwright/test";
import { expectAllDelivering, mockApi } from "../helpers.js";

const navigation = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/navigation.json"), "utf8"));
const pageErrors = new WeakMap();

test.beforeEach(async ({ page }) => {
  const errors = [];
  pageErrors.set(page, errors);
  page.on("pageerror", (error) => errors.push(error.message));
});

test.afterEach(async ({ page }) => {
  const errors = pageErrors.get(page);
  if (errors.length) test.fail(false, "Runtime errors are not accepted #142 TDD failures");
  expect(errors).toEqual([]);
});

async function openHome(page) {
  await mockApi(page);
  await page.goto("/#/");
  await expectAllDelivering(page);
}

async function expectAdmin(page) {
  await expect(page).toHaveURL(/#\/admin$/);
  await expect(page.getByRole("heading", { name: "Wrong way configuration", exact: true })).toBeVisible();
}

test("41-146 navbar_links_open_expected_pages @issue-142", async ({ page }) => {
  await openHome(page);
  const nav = page.getByRole("navigation");
  for (const name of ["Home", "Events", "Timeline", "Admin"]) {
    await expect(nav.getByRole("link", { name, exact: true })).toBeVisible();
  }
  await nav.getByRole("link", { name: "Admin", exact: true }).click();
  await expectAdmin(page);
  await nav.getByRole("link", { name: "Timeline", exact: true }).click();
  await expect(page).toHaveURL(/#\/timeline/);
  await expect(page.locator("main .timeline")).toBeVisible();
  await nav.getByRole("link", { name: "Home", exact: true }).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.locator("main")).toContainText("No events yet");
  await nav.getByRole("link", { name: "Events", exact: true }).click();
  await expect(page).toHaveURL(/#\/events$/);
  await expect(page.locator("main .events-page")).toBeVisible();
});

test("41-147 admin_direct_link_survives_reload @issue-142", async ({ page }) => {
  await mockApi(page);
  await page.goto("/#/admin");
  await expectAllDelivering(page);
  await expectAdmin(page);
  await page.reload();
  await expectAdmin(page);
});

test("41-148 back_and_forward_follow_navigation @issue-142", async ({ page }) => {
  await openHome(page);
  await page.getByRole("navigation").getByRole("link", { name: "Admin", exact: true }).click();
  await expectAdmin(page);
  await page.getByRole("navigation").getByRole("link", { name: "Timeline", exact: true }).click();
  await expect(page.locator("main .timeline")).toBeVisible();
  await page.goBack();
  await expectAdmin(page);
  await page.goBack();
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.locator("main")).toContainText("No events yet");
  await page.goForward();
  await expectAdmin(page);
  await page.goForward();
  await expect(page.locator("main .timeline")).toBeVisible();
});

test("41-149 active_page_has_visual_indicator_and_aria_current @issue-142", async ({ page }) => {
  await openHome(page);
  const nav = page.getByRole("navigation");
  for (const name of ["Home", "Admin", "Timeline", "Events"]) {
    const current = nav.getByRole("link", { name, exact: true });
    if (name !== "Home") await current.click();
    await expect(current).toHaveAttribute("aria-current", "page");
    await expect(nav.locator('[aria-current="page"]')).toHaveCount(1);
    await expect(current).toHaveClass(/\bactive\b/);
    for (const other of ["Home", "Admin", "Timeline", "Events"].filter((item) => item !== name)) {
      await expect(nav.getByRole("link", { name: other, exact: true })).not.toHaveClass(/\bactive\b/);
    }
  }
});

test("41-150 navigation_works_with_keyboard_at_narrow_width @issue-142", async ({ page }) => {
  await page.setViewportSize(navigation.narrow_viewport);
  await openHome(page);
  const admin = page.getByRole("navigation").getByRole("link", { name: "Admin", exact: true });
  await expect(admin).toBeInViewport();
  // Tab from the document start so the check exercises the tab sequence.
  await page.keyboard.press("Tab");
  const links = page.getByRole("navigation").getByRole("link");
  for (let index = 0; index < await links.count(); index++) {
    await expect(links.nth(index)).toBeFocused();
    if ((await links.nth(index).textContent()).trim() === "Admin") break;
    await page.keyboard.press("Tab");
  }
  await expect(admin).toBeFocused();
  await page.keyboard.press("Enter");
  await expectAdmin(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test("41-151 admin_heading_and_placeholder_render_without_api @issue-142", async ({ page }) => {
  await page.route("http://127.0.0.1:8000/**", (route) => route.abort("connectionrefused"));
  await page.goto("/#/admin");
  await expect(page.getByRole("navigation")).toBeVisible();
  await expectAdmin(page);
  const content = page.locator("main");
  // The issue does not prescribe the placeholder wording.
  const placeholder = await content.evaluate((main) => {
    const copy = main.cloneNode(true);
    copy.querySelectorAll("h1, h2, h3, h4, h5, h6").forEach((heading) => heading.remove());
    return copy.textContent.trim();
  });
  expect(placeholder.length).toBeGreaterThan(0);
});

test("41-205 overlapping_navigation_preserves_latest_transition_and_history @issue-160", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await openHome(page);
  await page.addStyleTag({ content: "::view-transition-group(*) { animation-duration: 2s; }" });
  await page.evaluate(async () => {
    const start = document.startViewTransition.bind(document);
    const transitions = [];
    let release;
    const gate = new Promise((resolve) => { release = resolve; });
    document.startViewTransition = (update) => {
      const first = transitions.length === 0;
      const view = start(async () => {
        // Hold the first update until the next navigation interrupts it.
        if (first) await gate;
        return update();
      });
      transitions.push(view);
      if (transitions.length === 2) release();
      return view;
    };
    window.navigationTransitions = transitions;
    const navigate = async (hash) => {
      const changed = new Promise((resolve) => addEventListener("hashchange", resolve, { once: true }));
      document.querySelector(`nav a[href="${hash}"]`).click();
      await changed;
    };
    await navigate("#/admin");
    await navigate("#/timeline");
    await Promise.all(transitions.map((view) => view.updateCallbackDone));
  });
  await expect(page.locator("main .timeline")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-transition", "tab");
  await page.evaluate(() => Promise.all(window.navigationTransitions.map((view) => view.finished)));
  await expect(page.locator("html")).not.toHaveAttribute("data-transition");
  await page.goBack();
  await expectAdmin(page);
  await page.goBack();
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.locator("main")).toContainText("No events yet");
  await page.goForward();
  await expectAdmin(page);
  await page.goForward();
  await expect(page.locator("main .timeline")).toBeVisible();
  await page.evaluate(() => Promise.all(window.navigationTransitions.map((view) => view.finished)));
});

test("41-206 transition_update_errors_remain_observable @issue-160", async ({ context }) => {
  const page = await context.newPage();
  try {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await openHome(page);
    const error = page.waitForEvent("pageerror");
    await page.evaluate(async () => {
      const { transition } = await import("/src/api.js");
      transition(() => { throw new Error("intentional transition update failure"); }, "tab");
    });
    expect((await error).message).toBe("intentional transition update failure");
    await expect(page.locator("html")).not.toHaveAttribute("data-transition");
  } finally {
    await page.close();
  }
});
