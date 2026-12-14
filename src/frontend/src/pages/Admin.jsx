import { useEffect, useId, useRef, useState } from "react";
import { API, get, postImage } from "../api.js";
import placeholderImage from "../camera-placeholder.svg";
import StatisticsSettings from "./StatisticsSettings.jsx";
import { BagHandoverSettings, bagHandoverState, useBagHandoverRule } from "./admin/BagHandover.jsx";
import { BlockedViewSettings, blockedViewState, useBlockedView } from "./admin/BlockedView.jsx";
import CellGrid from "./admin/CellGrid.jsx";
import Compass from "./admin/Compass.jsx";
import ConfirmDialog from "./admin/ConfirmDialog.jsx";
import { HighSpeedEditor, highSpeedState, useHighSpeedBaselines, useHighSpeedRule } from "./admin/HighSpeed.jsx";
import { LongDwellEditor, longDwellState, useLongDwellRule } from "./admin/LongDwell.jsx";
import { ManDownSettings, manDownState, useManDownRule } from "./admin/ManDown.jsx";
import { busy, cellKey, deleteOff, DeleteStatus, DETECTORS, EVENTS, failed, Info, InfoFieldset, RESOLUTIONS } from "./admin/shared.jsx";
import { TailgatingSettings, tailgatingState, useTailgatingRule } from "./admin/Tailgating.jsx";
import GatheringSettings, { GatheringRadius, gatheringState, useGathering } from "./admin/Gathering.jsx";
import { useVehicleExitEntryRule, VehicleExitEntrySettings, vehicleExitEntryState } from "./admin/VehicleExitEntry.jsx";
import { SuddenScatterSettings, suddenScatterState, useSuddenScatter } from "./admin/SuddenScatter.jsx";
import { OvercrowdingSettings, overcrowdingState, useOvercrowdingRule } from "./admin/Overcrowding.jsx";
import { CameraObstructionSettings, cameraObstructionState, useCameraObstruction } from "./admin/CameraObstruction.jsx";
import { DeadZoneSettings, deadZoneState, useDeadZoneRule } from "./admin/DeadZone.jsx";
import {
  forbiddenCells,
  forbiddenOf,
  forbiddenState,
  selectionOf,
  useGridRule,
  wrongWayCells,
  wrongWayState,
} from "./admin/useGridRule.js";

