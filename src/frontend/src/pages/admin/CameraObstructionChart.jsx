import { useEffect, useId, useState } from "react";
import { get, messagesOf } from "../../api.js";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { HighSpeedHourSelect, hourIn, hourLabel } from "./HighSpeedChart.jsx";

const W = 240;
const H = 140;

// FR-393/394–399 (#1260): #1257 supplies complete healthy windows and the
// detector's comparisons. Missing or malformed data must never become zeros.
function validDistribution(chart, cameraId, hour) {
  try {
    if (typeof chart?.timezone !== "string" || !chart.timezone) return false;
    hourIn(chart.timezone);
    const { settings, condition } = chart;
    return chart.camera_id === cameraId && chart.hour === hour &&
      typeof chart.baseline_id === "string" && chart.baseline_id.length > 0 &&
      Number.isInteger(chart.n) && chart.n >= 0 && chart.sample_count === chart.n &&
      Number.isInteger(chart.n_min) && chart.n_min > 0 &&
      chart.unit === "distinct tracks per window" &&
      Number.isFinite(chart.window_seconds) && chart.window_seconds > 0 &&
      typeof chart.active === "boolean" && typeof chart.detector_enabled === "boolean" &&
      typeof chart.readiness === "string" && typeof chart.baseline_readiness === "string" &&
      (chart.input_readiness === null || typeof chart.input_readiness === "string") &&
      (chart.expected === null || Number.isInteger(chart.expected) && chart.expected >= 0) &&
      Number.isFinite(settings.window_seconds) && settings.window_seconds > 0 &&
      Number.isInteger(settings.k_windows) && settings.k_windows > 0 &&
      Number.isFinite(settings.lower_percentile) && settings.lower_percentile >= 0 && settings.lower_percentile <= 100 &&
      chart.n_min === settings.n_min_baseline &&
      Number.isFinite(settings.a_min) && settings.a_min > 0 &&
      condition.operator === "==" && condition.value === (chart.active ? 0 : null) &&
      condition.consecutive_windows === settings.k_windows &&
      condition.minimum_expected_activity === settings.a_min &&
      condition.requires_healthy_windows === true && condition.requires_no_active_event === true &&
      Array.isArray(chart.bins) && chart.bins.every((bin, index) =>
        Number.isInteger(bin?.tracks) && bin.tracks >= 0 &&
        (index === 0 || bin.tracks > chart.bins[index - 1].tracks) &&
        Number.isInteger(bin.count) && bin.count > 0 &&
        (chart.active ? typeof bin.flagged === "boolean" : bin.flagged === null)) &&
      chart.bins.reduce((total, bin) => total + bin.count, 0) === chart.n;
  } catch {
    return false;
  }
}

