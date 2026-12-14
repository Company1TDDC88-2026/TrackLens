import { useEffect, useId, useState } from "react";
import { get, messagesOf, put } from "../api.js";
import Info from "../components/Info.jsx";
import DwellChart from "./admin/DwellChart.jsx";
import DirectionChart from "./admin/DirectionChart.jsx";
import { baselineTimeFormatter } from "./admin/baseline-time.js";

// A camera's statistical settings (FR-097), read from GET
// /cameras/{id}/statistics (ADR 0014) when the view opens, and edited here
// (FR-098, FR-099). Levels, labels, rates and ranges come only from the
// response's `levels` and `parameters`, never from UI code (CT3's contract).
// A level fills only its own detector's threshold; a threshold that matches
// no level shows that detector as Custom. The shown detector's switch and
// learning_enabled are checkboxes above the levels (#1111); Advanced settings
// shows every other entry of `parameters`. Each has its label and an (i) with
// its help (FR-120, #510);
// the key only names the input. It is Man down's toggle (#669): closed at
// first, its fields removed while closed, their values kept in the draft, and
// open or closed for the next camera like Man down's (#673). Read-only ones (k, timezone) show their
// value, and learning is editable as the response says. Save settings sends
// every loaded key of `statistics`, both levels and the loaded file_version
// to PUT (FR-100), on its own, never with a rule save. A 200 shows the saved versions and any
// warning; a 422 shows each message at its field and keeps the input; a 409
// offers to reload the saved settings; a 404 says the camera is unknown
// (FR-101). Nothing is saved on 422, 409 or 404.
//
// Each statistical view shows one detector (#672): its sensitivity group, its
// baseline and warning, and every parameter except the other detector's `own`
// ones, so a key the UI does not know shows in both views. Both routes are
// read once per camera and shared by the settings, the status and the
// warning. The detectors are keyed by their baseline feature, the `feature`
// GET /cameras/{id}/baselines returns (data model 02, section 2.10); `status`
// names the detector in the baseline status as the event list does (#674). A
// new statistical detector adds one entry at the end, with its feature as key
// and status "Statistical <its EVENTS label>" (AGENTS.md section 12).
const DETECTORS = {
  direction: {
    name: "Direction",
    label: "Statistical direction",
    status: "Statistical Wrong way",
    legend: "Direction sensitivity",
    level: "direction_sensitivity_level",
    threshold: "alpha",
    own: ["alpha", "d_min", "k", "direction_enabled"],
  },
  dwell: {
    name: "Long dwell",
    label: "Statistical Long dwell",
    status: "Statistical Long dwell",
    legend: "Long dwell sensitivity",
    level: "dwell_sensitivity_level",
    threshold: "dwell_percentile",
    own: ["dwell_percentile", "dwell_neighbour_hours", "dwell_enabled"],
  },
};

// numbers are kept as typed, so "0.0" is not rewritten while typing
const draftOf = (statistics) =>
  Object.fromEntries(
    Object.entries(statistics).map(([key, value]) => [key, typeof value === "number" ? String(value) : value]),
  );

// the level whose threshold equals the typed value, else "custom"
const levelOf = (levels, threshold, value) =>
  levels.find((l) => value !== "" && Number(value) === l[threshold])?.level ?? "custom";

// the PUT body: every loaded key, numbers as numbers again, an emptied number
// as null so the API rejects it
const bodyOf = ({ file_version, levels, statistics }, draft) => ({
  file_version,
  ...Object.fromEntries(
    Object.values(DETECTORS).map(({ level, threshold }) => [level, levelOf(levels, threshold, draft[threshold])]),
  ),
  statistics: Object.fromEntries(
    Object.entries(statistics).map(([key, value]) => [
      key,
      typeof value !== "number" ? draft[key] : draft[key] === "" ? null : Number(draft[key]),
    ]),
  ),
});

// FR-084: the camera's learning/baseline status for the shown detector, from
// GET /cameras/{camera_id}/baselines (FR-083, #527) as StatisticsSettings
// read it, with its own loading/error/empty state.
// No local copy of any learning algorithm, baseline construction or
// readiness logic (FR-085, #518, is a separate issue) — this only displays
// what the route returns. The raw wire field names are mapped to local
// names in one place (baselineRowsOf) so only this mapping needs to
// change if the response shape changes.
const baselineRowsOf = (baselines) =>
  (baselines ?? []).map((b) => ({
    feature: b.feature,
    trackCount: b.n,
    active: b.active,
    source: b.source,
    dataFrom: b.data_from,
    dataTo: b.data_to,
    builtAt: b.built_at,
  }));