// The image is the camera's saved still from the Query API (AD-15); Take new
// still replaces it with the first frame of the newest buffered video. Without
// a still, or with the API offline, a placeholder takes its place under the
// grid, so the editor stays usable. The grid
// sizes are the agreed presets, the first being the default (#106). A
// resolution change clears the shown editor's selection; with cells selected
// it asks first, and Cancel keeps the resolution and the cells (FR-104,
// #274). With loadSavedRule, opening the page reads the camera's saved
// rules from GET /cameras/{id}/rules/{type} (ADR 0016) and shows them for
// editing (FR-027); nothing saved (404) leaves the default grid. A failed
// read disables that editor's Save rule, so an empty draft cannot replace the
// saved rule. Save rule sends the shown grid to PUT /cameras/{id}/rules/{type}
// (ADR 0016 section 4; Forbidden zone #272, Wrong way #386); empty cells save
// a disabled rule (FR-105), and an invalid selection is the API's 422 (FR-106).
// Delete rule asks first, then sends DELETE /cameras/{id}/rules/{type} (ADR
// 0016 section 4) for the shown type only and empties its editor (FR-108). It
// is off while nothing is saved, while the saved rule loads or failed to load,
// and while a save or delete runs. Published events stay (section 6).
// Clear grid asks first, then empties the shown grid only, as unsaved edits;
// the saved rule changes only on Save rule (#425). It is off while the shown
// grid has no marked cells.
// Tailgating marks source (A) and destination (B) cells as Wrong way does,
// with an Enabled choice (FR-132, FR-134, #855); its rule and settings are in
// admin/Tailgating.jsx. Save rule is off until A and B each have a cell. It
// has no Delete rule.
// Tailgating is rule-based only: Statistical Tailgating was removed with
// US-021 (#1292). Until a camera's tailgating rule is read, it shows Loading…
// or that it is not loaded, and no cells; a 404 for the rule is no rule, an
// empty grid (#521, #636).
// An (i) beside Event, Detector, Mark cells as, Grid resolution, the Long
// dwell time and Tailgating's Enabled explains that setting on the page (#424,
// #513).
// Man down edits Enabled, the lying confirmation duration and, under Advanced
// settings, the ratio thresholds and the upright confirmation duration
// (FR-146 to FR-148, #511). It reads GET /cameras/{id}/rules/man_down and
// Save rule sends them to PUT /cameras/{id}/rules/man_down, showing Saving…,
// Rule saved. or Rule not saved and each field's error from the service
// (FR-149 to FR-152, #514). It has no Delete rule. Until a camera's settings
// are read it shows Loading… or that they are not available, and no form
// (FR-144, #515).
//
// The administrator first picks an event and then Rule-based or Statistical
// (decided in #269). The choice only selects which settings are edited; both
// detectors keep running. Statistical shows the camera's statistical settings
// for Wrong way and Long dwell; Forbidden zone is rule-based only. Admin
// shows only applied settings (#673): each editor opens with its saved
// settings (FR-103), and its unsaved edits exist only while it is shown, with
// a line naming its save button. Choosing another event or detector then asks
// first; Discard resets the editor to its saved settings, Cancel keeps it and
// both choices. Leaving the page with unsaved edits asks through the browser.
// Rule-based Long dwell edits one limit for the whole view in
// whole minutes and seconds, saved as max_seconds to PUT
// /cameras/{id}/rules/long_dwell (ADR 0016, #273).
// The layout follows the configuration design draft: the camera on the left,
// the choice and the settings in a panel on the right. Each editor's actions
// and status are the last row of the panel, so Save stays in one place; under
// the image there is only Take new still (#668).
// Each Event row shows its saved rule-based state for the camera (#697,
// FR-115), from the reads above and successful saves and deletes only; each
// event supplies its state from its own module.
const MODES = [
  { value: "A", label: "A (start)" },
  { value: "B", label: "B (end)" },
  { value: "clear", label: "Clear" },
];

const resolutionValue = ({ rows, columns }) => `${rows}x${columns}`;

