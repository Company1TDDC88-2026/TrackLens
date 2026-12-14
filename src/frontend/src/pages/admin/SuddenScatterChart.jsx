import { useEffect, useId, useState } from "react";
import { get, messagesOf } from "../../api.js";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { hourIn, hourLabel } from "./HighSpeedChart.jsx";

const HOURS = Array.from({ length: 24 }, (_, hour) => hour);
const W = 240;
const H = 140;
const number = (value) => Number(value.toFixed(1));
const ordinal = (value) => `${value}${value % 100 >= 11 && value % 100 <= 13 ? "th"
  : ({ 1: "st", 2: "nd", 3: "rd" }[value % 10] ?? "th")}`;

// Every answer belongs to its camera, hour, member minimum and saved version.
// Hide it immediately when any selection changes, including during debounce.
function useScatterDistribution(cameraId, hour, minimum, version, available, baselineStatus) {
  const key = JSON.stringify([cameraId, hour, minimum, version, available]);
  const [answer, setAnswer] = useState(null);
  useEffect(() => {
    if (!available) return;
    let current = true;
    const timer = setTimeout(() => {
      get(`/cameras/${cameraId}/baselines/sudden_scatter/distribution?hour=${hour}&n_min_scatter=${minimum}`).then(
        (chart) => {
          if (!current) return;
          // A missing/malformed response is never a baseline of zero samples.
          const valid = chart?.camera_id === cameraId && chart.hour === hour && typeof chart.timezone === "string" &&
            Number.isInteger(chart.n) && chart.n >= 0 && ["size", "speed"].every((name) => {
              const distribution = chart.distributions?.[name];
              return Array.isArray(distribution?.bins) && distribution.sample_count === chart.n &&
                Number.isFinite(distribution.step) && distribution.step > 0 &&
                distribution.bins.every((bin) => Number.isFinite(bin.value) && bin.value >= 0 &&
                  Number.isInteger(bin.count) && bin.count > 0) &&
                distribution.bins.reduce((total, bin) => total + bin.count, 0) === chart.n;
            }) && chart.settings?.n_min_scatter === minimum && chart.condition;
          setAnswer({ key, chart: valid ? chart : { failed: "Invalid baseline response." } });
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
  }, [key, baselineStatus]);
  return answer?.key === key ? answer.chart : "loading";
}

function Histogram({ distribution, active, label }) {
  const id = useId();
  const { bins, step } = distribution;
  const cutoff = active ? distribution.cutoff : null;
  const maximum = Math.max(step, ...bins.map((bin) => bin.value), cutoff ?? 0);
  const width = Math.min(24, W * step / (maximum + step));
  const x = (value) => width / 2 + value / maximum * (W - width);
  const scale = countScale(bins, H);
  const ticks = [...new Set([0, number(Math.round(maximum / 2 / step) * step), maximum])];
  return (
    <>
      <svg role="img" aria-labelledby={`${id}-title ${id}-count`} aria-describedby={`${id}-axis`}
        viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 50}`} className="admin-dwell-chart">
        <title id={`${id}-title`}>{label} baseline histogram</title>
        <defs>
          <pattern id={`${id}-eligible`} width="6" height="6" patternUnits="userSpaceOnUse">
            <rect width="6" height="6" style={{ fill: "#c24632" }} />
            <path d="M-1,1 l2,-2 M0,6 l6,-6 M5,7 l2,-2" stroke="white" strokeWidth="1.5" />
          </pattern>
        </defs>
        <CountAxis scale={scale} height={H} unit="Baseline samples" id={`${id}-count`} />
        {bins.map((bin) => {
          const flagged = active && bin.flagged === true;
          return (
            <rect key={bin.value} x={x(bin.value) - width / 2} y={scale.y(bin.count)}
              width={width} height={H - scale.y(bin.count)}
              style={{ fill: flagged ? `url(#${id}-eligible)` : "#64748b" }}>
              <title>{`${bin.value} ${distribution.unit}: ${bin.count} baseline samples${flagged ? "; meets value condition" : ""}`}</title>
            </rect>
          );
        })}
        <line x1={0} x2={W} y1={H} y2={H} />
        {ticks.map((value) => (
          <text key={value} x={x(value)} y={H + 16} textAnchor="middle">{value}</text>
        ))}
        {cutoff !== null && (
          <g className="admin-dwell-cutoff">
            <line x1={x(cutoff)} x2={x(cutoff)} y1={0} y2={H} />
            <text x={x(cutoff) > W / 2 ? x(cutoff) - 4 : x(cutoff) + 4} y={-2}
              textAnchor={x(cutoff) > W / 2 ? "end" : "start"}>
              {distribution.cutoff_inclusive ? "≥" : ">"} {cutoff}
            </text>
          </g>
        )}
      </svg>
      <p id={`${id}-axis`}>{label} ({distribution.unit})</p>
      <p>{active && cutoff !== null
        ? `Value condition: ${label.toLowerCase()} ${distribution.cutoff_inclusive ? "≥" : ">"} ${cutoff} ${distribution.unit}. Striped bars meet this value condition; the dashed line marks its boundary.`
        : "Value condition inactive; no currently eligible values are highlighted."}</p>
      <details>
        <summary>{label}: exact sample counts</summary>
        <ul>
          {bins.map((bin) => <li key={bin.value}>
            {bin.value} {distribution.unit}: {bin.count} baseline samples
            {active && bin.flagged === true ? " — meets value condition" : ""}
          </li>)}
        </ul>
      </details>
    </>
  );
}

