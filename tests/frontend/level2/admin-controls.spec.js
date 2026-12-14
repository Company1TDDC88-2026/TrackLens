import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";
import { openAdmin } from "../admin-helpers.js";

// One kind of control on Admin (#669, FR-103). Statistical "Advanced settings"
// is Man down's toggle: a button with aria-expanded, closed at first, its
// fields removed while closed. Selects, number and text inputs and checkboxes
// use the page's tokens: a var(--line) border, a 6 px radius, 36 px height for
// number and text inputs, 28 px for selects (the boxes' height, decided by the
// developer in #669 review), and the focus ring of the pills. Light theme only: the
// app has none other (dark removed from #669 by the tester). Button names stay.
const data = path.join(root, "tests/data/mocks_data/ui");
const read = (name) => JSON.parse(fs.readFileSync(path.join(data, name), "utf8"));
const controls = read("admin-controls.json");
const statistics = read("statistics.json");
const manDown = read("man-down.json");
const cors = { "access-control-allow-origin": "*" };

// Saved settings for every view, so each one shows all its controls.
async function open(page) {
  await page.setViewportSize(controls.viewport);
  const state = await openAdmin(page, { man_down: manDown.camera_1 });
  // after openAdmin, so it answers before the general API mock
  await page.route(`http://127.0.0.1:8000/cameras/${statistics.camera_id}/statistics`, (route) => route.fulfill({
    status: 200, contentType: "application/json", headers: cors, body: JSON.stringify(statistics.get),
  }));
  return state;
}

const label = (view) => `${view.event} (${view.detector})`;
const toggle = (page) => page.getByRole("button", { name: "Advanced settings", exact: true });
// the view's own advanced field: each statistical view has its own since #672
const advancedField = (page, view) => page.locator(`input[name='${view.advanced_field}']`);
const statisticalViews = controls.views.filter((view) => view.detector === "Statistical" && view.advanced);

async function showView(page, view) {
  await page.getByRole("radio", { name: view.event, exact: true }).check();
  await page.getByRole("radio", { name: view.detector, exact: true }).check();
  await expect(page.getByRole("heading", { name: view.heading, exact: true })).toBeVisible();
}

// Opens Advanced settings with either control, so the styling tests do not
// depend on 46-479.
async function openAdvanced(page) {
  if (await toggle(page).count()) {
    if ((await toggle(page).getAttribute("aria-expanded")) !== "true") await toggle(page).click();
  } else {
    await page.getByText("Advanced settings", { exact: true }).click();
  }
  await expect(toggle(page).or(page.getByText("Advanced settings", { exact: true })).first()).toBeVisible();
}

// The view's visible selects, number and text inputs and checkboxes (not the
// radio pills), checked against the fixture's counts.
async function viewControls(page, view) {
  await showView(page, view);
  if (view.advanced) await openAdvanced(page);
  const inputs = page.locator("main").locator("select, input[type='number'], input[type='text'], input[type='checkbox']")
    .filter({ visible: true });
  const kinds = await inputs.evaluateAll((els) => els.map((el) => (el.tagName === "SELECT" ? "select" : el.type)));
  const counts = {};
  for (const kind of kinds) counts[kind] = (counts[kind] ?? 0) + 1;
  expect(counts, `controls in ${label(view)}`).toEqual(view.controls);
  return inputs;
}

const nameOf = (el) => `${el.tagName.toLowerCase()} ${el.type} "${el.labels?.[0]?.textContent.trim() ?? el.name}"`;

test("46-479 statistical_advanced_settings_is_a_closed_toggle_button @issue-669", async ({ page }) => {
  const state = await open(page);
  for (const view of statisticalViews) {
    await showView(page, view);
    await expect(page.locator("main details"), `no <details> in ${label(view)}`).toHaveCount(0);
    const button = toggle(page);
    await expect(button).toHaveAttribute("aria-expanded", "false");
    // closed: the fields are removed, not only hidden
    await expect(advancedField(page, view)).toHaveCount(0);
    await button.click();
    await expect(button).toHaveAttribute("aria-expanded", "true");
    const controlled = await button.getAttribute("aria-controls");
    expect(controlled, `aria-controls in ${label(view)}`).toBeTruthy();
    await expect(page.locator(`[id='${controlled}']`).locator(`input[name='${view.advanced_field}']`)).toBeVisible();
    await button.click();
    await expect(button).toHaveAttribute("aria-expanded", "false");
    await expect(advancedField(page, view)).toHaveCount(0);
    // the keyboard opens it too
    await button.focus();
    await page.keyboard.press("Enter");
    await expect(button).toHaveAttribute("aria-expanded", "true");
    await expect(advancedField(page, view)).toBeVisible();
    await page.keyboard.press("Enter");
    await expect(advancedField(page, view)).toHaveCount(0);
  }
  expect(state.errors).toEqual([]);
});

