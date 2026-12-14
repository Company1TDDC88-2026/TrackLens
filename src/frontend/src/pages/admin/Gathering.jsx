import { useEffect, useId, useState } from "react";
import { get, messagesOf, put } from "../../api.js";
import Info from "../../components/Info.jsx";
import { rangeText } from "../StatisticsSettings.jsx";
import { baselineTimeFormatter } from "./baseline-time.js";
import ConfirmDialog from "./ConfirmDialog.jsx";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { ChartStatus, useDistribution } from "./distribution.jsx";

// A camera's Gathering settings (FR-244, #886), read from GET
// /cameras/{id}/rules/gathering (#883) when Admin opens. Labels, help,
// ranges and the sensitivity levels come only from the response's
// `parameters` and `levels`, never from UI code. A level sets
// gathering_percentile from the table; a percentile that matches no level
// shows as Custom. Advanced settings holds radius, confirmation time, minimum
// group size, learning window, time zone and the percentile typed as a number (#887):
// closed at first, its fields removed while
// closed, their values kept in the draft. The settings it does not show stay
// as loaded. Save settings sends every setting, the derived
// sensitivity_level and the loaded version to PUT. A 200 replaces the saved
// settings; a 422 shows each message at its field and keeps the input; a 409
// offers to reload the saved settings; a 404 says the camera is unknown.
//
// Enable learning (#1014) heads Advanced settings when the response names it.
// While the draft has it unchecked, the settings that rebuild or replace the
// baseline are locked with their values kept; checking it unlocks them in the
// same draft. Saving changes asks before restarting learning or deleting
// learned days; a draft with learning off cannot be saved until changes
// are restored or learning is checked again. The baseline status says when
// the saved settings freeze the baseline.
//
// Choosing Custom keeps it chosen, even while the typed percentile equals a
// level, and opens Advanced settings for the percentile (#1005); a level
// leaves Custom, and loading or saving shows the saved value's level again.
//
// While Advanced settings is open, the draft radius inside the API's allowed
// range is reported through onRadius, and Admin draws GatheringRadius over
// the camera still (#1005). Without a camera still the view says the preview
// is unavailable; the radius stays editable.
//
// Like StatisticsSettings the view keeps its own draft and reports unsaved
// edits through onDirty, so Admin's existing unsaved-changes handling covers
// it. Leaving the view or choosing another camera discards the draft.
const ADVANCED = ["r_gather", "t_confirm", "n_min_group", "n_min_baseline", "learning_window_days", "gathering_percentile", "timezone"];
// the settings locked while learning is disabled (#1014)
const BASELINE = ["r_gather", "t_confirm", "learning_window_days", "timezone"];
const LOCKED = "Enable learning to change these settings. Changes may restart learning or delete learned days.";
const SETTINGS = [
  "enabled",
  "learning_enabled",
  "gathering_percentile",
  "r_gather",
  "t_confirm",
  "t_gap",
  "n_min_group",
  "n_min_baseline",
  "learning_window_days",
  "timezone",
];

// numbers are edited as typed strings
const draftOf = (settings) =>
  Object.fromEntries(
    SETTINGS.map((key) => [key, typeof settings[key] === "number" ? String(settings[key]) : settings[key]]),
  );

// the level whose percentile equals the typed value, else "custom"
const levelOf = (levels, value) =>
  levels.find((l) => value !== "" && Number(value) === l.gathering_percentile)?.level ?? "custom";

// an empty number is sent as null, so the service names the field
const bodyOf = (settings, draft) => ({
  version: settings.version,
  sensitivity_level: levelOf(settings.levels, draft.gathering_percentile),
  ...Object.fromEntries(
    SETTINGS.map((key) => [
      key,
      typeof settings[key] === "number" ? (draft[key] === "" ? null : Number(draft[key])) : draft[key],
    ]),
  ),
});

