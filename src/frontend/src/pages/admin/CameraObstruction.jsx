import { useEffect, useId, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import Info from "../../components/Info.jsx";
import { rangeText } from "../StatisticsSettings.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";
import CameraObstructionChart from "./CameraObstructionChart.jsx";
import { busy, missingRule } from "./shared.jsx";

// A camera's Camera obstruction settings (FR-205 to FR-207, FR-211, #1166),
// read from GET /cameras/{id}/rules/camera_obstruction (#1170) when Admin
// opens. As Sudden scatter's: labels, help, units and ranges come only from
// the response's `parameters`; before a save the response is the defaults
// with saved false and version null, and learning is off. The main view
// edits Enabled and K and shows W and A_min; Advanced settings edits W,
// A_min, the lower percentile and N_activity, closed at first, its values
// kept in the draft while closed. The service decides what is valid.
// Save settings sends every setting, timezone and baseline_reset included,
// with the loaded version. Success shows only after the 200; a 422 shows
// each message at its field and keeps the input; a 409 offers to reload the
// saved settings. Every failure keeps the draft.
// Reset baseline (#1169) asks first, then PUTs the saved settings, their
// enabled and version, with a new baseline_reset, and reads the readiness
// again. It is off before the first save, when there is no baseline, and
// with unsaved edits, so a reset never replaces them.
// Clear all rules (#671) uses deleteRule(); the editor then shows the
// defaults again.
//
// The view keeps its own draft and reports unsaved edits through onDirty, so
// Admin's unsaved-changes handling covers it. Leaving the view or choosing
// another camera discards the draft.
const TYPE = "camera_obstruction";
const MAIN = ["enabled", "k_windows"];
const SHOWN = ["window_seconds", "a_min"];
const ADVANCED = ["window_seconds", "a_min", "lower_percentile", "n_min_baseline"];
const NUMBERS = ["window_seconds", "k_windows", "a_min", "lower_percentile", "n_min_baseline"];
const ABOUT =
  "Camera obstruction raises a Suspected camera obstruction event when this camera's activity is lost unexpectedly: " +
  "K healthy windows in a row without any track, in an hour whose baseline expects at least A_min tracks per window. " +
  "Healthy empty frames are delivered but show nobody, so they count as quiet windows. Missing frame delivery is " +
  "different: those windows are not healthy and never count toward an obstruction. W × K is the confirmation " +
  "period, the span of qualifying windows before the event is raised. It is not a guaranteed delay after a " +
  "physical blockage, whose exact time is unknown.";

// numbers are edited as typed strings
const draftOf = (settings) =>
  Object.fromEntries(["enabled", ...NUMBERS].map((key) => [key, key === "enabled" ? settings[key] : String(settings[key])]));

// an empty number is sent as null, so the service names the field
const bodyOf = (settings, draft) => ({
  version: settings.version ?? null,
  ...Object.fromEntries(
    Object.entries(draft).map(([key, value]) => [key, key === "enabled" ? value : value === "" ? null : Number(value)]),
  ),
  timezone: settings.timezone,
  baseline_reset: settings.baseline_reset ?? null,
});

// The camera's saved Camera obstruction settings, read when Admin opens so
// the Event list shows their state (#697); reload reads them again after a
// 409 or a delete. save is the shared save, reset and delete status, so
// Clear all rules is off while a save or delete runs.
export function useCameraObstruction(cameraId, loadSavedRule) {
  const [settings, setSettings] = useState(loadSavedRule ? "loading" : null); // loading | response | absent | {failed}
  const [reads, setReads] = useState(0);
  // null | saving | saved | resetting | reset | deleting | deleted |
  // {conflict} | {invalid} | {failed} | {resetFailed} | {deleteFailed}
  const [save, setSave] = useState(null);
  const url = `/cameras/${cameraId}/rules/${TYPE}`;

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setSettings("loading");
    get(url).then(
      (response) => current && setSettings(response),
      (error) => current && setSettings(missingRule(error) ? "absent" : { failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, url, reads]);

  const reload = () => setReads((n) => n + 1);

  // null when deleted, else why not; a failure keeps the saved settings
  async function deleteRule() {
    setSave("deleting");
    try {
      await del(url);
      setSave("deleted");
      reload();
      return null;
    } catch (error) {
      setSave({ deleteFailed: error.message });
      return error.message;
    }
  }

  const loaded =
    settings === "loading" ? "loading" : settings?.parameters ? "ready" : { failed: settings?.failed ?? "not loaded" };
  return { settings, setSettings, reload, loaded, save, setSave, deleteRule, url };
}

// the state in the Event list (#697): the saved settings, never the draft;
// the service's defaults for a camera with nothing saved are not saved
export function cameraObstructionState({ settings }) {
  if (settings === "loading") return "Loading…";
  if (settings === "absent") return "Not configured";
  if (!settings?.parameters) return "Not loaded";
  if (settings.saved === false) return "Default (not saved)";
  return settings.enabled ? "Enabled" : "Disabled";
}

// Camera obstruction readiness (#1169, FR-201, FR-205): the activity_count
// entry of GET /cameras/{id}/baselines, read when the editor opens and again
// when the saved version changes (a save or Reset baseline). The input
// readiness, the current local hour's healthy windows and its readiness come
// from the answer; nothing is computed here. Status, not an error: no alert.
const at = (hour) => `${String(hour).padStart(2, "0")}:00`;

function useObstructionReadiness(cameraId, version) {
  const key = JSON.stringify([cameraId, version]);
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    let current = true;
    get(`/cameras/${cameraId}/baselines`).then(
      (response) => current && setAnswer({ key, status: Array.isArray(response?.baselines)
        ? response : { failed: "Invalid baseline status response." } }),
      (error) => current && setAnswer({ key, status: { failed: error.message } }),
    );
    return () => {
      current = false;
    };
  }, [cameraId, version]);
  return answer?.key === key ? answer.status : "loading";
}