// One camera's settings. The page renders it again for each chosen camera, so
// nothing of one camera stays for the next; only the chosen event and detector
// stay (#513). With unsaved edits, choosing another camera asks first;
// Cancel keeps the camera and the edits.
function CameraConfig({
  cameraId,
  eventType,
  setEventType,
  detector,
  setDetector,
  manDownAdvanced,
  setManDownAdvanced,
  statisticsAdvanced,
  setStatisticsAdvanced,
  cameras, // the camera choice; absent in the grid harness
  camerasFailed, // why the camera list is missing
  onCamera,
  imageSrc = `${API}/cameras/${cameraId}/snapshot`,
  imageAlt = `Camera ${cameraId} still`,
  gridResolution = RESOLUTIONS[0],
  gridResolutions = RESOLUTIONS,
  onSelectionChange,
  loadSavedRule = false, // off for the grid harness, which allows only the still
}) {
  const [image, setImage] = useState("loading"); // loading | loaded | failed
  const [taken, setTaken] = useState(null); // object URL of a still taken on this page
  const [missing, setMissing] = useState(false); // no still could be loaded: show the placeholder
  const [still, setStill] = useState(null); // null | taking | {failed}
  const [flagged, setFlagged] = useState([]); // the Wrong way chart's flagged bins, drawn on the still (#677)
  const [k, setK] = useState(null); // the statistics' bin count, for the dial on the still (#1162)
  const [gatheringRadius, setGatheringRadius] = useState(null); // Gathering's draft radius, drawn on the still (#1005)
  const [mode, setMode] = useState("A");
  const [pendingResolution, setPendingResolution] = useState(null); // asked about (FR-104)
  const [pendingCamera, setPendingCamera] = useState(null); // asked about (#347)
  const [pendingChoice, setPendingChoice] = useState(null); // {eventType, detector} asked about (#673)
  const [statisticsDirty, setStatisticsDirty] = useState(false); // StatisticsSettings' unsaved edits (#673)
  const [pendingDelete, setPendingDelete] = useState(false); // asked about (#410)
  const [pendingClear, setPendingClear] = useState(false); // asked about (#425)
  const [pendingClearAll, setPendingClearAll] = useState(false); // asked about (#671)
  const [clearedAll, setClearedAll] = useState(null); // null | cleared | {failed}
  const [info, setInfo] = useState(null); // the open (i) explanation (#424)
  const wrongWay = useGridRule(cameraId, "wrong_direction", loadSavedRule, gridResolution, wrongWayCells);
  const forbiddenZone = useGridRule(cameraId, "forbidden_zone", loadSavedRule, gridResolution, forbiddenCells);
  const tailgatingRule = useTailgatingRule(cameraId, loadSavedRule, gridResolution);
  const longDwell = useLongDwellRule(cameraId, loadSavedRule);
  const manDown = useManDownRule(cameraId, loadSavedRule);
  const gathering = useGathering(cameraId, loadSavedRule);
  const highSpeedShown = eventType === "high_speed";
  const highSpeed = useHighSpeedRule(cameraId, loadSavedRule, highSpeedShown);
  const highSpeedBaselines = useHighSpeedBaselines(cameraId, highSpeedShown && loadSavedRule);
  const vehicleExitEntry = useVehicleExitEntryRule(cameraId, loadSavedRule);
  const bagHandover = useBagHandoverRule(cameraId, loadSavedRule);
  const suddenScatter = useSuddenScatter(cameraId, loadSavedRule);
  const scatterShown = eventType === "sudden_scatter"; // its own editor, as High speed's (#1143)
  const overcrowding = useOvercrowdingRule(cameraId, loadSavedRule);
  const overcrowdingShown = eventType === "overcrowding"; // its own editor, as Sudden scatter's (#1146)
  const cameraObstruction = useCameraObstruction(cameraId, loadSavedRule);
  const obstructionShown = eventType === "camera_obstruction"; // its own editor, as Sudden scatter's (#1166)
  const deadZone = useDeadZoneRule(cameraId, loadSavedRule);
  const deadZoneShown = eventType === "dead_zone"; // its own editor, as Overcrowding's (#1181)
  const blockedView = useBlockedView(cameraId, loadSavedRule);
  const blockedViewShown = eventType === "blocked_view";
  // nothing is read in the grid harness, so it shows no states
  const states = loadSavedRule && {
    wrong_direction: wrongWayState(wrongWay),
    forbidden_zone: forbiddenState(forbiddenZone),
    long_dwell: longDwellState(longDwell),
    tailgating: tailgatingState(tailgatingRule),
    man_down: manDownState(manDown),
    gathering: gatheringState(gathering),
    high_speed: highSpeedState(highSpeed),
    vehicle_exit_entry: vehicleExitEntryState(vehicleExitEntry),
    bag_handover: bagHandoverState(bagHandover),
    sudden_scatter: suddenScatterState(suddenScatter),
    overcrowding: overcrowdingState(overcrowding),
    camera_obstruction: cameraObstructionState(cameraObstruction),
    dead_zone: deadZoneState(deadZone),
    blocked_view: blockedViewState(blockedView),
  };
  // the rules Clear all rules deletes (#671); off while any loads, saves or
  // deletes
  const rulesOf = {
    wrong_direction: wrongWay,
    forbidden_zone: forbiddenZone,
    long_dwell: longDwell,
    tailgating: tailgatingRule,
    man_down: manDown,
    high_speed: highSpeed,
    vehicle_exit_entry: vehicleExitEntry,
    bag_handover: bagHandover,
    sudden_scatter: suddenScatter,
    overcrowding: overcrowding,
    camera_obstruction: cameraObstruction,
    dead_zone: deadZone,
    blocked_view: blockedView,
  };
  const clearAllOff = Object.values(rulesOf).some((rule) => rule.loaded === "loading" || busy(rule.save));
  const eventName = useId();
  const detectorName = useId();
  const detectors = EVENTS.find((e) => e.value === eventType).detectors;
  const statistical = detector === "statistical";
  const forbidden = eventType === "forbidden_zone";
  const tailgating = eventType === "tailgating"; // A and B too, with no Delete rule
  const zone = forbidden; // a single-zone grid, not A and B
  const dwell = eventType === "long_dwell" && !statistical; // no grid
  const manDownShown = eventType === "man_down"; // no grid, its own Save rule
  const vehicleExitEntryShown = eventType === "vehicle_exit_entry"; // as Man down (#1110)
  const bagHandoverShown = eventType === "bag_handover";
  const noGrid = dwell || manDownShown || vehicleExitEntryShown || bagHandoverShown;
  const editor = forbidden ? forbiddenZone : tailgating ? tailgatingRule : wrongWay; // the grid shown
  const shownRule = dwell ? longDwell : manDownShown ? manDown : vehicleExitEntryShown ? vehicleExitEntry : bagHandoverShown ? bagHandover : editor;
  // the shown editor's unsaved edits; StatisticsSettings resets its own draft
  const shownDirty = statistical ? statisticsDirty : shownRule.dirty;
  const activeDirty = highSpeedShown ? highSpeed.dirty : shownDirty;
  const unsaved = statisticsDirty || Object.values(rulesOf).some((rule) => rule.dirty);
  const { resolution, cellStates, save, loaded } = editor;
  const resolutionId = useId();
  const cameraChoiceId = useId();
  const modeName = useId();
  const { rows, columns } = resolution;
  const placeholder = !taken && missing;
  const src = taken ?? (placeholder ? placeholderImage : imageSrc);
  // a saved resolution outside the presets is still offered, so it can be shown
  const resolutions = gridResolutions.some((r) => resolutionValue(r) === resolutionValue(resolution))
    ? gridResolutions
    : [...gridResolutions, resolution];

  // free a replaced or unmounted still's memory
  useEffect(() => () => taken && URL.revokeObjectURL(taken), [taken]);

  // the browser asks before a reload or a closed tab loses unsaved edits
  useEffect(() => {
    if (!unsaved) return;
    const warn = (event) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  // the selection stays: cells are image positions, not image content
  async function takeStill() {
    setStill("taking");
    try {
      const blob = await postImage(`/cameras/${cameraId}/snapshot`);
      setImage("loading");
      setTaken(URL.createObjectURL(blob));
      setStill(null);
    } catch (error) {
      setStill({ failed: error.message });
    }
  }

  // a still that cannot be loaded falls back to the placeholder; only the
  // placeholder itself failing leaves no image
  function imageFailed() {
    if (placeholder) {
      setImage("failed");
    } else {
      setTaken(null);
      setMissing(true);
    }
  }

  // with cells selected the new resolution waits for the dialog; the select is
  // controlled, so it shows the old resolution until then
  function changeResolution(value) {
    const next = resolutions.find((r) => resolutionValue(r) === value);
    if (Object.keys(cellStates).length > 0) setPendingResolution(next);
    else applyResolution(next);
  }

  function applyResolution(next) {
    setPendingResolution(null);
    editor.changeResolution(next);
    if (!zone) onSelectionChange?.({ source_cells: [], destination_cells: [] });
  }

  function chooseCamera(value) {
    const next = Number(value);
    if (unsaved) setPendingCamera(next);
    else onCamera(next);
  }

  // the cells with this drag's edits: a drag can change several cells before
  // React renders again
  const cellsNow = useRef(cellStates);
  cellsNow.current = cellStates;
  const marking = useRef(true); // the drag marks, or clears, the zone's cells

  function setCells(rule, next) {
    cellsNow.current = next;
    rule.setCells(next);
  }

  function markCell(row, column) {
    const next = { ...cellsNow.current };
    if (mode === "clear") delete next[cellKey(row, column)];
    else next[cellKey(row, column)] = mode;
    setCells(editor, next);
    onSelectionChange?.(selectionOf(next, rows, columns));
  }

  // a click toggles a Forbidden Cell; any cells, adjacent or not. A drag does
  // to every cell what its first cell's toggle did.
  const toggleZone = (rule, state) => (row, column, first) => {
    const next = { ...cellsNow.current };
    if (first) marking.current = !next[cellKey(row, column)];
    if (marking.current) next[cellKey(row, column)] = state;
    else delete next[cellKey(row, column)];
    setCells(rule, next);
  };

  function clearGrid() {
    setPendingClear(false);
    setCells(editor, {});
    if (!zone) onSelectionChange?.({ source_cells: [], destination_cells: [] });
  }

  // all deletes are sent even if one fails; each rule resets its own editor, and
  // a failed one keeps its saved values (#671)
  async function clearAllRules() {
    setPendingClearAll(false);
    setClearedAll(null);
    const answers = await Promise.all(Object.entries(rulesOf).map(async ([type, rule]) => [type, await rule.deleteRule()]));
    const failures = answers
      .filter(([, message]) => message)
      .map(([type, message]) => `${EVENTS.find((e) => e.value === type).label} (${message})`);
    setClearedAll(failures.length ? { failed: failures.join("; ") } : "cleared");
  }

  // with unsaved edits in the shown editor the choice waits for the dialog;
  // the radios are controlled, so they show the old choice until then
  function choose(next) {
    if (blockedViewShown && blockedView.dirty) {
      setPendingChoice(next);
      return;
    }
    if (activeDirty) setPendingChoice(next);
    else applyChoice(next);
  }

  function applyChoice(next) {
    setPendingChoice(null);
    setEventType(next.eventType);
    const offered = EVENTS.find((e) => e.value === next.eventType).detectors;
    setDetector(offered.includes(next.detector) ? next.detector : offered[0]);
  }

  // StatisticsSettings needs no call: leaving it, or its other detector,
  // resets its draft
  function discardChoice() {
    if (blockedViewShown) {
      blockedView.discard();
      applyChoice(pendingChoice);
      return;
    }
    if (highSpeedShown) highSpeed.discard();
    else if (!statistical) shownRule.discard();
    applyChoice(pendingChoice);
  }

  function saveRule() {
    const grid_resolution = { rows, columns };
    if (forbidden) {
      forbiddenZone.saveRule(`/cameras/${cameraId}/rules/forbidden_zone`, {
        grid_resolution,
        ...forbiddenOf(cellStates, rows, columns),
      });
    } else if (tailgating) {
      tailgatingRule.saveRule();
    } else {
      wrongWay.saveRule(`/cameras/${cameraId}/rules/wrong_direction`, {
        grid_resolution,
        ...selectionOf(cellStates, rows, columns),
      });
    }
  }

  return (
    <section className="admin-page" aria-labelledby="admin-title">
      <div className="admin-heading">
        <div className="admin-heading-content">
          <div className="admin-camera-heading">
            <h2 id="admin-title">Camera {cameraId}</h2>
            {cameras && (
              <span className="admin-camera-choice">
                <label htmlFor={cameraChoiceId}>Camera</label>
                <select id={cameraChoiceId} value={cameraId} onChange={(e) => chooseCamera(e.target.value)}>
                  {cameras.map((id) => (
                    <option key={id} value={id}>
                      Camera {id}
                    </option>
                  ))}
                </select>
              </span>
            )}
          </div>
          {loadSavedRule && (
            <div className="admin-actions">
              <button type="button" className="button secondary" onClick={() => setPendingClearAll(true)} disabled={clearAllOff}>
                Clear all rules
              </button>
              <p role="status" className={clearedAll?.failed ? "admin-failed" : undefined}>
                {clearedAll === "cleared" && "All rules cleared."}
                {clearedAll?.failed && `Not cleared: ${clearedAll.failed}.`}
              </p>
            </div>
          )}
        </div>
        {camerasFailed && (
          <p role="alert" className="admin-failed">
            Camera list not loaded: {camerasFailed}. Showing camera {cameraId}.
          </p>
        )}
        {pendingCamera && (
          <ConfirmDialog
            title="Switch camera?"
            message={`Your unsaved changes for Camera ${cameraId} are discarded.`}
            confirm="Switch camera"
            onConfirm={() => onCamera(pendingCamera)}
            onCancel={() => setPendingCamera(null)}
          />
        )}
        {pendingChoice && (
          <ConfirmDialog
            title="Discard unsaved changes?"
            message={`Your unsaved changes to ${EVENTS.find((e) => e.value === eventType).label} (${DETECTORS[detector]}) are discarded. The saved settings stay as they are.`}
            confirm="Discard"
            onConfirm={discardChoice}
            onCancel={() => setPendingChoice(null)}
          />
        )}
        {pendingDelete && (
          <ConfirmDialog
            title="Delete rule?"
            message={`The saved ${EVENTS.find((e) => e.value === eventType).label} rule for Camera ${cameraId} is deleted and stops running. Events it already raised are kept.`}
            confirm="Delete rule"
            onConfirm={() => {
              setPendingDelete(false);
              if (highSpeedShown) highSpeed.deleteRule();
              else shownRule.deleteRule();
            }}
            onCancel={() => setPendingDelete(false)}
          />
        )}
        {pendingClear && (
          <ConfirmDialog
            title="Clear grid?"
            message={`All marked cells in the ${EVENTS.find((e) => e.value === eventType).label} grid are cleared. The saved rule stays until you save.`}
            confirm="Clear grid"
            onConfirm={clearGrid}
            onCancel={() => setPendingClear(false)}
          />
        )}
        {pendingClearAll && (
          <ConfirmDialog
            title="Clear all rules?"
            message={`All saved rules for Camera ${cameraId} are deleted and stop running: ${new Intl.ListFormat("en").format(
              Object.keys(rulesOf).map((type) => EVENTS.find((e) => e.value === type).label),
            )}. Unsaved edits are discarded too. Events already raised are kept.`}
            confirm="Clear all rules"
            onConfirm={clearAllRules}
            onCancel={() => setPendingClearAll(false)}
          />
        )}
      </div>
      {/* the camera on the left, its settings on the right, as in the
          configuration design draft; stacked on a narrow screen */}
      <div className="admin-layout">
        <div className="admin-stage">
          <div className="admin-camera" hidden={image === "failed"}>
            <img
              src={src}
              alt={placeholder ? "Camera image placeholder" : imageAlt}
              onLoad={() => setImage("loaded")}
              onError={imageFailed}
            />
            {/* no grid until the saved rule is in, so it cannot be edited over */}
            {/* Tailgating's not after a failed read either: no made-up zone (#521) */}
            {!highSpeedShown &&
              !blockedViewShown &&
              image === "loaded" && loaded !== "loading" && !(tailgating && loaded.failed) && !statistical && !noGrid && (forbidden ? (
              <CellGrid
                label="Forbidden zone grid"
                resolution={resolution}
                cellStates={cellStates}
                stateLabel={() => "forbidden"}
                mark={() => "✕"}
                onCell={toggleZone(forbiddenZone, "forbidden")}
              />
            ) : (
              <CellGrid
                label={tailgating ? "Tailgating grid" : "Direction grid"}
                resolution={resolution}
                cellStates={cellStates}
                stateLabel={(state) => MODES.find((m) => m.value === state).label}
                mark={(state) => state}
                onCell={markCell}
              />
            ))}
            {image === "loaded" && statistical && eventType === "wrong_direction" && <Compass flagged={flagged} k={k} />}
            {/* not over the placeholder: a radius on no camera image misleads (#1005) */}
            {image === "loaded" && !placeholder && eventType === "gathering" && gatheringRadius !== null && (
              <GatheringRadius radius={gatheringRadius} />
            )}
          </div>
          {image === "failed" && <p>Camera image unavailable.</p>}
          <div className="admin-actions">
            <button type="button" className="button" onClick={takeStill} disabled={still === "taking"}>
              Take new still
            </button>
            {/* not role="status": that is the rule's save confirmation */}
            <p aria-live="polite" className={still?.failed ? "admin-failed" : undefined}>
              {still === "taking" && "Taking still…"}
              {still?.failed && `Still not taken: ${still.failed}`}
            </p>
          </div>
        </div>
        <div className="card admin-panel" role="region" aria-label="Rule editor">
          {activeDirty && <p>{`Unsaved changes. ${statistical && !overcrowdingShown && !deadZoneShown ? "Save settings" : "Save rule"} to apply them.`}</p>}
          {/* the radio is named by its event only; the state is its description */}
          <InfoFieldset name="Event" className="admin-event-list" info={info} onInfo={setInfo}>
            {EVENTS.map(({ value, label }) => (
              <label key={value}>
                <input
                  type="radio"
                  name={eventName}
                  value={value}
                  checked={eventType === value}
                  onChange={() => choose({ eventType: value, detector })}
                  aria-labelledby={`${eventName}-${value}`}
                  aria-describedby={states ? `${eventName}-${value}-state` : undefined}
                />
                <span id={`${eventName}-${value}`}>{label}</span>
                {states && <small id={`${eventName}-${value}-state`}>{states[value]}</small>}
              </label>
            ))}
          </InfoFieldset>
          <InfoFieldset name="Detector" info={info} onInfo={setInfo}>
            {detectors.map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name={detectorName}
                  value={value}
                  checked={detector === value}
                  onChange={() => choose({ eventType, detector: value })}
                />
                {DETECTORS[value]}
              </label>
            ))}
          </InfoFieldset>
          {highSpeedShown && (
            <HighSpeedEditor
              rule={highSpeed}
              detector={detector}
              baselines={highSpeedBaselines}
              onDelete={() => setPendingDelete(true)}
              info={info}
              onInfo={setInfo}
            />
          )}
          {/* Sudden scatter's own settings (#1143); its draft reports through
              setStatisticsDirty, as Gathering's */}
          {scatterShown && (
            <SuddenScatterSettings
              scatter={suddenScatter}
              cameraId={cameraId}
              info={info}
              onInfo={setInfo}
              onDirty={setStatisticsDirty}
            />
          )}
          {/* Overcrowding's Enable switch (#1146); its draft reports through
              setStatisticsDirty, as Sudden scatter's */}
          {overcrowdingShown && (
            <OvercrowdingSettings rule={overcrowding} info={info} onInfo={setInfo} onDirty={setStatisticsDirty} />
          )}
          {/* Camera obstruction's own settings (#1166); its draft reports
              through setStatisticsDirty, as Sudden scatter's */}
          {obstructionShown && (
            <CameraObstructionSettings
              obstruction={cameraObstruction}
              cameraId={cameraId}
              info={info}
              onInfo={setInfo}
              onDirty={setStatisticsDirty}
            />
          )}
          {/* Dead Zone's Enabled switch (#1181); its draft reports through
              setStatisticsDirty, as Overcrowding's */}
          {deadZoneShown && <DeadZoneSettings rule={deadZone} info={info} onInfo={setInfo} onDirty={setStatisticsDirty} />}
          {blockedViewShown && <BlockedViewSettings rule={blockedView} info={info} onInfo={setInfo} />}
          {!blockedViewShown && <>
          {/* Gathering's own settings (#886); its draft reports through
              setStatisticsDirty, so the unsaved-changes handling covers it */}
          {!highSpeedShown && !scatterShown && !overcrowdingShown && !obstructionShown && !deadZoneShown && (eventType === "gathering" ? (
            <GatheringSettings
              gathering={gathering}
              cameraId={cameraId}
              still={!placeholder && image !== "failed"}
              info={info}
              onInfo={setInfo}
              onDirty={setStatisticsDirty}
              onRadius={setGatheringRadius}
            />
          ) : statistical ? (
            <>
              <h3>Statistical settings</h3>
              <p>How rare a direction or a stay must be before the statistical detector raises an event.</p>
              <StatisticsSettings
                cameraId={cameraId}
                detector={eventType === "long_dwell" ? "dwell" : "direction"}
                advanced={statisticsAdvanced}
                setAdvanced={setStatisticsAdvanced}
                info={info}
                onInfo={setInfo}
                onFlagged={(bins, k) => {
                  setFlagged(bins);
                  setK(k);
                }}
                onDirty={setStatisticsDirty}
              />
            </>
          ) : dwell ? (
            <LongDwellEditor rule={longDwell} onDelete={() => setPendingDelete(true)} info={info} onInfo={setInfo} />
          ) : manDownShown ? (
            <ManDownSettings
              rule={manDown}
              advanced={manDownAdvanced}
              setAdvanced={setManDownAdvanced}
              info={info}
              onInfo={setInfo}
            />
          ) : bagHandoverShown ? (
            <BagHandoverSettings rule={bagHandover} info={info} onInfo={setInfo} />
          ) : vehicleExitEntryShown ? (
            <VehicleExitEntrySettings rule={vehicleExitEntry} info={info} onInfo={setInfo} />
          ) : (
            <>
              {forbidden ? (
                <>
                  <h3>Forbidden zone configuration</h3>
                  <p>Click or drag over the cells where nobody may be. Click a cell again to clear it.</p>
                </>
              ) : tailgating ? (
                <TailgatingSettings rule={tailgatingRule} info={info} onInfo={setInfo} />
              ) : (
                <>
                  <h3>Wrong way configuration</h3>
                  <p>Define which movements are forbidden for each camera.</p>
                </>
              )}
              <span className="admin-resolution">
                <label htmlFor={resolutionId}>Grid resolution</label>
                <select
                  id={resolutionId}
                  value={resolutionValue(resolution)}
                  onChange={(e) => changeResolution(e.target.value)}
                >
                  {resolutions.map((r) => (
                    <option key={resolutionValue(r)} value={resolutionValue(r)}>
                      {r.rows} × {r.columns}
                    </option>
                  ))}
                </select>
                <Info name="Grid resolution" info={info} onInfo={setInfo} />
              </span>
              {pendingResolution && (
                <ConfirmDialog
                  title="Change grid resolution?"
                  message={`Changing to ${pendingResolution.rows} rows × ${pendingResolution.columns} columns clears the selected cells.`}
                  confirm="Change resolution"
                  onConfirm={() => applyResolution(pendingResolution)}
                  onCancel={() => setPendingResolution(null)}
                />
              )}
              {!zone && (
                <InfoFieldset name="Mark cells as" info={info} onInfo={setInfo}>
                  {MODES.map(({ value, label }) => (
                    <label key={value}>
                      <input
                        type="radio"
                        name={modeName}
                        value={value}
                        checked={mode === value}
                        onChange={() => setMode(value)}
                      />
                      {label}
                    </label>
                  ))}
                </InfoFieldset>
              )}
              {loaded.failed && (
                <p role="alert" className="admin-failed">
                  Saved rule not loaded: {loaded.failed}. Saving is off so the saved rule is not replaced.
                </p>
              )}
              <div className="admin-actions">
                <button
                  type="button"
                  className="button"
                  onClick={saveRule}
                  disabled={busy(save) || loaded !== "ready" || (tailgating && !tailgatingRule.complete)}
                >
                  Save rule
                </button>
                {!tailgating && (
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() => setPendingDelete(true)}
                    disabled={deleteOff(editor)}
                  >
                    Delete rule
                  </button>
                )}
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setPendingClear(true)}
                  disabled={Object.keys(cellStates).length === 0}
                >
                  Clear grid
                </button>
                <p role="status" className={failed(save) ? "admin-failed" : undefined}>
                  {save === "saving" && "Saving…"}
                  {save === "saved" && "Rule saved."}
                  {save?.failed && `Rule not saved: ${save.failed}`}
                  <DeleteStatus save={save} />
                </p>
              </div>
            </>
          ))}
          </>}
        </div>
      </div>
    </section>
  );
}

