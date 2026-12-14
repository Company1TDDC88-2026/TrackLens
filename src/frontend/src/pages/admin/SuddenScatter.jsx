import { useEffect, useId, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import Info from "../../components/Info.jsx";
import { rangeText } from "../StatisticsSettings.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";
import SuddenScatterChart from "./SuddenScatterChart.jsx";
import { busy } from "./shared.jsx";

// A camera's Sudden scatter settings (FR-325, #1143), read from GET
// /cameras/{id}/rules/sudden_scatter (#1142) when Admin opens. As Gathering's
// (#886): labels, help, units, ranges and the sensitivity levels come only
// from the response's `parameters` and `levels`; before a save the response
// is the defaults with saved false. A level sets scatter_percentile from the
// table; a percentile that matches no level shows as Custom. Advanced
// settings holds the radius, speed window, speed increase, scatter size, the
// baseline settings and the percentile typed as a number, with the time zone
// editable; closed at first, its values kept in the draft while
// closed. The ranges are the API's allowed and recommended values: a value
// outside the recommended range is still sent, so the service decides.
// Save settings sends every setting, the derived sensitivity_level and the
// loaded version to PUT, also while disabled. A 200 replaces the saved
// settings; a 422 shows each message at its field and keeps the input; a 409
// offers to reload the saved settings; a 404 says the camera is unknown.
// Delete settings asks first and sends DELETE; the editor then shows the
// defaults again. Clear all rules (#671) uses the same deleteRule().
//
// The view keeps its own draft and reports unsaved edits through onDirty, so
// Admin's unsaved-changes handling covers it. Leaving the view or choosing
// another camera discards the draft.
const TYPE = "sudden_scatter";
const ADVANCED = [
  "r_origin",
  "t_window",
  "speed_floor",
  "n_min_scatter",
  "n_min_baseline",
  "learning_window_days",
  "scatter_percentile",
  "timezone",
];
const SETTINGS = ["enabled", ...ADVANCED];
const CALIBRATION =
  "The defaults are agreed starting values for calibration, not values validated on real camera footage. " +
  "Review them for this camera before relying on its alerts. The recommended ranges guide calibration; " +
  "other allowed values can still be saved.";

// numbers are edited as typed strings
const draftOf = (settings) =>
  Object.fromEntries(
    SETTINGS.map((key) => [key, typeof settings[key] === "number" ? String(settings[key]) : settings[key]]),
  );

// the level whose percentile equals the typed value, else "custom"
const levelOf = (levels, value) =>
  levels.find((l) => value !== "" && Number(value) === l.scatter_percentile)?.level ?? "custom";

// an empty number is sent as null, so the service names the field
const bodyOf = (settings, draft) => ({
  version: settings.version,
  sensitivity_level: levelOf(settings.levels, draft.scatter_percentile),
  ...Object.fromEntries(
    SETTINGS.map((key) => [
      key,
      typeof settings[key] === "number" ? (draft[key] === "" ? null : Number(draft[key])) : draft[key],
    ]),
  ),
});

// The camera's saved Sudden scatter settings, read when Admin opens so the
// Event list shows their state (#697); reload reads them again after a 409 or
// a delete. save is the shared save and delete status, so Clear all rules is
// off while either runs.
export function useSuddenScatter(cameraId, loadSavedRule) {
  // loading | response | absent (a 404) | {failed}
  const [settings, setSettings] = useState(loadSavedRule ? "loading" : null);
  const [reads, setReads] = useState(0);
  // null | saving | saved | deleting | deleted | {conflict} | {unknown} |
  // {invalid} | {failed} | {deleteFailed}
  const [save, setSave] = useState(null);
  const url = `/cameras/${cameraId}/rules/${TYPE}`;

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setSettings("loading");
    get(url).then(
      (response) => current && setSettings(response),
      (error) => current && setSettings(error.status === 404 ? "absent" : { failed: error.message }),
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
export function suddenScatterState({ settings }) {
  if (settings === "loading") return "Loading…";
  if (settings === "absent") return "Not configured";
  if (!settings?.parameters) return "Not loaded";
  if (settings.saved === false) return "Default (not saved)";
  return settings.enabled ? "Enabled" : "Disabled";
}

// Sudden scatter baseline readiness (#1137, FR-309, FR-326): the
// scatter_size entry of GET /cameras/{id}/baselines, read when the editor
// opens, for another camera, after a save and every minute, so the status
// follows a new local hour and a growing baseline. Its samples in the current
// local hour against n_min_baseline come from the answer; nothing is computed
// here. An answer for a camera no longer shown is dropped.
const READINESS_POLL_MS = 60_000;
const at = (hour) => `${String(hour).padStart(2, "0")}:00`;

// version changes on a save
function useScatterReadiness(cameraId, version) {
  const [status, setStatus] = useState("loading"); // loading | response | {failed}
  useEffect(() => {
    let current = true;
    setStatus("loading");
    const read = () =>
      get(`/cameras/${cameraId}/baselines`).then(
        (response) => current && setStatus(response),
        (error) => current && setStatus({ failed: error.message }),
      );
    read();
    const timer = setInterval(read, READINESS_POLL_MS);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [cameraId, version]);
  return status;
}

// "Sudden scatter is not yet active for this camera: insufficient baseline,
// 9 samples at 11:00 (Europe/Stockholm), 10 needed."
function readinessText(entry) {
  const state = entry.active
    ? "Sudden scatter is active:"
    : "Sudden scatter is not yet active for this camera: insufficient baseline,";
  return `${state} ${entry.n} samples at ${at(entry.hour_of_day)} (${entry.timezone}), ${entry.n_min} needed.`;
}

function ScatterReadiness({ cameraId, settings, draft }) {
  const status = useScatterReadiness(cameraId, settings.version);
  const entry = status.baselines?.find((b) => b.feature === "scatter_size");
  return (
    <>
      {status === "loading" ? <p className="muted">Loading baseline status…</p> : status.failed ? (
        <p role="alert" className="admin-failed">
          Baseline status not loaded: {status.failed}
        </p>
      ) : (
        <section aria-label="Baseline status" className="admin-baseline-status">
          <p>{entry ? readinessText(entry) : "Sudden scatter baseline status is unavailable. See the baseline charts below."}</p>
        </section>
      )}
      <SuddenScatterChart cameraId={cameraId} baselines={status} settings={settings} draft={draft} />
    </>
  );
}

export function SuddenScatterSettings({ scatter, cameraId, info, onInfo, onDirty }) {
  const { settings, setSettings, reload, save, setSave, deleteRule, url } = scatter;
  const [draft, setDraft] = useState(null);
  const [advanced, setAdvanced] = useState(false);
  const [pendingDelete, setPendingDelete] = useState(false);
  const [pendingSave, setPendingSave] = useState(false);
  const id = useId();

  useEffect(() => () => onDirty(false), [onDirty]);

  // read or read again: the draft starts from the saved settings
  useEffect(() => {
    setDraft(settings?.parameters ? draftOf(settings) : null);
    onDirty(false);
  }, [settings]);

  if (settings === "loading" || (settings?.parameters && !draft)) {
    return <p className="muted">Loading Sudden scatter settings…</p>;
  }
  if (!settings || settings === "absent") return <p>Sudden scatter settings are not available for Camera {cameraId}.</p>;
  if (settings.failed) {
    return (
      <p role="alert" className="admin-failed">
        Sudden scatter settings not loaded: {settings.failed}
      </p>
    );
  }

  const { levels, parameters } = settings;
  const selected = levelOf(levels, draft.scatter_percentile);
  const restarts = ["r_origin", "t_window", "speed_floor", "timezone"].some((key) =>
    typeof settings[key] === "number" ? Number(draft[key]) !== settings[key] : draft[key] !== settings[key],
  );
  const prunes = Number(draft.learning_window_days) < settings.learning_window_days;
  const consequences = [
    restarts && `Learning starts again from empty for Camera ${cameraId}.`,
    prunes && "Learned days outside the new learning window are deleted.",
  ].filter(Boolean).join(" ");
  const invalid = save?.invalid ?? {};
  // an edited field's message no longer applies
  const change = (key, value) => {
    setDraft((d) => ({ ...d, [key]: value }));
    onDirty(true);
    if (key in invalid) setSave((s) => ({ invalid: { ...s.invalid, [key]: undefined } }));
  };
  // messages without a field on screen
  const unplaced = Object.entries(invalid).filter(
    ([key, message]) => message && key !== "enabled" && (!advanced || !ADVANCED.includes(key)),
  );
  const fieldMessage = (key) =>
    invalid[key] && (
      <small id={`${id}-${key}-invalid`} className="admin-failed">
        {invalid[key]}
      </small>
    );

  async function saveSettings() {
    setSave("saving");
    try {
      setSettings(await put(url, bodyOf(settings, draft))); // the effect above takes the draft from it
      setSave("saved");
    } catch (error) {
      const messages = error.status === 422 ? messagesOf(error.body) : {};
      setSave(
        error.status === 409 ? { conflict: true }
        : error.status === 404 ? { unknown: true }
        : Object.keys(messages).length ? { invalid: messages }
        : { failed: error.message },
      );
    }
  }

  return (
    <>
      <h3>Sudden scatter settings</h3>
      {!settings.saved && <p className="muted">Nothing saved for this camera yet: these are the defaults.</p>}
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
      <ScatterReadiness cameraId={cameraId} settings={settings} draft={draft} />
      <fieldset className="admin-levels">
        <legend>
          {parameters.sensitivity_level.label}{" "}
          <Info
            name={parameters.sensitivity_level.label}
            text={parameters.sensitivity_level.help}
            info={info}
            onInfo={onInfo}
          />
        </legend>
        {levels.map((l) => (
          <label key={l.level}>
            <input
              type="radio"
              name={`${id}-level`}
              value={l.level}
              checked={selected === l.level}
              onChange={() => change("scatter_percentile", String(l.scatter_percentile))}
            />
            {l.label}
          </label>
        ))}
        <label>
          <input type="radio" name={`${id}-level`} value="custom" checked={selected === "custom"} onChange={() => {}} />
          Custom <span className="muted">{draft.scatter_percentile}</span>
        </label>
      </fieldset>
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
          <p className="muted">{CALIBRATION}</p>
          {ADVANCED.map((key) => {
            const parameter = parameters[key];
            const number = typeof settings[key] === "number"; // the time zone is text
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
                  type={number ? "number" : "text"}
                  name={key}
                  value={draft[key]}
                  readOnly={parameter.editable === false}
                  step={number ? (parameter.integer ? 1 : "any") : undefined}
                  min={parameter.min}
                  max={parameter.max}
                  aria-invalid={invalid[key] ? true : undefined}
                  aria-describedby={
                    [note && `${id}-${key}`, invalid[key] && `${id}-${key}-invalid`].filter(Boolean).join(" ") ||
                    undefined
                  }
                  onChange={(event) => change(key, event.target.value)}
                />
              </div>
            );
          })}
        </div>
      )}
      {pendingSave && (
        <ConfirmDialog
          title="Save settings?"
          message={consequences}
          confirm="Save settings"
          onConfirm={() => {
            setPendingSave(false);
            saveSettings();
          }}
          onCancel={() => setPendingSave(false)}
        />
      )}
      {pendingDelete && (
        <ConfirmDialog
          title="Delete settings?"
          message={`The saved Sudden scatter settings for Camera ${cameraId} are deleted; the camera uses the defaults again. Events already raised are kept.`}
          confirm="Delete settings"
          onConfirm={() => {
            setPendingDelete(false);
            deleteRule();
          }}
          onCancel={() => setPendingDelete(false)}
        />
      )}
      <div className="admin-actions">
        <button type="button" className="button" onClick={() => consequences ? setPendingSave(true) : saveSettings()} disabled={busy(save)}>
          Save settings
        </button>
        <button
          type="button"
          className="button secondary"
          onClick={() => setPendingDelete(true)}
          disabled={!settings.saved || busy(save)}
        >
          Delete settings
        </button>
        {["saving", "saved", "deleting", "deleted"].includes(save) && (
          <div role="status">
            {{ saving: "Saving…", saved: "Settings saved.", deleting: "Deleting…", deleted: "Settings deleted." }[save]}
          </div>
        )}
        {save?.invalid && (
          <div role="alert" className="admin-failed">
            <p>Settings not saved: correct the marked values.</p>
            {unplaced.length > 0 && (
              <ul>
                {unplaced.map(([key, message]) => (
                  <li key={key}>
                    {parameters[key]?.label ?? key}: {message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {save?.conflict && (
          <p role="alert" className="admin-failed">
            These settings were changed elsewhere since they were loaded; nothing saved.{" "}
            <button
              type="button"
              className="button"
              onClick={() => {
                setSave(null);
                reload();
              }}
            >
              Reload saved settings
            </button>
          </p>
        )}
        {save?.unknown && (
          <p role="alert" className="admin-failed">
            Camera {cameraId} is unknown; nothing saved.
          </p>
        )}
        {save?.failed && (
          <p role="alert" className="admin-failed">
            Settings not saved: {save.failed}
          </p>
        )}
        {save?.deleteFailed && (
          <p role="alert" className="admin-failed">
            Settings not deleted: {save.deleteFailed}
          </p>
        )}
      </div>
    </>
  );
}
