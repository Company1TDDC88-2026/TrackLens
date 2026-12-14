import SharedInfo, { infoId } from "../../components/Info.jsx";

export const EVENTS = [
  { value: "wrong_direction", label: "Wrong way", detectors: ["rule", "statistical"] },
  { value: "forbidden_zone", label: "Forbidden zone", detectors: ["rule"] },
  { value: "long_dwell", label: "Long dwell", detectors: ["rule", "statistical"] },
  { value: "tailgating", label: "Tailgating", detectors: ["rule"] },
  { value: "man_down", label: "Man down", detectors: ["rule"] },
  { value: "gathering", label: "Gathering", detectors: ["statistical"] },
  { value: "high_speed", label: "High speed", detectors: ["rule", "statistical"] },
  { value: "vehicle_exit_entry", label: "Vehicle exit and entry", detectors: ["rule"] },
  { value: "bag_handover", label: "Bag handover", detectors: ["rule"] },
  { value: "sudden_scatter", label: "Sudden scatter", detectors: ["statistical"] },
  { value: "overcrowding", label: "Overcrowding", detectors: ["statistical"] },
  { value: "camera_obstruction", label: "Camera obstruction", detectors: ["statistical"] },
  { value: "dead_zone", label: "Dead Zone", detectors: ["statistical"] },
  { value: "blocked_view", label: "Blocked camera view", detectors: ["rule"] },
];

export const DETECTORS = { rule: "Rule-based", statistical: "Statistical" };
export const RESOLUTIONS = [
  { rows: 6, columns: 8 },
  { rows: 12, columns: 16 },
  { rows: 24, columns: 32 },
];

// what each (i) explains, one per heading (#424)
export const INFO = {
  Event: (
    <>
      <strong>Wrong way:</strong> someone moves from an A (start) cell to a B (end) cell.{" "}
      <strong>Forbidden zone:</strong> someone is in a marked cell.{" "}
      <strong>Long dwell:</strong> someone stays in the camera view longer than the limit.{" "}
      <strong>Tailgating:</strong> someone passes from an A (start) cell to a B (end) cell and another person follows within the set interval.
      {" "}<strong>Gathering:</strong> a group of people stays together that is unusually large for this camera and hour.{" "}
      <strong>High speed:</strong> a person or vehicle moves faster than its configured limit or statistical threshold. Its state covers both detection methods.{" "}
      <strong>Vehicle exit and entry:</strong> a person gets out of or into a stopped vehicle. It is off until you enable it for this camera.{" "}
      <strong>Bag handover:</strong> a person receives a bag from another person. It is off until you enable it for this camera.{" "}
      <strong>Sudden scatter:</strong> several people speed up away from a common point, more than is usual for this camera and hour. It is off until you enable it for this camera.{" "}
      <strong>Camera obstruction:</strong> this camera's activity stops unexpectedly.{" "}
      <strong>Blocked camera view:</strong> the view stays visibly blocked for the configured duration.{" "}
      Beside each event is its saved rule-based rule's state for this camera, also while Statistical is selected.
    </>
  ),
  "Bag handover enabled": "Turns Bag handover detection on or off for this camera. While it is off, no new Bag handover events are raised for this camera.",
  Detector: (
    <>
      <strong>Rule-based:</strong> raises an event when the rule you draw or enter here is broken.{" "}
      <strong>Statistical:</strong> learns what is normal for this camera at each hour and raises an event when
      something is rare. Both detectors always run; this choice only selects which settings you edit.
    </>
  ),
  "Mark cells as": "A marks where a passage starts, B where it ends, and Clear removes a mark. Click a cell or drag over several cells.",
  "Grid resolution": "How finely the image is divided into cells. Changing it clears the marked cells.",
  "Long dwell time": "The longest time anyone may stay anywhere in the camera view: from 1 second to 10 minutes.",
  Enabled:
    "Turns tailgating detection on or off for this camera. Turning it off keeps the marked A and B cells, so it can be turned on again without marking the cells anew.",
  // Man down (FR-153, #517): a distinct lookup key, since the Enabled
  // checkbox's accessible name ("About Enabled") is shared with Tailgating's
  // above; Info's textKey parameter looks this up while name keeps the label.
  "Man down enabled":
    "Turns Man down detection on or off for this camera. While it is off, no new Man down events are raised for this camera.",
  "Lying confirmation duration":
    "How long, in seconds, a person who was standing must stay lying before a Man down event is raised. A higher value gives fewer false alarms from someone bending or sitting down briefly, but a later alert. A lower value alerts sooner but more often by mistake.",
  "Upright ratio threshold":
    "The height divided by the width of the person's box, with no unit. A person counts as standing when the ratio is at or above this value. A higher value means fewer postures count as standing, so fewer Man down events are possible. Must be higher than the lying ratio threshold.",
  "Lying ratio threshold":
    "The height divided by the width of the person's box, with no unit. A person counts as lying when the ratio is at or below this value. A higher value means more postures count as lying, which gives more events and more false alarms. Must be lower than the upright ratio threshold.",
  "Upright confirmation duration":
    "How long, in seconds, a person must be seen standing before a later fall can raise a Man down event. A higher value gives fewer events for people who are already lying or crouching when they appear, but a fall shortly after someone appears may be missed.",
  // Vehicle exit and entry (FR-363, #1110): its own key, as Man down's
  "Vehicle exit and entry enabled":
    "Turns vehicle exit and entry detection on or off for this camera. While it is off, no Vehicle exit or Vehicle entry events are raised for this camera.",
  // Overcrowding (FR-260, #1146): its own key, as Vehicle exit and entry's
  "Overcrowding enabled":
    "Turns Overcrowding events on or off for this camera. While they are off, no Overcrowding events are raised for this camera, but its baseline keeps learning, so it is ready when you turn them on again.",
  // Dead Zone (FR-294, #1181): its own key, as Overcrowding's
  "Dead Zone enabled":
    "Turns Dead Zone events on or off for this camera. While they are off, no Dead Zone events are raised for this camera, but its baseline keeps learning, so it is ready when you turn them on again.",
};

