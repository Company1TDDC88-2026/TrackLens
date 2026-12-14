import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import Admin from "../../../../src/frontend/src/pages/Admin.jsx";
import CellGrid from "../../../../src/frontend/src/pages/admin/CellGrid.jsx";
import fixture from "../../../data/mocks_data/ui/camera-still.json";

const optionValue = ({ rows, columns }) => `${rows}x${columns}`;

test("42-142 Admin offers the agreed options and default @issue-106", () => {
  render(<Admin />);
  const select = screen.getByRole("combobox", { name: "Grid resolution" });
  expect(Array.from(select.options, (option) => option.value)).toEqual(fixture.resolutions.map(optionValue));
  expect(select.value).toBe(optionValue(fixture.default_resolution));
});

test.each(fixture.resolutions.map((resolution) => [optionValue(resolution), resolution]))(
  "42-142 CellGrid renders and indexes the %s grid @issue-106",
  (_label, resolution) => {
    const { rows, columns } = resolution;
    const onCell = vi.fn();
    const { rerender } = render(
      <CellGrid label="Direction grid" resolution={resolution} cellStates={{}} onCell={onCell} />,
    );
    const grid = within(screen.getByRole("grid", { name: "Direction grid" }));
    const gridRows = grid.getAllByRole("row");
    expect(gridRows).toHaveLength(rows);
    for (const row of gridRows) expect(within(row).getAllByRole("gridcell")).toHaveLength(columns);
    const corner = within(gridRows.at(-1)).getAllByRole("button").at(-1);
    expect(corner.getAttribute("aria-label")).toBe(`Row ${rows}, column ${columns}: unselected`);
    fireEvent.click(corner);
    expect(onCell).toHaveBeenCalledExactlyOnceWith(rows - 1, columns - 1, true);
    rerender(
      <CellGrid label="Direction grid" resolution={resolution} cellStates={{ [`${rows - 1},${columns - 1}`]: "B" }}
        stateLabel={() => "destination"} mark={(state) => state} onCell={onCell} />,
    );
    expect(corner.textContent).toBe("B");
    expect(corner.getAttribute("aria-label")).toBe(`Row ${rows}, column ${columns}: destination`);
  },
);