// FR-391/394–399 (#1258): observations and comparisons come from #1257.
// Only the member minimum is previewable by this API; other draft settings
// must be saved before they can change its detector-consistent comparisons.
export default function SuddenScatterChart({ cameraId, baselines, settings, draft }) {
  const entry = baselines.baselines?.find((baseline) => baseline.feature === "scatter_size");
  const [discovered, setDiscovered] = useState(null);
  // The status route omits unreadable copies as well as absent ones. Probe
  // the distribution using the saved timezone when no status entry exists;
  // a successful answer then supplies the actual baseline timezone.
  const timezone = entry?.timezone ?? (discovered?.cameraId === cameraId && discovered.version === settings.version
    ? discovered.timezone : settings.timezone);
  const [selection, setSelection] = useState(null);
  const hour = timezone ? (selection?.cameraId === cameraId && selection.timezone === timezone
    ? selection.hour : hourIn(timezone)) : null;
  const minimum = draft.n_min_scatter === "" ? NaN : Number(draft.n_min_scatter);
  const parameter = settings.parameters.n_min_scatter;
  const valid = Number.isInteger(minimum) && minimum >= parameter.min && minimum <= parameter.max;
  const chart = useScatterDistribution(cameraId, hour, minimum, settings.version,
    baselines !== "loading" && !baselines.failed && valid, baselines);
  useEffect(() => {
    if (typeof chart.timezone === "string") {
      setDiscovered({ cameraId, version: settings.version, timezone: chart.timezone });
    }
  }, [cameraId, settings.version, chart.timezone]);
  const preview = valid && minimum !== settings.n_min_scatter;
  const edited = Object.keys(draft).some((key) => key !== "n_min_scatter" &&
    (typeof settings[key] === "number" ? Number(draft[key]) !== settings[key] : draft[key] !== settings[key]));
  let content;
  if (baselines === "loading") content = <p role="status">Loading baseline…</p>;
  else if (baselines.failed) content = <p role="alert">Unable to load baseline: {baselines.failed}</p>;
  else content = (
    <>
      <label>
        Local hour ({chart.timezone ?? timezone})
        <select value={hour} onChange={(event) => setSelection({ cameraId, timezone, hour: Number(event.target.value) })}>
          {HOURS.map((value) => <option key={value} value={value}>{hourLabel(value)}</option>)}
        </select>
      </label>
      <p>Camera {cameraId} · {hourLabel(hour)} · {chart.timezone ?? timezone}</p>
      {preview && <p className="admin-dwell-preview">Sample selection preview, not saved.</p>}
      {edited && <p>Charts use saved detection settings. Save edits to update the percentile, readiness and sample definition.</p>}
      {!valid ? <p>Enter a whole-number minimum group size from {parameter.min} to {parameter.max} to show baseline data.</p>
        : chart === "loading" ? <p role="status">Loading baseline…</p>
        : chart.missing ? <p>No baseline data.</p>
        : chart.failed ? <p role="alert">Unable to load baseline: {chart.failed}</p>
        : <>
          <p>{chart.n} baseline samples from candidates with at least {chart.settings.n_min_scatter} member tracks.
            {" "}Baseline observations, not detected events. Baseline: {chart.baseline_id}.</p>
          <p>{chart.active ? "Detection available for these settings."
            : `Detection inactive: ${chart.readiness}. ${chart.n_min} baseline samples needed; ${chart.n} available.`}</p>
          <p>A candidate additionally needs at least {chart.condition.minimum_tracks_moving_away} tracks moving away.
            {" "}The size percentile OR the speed percentile must be {chart.condition.percentile_rank_operator === ">=" ? "at or above" : "above"}
            {" "}{chart.condition.percentile_rank}; both may qualify. A highlighted value alone does not guarantee an event.</p>
          <p>Speed means speed increase, not absolute track speed: the {ordinal(chart.settings.n_min_scatter)} largest qualifying
            {" "}increase, rounded to 0.1 body heights per second, or zero with too few tracks moving away.
            {" "}Moving-away tracks need a speed increase ≥ {chart.settings.speed_floor} body heights per second
            {" "}and must end farther from the origin, with at least 0.5 seconds observed after it.
            {" "}Speed windows cover {chart.settings.t_window} seconds before and after the origin;
            {" "}the candidate is evaluated on the first frame at or after the latter window ends.
            {" "}The same member tracks must remain within the origin radius of {chart.settings.r_origin} image units
            {" "}for at least {chart.settings.t_window} seconds before the group breaks up.
            {chart.condition.requires_no_repeat && ` A previously reported scatter within ${chart.settings.t_window} seconds and radius ${chart.settings.r_origin} suppresses a repeat.`}</p>
          {chart.n === 0 ? <p>No baseline data for this local hour and member minimum.</p>
            : ["size", "speed"].map((name) => (
              <section key={name} aria-label={`Sudden scatter ${name} histogram`}>
                <h4>{name === "size" ? "Size value" : "Speed increase"}</h4>
                <Histogram distribution={chart.distributions[name]} active={chart.active}
                  label={name === "size" ? "Size value" : "Speed increase"} />
              </section>
            ))}
        </>}
    </>
  );
  return <section aria-label="Sudden scatter baseline charts" className="admin-dwell">{content}</section>;
}
