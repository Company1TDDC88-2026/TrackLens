import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { baselineTimeFormatter } from "./baseline-time.js";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { HighSpeedHourSelect, hourIn, hourLabel } from "./HighSpeedChart.jsx";
import { busy, failed, Info, missingRule, ruleState } from "./shared.jsx";

// Overcrowding (FR-260, #1146): one Enable checkbox per camera, saved with
// PUT /cameras/{id}/rules/overcrowding. It switches the camera's events only:
// the baseline keeps learning while they are off. The service answers enabled
// true for a camera with nothing saved. The detector settings are a defaults
// file only and are not shown here.
//
// The view keeps its own draft and reports unsaved edits through onDirty, as
// Sudden scatter's (SuddenScatter.jsx), so Admin's unsaved-changes handling
// covers this statistical event. Leaving the view or choosing another camera
// discards the draft.
const rulePath = (cameraId) => `/cameras/${cameraId}/rules/overcrowding`;

export const overcrowdingState = (rule) => ruleState(rule, (configuration) => configuration.enabled === true);

// The camera's saved setting, read when Admin opens so the Event list shows
// its state (#697); a delete reads it again. save is the shared save and
// delete status, so Clear all rules is off while either runs.
export function useOvercrowdingRule(cameraId, loadSavedRule) {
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

// Overcrowding's baseline (#1229, FR-084, FR-184): the overcrowding entry of
// GET /cameras/{id}/baselines, read when the view opens, and a chart of one
// local hour's people counts from GET
// /cameras/{id}/baselines/overcrowding/distribution?hour=, starting at the
// current hour in the baseline's timezone. The percentile is the defaults
// file's (ADR 0016), so there is no preview. Counts, threshold and flags are
// the API's, from the detector's own threshold; nothing is computed here.
const timeText = baselineTimeFormatter();
const W = 260;
const H = 150;
const entryOf = (status) => status.baselines?.find((b) => b.feature === "overcrowding");

function useBaselineStatus(cameraId) {
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    let current = true;
    get(`/cameras/${cameraId}/baselines`).then(
      (response) => current && setAnswer({ cameraId, status: Array.isArray(response?.baselines)
        ? response : { failed: "Invalid baseline status response." } }),
      (error) => current && setAnswer({ cameraId, status: { failed: error.message } }),
    );
    return () => {
      current = false;
    };
  }, [cameraId]);
  return answer?.cameraId === cameraId ? answer.status : "loading";
}

// "Overcrowding is active: 40 samples this hour, 30 needed. Last update: …"
function readinessText(entry, enabled) {
  const state = enabled && entry.active ? "Overcrowding is active" : "Overcrowding is not active for this camera";
  const update = entry.built_at ? ` Last update: ${timeText(entry.built_at)}.` : " Last update: none yet.";
  return `${state}: ${entry.n} samples this hour, ${entry.n_min} needed.${update}`;
}

function OvercrowdingStatus({ status, enabled }) {
  if (status === "loading") return <p role="status">Loading baseline status…</p>;
  if (status.failed) {
    return (
      <p role="alert" className="admin-failed">
        Unable to load baseline status: {status.failed}
      </p>
    );
  }
  const entry = entryOf(status);
  return (
    <section aria-label="Baseline status" className="admin-baseline-status">
      <p>{entry ? readinessText(entry, enabled) : "No baseline status available for this camera."}</p>
      {!enabled && <p>Detection inactive: Disabled.</p>}
      <p>The baseline keeps learning while events are off.</p>
    </section>
  );
}

