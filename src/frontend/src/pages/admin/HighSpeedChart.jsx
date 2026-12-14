import { useId, useState } from "react";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { ChartStatus, useDistribution } from "./distribution.jsx";

const HOURS = Array.from({ length: 24 }, (_, hour) => hour);
export const hourLabel = (hour) => `${String(hour).padStart(2, "0")}:00`;
export const hourIn = (timeZone) => Number(new Intl.DateTimeFormat("en-GB", {
  hour: "numeric", hourCycle: "h23", timeZone,
}).format(new Date()));
const UNIT = "box heights per second";
const W = 320;
const H = 120;

function Histogram({ bins, threshold, labelledBy }) {
  const from = bins[0].from;
  const to = bins.at(-1).to;
  const x = (speed) => ((speed - from) / (to - from || 1)) * W;
  const axisId = `${useId()}-count`;
  const scale = countScale(bins, H);
  const width = W / bins.length;
  const line = threshold === null ? null : x(threshold);
  return (
    <svg role="img" aria-labelledby={`${labelledBy} ${axisId}`} viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 50}`} className="admin-dwell-chart">
      <CountAxis scale={scale} height={H} unit="Tracks" id={axisId} />
      {bins.map((bin, index) => {
        const height = H - scale.y(bin.count);
        return (
          <rect key={index} x={index * width} y={H - height} width={Math.max(width - 1, 1)} height={height}
            style={{ fill: bin.flagged ? "#c24632" : "#64748b" }}>
            <title>{`${bin.from}–${bin.to} ${UNIT}: ${bin.count} tracks${bin.flagged ? ", flagged" : ""}`}</title>
          </rect>
        );
      })}
      <line x1={0} x2={W} y1={H} y2={H} />
      <text x={0} y={H + 14}>{Number(from.toPrecision(3))}</text>
      <text x={W} y={H + 14} textAnchor="end">{Number(to.toPrecision(3))}</text>
      {line !== null && (
        <g className="admin-dwell-cutoff">
          <line x1={line} x2={line} y1={0} y2={H} />
          <text x={line > W / 2 ? line - 4 : line + 4} y={10} textAnchor={line > W / 2 ? "end" : "start"}>
            threshold
          </text>
        </g>
      )}
    </svg>
  );
}

export function useHighSpeedDistribution(cameraId, classType, hour, saved, draft) {
  return useDistribution(
    cameraId, "high_speed", "percentile", saved, draft, `class=${classType}&hour=${hour}`,
  );
}

export function HighSpeedHourSelect({ timezone, hour, onChange }) {
  return (
    <label>
      Hour ({timezone})
      <select value={hour} onChange={(event) => onChange(Number(event.target.value))}>
        {HOURS.map((h) => <option key={h} value={h}>{hourLabel(h)}</option>)}
      </select>
    </label>
  );
}

function ClassChart({ cameraId, classType, hour, saved, draft }) {
  const { chart, preview, pending } = useHighSpeedDistribution(cameraId, classType, hour, saved, draft);
  const id = useId();
  // useDistribution retains its last answer for an empty/unreadable draft.
  // Hide it here: that answer may belong to another hour or percentile.
  if (draft === "" || !Number.isFinite(Number(draft))) {
    return (
      <section aria-label={`High speed ${classType} baseline chart`}>
        <h4>{classType}</h4>
        <p className="muted">Enter a percentile to show this class's baseline chart.</p>
      </section>
    );
  }
  const shown = pending ? "loading" : chart;
  return (
    <section aria-label={`High speed ${classType} baseline chart`}>
      <h4>{classType}</h4>
      {preview && <p className="admin-dwell-preview">Preview, not saved</p>}
      <ChartStatus chart={shown} />
      {shown !== "loading" && !shown.missing && !shown.failed && (
        <>
          <p id={id}>{`${shown.n} tracks at ${hourLabel(hour)}. `}{shown.active
            ? `Active. Speeds strictly above ${shown.threshold} ${UNIT} are flagged.`
            : `Not active: insufficient or incompatible baseline for this class and hour; ${shown.n_min} tracks needed.`}</p>
          {shown.bins.length > 0 ? (
            <>
              <Histogram bins={shown.bins} threshold={shown.active ? shown.threshold : null} labelledBy={id} />
              <p className="muted">Speed ({UNIT}); bar height: tracks. Red bars start above the threshold; the bar containing it can also contain flagged speeds.</p>
            </>
          ) : <p className="muted">No speed samples for this hour.</p>}
        </>
      )}
    </section>
  );
}

function Charts({ cameraId, timezone, classes, savedOf, draftOf }) {
  const [hour, setHour] = useState(() => hourIn(timezone));
  return (
    <section aria-label="High speed baseline charts" className="admin-dwell">
      <HighSpeedHourSelect timezone={timezone} hour={hour} onChange={setHour} />
      {classes.map((classType) => (
        <ClassChart key={classType} cameraId={cameraId} classType={classType} hour={hour}
          saved={savedOf(classType)} draft={draftOf(classType)} />
      ))}
    </section>
  );
}

// The baseline's timezone sets the initial hour, independently of the browser
// and of settings edited since that baseline was built (#1102, FR-184).
export default function HighSpeedCharts({ baselines, ...props }) {
  if (baselines === "loading") return <ChartStatus chart="loading" />;
  if (baselines.failed) return <ChartStatus chart={{ failed: baselines.failed }} />;
  const entry = baselines.baselines?.find((baseline) => baseline.feature === "high_speed");
  if (!entry) return <ChartStatus chart={{ missing: true }} />;
  return <Charts key={entry.timezone} timezone={entry.timezone} {...props} />;
}
