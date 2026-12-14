import { useEffect, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { cellKey, missingRule, ruleState } from "./shared.jsx";

// zero-based cells in row-major order, the shape of a saved rule
// (docs/design/01-data-model.md)
export function selectionOf(cellStates, rows, columns) {
  const selection = { source_cells: [], destination_cells: [] };
  for (let row = 0; row < rows; row++) {
    for (let column = 0; column < columns; column++) {
      const state = cellStates[cellKey(row, column)];
      if (state) selection[state === "A" ? "source_cells" : "destination_cells"].push({ row, column });
    }
  }
  return selection;
}

// the same for a one-zone rule: Forbidden zone (ADR 0016 section 4)
const zoneOf = (key) => (cellStates, rows, columns) => {
  const cells = [];
  for (let row = 0; row < rows; row++) {
    for (let column = 0; column < columns; column++) {
      if (cellStates[cellKey(row, column)]) cells.push({ row, column });
    }
  }
  return { [key]: cells };
};
export const forbiddenOf = zoneOf("forbidden_cells");

// a saved rule's cells as "row,column" -> state
export function wrongWayCells(rule) {
  const cells = {};
  for (const { row, column } of rule.source_cells) cells[cellKey(row, column)] = "A";
  for (const { row, column } of rule.destination_cells) cells[cellKey(row, column)] = "B";
  return cells;
}

// a one-zone rule's cells, each in the same state
const zoneCells = (key, state) => (rule) =>
  Object.fromEntries((rule[key] ?? []).map(({ row, column }) => [cellKey(row, column), state]));
export const forbiddenCells = zoneCells("forbidden_cells", "forbidden");

// each grid rule's state in the Event list (#697): Wrong way needs A and B
// cells, Forbidden zone a cell. Tailgating's is in Tailgating.jsx.
export const wrongWayState = (rule) => ruleState(rule, (saved) => saved.source_cells.length > 0 && saved.destination_cells.length > 0);
export const forbiddenState = (rule) => ruleState(rule, (saved) => saved.forbidden_cells.length > 0);
// One grid editor's rule: its resolution, cells, read and save. A reply for
// another camera, or after leaving the page, is ignored; a save's answer only
// counts if nothing changed since. A 422 shows the API's messages (#272).
// dirty: edited since the saved rule was read or saved (#347). stored: the
// camera has a saved configuration of this type, so it can be deleted (#410).
// enabled: the rule's Enabled choice, which only Tailgating shows (#513); cell
// and resolution edits leave it as it is. A save sent with a version that was
// changed elsewhere is the API's 409 (#855). values: a rule's other fields as
// typed strings, from valuesOf(rule) or valuesOf(null), which only Tailgating
// has (its passage intervals, #856).
const noValues = () => ({});

export function useGridRule(cameraId, type, loadSavedRule, gridResolution, cellsOf, valuesOf = noValues) {
  const [configuration, setConfiguration] = useState(null); // backend values, independent of the draft
  const [resolution, setResolution] = useState(gridResolution);
  const [cellStates, setCellStates] = useState({}); // "row,column" -> state
  const [enabled, setEnabledState] = useState(false);
  const [values, setValues] = useState(() => valuesOf(null));
  const [save, setSave] = useState(null); // null | saving | saved | deleting | deleted | {failed} | {deleteFailed}
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready"); // loading | ready | {failed}
  const [dirty, setDirty] = useState(false);
  const edits = useRef(0);

  // the editor showing a rule, or the default grid with no cells for none
  function show(rule) {
    setResolution(rule?.grid_resolution ?? gridResolution);
    setCellStates(rule ? cellsOf(rule) : {});
    setEnabledState(rule?.enabled === true);
    setValues(valuesOf(rule));
    setDirty(false);
  }

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setLoaded("loading");
    get(`/cameras/${cameraId}/rules/${type}`).then(
      (rule) => {
        if (!current) return;
        setConfiguration(rule);
        show(rule);
        setLoaded("ready");
      },
      (error) => {
        if (current) setLoaded(missingRule(error) ? "ready" : { failed: error.message });
      },
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, cameraId, type, cellsOf, valuesOf, gridResolution]);

  function edited() {
    edits.current += 1;
    setSave(null);
    setDirty(true);
  }

  function setCells(next) {
    setCellStates(next);
    edited();
  }

  function setEnabled(next) {
    setEnabledState(next);
    edited();
  }

  function setValue(name, value) {
    setValues((current) => ({ ...current, [name]: value }));
    edited();
  }

  function changeResolution(next) {
    setResolution(next);
    setCellStates({});
    edited();
  }

  async function saveRule(path, body) {
    const edit = edits.current;
    setSave("saving");
    try {
      const saved = await put(path, body);
      setConfiguration(saved);
      if (edits.current === edit) {
        setSave("saved");
        setDirty(false);
      }
    } catch (error) {
      const messages = Object.values(messagesOf(error.body));
      const failed = error.status === 409 ? "the rule was changed elsewhere since it was loaded."
        : messages.length ? messages.join(" ") : error.message;
      if (edits.current === edit) setSave({ failed });
    }
  }

  // no new read: a deleted type has nothing saved, so the editor shows the
  // default grid with no cells. Answers null, or why it failed (#671).
  async function deleteRule() {
    const edit = edits.current;
    setSave("deleting");
    try {
      await del(`/cameras/${cameraId}/rules/${type}`);
      setConfiguration(null);
      if (edits.current === edit) {
        show(null);
        setSave("deleted");
      }
      return null;
    } catch (error) {
      if (edits.current === edit) setSave({ deleteFailed: error.message });
      return error.message;
    }
  }

  // unsaved edits discarded: the last saved rule again, no new read (#673)
  function discard() {
    edits.current += 1;
    show(configuration);
    setSave(null);
  }

  return {
    configuration, resolution, cellStates, enabled, values, save, loaded, dirty, stored: configuration !== null,
    setCells, setEnabled, setValue, changeResolution, saveRule, deleteRule, discard,
  };
}
