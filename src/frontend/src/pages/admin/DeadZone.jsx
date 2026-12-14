import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { hourLabel } from "./HighSpeedChart.jsx";
import { busy, failed, Info, missingRule, ruleState } from "./shared.jsx";

// Dead Zone (FR-294, #1181): one Enabled checkbox per camera, saved with
// PUT /cameras/{id}/rules/dead_zone. It switches the camera's events only:
// the baseline keeps learning while they are off. The service answers enabled
// false for a camera with nothing saved. The detector settings are a defaults
// file only and are not shown here.
//
// The view keeps its own draft and reports unsaved edits through onDirty, as
// Overcrowding's (Overcrowding.jsx), so Admin's unsaved-changes handling
// covers this statistical event. Leaving the view or choosing another camera
// discards the draft. Below it, the read-only baseline chart (#1284).
const rulePath = (cameraId) => `/cameras/${cameraId}/rules/dead_zone`;

export const deadZoneState = (rule) => ruleState(rule, (configuration) => configuration.enabled === true);

// The camera's saved setting, read when Admin opens so the Event list shows
// its state (#697); a delete reads it again. save is the shared save and
// delete status, so Clear all rules is off while either runs.
export function useDeadZoneRule(cameraId, loadSavedRule) {
  const [configuration, setConfiguration] = useState(null);
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready"); // loading | ready | absent | {failed}
  const [save, setSave] = useState(null); // null | saving | {saved} | {failed} | deleting
  const [reads, setReads] = useState(0);
  const request = useRef(0);

  useEffect(() => {
    request.current += 1;
    setSave(null);
    if (!loadSavedRule) return;
    let current = true;
    setLoaded("loading");
    get(rulePath(cameraId)).then(
      (rule) => {
        if (!current) return;
        setConfiguration(rule);
        setLoaded("ready");
      },
      (error) => {
        if (current) setLoaded(missingRule(error) ? "absent" : { failed: error.message });
      },
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, cameraId, reads]);

  // a newer save or another camera makes an answer stale
  async function saveRule(enabled) {
    const mine = (request.current += 1);
    setSave("saving");
    try {
      const saved = await put(rulePath(cameraId), { enabled });
      if (request.current !== mine) return;
      setConfiguration(saved);
      setSave({ saved: true });
    } catch (error) {
      if (request.current !== mine) return;
      const messages = error.status === 422 ? Object.values(messagesOf(error.body)) : [];
      setSave({ failed: messages.join(" ") || error.message });
    }
  }

  // Clear all rules (#671): answers null, or why it failed
  async function deleteRule() {
    setSave("deleting");
    try {
      await del(rulePath(cameraId));
      setReads((n) => n + 1);
      return null;
    } catch (error) {
      setSave(null);
      return error.message;
    }
  }

  return { cameraId, configuration, loaded, save, saveRule, deleteRule };
}

// Dead Zone's baseline (#1284, FR-184, FR-290, FR-291): GET /cameras/{id}/
// baselines/dead_zone/distribution as a 24-hour bar chart of the share of
// observed prior dates with Human presence, with the defaults file's maximum
// share as a line, and the same values in a table. Counts, readiness and
// whether an hour qualifies are the API's, from the detector's own rule;
// nothing is computed here. The answer is per camera and saved Enabled; a
// late answer for another selection is never shown. When the local hour or
// date of the baseline's timezone passes the answer's, the chart is asked
// again. Both dropdowns, the table and the baseline's details, start closed (#1327).
const W = 384;
const H = 150;
const READINESS = ["missing", "insufficient", "ready"];
const percent = (share) => `${Number((share * 100).toFixed(1))}%`;

function localNow(timeZone) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone, year: "numeric", month: "2-digit", day: "2-digit", hour: "numeric", hourCycle: "h23",
  }).formatToParts(new Date()).map(({ type, value }) => [type, value]));
  return { date: `${parts.year}-${parts.month}-${parts.day}`, hour: Number(parts.hour) };
}

function validChart(chart, cameraId) {
  if (chart?.camera_id !== cameraId || typeof chart.baseline_id !== "string" ||
    typeof chart.reference_date !== "string" || !Number.isInteger(chart.current_hour) ||
    !Number.isInteger(chart.min_observed_dates) || !Number.isFinite(chart.max_presence_share) ||
    typeof chart.detector_enabled !== "boolean" || !Array.isArray(chart.hours) || chart.hours.length !== 24) return false;
  try {
    localNow(chart.timezone);
  } catch {
    return false;
  }
  return chart.hours.every((entry, hour) => entry?.hour === hour &&
    Number.isInteger(entry.observed_dates) && Number.isInteger(entry.presence_dates) &&
    READINESS.includes(entry.readiness) && typeof entry.qualifies === "boolean" &&
    (entry.readiness === "missing"
      ? entry.observed_dates === 0 && entry.presence_share === null && !entry.qualifies
      : entry.observed_dates > 0 && Number.isFinite(entry.presence_share)));
}