// One bar per people count. Stripes and a labelled boundary supplement colour;
// the boundary follows the threshold's bar because equality is not high.
function Histogram({ bins, threshold, active, labelledBy }) {
  const axisId = `${useId()}-count`;
  const scale = countScale(bins, H);
  const width = W / bins.length;
  const line = threshold === null ? null : Math.min(threshold + 1, bins.length) * width;
  const tickStep = Math.max(1, Math.ceil(bins.length / 6));
  return (
    <svg role="img" aria-labelledby={`${labelledBy} ${axisId}`} viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 72}`} className="admin-dwell-chart">
      <defs>
        <pattern id={`${axisId}-eligible`} width="6" height="6" patternUnits="userSpaceOnUse">
          <rect width="6" height="6" style={{ fill: "#c24632" }} />
          <path d="M-1,1 l2,-2 M0,6 l6,-6 M5,7 l2,-2" stroke="white" strokeWidth="1.5" />
        </pattern>
      </defs>
      <CountAxis scale={scale} height={H} unit="Intervals" id={axisId} />
      {bins.map((bin, index) => {
        const height = H - scale.y(bin.count);
        return (
          <g key={bin.people}>
            <rect x={index * width} y={H - height} width={Math.max(width - 1, 1)} height={height}
              style={{ fill: active && bin.flagged === true ? `url(#${axisId}-eligible)` : "#64748b" }}>
              <title>{`${bin.people} people: ${bin.count} intervals${active && bin.flagged === true ? ", flagged — meets value condition" : ""}`}</title>
            </rect>
            {(index % tickStep === 0 || index === bins.length - 1 && index % tickStep > tickStep / 2) &&
              <text x={index * width + width / 2} y={H + 16} textAnchor="middle">{bin.people}</text>}
          </g>
        );
      })}
      <line x1={0} x2={W} y1={H} y2={H} />
      <text x={W / 2} y={H + 36} textAnchor="middle">People (count)</text>
      {line !== null && (
        <g className="admin-dwell-cutoff">
          <line x1={line} x2={line} y1={0} y2={H} />
          <text x={line > W / 2 ? line - 4 : line + 4} y={-4} textAnchor={line > W / 2 ? "end" : "start"}>
            {`> ${threshold}`}
          </text>
        </g>
      )}
    </svg>
  );
}

// A saved enable change is part of the request identity, as are camera/hour.
// A late answer can never become the current selection, even during debounce.
function useOvercrowdingDistribution(cameraId, hour, timezone, configuration) {
  const key = JSON.stringify([cameraId, hour, timezone, configuration.version, configuration.enabled]);
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      get(`/cameras/${cameraId}/baselines/overcrowding/distribution?hour=${hour}`).then(
        (chart) => {
          if (!current) return;
          const valid = chart?.camera_id === cameraId && chart.hour === hour &&
            typeof chart.timezone === "string" && chart.timezone.length > 0 &&
            Number.isInteger(chart.n) && chart.n >= 0 && chart.sample_count === chart.n &&
            Number.isInteger(chart.n_min) && chart.n_min > 0 &&
            typeof chart.active === "boolean" && typeof chart.readiness === "string" &&
            Array.isArray(chart.bins) && chart.bins.every((bin, index) => bin?.people === index &&
              Number.isInteger(bin.count) && bin.count >= 0 &&
              (chart.active ? typeof bin.flagged === "boolean" : bin.flagged === null)) &&
            chart.bins.reduce((total, bin) => total + bin.count, 0) === chart.n &&
            chart.condition?.operator === ">" && chart.condition.consecutive_intervals === 2 &&
            chart.condition.requires_no_active_event === true &&
            Number.isFinite(chart.condition.interval_seconds) && chart.condition.interval_seconds > 0 &&
            (!chart.active || (Number.isFinite(chart.threshold) && chart.condition.value === chart.threshold &&
              Number.isFinite(chart.percentile)));
          let timezoneValid = false;
          try {
            hourIn(chart?.timezone);
            timezoneValid = true;
          } catch {
            timezoneValid = false;
          }
          setAnswer({ key, chart: valid && timezoneValid ? chart : { failed: "Invalid baseline response." } });
        },
        (error) => current && setAnswer({ key, chart: error.body?.error === "baseline_not_found"
          ? { missing: true }
          : { failed: Object.values(messagesOf(error.body)).join(" ") || error.message } }),
      );
    }, 300);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [key]);
  return answer?.key === key ? answer.chart : "loading";
}