// Bind an answer to the selection and saved version before displaying it.
// A late answer cannot replace a newer camera/hour, even during debounce.
function useObstructionDistribution(cameraId, hour, timezone, settings, available) {
  const key = JSON.stringify([cameraId, hour, timezone, settings.version, settings.enabled, available]);
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    if (!available) return;
    let current = true;
    const timer = setTimeout(() => {
      get(`/cameras/${cameraId}/baselines/camera_obstruction/distribution?hour=${hour}`).then(
        (chart) => current && setAnswer({ key, chart: validDistribution(chart, cameraId, hour)
          ? chart : { failed: "Invalid baseline response." } }),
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

function Histogram({ bins, active }) {
  const id = useId();
  const maximum = Math.max(1, ...bins.map((bin) => bin.tracks));
  const width = Math.min(24, W / (maximum + 1));
  const x = (tracks) => width / 2 + tracks / maximum * (W - width);
  const scale = countScale(bins, H);
  const ticks = [...new Set([0, Math.round(maximum / 2), maximum])];
  return (
    <>
      <svg role="img" aria-labelledby={`${id}-title ${id}-count`} aria-describedby={`${id}-axis`}
        viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 50}`} className="admin-dwell-chart">
        <title id={`${id}-title`}>Camera obstruction baseline histogram</title>
        <defs>
          <pattern id={`${id}-eligible`} width="6" height="6" patternUnits="userSpaceOnUse">
            <rect width="6" height="6" style={{ fill: "#c24632" }} />
            <path d="M-1,1 l2,-2 M0,6 l6,-6 M5,7 l2,-2" stroke="white" strokeWidth="1.5" />
          </pattern>
        </defs>
        <CountAxis scale={scale} height={H} unit="Baseline windows" id={`${id}-count`} />
        {bins.map((bin) => (
          <rect key={bin.tracks} x={x(bin.tracks) - width / 2} y={scale.y(bin.count)}
            width={width} height={H - scale.y(bin.count)}
            style={{ fill: active && bin.flagged === true ? `url(#${id}-eligible)` : "#64748b" }}>
            <title>{`${bin.tracks} distinct tracks per window: ${bin.count} baseline windows${active && bin.flagged === true ? "; meets value condition" : ""}`}</title>
          </rect>
        ))}
        <line x1={0} x2={W} y1={H} y2={H} />
        {ticks.map((value) => <text key={value} x={x(value)} y={H + 16} textAnchor="middle">{value}</text>)}
        {active && <g className="admin-dwell-cutoff">
          <line x1={x(0)} x2={x(0)} y1={0} y2={H} />
          <text x={x(0) + 4} y={-2}>= 0</text>
        </g>}
      </svg>
      <p id={`${id}-axis`}>Distinct tracks per window (count)</p>
      <p>Vertical axis: baseline windows (samples).
        {active ? " Striped bars meet the zero-count value condition; the dashed line marks zero."
          : " Value condition inactive; no currently eligible values are highlighted."}</p>
      <details>
        <summary>Exact sample counts</summary>
        <ul>{bins.map((bin) => <li key={bin.tracks}>
          {bin.tracks} distinct tracks per window: {bin.count} baseline windows
          {active && bin.flagged === true ? " — meets value condition" : ""}
        </li>)}</ul>
      </details>
    </>
  );
}

export default function CameraObstructionChart({ cameraId, settings, baselines, edited }) {
  const entry = baselines.baselines?.find((baseline) => baseline.feature === "activity_count");
  // Keep the chosen hour over saves/resets and clock changes. If status omits
  // a copy, probe using the saved timezone, then discover the published zone.
  const [selection, setSelection] = useState(null);
  const timezone = selection?.timezone ?? entry?.timezone ?? settings.timezone;
  const hour = selection?.hour ?? hourIn(timezone);
  const available = baselines !== "loading";
  const chart = useObstructionDistribution(cameraId, hour, timezone, settings, available);
  const changedTimezone = typeof chart.timezone === "string" && chart.timezone !== timezone;
  const shown = changedTimezone ? "loading" : chart;
  useEffect(() => {
    if (changedTimezone) setSelection({ timezone: chart.timezone, hour: hourIn(chart.timezone) });
    else if (available && !selection) setSelection({ timezone, hour });
  }, [available, selection, timezone, hour, chart.timezone, changedTimezone]);
  const active = shown.active === true && shown.detector_enabled === true && settings.enabled === true;
  return (
    <section aria-label="Camera obstruction baseline chart" className="admin-dwell">
      <h4>Activity distribution</h4>
      <HighSpeedHourSelect timezone={timezone} hour={hour}
        onChange={(value) => setSelection({ timezone, hour: value })} />
      <p>Camera {cameraId} · {hourLabel(hour)} · {timezone}</p>
      {edited && <p>The chart uses saved detection settings. Save settings to update its conditions and readiness.</p>}
      {shown === "loading" ? <p role="status">Loading baseline…</p>
        : shown.missing ? <p>No baseline data.</p>
        : shown.failed ? <p role="alert">Unable to load baseline: {shown.failed}</p>
        : <>
          <p>{shown.n} baseline windows; {shown.n_min} needed (N_activity). Baseline: {shown.baseline_id}.</p>
          <p>Observation window W = {shown.window_seconds} seconds.</p>
          <p>{active ? "Detection available for these settings."
            : `Detection inactive: ${settings.enabled ? shown.readiness : "Disabled"}.`}
            {" "}Baseline readiness: {shown.baseline_readiness}.
            {" "}Metadata input: {shown.input_readiness ?? "Unknown (health not yet established)"}.</p>
          {shown.n > 0 ? <Histogram bins={shown.bins} active={active} />
            : <p>No baseline data for this local hour.</p>}
          <p>One sample counts distinct track IDs observed over the entire complete healthy window,
            {" "}W = {shown.window_seconds} seconds, including genuine zero-count windows.
            {" "}Missing, incomplete or unhealthy windows are excluded, never zero samples.
            {" "}These are baseline observations, not detected events or persons in one frame or completed tracks.</p>
          <p>Lower-percentile expected count ({shown.settings.lower_percentile}th percentile):
            {" "}{shown.expected === null ? "unavailable until enough baseline windows exist" : `${shown.expected} distinct tracks per window`}.
            {" "}Expected count must be ≥ A_min = {shown.condition.minimum_expected_activity} tracks per window.</p>
          <p>Value condition: observed count = 0 distinct tracks per window.
            {" "}A nonzero count below the baseline percentile does not qualify.
            {" "}A highlighted value alone does not guarantee an event or prove physical obstruction.</p>
          <p>Detection requires monitoring enabled, healthy metadata delivery and K = {shown.condition.consecutive_windows}
            {" "}consecutive complete zero-count windows. At least N_activity = {shown.n_min} baseline windows
            {" "}and an expected lower-percentile count ≥ A_min = {shown.condition.minimum_expected_activity}
            {" "}must hold throughout confirmation, including across local hours.</p>
          <p>Detection window W = {shown.settings.window_seconds} seconds.
            {" "}Confirmation span W × K = {shown.settings.window_seconds * shown.condition.consecutive_windows} seconds;
            {" "}this is not a guaranteed delay after a physical blockage.
            {" "}A nonqualifying window breaks the pending sequence. An active obstruction event suppresses another
            {" "}until a healthy window contains at least one track.
            {" "}Inactive status is not proof of physical obstruction.</p>
        </>}
    </section>
  );
}