export const missingRule = (error) => error.status === 404 && error.body?.error === "rule_not_found";

export const cellKey = (row, column) => `${row},${column}`;
export const DECIMAL = /^\d*\.?\d+$|^\d+\.$/;

// Save rule and Delete rule share one status line
export const busy = (save) => save === "saving" || save === "deleting";
export const deleteOff = ({ save, loaded, stored }) => !stored || loaded !== "ready" || busy(save);
export const failed = (save) => save?.failed || save?.deleteFailed;

// An Event row's state (#697, FR-115): the saved rule-based rule, never the
// draft. A read failure is never shown as Disabled or Not configured; its
// reason stays in the editor's alert. isEnabled reads a saved configuration.
export function ruleState({ configuration, loaded }, isEnabled) {
  if (loaded === "loading") return "Loading…";
  if (loaded.failed) return "Not loaded";
  if (!configuration) return "Not configured";
  return isEnabled(configuration) ? "Enabled" : "Disabled";
}

export function DeleteStatus({ save }) {
  return (
    <>
      {save === "deleting" && "Deleting…"}
      {save === "deleted" && "Rule deleted."}
      {save?.deleteFailed && `Rule not deleted: ${save.deleteFailed}`}
    </>
  );
}

// Admin's (i) with its text from INFO; textKey looks up a text whose label
// is shared with another (i).
export function Info({ name, textKey = name, info, onInfo }) {
  return <SharedInfo name={name} text={INFO[textKey]} info={info} onInfo={onInfo} />;
}

// Pills under a heading with its (i). The heading alone names the group, not
// "Event About Event".
export function InfoFieldset({ name, info, onInfo, className = "", children }) {
  const legendId = `${infoId(name)}-legend`;
  return (
    <fieldset className={`admin-pills ${className}`.trim()} aria-labelledby={legendId}>
      <legend>
        <span id={legendId}>{name}</span>
        <Info name={name} info={info} onInfo={onInfo} />
      </legend>
      {children}
    </fieldset>
  );
}