function ObstructionReadiness({ cameraId, settings, edited }) {
  const status = useObstructionReadiness(cameraId, settings.version);
  const entry = status.baselines?.find((b) => b.feature === "activity_count");
  const { parameters } = settings;
  const expected = entry?.expected ?? null;
  return (
    <>
      <section aria-label="Baseline status" className="admin-baseline-status">
        <h4>Statistical Suspected camera obstruction</h4>
        {status === "loading" ? (
          <p className="muted">Loading baseline status…</p>
        ) : status.failed ? (
          <p role="alert" className="admin-failed">
            Baseline status not loaded: {status.failed}
          </p>
        ) : !entry ? (
          <p>Baseline status unavailable. See the activity distribution below.</p>
        ) : (
          <>
            <p>Input: {entry.input_readiness ?? "Unknown (health not yet established)"}</p>
            {/* "09:00 (Europe/Stockholm): 52 healthy windows, 40 needed; expected 4 tracks per window. Ready" */}
            <p>
              {`${at(entry.hour_of_day)} (${entry.timezone}): ${entry.n} healthy windows, ${settings.n_min_baseline} needed`}
              {expected !== null && `; expected ${[expected, parameters.a_min.unit].filter(Boolean).join(" ")}`}
              {`. ${entry.readiness}`}
            </p>
          </>
        )}
      </section>
      <CameraObstructionChart key={cameraId} cameraId={cameraId} settings={settings} baselines={status} edited={edited} />
    </>
  );
}