function Chart({ cameraId, timezone: baselineTimezone, configuration }) {
  // The initial hour stays selected when the clock advances or Enabled changes.
  const [{ timezone, hour }, setSelection] = useState(() => ({
    timezone: baselineTimezone ?? null,
    hour: baselineTimezone ? hourIn(baselineTimezone) : 0,
  }));
  // When status omits a copy, probe the existing route to distinguish missing
  // from unreadable data and discover the baseline timezone if it is readable.
  const chart = useOvercrowdingDistribution(cameraId, hour, timezone, configuration);
  const timezoneChanged = typeof chart.timezone === "string" && chart.timezone !== timezone;
  // A distribution may be newer than the status entry. Do not label its bins
  // with the old timezone, even before the corrected selection is rendered.
  const shown = timezoneChanged ? "loading" : chart;
  useEffect(() => {
    if (timezoneChanged) setSelection({ timezone: chart.timezone, hour: hourIn(chart.timezone) });
  }, [chart.timezone, timezoneChanged]);
  const id = useId();
  const active = shown.active === true && configuration.enabled === true;
  return (
    <section aria-label="Overcrowding baseline chart" className="admin-dwell">
      {timezone && <HighSpeedHourSelect timezone={timezone} hour={hour}
        onChange={(value) => setSelection({ timezone, hour: value })} />}
      <p>Camera {cameraId}{timezone && ` · ${hourLabel(hour)} · ${timezone}`}</p>
      {shown === "loading" ? <p role="status">Loading baseline chart…</p>
        : shown.missing ? <p>No baseline data.</p>
        : shown.failed ? <p role="alert">Unable to load baseline: {shown.failed}</p>
        : timezone && <>
          <p id={id}>
            {`${shown.n} samples at ${hourLabel(hour)}. `}
            {active
              ? `Active. People counts strictly above the threshold of ${shown.threshold} are flagged (${shown.percentile}th percentile). Equality is not high.`
              : `Not active: ${configuration.enabled ? shown.readiness : "Disabled"}. ${shown.n_min} samples needed.`}
          </p>
          <p>One baseline sample is the first valid frame in each fixed {shown.condition.interval_seconds}-second interval,
            counting distinct Human track IDs (Human in that frame or earlier in the same track).
            {" "}Zero-person observations are included; intervals without a valid frame are missing samples.
            {" "}These are baseline observations, not detected events. The threshold uses historical baseline samples.</p>
          <p>An event requires high observations in {shown.condition.consecutive_intervals} consecutive {shown.condition.interval_seconds}-second intervals
            {" "}while no Overcrowding event is active. Another event is suppressed until a valid, baseline-ready observation
            {" "}is at or below its applicable threshold. Missing intervals do not end an active event.
            {" "}A highlighted value alone does not guarantee an event.</p>
          {shown.n > 0 ? <>
            <Histogram bins={shown.bins} threshold={active ? shown.threshold : null} active={active} labelledBy={id} />
            <p className="muted">Horizontal axis: People (count). Vertical axis: Intervals (baseline samples).
              {active ? " Striped bars meet the value condition; the dashed line marks its boundary."
                : " Value condition inactive; no currently eligible values are highlighted."}</p>
            <details>
              <summary>Exact sample counts</summary>
              <ul>{shown.bins.map((bin) => <li key={bin.people}>
                {bin.people} people: {bin.count} baseline samples
                {active && bin.flagged === true ? " — meets value condition" : ""}
              </li>)}</ul>
            </details>
          </> : <p>No baseline data for this local hour.</p>}
        </>}
    </section>
  );
}

// The baseline's timezone sets the initial hour, independently of the browser.
function OvercrowdingBaseline({ cameraId, configuration }) {
  const status = useBaselineStatus(cameraId);
  const entry = status !== "loading" && !status.failed ? entryOf(status) : undefined;
  return (
    <>
      <OvercrowdingStatus status={status} enabled={configuration.enabled} />
      {status !== "loading" && !status.failed && <Chart key={cameraId} cameraId={cameraId}
        timezone={entry?.timezone} configuration={configuration} />}
    </>
  );
}

export function OvercrowdingSettings({ rule, info, onInfo, onDirty }) {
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
        <h3>Overcrowding configuration</h3>
        {loaded === "loading" && <p className="muted">Loading Overcrowding settings…</p>}
        {loaded === "absent" && <p className="muted">Overcrowding settings are not available for this camera.</p>}
        {loaded.failed && (
          <p role="alert" className="admin-failed">
            Overcrowding settings not available: {loaded.failed}.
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
      <h3>Overcrowding configuration</h3>
      <div className="admin-info-row man-down-info-row">
        <label htmlFor={`${id}-enabled`}>
          <input id={`${id}-enabled`} type="checkbox" checked={enabled} onChange={(e) => change(e.target.checked)} />
          Enabled
        </label>
        <Info name="Enabled" textKey="Overcrowding enabled" info={info} onInfo={onInfo} />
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
      {enabled !== configuration?.enabled && <p>The chart uses the saved Enabled setting. Save rule to update detection status.</p>}
      <OvercrowdingBaseline cameraId={rule.cameraId} configuration={configuration} />
    </>
  );
}