function useDeadZoneChart(cameraId, enabled) {
  const [refresh, setRefresh] = useState(0);
  const key = JSON.stringify([cameraId, enabled, refresh]);
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    let current = true;
    get(`/cameras/${cameraId}/baselines/dead_zone/distribution`).then(
      (chart) => current && setAnswer({ key, chart: validChart(chart, cameraId) ? chart : { invalid: true } }),
      (error) => current && setAnswer({ key, chart: error.body?.error === "baseline_not_found"
        ? { missing: true } : { failed: error.message } }),
    );
    return () => {
      current = false;
    };
  }, [key]);
  const chart = answer?.key === key ? answer.chart : "loading";

  // a new local hour or date asks again
  useEffect(() => {
    if (!chart.hours) return undefined;
    const timer = setInterval(() => {
      const now = localNow(chart.timezone);
      if (now.date !== chart.reference_date || now.hour !== chart.current_hour) setRefresh((n) => n + 1);
    }, 60_000);
    return () => clearInterval(timer);
  }, [chart]);
  return chart;
}

// One bar per local hour. Qualifying hours are striped and marked with a
// check, insufficient hours are hatched, missing hours have no bar and a dash,
// so colour is never the only signal.
function HourChart({ chart, labelledBy }) {
  const id = useId();
  const width = W / 24;
  const y = (share) => H - share * H;
  const line = y(chart.max_presence_share);
  return (
    <svg role="img" aria-labelledby={labelledBy} viewBox={`-44 -28 ${W + 60} ${H + 72}`} className="admin-dwell-chart">
      <defs>
        <pattern id={`${id}-qualifies`} width="6" height="6" patternUnits="userSpaceOnUse">
          <rect width="6" height="6" style={{ fill: "#2f7d4f" }} />
          <path d="M-1,1 l2,-2 M0,6 l6,-6 M5,7 l2,-2" stroke="white" strokeWidth="1.5" />
        </pattern>
        <pattern id={`${id}-insufficient`} width="6" height="6" patternUnits="userSpaceOnUse">
          <rect width="6" height="6" style={{ fill: "#e2e8f0" }} />
          <path d="M-1,5 l2,2 M0,0 l6,6 M5,-1 l2,2" stroke="#64748b" strokeWidth="1" />
        </pattern>
      </defs>
      <text x={-40} y={-14}>Dates with Human presence</text>
      <line x1={0} x2={0} y1={0} y2={H} />
      {[0, 0.25, 0.5, 0.75, 1].map((share) => (
        <g key={share}>
          <line x1={-4} x2={0} y1={y(share)} y2={y(share)} />
          <text x={-8} y={y(share)} dy="0.35em" textAnchor="end">{percent(share)}</text>
        </g>
      ))}
      {chart.hours.map((entry) => {
        const x = entry.hour * width;
        const fill = entry.qualifies ? `url(#${id}-qualifies)`
          : entry.readiness === "insufficient" ? `url(#${id}-insufficient)` : "#64748b";
        const top = entry.presence_share === null ? H : y(entry.presence_share);
        return (
          <g key={entry.hour}>
            {entry.readiness === "missing"
              ? <text x={x + width / 2} y={H - 4} textAnchor="middle">–</text>
              : <rect x={x} y={Math.min(top, H - 2)} width={width - 1} height={Math.max(H - top, 2)} style={{ fill }}>
                <title>{`${hourLabel(entry.hour)}: ${percent(entry.presence_share)}, ${entry.readiness}${entry.qualifies ? ", qualifies" : ""}`}</title>
              </rect>}
            {entry.qualifies && <text x={x + width / 2} y={top - 4} textAnchor="middle">✓</text>}
            {entry.hour === chart.current_hour &&
              <text x={x + width / 2} y={H + 30} textAnchor="middle">now</text>}
            {entry.hour % 3 === 0 || entry.hour === 23
              ? <text x={x + width / 2} y={H + 16} textAnchor="middle">{String(entry.hour).padStart(2, "0")}</text> : null}
          </g>
        );
      })}
      <line x1={0} x2={W} y1={H} y2={H} />
      <text x={W / 2} y={H + 44} textAnchor="middle">Local hour</text>
      <g className="admin-dwell-cutoff">
        <line x1={0} x2={W} y1={line} y2={line} />
        <text x={W} y={line - 4} textAnchor="end">{`Maximum ${percent(chart.max_presence_share)}`}</text>
      </g>
    </svg>
  );
}

// each cell ends in a space, so a row reads as separate values in text
const Cell = ({ children }) => <td>{children}{" "}</td>;

function readinessText(entry, required) {
  if (entry.readiness === "missing") return "Missing history: no observed dates";
  if (entry.readiness === "insufficient") return `Insufficient: ${entry.observed_dates} of ${required} dates`;
  return "Ready";
}