// The cameras come from GET /health/cameras (#324), one entry per configured
// camera in camera_id order; the first is shown (FR-115, #347). Without the
// list (API offline) the page configures camera 1 as before and says why.
export default function Admin({ cameraId = 1, loadSavedRule = false, ...props }) {
  const [cameras, setCameras] = useState(loadSavedRule ? "loading" : null); // loading | [id] | {failed} | null
  const [selected, setSelected] = useState(cameraId);
  const [eventType, setEventType] = useState("wrong_direction");
  const [detector, setDetector] = useState("rule");
  const [manDownAdvanced, setManDownAdvanced] = useState(false);
  const [statisticsAdvanced, setStatisticsAdvanced] = useState(false);

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    get("/health/cameras")
      .then((report) => report.map((camera) => camera.camera_id))
      .then(
        (ids) => {
          if (!current) return;
          setCameras(ids);
          if (ids.length) setSelected(ids[0]);
        },
        (error) => {
          if (current) setCameras({ failed: error.message });
        },
      );
    return () => {
      current = false;
    };
  }, [loadSavedRule]);

  if (cameras === "loading") return <p className="muted">Loading cameras…</p>;
  return (
    <CameraConfig
      key={selected}
      cameraId={selected}
      cameras={Array.isArray(cameras) && cameras.length ? cameras : undefined}
      camerasFailed={cameras?.failed}
      onCamera={setSelected}
      eventType={eventType}
      setEventType={setEventType}
      detector={detector}
      setDetector={setDetector}
      manDownAdvanced={manDownAdvanced}
      setManDownAdvanced={setManDownAdvanced}
      statisticsAdvanced={statisticsAdvanced}
      setStatisticsAdvanced={setStatisticsAdvanced}
      loadSavedRule={loadSavedRule}
      {...props}
    />
  );
}
