import { expect, test } from "@playwright/test";
import { fixture, grid, cells, installGridFixture, expectSnapshotRequested } from "../grid-helpers.js";

installGridFixture();

const resolutionValue = ({ rows, columns }) => `${rows}x${columns}`;

async function expectGeometry(page, { rows, columns }) {
  const image = page.getByRole("img", { name: "Fictional camera view", exact: true });
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((el) => ({
    complete: el.complete, width: el.naturalWidth, height: el.naturalHeight,
  }))).toEqual({ complete: true, width: fixture.image.width, height: fixture.image.height });
  // One request is the setup probe; rendering must also obtain the image from the API.
  await expectSnapshotRequested(page);
  await expect(grid(page)).toBeVisible();
  await expect(cells(page)).toHaveCount(rows * columns);
  const imageBox = await image.boundingBox();
  const gridBox = await grid(page).boundingBox();
  for (const key of ["x", "y", "width", "height"]) expect(Math.abs(gridBox[key] - imageBox[key])).toBeLessThanOrEqual(1);
  expect(Math.abs(imageBox.width / imageBox.height - fixture.image.width / fixture.image.height)).toBeLessThan(0.01);
  const boxes = await cells(page).evaluateAll((elements) => elements.map((element) => {
    const { x, y, width, height } = element.getBoundingClientRect();
    return { x, y, width, height };
  }));
  for (let index = 0; index < boxes.length; index++) {
    const box = boxes[index];
    expect(Math.abs(box.width - imageBox.width / columns)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.height - imageBox.height / rows)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.x - imageBox.x - (index % columns) * imageBox.width / columns)).toBeLessThanOrEqual(1);
    expect(Math.abs(box.y - imageBox.y - Math.floor(index / columns) * imageBox.height / rows)).toBeLessThanOrEqual(1);
  }
}

test("41-219 fictional_api_still_and_rectangular_grid_cover_the_image @issue-106", async ({ page }) => {
  await expectGeometry(page, fixture.initial_resolution);
  await page.setViewportSize(fixture.narrow_viewport);
  await expectGeometry(page, fixture.initial_resolution);
});


test("41-220 fixture_grid_resolutions_can_be_selected @issue-106", async ({ page }) => {
  const resolution = page.getByRole("combobox", { name: "Grid resolution", exact: true });
  await expect(resolution).toBeVisible();
  // Supplied rendering cases are not a production option list or default.
  for (const dimensions of fixture.resolutions) {
    await resolution.selectOption(resolutionValue(dimensions));
    await expectGeometry(page, dimensions);
  }
});