// the route's `source`, in words; the route answers "built" when unknown (#674)
const SOURCES = { learned: "learned from recent tracks", built: "built from a fixed recording" };

// "4 Nov 2026, 09:49" in the browser's time zone, the same in every locale
// (#674), from the supplied times only — never the current time or a polling
// timestamp. en-US parts, as en-GB writes September "Sept".
const timeText = baselineTimeFormatter();

// "Statistical Long dwell is active. 100 tracks from <from> to <to>, built
// from a fixed recording on <built>." The period is left out unless both ends
// are known. No colon after the name: "dwell:" was the old raw text (46-510).
const statusText = (row) =>
  `${DETECTORS[row.feature].status} is ${row.active ? "active" : "not active"}. ${row.trackCount} tracks` +
  `${row.dataFrom && row.dataTo ? ` from ${timeText(row.dataFrom)} to ${timeText(row.dataTo)}` : ""}` +
  `, ${SOURCES[row.source] ?? "built"} on ${timeText(row.builtAt)}.`;

// Status (2026-11-11): tests/frontend/level2/statistics.spec.js 46-143 and
// 46-146 pass against this component. 46-142, 46-144 and 46-145
// (@issue-512) still fail, not because of this component:
// - 46-142, 46-144 switch camera and expect the Statistical/Long dwell
//   selection to survive it. Admin's <CameraConfig key={selected}> remounts
//   on camera change today, resetting eventType/detector to the defaults;
//   !331 (#513) lifts that state up to Admin and removes the reset. Blocked
//   on !331 merging, not implemented here to avoid duplicating that work.
// - 46-145 expects the same selection to survive a full page.reload(). No
//   code (main or !331) persists it across a reload (no hash/storage use
//   anywhere in src/frontend/src). This looks like a test assumption beyond
//   #512's or #513's scope; raised with the tester, not changed here.
function BaselineStatus({ status, detector }) {
  if (status === "loading") return <p className="muted">Loading baseline status…</p>;
  if (status.failed) {
    return (
      <p role="alert" className="admin-failed">
        Baseline status not loaded: {status.failed}
      </p>
    );
  }

  const rows = baselineRowsOf(status.baselines).filter((row) => row.feature === detector);
  return (
    <section aria-label="Baseline status" className="admin-baseline-status">
      <p>{status.learning_enabled ? "Learning on" : "Learning off"}</p>
      {rows.length === 0 ? (
        <p className="muted">No baseline data</p>
      ) : (
        <ul>
          {rows.map((row) => (
            <li key={row.feature}>{statusText(row)}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

// FR-085 (#518): a warning that the shown detector is not yet active because
// its baseline holds fewer than n_min tracks, and how many more are needed,
// from the settings' and the baselines' answers. Hidden while either is
// loading or has failed (46-376). No learning, baseline-building or save
// logic belongs here.
function DetectorWarnings({ settings, baselines, detector }) {
  if (settings === "loading" || !settings.statistics || baselines === "loading" || baselines.failed) return null;
  if (!settings.statistics[`${detector}_enabled`]) return null;

  const { n_min: nMin } = baselines;
  const count = baselines.baselines?.find((b) => b.feature === detector)?.n ?? null;
  if (count !== null && count >= nMin) return null;
  return (
    <ul className="admin-detector-warnings">
      <li role="status">
        {DETECTORS[detector].label} is not yet active for this camera: {nMin - (count ?? 0)} more tracks needed.
      </li>
    </ul>
  );
}

// "Allowed 0.002 to below 1, recommended up to 0.25", from `parameters` only
export function rangeText(p) {
  const from = p.min ?? (p.min_exclusive !== undefined ? `above ${p.min_exclusive}` : undefined);
  const to = p.max ?? (p.max_exclusive !== undefined ? `below ${p.max_exclusive}` : undefined);
  const allowed = from !== undefined && to !== undefined ? `${from} to ${to}`
    : from !== undefined ? `from ${from}` : to !== undefined ? `up to ${to}` : undefined;
  const recommended = p.recommended_min !== undefined && p.recommended_max !== undefined
    ? `${p.recommended_min} to ${p.recommended_max}`
    : p.recommended_min !== undefined ? `from ${p.recommended_min}`
    : p.recommended_max !== undefined ? `up to ${p.recommended_max}` : undefined;
  return [allowed && `Allowed ${allowed}`, recommended && `recommended ${recommended}`].filter(Boolean).join(", ");
}

// Admin asks before unsaved edits are discarded (#673), so the view reports
// them through onDirty as they happen: true on an edit, in its own event so
// the leave-page warning is on at once, false once the settings are read,
// saved, or shown for the other detector. Leaving the view, or showing the
// other detector, discards the draft; a failed save keeps it.
export default function StatisticsSettings({ cameraId, detector, advanced, setAdvanced, info, onInfo, onFlagged, onDirty }) {
  const [settings, setSettings] = useState("loading"); // loading | response | {unknown} | {failed}
  const [baselines, setBaselines] = useState("loading"); // loading | response | {failed}
  const [draft, setDraft] = useState(null);
  const [save, setSave] = useState(null); // null | saving | {saved} | {conflict} | {unknown} | {invalid} | {failed}
  const [loads, setLoads] = useState(0); // a reload after a 409 reads the settings again
  const id = useId();

  useEffect(() => () => onDirty(false), [onDirty]);

  useEffect(() => {
    let current = true;
    setSettings("loading");
    setDraft(null);
    onDirty(false);
    setSave(null);
    get(`/cameras/${cameraId}/statistics`).then(
      (response) => {
        if (!current) return;
        setSettings(response);
        setDraft(draftOf(response.statistics));
      },
      (error) => current && setSettings(error.status === 404 ? { unknown: true } : { failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [cameraId, loads]);

  useEffect(() => {
    let current = true;
    setBaselines("loading");
    get(`/cameras/${cameraId}/baselines`).then(
      (response) => current && setBaselines(response),
      (error) => current && setBaselines({ failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [cameraId]);

  // the other view's unsaved edits do not follow into this one
  useEffect(() => {
    if (!settings.statistics) return;
    setDraft(draftOf(settings.statistics));
    onDirty(false);
    setSave(null);
  }, [detector]);

  // the status and the warning stand above the settings in every state
  const view = (content) => (
    <>
      <BaselineStatus status={baselines} detector={detector} />
      <DetectorWarnings settings={settings} baselines={baselines} detector={detector} />
      {content}
    </>
  );

  if (settings === "loading") return view(<p className="muted">Loading statistical settings…</p>);
  if (settings.unknown) return view(<p>Camera {cameraId} is unknown.</p>);
  if (settings.failed) {
    return view(
      <p role="alert" className="admin-failed">
        Statistical settings not loaded: {settings.failed}
      </p>,
    );
  }

  const { levels, parameters } = settings;
  const { name, legend, level, threshold } = DETECTORS[detector];
  const hidden = Object.entries(DETECTORS).flatMap(([other, { own }]) => (other === detector ? [] : own));
  // shown above the levels, not under Advanced settings (#1111), if the API
  // returns them
  const switches = [`${detector}_enabled`, "learning_enabled"].filter((key) => parameters[key]);
  const selected = levelOf(levels, threshold, draft[threshold]);
  const invalid = save?.invalid ?? {};
  // an edited field's message no longer applies
  const change = (key, value) => {
    setDraft((d) => ({ ...d, [key]: value }));
    onDirty(true);
    if (key in invalid) setSave((s) => ({ invalid: { ...s.invalid, [key]: undefined } }));
  };
  // messages without a field on screen, such as a level, the other view's
  // setting or any parameter while Advanced settings is closed
  const unplaced = Object.entries(invalid).filter(
    ([key, message]) => message && !switches.includes(key) && (!advanced || !parameters[key] || hidden.includes(key)),
  );
  const describedBy = (key, own) => [own, invalid[key] && `${id}-${key}-invalid`].filter(Boolean).join(" ") || undefined;
  const fieldMessage = (key) =>
    invalid[key] && (
      <small id={`${id}-${key}-invalid`} className="admin-failed">
        {invalid[key]}
      </small>
    );

  async function saveSettings() {
    setSave("saving");
    try {
      const { warnings, ...saved } = await put(`/cameras/${cameraId}/statistics`, bodyOf(settings, draft));
      setSettings((s) => ({ ...s, ...saved }));
      onDirty(false);
      setSave({ saved: { versions: saved.config_versions, warnings } });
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

  return view(
    <>
      {switches.map((key) => (
        <div key={key}>
          <div className="admin-info-row">
            <label htmlFor={`${id}-${key}-input`}>
              <input
                id={`${id}-${key}-input`}
                type="checkbox"
                name={key}
                checked={draft[key]}
                disabled={!parameters[key].editable}
                aria-invalid={invalid[key] ? true : undefined}
                aria-describedby={describedBy(key)}
                onChange={(event) => change(key, event.target.checked)}
              />
              {parameters[key].label}
            </label>
            <Info name={parameters[key].label} text={parameters[key].help} info={info} onInfo={onInfo} />
          </div>
          {fieldMessage(key)}
        </div>
      ))}
      <fieldset className="admin-levels">
        <legend>{legend}</legend>
        {levels.map((l) => (
          <label key={l.level}>
            <input
              type="radio"
              name={level}
              value={l.level}
              checked={selected === l.level}
              onChange={() => change(threshold, String(l[threshold]))}
            />
            {l.label} <span className="muted">{l.rate}</span>
          </label>
        ))}
        <label>
          <input type="radio" name={level} value="custom" checked={selected === "custom"} onChange={() => {}} />
          Custom <span className="muted">{draft[threshold]}</span>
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
          {Object.entries(parameters).filter(([key]) => !hidden.includes(key) && !switches.includes(key)).map(([key, parameter]) => {
            const boolean = typeof draft[key] === "boolean";
            const range = !boolean && parameter.editable && rangeText(parameter);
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
                {boolean ? (
                  <input
                    id={`${id}-${key}-input`}
                    type="checkbox"
                    name={key}
                    checked={draft[key]}
                    disabled={!parameter.editable}
                    aria-invalid={invalid[key] ? true : undefined}
                    aria-describedby={describedBy(key)}
                    onChange={(event) => change(key, event.target.checked)}
                  />
                ) : (
                  <input
                    id={`${id}-${key}-input`}
                    type={typeof settings.statistics[key] === "number" ? "number" : "text"}
                    name={key}
                    value={draft[key]}
                    readOnly={!parameter.editable}
                    step={parameter.integer ? 1 : "any"}
                    min={parameter.min}
                    max={parameter.max}
                    aria-invalid={invalid[key] ? true : undefined}
                    aria-describedby={describedBy(key, range && `${id}-${key}`)}
                    onChange={(event) => change(key, event.target.value)}
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
      {detector === "dwell" && (
        <DwellChart
          cameraId={cameraId}
          timezone={settings.statistics.timezone}
          saved={settings.statistics.dwell_percentile}
          draft={draft.dwell_percentile}
        />
      )}
      {detector === "direction" && (
        <DirectionChart
          cameraId={cameraId}
          saved={settings.statistics.alpha}
          draft={draft.alpha}
          onFlagged={(bins) => onFlagged?.(bins, settings.statistics.k)} // k for the dial on the still (#1162)
        />
      )}
      <div className="admin-actions">
        <button type="button" className="button" onClick={saveSettings} disabled={save === "saving"}>
          Save settings
        </button>
        {(save === "saving" || save?.saved) && (
          <div role="status">
            {save === "saving" && <p>Saving…</p>}
            {save?.saved && (
              <>
                <p>
                  Settings saved. {name} version {save.saved.versions[detector]}.
                </p>
                {save.saved.warnings.length > 0 && (
                  <ul>
                    {save.saved.warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        )}
        {save?.invalid && (
          <div role="alert" className="admin-failed">
            <p>Settings not saved: correct the marked values.</p>
            {unplaced.length > 0 && (
              <ul>
                {unplaced.map(([key, message]) => (
                  <li key={key}>
                    {key}: {message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {save?.conflict && (
          <p role="alert" className="admin-failed">
            These settings were changed elsewhere since they were loaded; nothing saved.{" "}
            <button type="button" className="button" onClick={() => setLoads((n) => n + 1)}>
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