export function CameraObstructionSettings({ obstruction, cameraId, info, onInfo, onDirty }) {
  const { settings, setSettings, reload, save, setSave, url } = obstruction;
  const [draft, setDraft] = useState(null);
  const [edited, setEdited] = useState(false);
  const [advanced, setAdvanced] = useState(false);
  const [pendingReset, setPendingReset] = useState(false);
  const id = useId();

  useEffect(() => () => onDirty(false), [onDirty]);

  // read or read again: the draft starts from the saved settings
  useEffect(() => {
    setDraft(settings?.parameters ? draftOf(settings) : null);
    setEdited(false);
    onDirty(false);
  }, [settings]);

  if (settings === "loading" || (settings?.parameters && !draft)) {
    return <p className="muted">Loading Camera obstruction settings…</p>;
  }
  if (settings === "absent") return <p>Camera obstruction settings are not available for Camera {cameraId}.</p>;
  if (!settings?.parameters) {
    return (
      <p role="alert" className="admin-failed">
        Camera obstruction settings not loaded: {settings?.failed ?? "not available"}
      </p>
    );
  }

  const { parameters } = settings;
  const invalid = save?.invalid ?? {};
  const working = busy(save) || save === "resetting";
  // an edited field's message no longer applies
  const change = (key, value) => {
    setDraft((d) => ({ ...d, [key]: value }));
    setEdited(true);
    onDirty(true);
    setSave((s) => (s?.invalid ? { invalid: { ...s.invalid, [key]: undefined } } : s === "saved" || s === "reset" ? null : s));
  };
  // messages without a field on screen
  const unplaced = Object.entries(invalid).filter(
    ([key, message]) => message && !MAIN.includes(key) && (!advanced || !ADVANCED.includes(key)),
  );
  const fieldMessage = (key) =>
    invalid[key] && (
      <small id={`${id}-${key}-invalid`} className="admin-failed">
        {invalid[key]}
      </small>
    );

  function failure(error) {
    const messages = error.status === 422 ? messagesOf(error.body) : {};
    return error.status === 409 ? { conflict: true }
      : Object.keys(messages).length ? { invalid: messages }
      : { failed: error.message };
  }

  async function saveSettings() {
    setSave("saving");
    try {
      setSettings(await put(url, bodyOf(settings, draft))); // the effect above takes the draft from it
      setSave("saved");
    } catch (error) {
      setSave(failure(error));
    }
  }

  async function resetBaseline() {
    setPendingReset(false);
    setSave("resetting");
    try {
      const body = { ...bodyOf(settings, draftOf(settings)), baseline_reset: `reset-${new Date().toISOString()}` };
      setSettings(await put(url, body));
      setSave("reset");
    } catch (error) {
      const why = failure(error);
      setSave(why.conflict ? why : { resetFailed: why.failed ?? Object.values(why.invalid).join(" ") });
    }
  }

  const numberField = (key) => {
    const parameter = parameters[key];
    const range = rangeText(parameter);
    const note = [range, parameter.unit && `in ${parameter.unit}`].filter(Boolean).join(", ");
    return (
      <div key={key}>
        <span className="admin-info-row">
          <label htmlFor={`${id}-${key}-input`}>{parameter.label}</label>
          <Info name={parameter.label} text={parameter.help} info={info} onInfo={onInfo} />
        </span>
        {note && (
          <small id={`${id}-${key}`} className="muted">
            {note}
          </small>
        )}
        {fieldMessage(key)}
        <input
          id={`${id}-${key}-input`}
          type="number"
          name={key}
          value={draft[key]}
          step={parameter.integer ? 1 : "any"}
          min={parameter.min}
          max={parameter.max}
          aria-invalid={invalid[key] ? true : undefined}
          aria-describedby={
            [note && `${id}-${key}`, invalid[key] && `${id}-${key}-invalid`].filter(Boolean).join(" ") || undefined
          }
          onChange={(event) => change(key, event.target.value)}
        />
      </div>
    );
  };

  return (
    <>
      <div className="admin-info-row">
        <h3>Camera obstruction settings</h3>
        <Info name="Camera obstruction" text={ABOUT} info={info} onInfo={onInfo} />
      </div>
      {!settings.saved && (
        <p className="muted">
          Nothing saved for this camera yet: these are the defaults. Learning is off until the detector is first saved
          as enabled.
        </p>
      )}
      <div className="admin-info-row">
        <label htmlFor={`${id}-enabled`}>
          <input
            id={`${id}-enabled`}
            type="checkbox"
            checked={draft.enabled}
            aria-invalid={invalid.enabled ? true : undefined}
            aria-describedby={invalid.enabled ? `${id}-enabled-invalid` : undefined}
            onChange={(event) => change("enabled", event.target.checked)}
          />
          {parameters.enabled.label}
        </label>
        <Info name={parameters.enabled.label} text={parameters.enabled.help} info={info} onInfo={onInfo} />
      </div>
      {fieldMessage("enabled")}
      {numberField("k_windows")}
      {SHOWN.map((key) => (
        <p key={key}>
          {parameters[key].label}: {draft[key]} {parameters[key].unit}
        </p>
      ))}
      <ObstructionReadiness cameraId={cameraId} settings={settings} edited={edited} />
      <button
        type="button"
        className="admin-advanced-toggle"
        aria-expanded={advanced}
        aria-controls={advanced ? `${id}-advanced` : undefined}
        onClick={() => setAdvanced((open) => !open)}
      >
        Advanced settings
      </button>
      {advanced && (
        <div id={`${id}-advanced`} className="admin-advanced admin-advanced-fields">
          {ADVANCED.map(numberField)}
        </div>
      )}
      {pendingReset && (
        <ConfirmDialog
          title="Reset baseline?"
          message={`The Camera obstruction baseline of Camera ${cameraId} is cleared and learning starts again from now${
            settings.enabled ? "" : ", once the detector is saved as enabled"
          }. The saved settings, Enabled included, stay as they are. Other cameras keep their baselines.`}
          confirm="Reset baseline"
          onConfirm={resetBaseline}
          onCancel={() => setPendingReset(false)}
        />
      )}
      <div className="admin-actions">
        <button type="button" className="button" onClick={saveSettings} disabled={working}>
          Save settings
        </button>
        <button
          type="button"
          className="button secondary"
          onClick={() => setPendingReset(true)}
          disabled={!settings.saved || edited || working}
        >
          Reset baseline
        </button>
        <div role="status" className={typeof save === "object" && save ? "admin-failed" : undefined}>
          {{ saving: "Saving…", saved: "Settings saved.", resetting: "Resetting baseline…", reset: "Baseline reset.", deleting: "Deleting…", deleted: "Settings deleted." }[save]}
          {save?.conflict && "Settings not saved: the settings were changed elsewhere since they were loaded."}
          {save?.invalid && "Settings not saved: correct the marked values."}
          {save?.invalid && unplaced.length > 0 && (
            <ul>
              {unplaced.map(([key, message]) => (
                <li key={key}>
                  {parameters[key]?.label ?? key}: {message}
                </li>
              ))}
            </ul>
          )}
          {save?.failed && `Settings not saved: ${save.failed}`}
          {save?.resetFailed && `Baseline not reset: ${save.resetFailed}`}
          {save?.deleteFailed && `Settings not deleted: ${save.deleteFailed}`}
        </div>
        {save?.conflict && (
          <button
            type="button"
            className="button secondary"
            onClick={() => {
              setSave(null);
              reload();
            }}
          >
            Reload saved settings
          </button>
        )}
      </div>
    </>
  );
}
