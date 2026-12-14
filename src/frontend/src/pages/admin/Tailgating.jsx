import { useId } from "react";
import { DECIMAL, Info, ruleState } from "./shared.jsx";
import { selectionOf, useGridRule, wrongWayCells } from "./useGridRule.js";

// Tailgating as a passage from source cells (A) to destination cells (B),
// followed by another passage within min_delta and max_delta (FR-132, #855;
// ADR 0016 and ADR 0019, updates of 2026-11-16). The cells are marked as for
// Wrong way, and the rule keeps its Enabled choice (FR-134). GET and PUT
// /cameras/{id}/rules/tailgating carry the grid resolution, both cell lists,
// the deltas, Enabled and the version (#850); a 404, also for a sprint 3 file
// (FR-285), opens an empty grid. The operator sets the deltas in seconds
// (FR-133, #856).

// the state in the Event list (#697): an incomplete saved configuration is not
// loaded, and enabled without both A and B cells has no area
export function tailgatingState(rule) {
  const { configuration: saved, loaded } = rule;
  if (loaded !== "ready" || !saved) return ruleState(rule);
  const complete = Array.isArray(saved.source_cells) && Array.isArray(saved.destination_cells)
    && Number.isFinite(saved.min_delta) && Number.isFinite(saved.max_delta) && typeof saved.enabled === "boolean";
  if (!complete) return "Not loaded";
  if (saved.enabled && !(saved.source_cells.length && saved.destination_cells.length)) return "Enabled, no area";
  return saved.enabled ? "Enabled" : "Disabled";
}

// a saved rule's A and B cells; an incomplete file shows none (it is Not loaded)
const tailgatingCells = ({ source_cells = [], destination_cells = [] }) => wrongWayCells({ source_cells, destination_cells });

// The passage intervals (FR-133, #856). The labels and help texts are those of
// config/defaults/tailgating.json, which the frontend build cannot read; the
// Playwright spec compares them with the file. The limits, 0 <= min_delta <=
// max_delta <= 60 s, were decided on 2026-11-17. The values are kept as typed
// strings; null is text the number field could not read.
const INTERVALS = [
  {
    field: "min_delta",
    label: "Minimum time between passages (s)",
    help: "The shortest time, in seconds, from one person's passage from A to B to the next person's passage that counts as tailgating. From 0 to 60.",
  },
  {
    field: "max_delta",
    label: "Maximum time between passages (s)",
    help: "The longest time, in seconds, from one person's passage from A to B to the next person's passage that counts as tailgating. At least the minimum and at most 60.",
  },
];
const MAX_INTERVAL = 60;
const intervalsOf = (rule) => ({ min_delta: String(rule?.min_delta ?? ""), max_delta: String(rule?.max_delta ?? "") });
const inRange = (value) => value !== null && DECIMAL.test(value) && Number(value) <= MAX_INTERVAL;

// field -> message, checked as the operator types
function intervalErrors({ min_delta: min, max_delta: max }) {
  const errors = {};
  for (const [field, value] of [["min_delta", min], ["max_delta", max]]) {
    if (!inRange(value)) errors[field] = `Enter a number of seconds from 0 to ${MAX_INTERVAL}.`;
  }
  if (!Object.keys(errors).length && Number(min) > Number(max)) {
    errors.min_delta = `The minimum must not be above the maximum (${max} s).`;
  }
  return errors;
}

// The grid rule with Save off until A and B each have a cell and both
// intervals are valid. Save sends the cells with the loaded version, so a
// change made elsewhere is the API's 409.
export function useTailgatingRule(cameraId, loadSavedRule, gridResolution) {
  const rule = useGridRule(cameraId, "tailgating", loadSavedRule, gridResolution, tailgatingCells, intervalsOf);
  const states = Object.values(rule.cellStates);
  const { rows, columns } = rule.resolution;
  const errors = intervalErrors(rule.values);
  return {
    ...rule,
    errors,
    complete: states.includes("A") && states.includes("B") && !Object.keys(errors).length,
    saveRule: () => rule.saveRule(`/cameras/${cameraId}/rules/tailgating`, {
      version: rule.configuration?.version,
      grid_resolution: { rows, columns },
      ...selectionOf(rule.cellStates, rows, columns),
      min_delta: Number(rule.values.min_delta),
      max_delta: Number(rule.values.max_delta),
      enabled: rule.enabled,
    }),
  };
}

// The heading, the explanation, Enabled and the intervals; the grid, Mark
// cells as and the actions are the grid editors' own, as for Wrong way. Each
// interval's help is beneath it and its error after that, both in its
// description. Errors are shown once there is an unsaved edit, so an empty
// editor (a 404) opens without them; Save stays off either way.
export function TailgatingSettings({ rule, info, onInfo }) {
  const id = useId();
  const { values } = rule;
  const errors = rule.dirty ? rule.errors : {};
  return (
    <>
      <h3>Tailgating configuration</h3>
      {rule.loaded === "loading" ? (
        <p className="muted">Loading tailgating rule…</p>
      ) : (
        !rule.loaded.failed && (
          <>
            <p>Mark where a passage starts (A) and where it ends (B).</p>
            <div className="admin-info-row">
              <label htmlFor={id}>
                <input id={id} type="checkbox" checked={rule.enabled} onChange={(e) => rule.setEnabled(e.target.checked)} />
                Enabled
              </label>
              <Info name="Enabled" info={info} onInfo={onInfo} />
            </div>
            <div className="admin-time">
              {INTERVALS.map(({ field, label, help }) => (
                <div key={field}>
                  <label htmlFor={`${id}-${field}`}>{label}</label>
                  <input
                    id={`${id}-${field}`}
                    type="number"
                    value={values[field] ?? ""}
                    min={0}
                    max={MAX_INTERVAL}
                    step="any"
                    aria-invalid={errors[field] ? true : undefined}
                    aria-describedby={[`${id}-${field}-help`, errors[field] && `${id}-${field}-invalid`].filter(Boolean).join(" ")}
                    onChange={(e) => rule.setValue(field, e.target.validity.badInput ? null : e.target.value)}
                  />
                  <small id={`${id}-${field}-help`} className="muted">
                    {help}
                  </small>
                  {errors[field] && (
                    <small id={`${id}-${field}-invalid`} className="admin-failed">
                      {errors[field]}
                    </small>
                  )}
                </div>
              ))}
            </div>
          </>
        )
      )}
    </>
  );
}