function conditionText(entry, chart) {
  if (entry.qualifies) return "Qualifies";
  if (entry.readiness === "ready") return `No, above ${percent(chart.max_presence_share)}`;
  return "No, not ready";
}

function DeadZoneBaseline({ cameraId, enabled }) {
  const chart = useDeadZoneChart(cameraId, enabled);
  const id = useId();
  const ready = chart.hours?.filter((entry) => entry.readiness === "ready").length;
  return (
    <section aria-label="Dead Zone baseline chart" className="admin-dwell">
      <h4>Baseline</h4>
      {chart === "loading" ? <p role="status">Loading baseline chart…</p>
        : chart.missing ? <p>No baseline for this camera yet.</p>
        : chart.invalid ? <p role="alert" className="admin-failed">Baseline not available: the response is invalid.</p>
        : chart.failed ? <p role="alert" className="admin-failed">Baseline could not be loaded: {chart.failed}</p>
        : <>
          <p>Current hour: {hourLabel(chart.current_hour)} ({chart.timezone}) · Event publication: {chart.detector_enabled ? "On" : "Off"}
            {" "}· Baseline readiness: {ready} of 24 hours ready ({chart.min_observed_dates} observed dates needed)</p>
          <p id={id}>Share of observed prior dates with Human presence, per local hour.
            {" "}Maximum presence share: {percent(chart.max_presence_share)}.</p>
          <HourChart chart={chart} labelledBy={id} />
          <details>
            <summary>Exact values per hour</summary>
            <table>
              <thead>
                <tr><th>Hour</th><th>Observed prior dates</th><th>Human-presence dates</th><th>Presence share</th>
                  <th>Readiness</th><th>Baseline condition</th></tr>
              </thead>
              <tbody>
                {chart.hours.map((entry) => (
                  <tr key={entry.hour}>
                    <Cell>{hourLabel(entry.hour)}</Cell>
                    <Cell>{entry.observed_dates}</Cell>
                    <Cell>{entry.presence_dates}</Cell>
                    <Cell>{entry.presence_share === null ? "—" : percent(entry.presence_share)}</Cell>
                    <Cell>{readinessText(entry, chart.min_observed_dates)}</Cell>
                    <Cell>{conditionText(entry, chart)}</Cell>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
          <details>
            <summary>Baseline details</summary>
            <p>Camera {cameraId} · Baseline {chart.baseline_id} · {chart.timezone} · Reference date {chart.reference_date}.
              {" "}Only observed dates before the reference date count. The maximum share is read-only, from the detector
              {" "}defaults.</p>
            <p>Striped bars with a check qualify; hatched bars have too few observed dates; a dash is an hour
              {" "}without observed dates (missing history, not 0%).</p>
            <p>A qualifying hour only meets the historical baseline condition. An event also needs an eligible Human sighting,
              {" "}enabled event publication and no active visit. The baseline keeps learning while events are off.</p>
          </details>
        </>}
    </section>
  );
}

export function DeadZoneSettings({ rule, info, onInfo, onDirty }) {
  const id = useId();
  const { configuration, loaded, save } = rule;
  const [enabled, setEnabled] = useState(configuration?.enabled === true);

  useEffect(() => () => onDirty(false), [onDirty]);

  // read or saved again: the draft starts from the saved setting
  useEffect(() => {
    setEnabled(configuration?.enabled === true);
    onDirty(false);
  }, [configuration]);

  if (loaded !== "ready")
    return (
      <>
        <h3>Dead Zone configuration</h3>
        {loaded === "loading" && <p className="muted">Loading Dead Zone settings…</p>}
        {loaded === "absent" && <p className="muted">Dead Zone settings are not available for this camera.</p>}
        {loaded.failed && (
          <p role="alert" className="admin-failed">
            Dead Zone settings not available: {loaded.failed}.
          </p>
        )}
      </>
    );

  function change(value) {
    setEnabled(value);
    onDirty(true);
  }

  return (
    <>
      <h3>Dead Zone configuration</h3>
      <div className="admin-info-row man-down-info-row">
        <label htmlFor={`${id}-enabled`}>
          <input id={`${id}-enabled`} type="checkbox" checked={enabled} onChange={(e) => change(e.target.checked)} />
          Enabled
        </label>
        <Info name="Enabled" textKey="Dead Zone enabled" info={info} onInfo={onInfo} />
      </div>
      <div className="admin-actions">
        <button type="button" className="button" onClick={() => rule.saveRule(enabled)} disabled={busy(save)}>
          Save rule
        </button>
        <div role="status" className={failed(save) ? "admin-failed" : undefined}>
          {save === "saving" && "Saving…"}
          {save?.saved && "Rule saved."}
          {save?.failed && `Rule not saved: ${save.failed}`}
        </div>
      </div>
      <DeadZoneBaseline cameraId={rule.cameraId} enabled={configuration?.enabled === true} />
    </>
  );
}
