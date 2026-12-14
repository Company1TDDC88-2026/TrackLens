import { useEffect, useRef } from "react";
import { cellKey } from "./shared.jsx";

// The grid lies over the whole image: equal cells, row 0 at the top, column 0
// at the left, as the detector maps tracks. Each cell's button shows its mark,
// so a state does not depend on colour alone. Pressing a cell and dragging,
// with a mouse or a finger, changes every cell passed over, each once; the
// drag ends wherever the pointer is released. onCell's first is true for the
// drag's first cell and for a keyboard press.
export default function CellGrid({ label, resolution: { rows, columns }, cellStates, stateLabel, mark, onCell }) {
  const drag = useRef(null); // the keys changed by the pointer that is down
  const pressed = useRef(false); // the next click was already handled on pointerdown

  useEffect(() => {
    const end = () => {
      drag.current = null;
    };
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
    return () => {
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
    };
  }, []);

  function dragOver(row, column) {
    const key = cellKey(row, column);
    if (drag.current.has(key)) return;
    onCell(row, column, drag.current.size === 0);
    drag.current.add(key);
  }

  function press(e, row, column) {
    if (!e.isPrimary || e.button !== 0) return;
    // a touch is captured by its first cell, which would hide the others
    e.currentTarget.releasePointerCapture(e.pointerId);
    pressed.current = true;
    drag.current = new Set();
    dragOver(row, column);
  }

  // Enter and Space click with detail 0; a pointer's click follows its pointerdown
  function click(e, row, column) {
    if (e.detail === 0 || !pressed.current) onCell(row, column, true);
    pressed.current = false;
  }

  return (
    <div
      role="grid"
      aria-label={label}
      className="direction-grid"
      style={{
        gridTemplateRows: `repeat(${rows}, 1fr)`,
        gridTemplateColumns: `repeat(${columns}, 1fr)`,
      }}
    >
      {Array.from({ length: rows }, (_, row) => (
        <div role="row" key={row} className="direction-row">
          {Array.from({ length: columns }, (_, column) => {
            const state = cellStates[cellKey(row, column)];
            return (
              <div role="gridcell" key={column} className="direction-cell" data-state={state ?? "unselected"}>
                <button
                  type="button"
                  aria-label={`Row ${row + 1}, column ${column + 1}: ${state ? stateLabel(state) : "unselected"}`}
                  onPointerDown={(e) => press(e, row, column)}
                  onPointerEnter={() => drag.current && dragOver(row, column)}
                  onClick={(e) => click(e, row, column)}
                >
                  {state && mark(state)}
                </button>
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