test("46-480 admin_inputs_have_the_line_border_and_6px_radius @issue-669", async ({ page }) => {
  const state = await open(page);
  for (const view of controls.views) {
    const inputs = await viewControls(page, view);
    const wrong = await inputs.evaluateAll((els, { radius, nameSource }) => {
      const nameOfEl = new Function(`return ${nameSource}`)();
      const probe = document.createElement("div");
      probe.style.color = "var(--line)";
      document.body.append(probe);
      const line = getComputedStyle(probe).color;
      probe.remove();
      const problems = [];
      for (const el of els) {
        const s = getComputedStyle(el);
        for (const side of ["Top", "Right", "Bottom", "Left"]) {
          const width = parseFloat(s[`border${side}Width`]);
          if (!(width > 0) || s[`border${side}Style`] !== "solid" || s[`border${side}Color`] !== line) {
            problems.push(`${nameOfEl(el)} border ${side.toLowerCase()} ${s[`border${side}Width`]} ${s[`border${side}Style`]} ${s[`border${side}Color`]}, not ${line}`);
          }
        }
        for (const corner of ["TopLeft", "TopRight", "BottomRight", "BottomLeft"]) {
          if (s[`border${corner}Radius`] !== `${radius}px`) problems.push(`${nameOfEl(el)} radius ${s[`border${corner}Radius`]}`);
        }
      }
      return problems;
    }, { radius: controls.radius_px, nameSource: nameOf.toString() });
    expect(wrong, `borders and radii in ${label(view)}`).toEqual([]);
  }
  expect(state.errors).toEqual([]);
});

test("46-481 text_like_inputs_are_36px_high @issue-669", async ({ page }) => {
  const state = await open(page);
  for (const view of controls.views) {
    const inputs = await viewControls(page, view);
    const heights = await inputs.evaluateAll((els, nameSource) => {
      const nameOfEl = new Function(`return ${nameSource}`)();
      return els.filter((el) => el.type !== "checkbox")
        .map((el) => ({ input: nameOfEl(el), select: el.tagName === "SELECT", height: el.getBoundingClientRect().height }));
    }, nameOf.toString());
    for (const { input, select, height } of heights) {
      const expected = select ? controls.select_height_px : controls.text_like_height_px;
      expect(Math.abs(height - expected), `${input} height ${height} in ${label(view)}`)
        .toBeLessThanOrEqual(controls.tolerance_px);
    }
  }
  expect(state.errors).toEqual([]);
});

// The outline of the element that shows the ring: the input, or its label as
// for the pills.
const ringOf = (el) => {
  const ring = (node) => {
    const s = getComputedStyle(node);
    return s.outlineStyle === "none" ? null
      : { style: s.outlineStyle, width: s.outlineWidth, color: s.outlineColor, offset: s.outlineOffset };
  };
  return ring(el) ?? (el.closest("label") ? ring(el.closest("label")) : null);
};

test("46-482 admin_inputs_show_the_pill_focus_ring @issue-669", async ({ page }) => {
  const state = await open(page);
  // the pills' ring, read from the Event pill on keyboard focus
  await page.keyboard.press("Shift");
  const pill = page.getByRole("radio", { name: controls.views[0].event, exact: true });
  await pill.focus();
  const pillRing = await pill.evaluate((el) => {
    const s = getComputedStyle(el.closest("label"));
    return { style: s.outlineStyle, width: s.outlineWidth, color: s.outlineColor, offset: s.outlineOffset };
  });
  expect(pillRing.style).not.toBe("none");
  for (const view of controls.views) {
    const inputs = await viewControls(page, view);
    for (let index = 0; index < (await inputs.count()); index++) {
      const input = inputs.nth(index);
      await page.keyboard.press("Shift"); // keyboard focus, as for the pill
      await input.focus();
      const { name, focusVisible, ring } = await input.evaluate((el, [ringSource, nameSource]) => ({
        name: new Function(`return ${nameSource}`)()(el),
        focusVisible: el.matches(":focus-visible"),
        ring: new Function(`return ${ringSource}`)()(el),
      }), [ringOf.toString(), nameOf.toString()]);
      expect(focusVisible, `${name} has keyboard focus in ${label(view)}`).toBe(true);
      expect(ring, `focus ring of ${name} in ${label(view)}`).toEqual(pillRing);
    }
  }
  expect(state.errors).toEqual([]);
});

// On load every pill keeps the height of its own text (#669): a stretched
// flex line made the Mark cells as pills taller than the Detector pills. The
// one-line pills share one height, the two-line Event rows another.
test("47-CT1-6 every_pill_in_a_group_has_the_same_height @issue-669", async ({ page }) => {
  const state = await open(page);
  await showView(page, controls.views[0]);
  for (const names of controls.pill_groups) {
    const heights = [];
    for (const name of names) {
      const pills = page.getByRole("group", { name, exact: true }).locator("label");
      await expect(pills.first(), `pills in ${name}`).toBeVisible();
      for (const height of await pills.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height))) {
        heights.push({ name, height });
      }
    }
    for (const { name, height } of heights) {
      expect(Math.abs(height - heights[0].height), `${name} pill ${height} px, ${heights[0].name} ${heights[0].height} px`)
        .toBeLessThanOrEqual(controls.tolerance_px);
    }
  }
  expect(state.errors).toEqual([]);
});

test("46-483 admin_button_names_are_unchanged @issue-669", async ({ page }) => {
  const state = await open(page);
  for (const view of controls.views) {
    await showView(page, view);
    for (const name of view.buttons) {
      await expect(page.getByRole("button", { name, exact: true }), `${name} in ${label(view)}`).toHaveCount(1);
    }
  }
  expect(state.errors).toEqual([]);
});