// The camera's saved Gathering settings, read when Admin opens so the Event
// list shows their state (#697); reload reads them again after a 409.
export function useGathering(cameraId, loadSavedRule) {
  // loading | response | absent (a 404) | {failed}; the service answers its
  // defaults for a known camera, so a 404 is an unknown camera
  const [settings, setSettings] = useState(loadSavedRule ? "loading" : null);
  const [reads, setReads] = useState(0);

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setSettings("loading");
    get(`/cameras/${cameraId}/rules/gathering`).then(
      (response) => current && setSettings(response),
      (error) => current && setSettings(error.status === 404 ? "absent" : { failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, cameraId, reads]);

  return { settings, setSettings, reload: () => setReads((n) => n + 1) };
}

// the state in the Event list (#697): the saved settings, never the draft;
// the service's defaults for a camera with nothing saved are not saved
export function gatheringState({ settings }) {
  if (settings === "loading") return "Loading…";
  if (settings === "absent") return "Not configured";
  if (!settings?.parameters) return "Not loaded";
  if (settings.saved === false) return "Default (not saved)";
  return settings.enabled ? "Enabled" : "Disabled";
}

// Gathering baseline readiness (#887, FR-245, FR-084): GET
// /cameras/{id}/baselines, read when the view opens and again after a save.
// It shows the frame baseline, its groups in the current local hour against
// n_min_baseline and its period, apart from the enabled setting above.
// Everything comes from the answer; nothing is computed here.
const INPUTS = { frame: "live frames" };
const timeText = baselineTimeFormatter();
const at = (hour) => `${String(hour).padStart(2, "0")}:00`;

// version is undefined until the settings are read, and changes on a save
function useBaselineStatus(cameraId, version) {
  const [status, setStatus] = useState("loading"); // loading | response | {failed}
  useEffect(() => {
    if (version === undefined) return undefined;
    let current = true;
    setStatus("loading");
    get(`/cameras/${cameraId}/baselines`).then(
      (response) => current && setStatus(response),
      (error) => current && setStatus({ failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [cameraId, version]);
  return status;
}

// "Gathering is not yet active for this camera: 9 groups this hour from
// live frames, 10 needed. Learned from <from> to <to>."
function readinessText(entry) {
  const state = entry.active ? "Gathering is active" : "Gathering is not yet active for this camera";
  const period = entry.data_from && entry.data_to ? ` Learned from ${timeText(entry.data_from)} to ${timeText(entry.data_to)}.` : "";
  return `${state}: ${entry.n} groups this hour from ${INPUTS[entry.input]}, ${entry.n_min} needed.${period}`;
}

function GatheringStatus({ status, frozen }) {
  if (status === "loading") return <p className="muted">Loading baseline status…</p>;
  if (status.failed) {
    return (
      <p role="alert" className="admin-failed">
        Baseline status not loaded: {status.failed}
      </p>
    );
  }
  const input = "frame";
  const entry = status.baselines.find((b) => b.feature === "gathering" && b.input === input);
  return (
    <section aria-label="Baseline status" className="admin-baseline-status">
      <p>
        {entry
          ? readinessText(entry)
          : `Gathering is not yet active for this camera: no baseline from ${INPUTS[input]} yet.`}
      </p>
      {frozen &&
        (entry?.active ? (
          <p>Learning disabled: the baseline is frozen and no longer updated.</p>
        ) : (
          <p>Learning disabled - insufficient baseline</p>
        ))}
    </section>
  );
}

// The group sizes of the frame baseline for the current hour
// (#887, FR-184), from GET /cameras/{id}/baselines/gathering/distribution:
// one bar per size, the flagged ones hatched as in the Wrong way chart, and
// the threshold in words. While the typed percentile differs from the saved
// one the chart is a preview. Threshold and flags are the API's, from the
// detector's scoring (#878).
const W = 320;
const H = 120;
function GatheringChart({ cameraId, hour, input, saved, draft }) {
  const { chart, preview, pending } = useDistribution(
    cameraId,
    "gathering",
    "gathering_percentile",
    saved,
    draft,
    `hour=${hour}&input=${input}`,
  );
  const id = useId();

  let body = <ChartStatus chart={chart} />;
  if (chart !== "loading" && !chart.missing && !chart.failed) {
    const scale = countScale(chart.bins, H);
    const width = W / Math.max(chart.bins.length, 1);
    body = (
      <>
        <p id={`${id}-threshold`}>
          {chart.active
            ? `Group sizes of ${chart.threshold} or more are flagged.`
            : `Not active: ${chart.n_min - chart.n} more groups needed.`}
        </p>
        {chart.bins.length > 0 && (
          <svg
            role="img"
            aria-labelledby={`${id}-threshold ${id}-count`}
            viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 50}`}
            className="admin-dwell-chart admin-direction-chart"
          >
            <defs>
              <pattern id={`${id}-hatch`} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <rect width="6" height="6" />
                <line x1="0" y1="0" x2="0" y2="6" />
              </pattern>
            </defs>
            <CountAxis scale={scale} height={H} unit="Groups" id={`${id}-count`} />
            {chart.bins.map((bin, index) => {
              const height = H - scale.y(bin.count);
              return (
                <g key={bin.size}>
                  <rect
                    x={index * width}
                    y={H - height}
                    width={Math.max(width - 2, 1)}
                    height={height}
                    style={bin.flagged ? { fill: `url(#${id}-hatch)` } : undefined}
                    className={bin.flagged ? "flagged" : undefined}
                  />
                  <text x={index * width + width / 2} y={H + 14} textAnchor="middle">
                    {bin.size}
                  </text>
                </g>
              );
            })}
            <line x1={0} x2={W} y1={H} y2={H} />
          </svg>
        )}
      </>
    );
  }

  return (
    <section aria-label="Gathering baseline chart" className="admin-dwell">
      <div className="admin-dwell-head">
        <span>
          Groups at {at(hour)} from {INPUTS[input]}
        </span>
        {preview && <span className="admin-dwell-preview">Preview, not saved</span>}
        {pending && chart !== "loading" && <span className="muted">Loading…</span>}
      </div>
      {body}
    </section>
  );
}

// The Gathering radius over the camera still (#1005): a size reference, not a
// zone. The detector measures r_gather in normalised image coordinates, x and
// y each 0 to 1, so the shape is r of the still's width across and r of its
// height down, around the still's centre. Decoration only, as Compass.
export function GatheringRadius({ radius }) {
  return (
    <div aria-hidden="true" className="admin-gathering-radius">
      <svg viewBox="0 0 1 1" preserveAspectRatio="none">
        <ellipse cx="0.5" cy="0.5" rx={radius} ry={radius} />
      </svg>
    </div>
  );
}

// the typed radius when the API allows it, else null
function radiusOf(parameter, value) {
  const r = Number(value);
  if (value === "" || !Number.isFinite(r)) return null;
  if (parameter.min !== undefined && r < parameter.min) return null;
  if (parameter.min_exclusive !== undefined && r <= parameter.min_exclusive) return null;
  if (parameter.max !== undefined && r > parameter.max) return null;
  if (parameter.max_exclusive !== undefined && r >= parameter.max_exclusive) return null;
  return r;
}

export default function GatheringSettings({ gathering, cameraId, still, info, onInfo, onDirty, onRadius }) {
  const { settings, setSettings, reload } = gathering;
  const [draft, setDraft] = useState(null);
  const [save, setSave] = useState(null); // null | saving | saved | {conflict} | {unknown} | {invalid} | {failed}
  const [advanced, setAdvanced] = useState(false);
  const [pendingSave, setPendingSave] = useState(false);
  const [custom, setCustom] = useState(false); // Custom chosen (#1005)
  const id = useId();
  const status = useBaselineStatus(cameraId, settings?.parameters ? settings.version : undefined);
  const frameBaseline = status?.baselines?.find((b) => b.feature === "gathering" && b.input === "frame");
  const radius = advanced && draft && settings?.parameters ? radiusOf(settings.parameters.r_gather, draft.r_gather) : null;

  useEffect(() => () => onDirty(false), [onDirty]);

  useEffect(() => {
    onRadius(radius);
  }, [onRadius, radius]);
  useEffect(() => () => onRadius(null), [onRadius]);

  // read or read again: the draft starts from the saved settings
  useEffect(() => {
    setDraft(settings?.parameters ? draftOf(settings) : null);
    setCustom(false);
    onDirty(false);
  }, [settings]);

  if (settings === "loading" || (settings?.parameters && !draft)) {
    return <p className="muted">Loading Gathering settings…</p>;
  }
  if (!settings || settings === "absent") return <p>Gathering settings are not available for Camera {cameraId}.</p>;
  if (settings.failed) {
    return (
      <p role="alert" className="admin-failed">
        Gathering settings not loaded: {settings.failed}
      </p>
    );
  }

  const { levels, parameters } = settings;
  const selected = custom ? "custom" : levelOf(levels, draft.gathering_percentile);
  // a response without learning_enabled learns, as the setting's default
  const learning = draft.learning_enabled !== false;
  const rebuilds = BASELINE.some((key) =>
    typeof settings[key] === "number" ? Number(draft[key]) !== settings[key] : draft[key] !== settings[key],
  );
  const restarts = ["r_gather", "t_confirm", "timezone"].some((key) =>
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
    ([key, message]) =>
      message && key !== "enabled" && (!advanced || ![...ADVANCED, "learning_enabled"].includes(key)),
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
      // the answer is the GET body with warnings, which Gathering never gives
      const saved = await put(`/cameras/${cameraId}/rules/gathering`, bodyOf(settings, draft));
      setSettings(saved); // the effect above takes the draft from it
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
      <h3>Gathering settings</h3>
      <GatheringStatus status={status} frozen={settings.learning_enabled === false} />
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
      <fieldset className="admin-levels">
        <legend>
          {parameters.gathering_percentile.label}{" "}
          <Info
            name={parameters.gathering_percentile.label}
            text={parameters.gathering_percentile.help}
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
              onChange={() => {
                setCustom(false);
                change("gathering_percentile", String(l.gathering_percentile));
              }}
            />
            {l.label}
          </label>
        ))}
        <label>
          <input
            type="radio"
            name={`${id}-level`}
            value="custom"
            checked={selected === "custom"}
            onChange={() => {
              setCustom(true);
              setAdvanced(true);
            }}
          />
          Custom <span className="muted">{draft.gathering_percentile}</span>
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
          {parameters.learning_enabled && (
            <div>
              <span className="admin-info-row">
                <label htmlFor={`${id}-learning_enabled`}>
                  <input
                    id={`${id}-learning_enabled`}
                    type="checkbox"
                    checked={learning}
                    aria-invalid={invalid.learning_enabled ? true : undefined}
                    aria-describedby={invalid.learning_enabled ? `${id}-learning_enabled-invalid` : undefined}
                    onChange={(event) => change("learning_enabled", event.target.checked)}
                  />
                  {parameters.learning_enabled.label}
                </label>
                <Info
                  name={parameters.learning_enabled.label}
                  text={parameters.learning_enabled.help}
                  info={info}
                  onInfo={onInfo}
                />
              </span>
              {fieldMessage("learning_enabled")}
              {!learning && <p className="muted">{LOCKED}</p>}
            </div>
          )}
          {ADVANCED.map((key) => {
            const parameter = parameters[key];
            const range = rangeText(parameter);
            return (
              <div key={key}>
                <span className="admin-info-row">
                  <label htmlFor={`${id}-${key}-input`}>{parameter.label}</label>
                  <Info name={parameter.label} text={parameter.help} info={info} onInfo={onInfo} />
                </span>
                {range && (
                  <small id={`${id}-${key}`} className="muted">
                    {range}
                  </small>
                )}
                {fieldMessage(key)}
                {key === "r_gather" && !still && (
                  <small className="muted">Radius preview unavailable: no camera image.</small>
                )}
                <input
                  id={`${id}-${key}-input`}
                  type={typeof settings[key] === "number" ? "number" : "text"}
                  name={key}
                  value={draft[key]}
                  step={typeof settings[key] === "number" ? (parameter.integer ? 1 : "any") : undefined}
                  disabled={!learning && BASELINE.includes(key)}
                  min={parameter.min}
                  max={parameter.max}
                  aria-invalid={invalid[key] ? true : undefined}
                  aria-describedby={
                    [range && `${id}-${key}`, invalid[key] && `${id}-${key}-invalid`].filter(Boolean).join(" ") ||
                    undefined
                  }
                  onChange={(event) => change(key, event.target.value)}
                />
              </div>
            );
          })}
        </div>
      )}
      {frameBaseline && (
        <GatheringChart
          cameraId={cameraId}
          hour={frameBaseline.hour}
          input="frame"
          saved={settings.gathering_percentile}
          draft={draft.gathering_percentile}
        />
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
      {!learning && rebuilds && (
        <p role="alert" className="admin-failed">
          Restore the changed settings or enable learning before saving.
        </p>
      )}
      <div className="admin-actions">
        <button
          type="button"
          className="button"
          onClick={() => consequences ? setPendingSave(true) : saveSettings()}
          disabled={save === "saving" || (!learning && rebuilds)}
        >
          Save settings
        </button>
        {(save === "saving" || save === "saved") && (
          <div role="status">{save === "saving" ? "Saving…" : "Settings saved."}</div>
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
      </div>
    </>
  );
}
