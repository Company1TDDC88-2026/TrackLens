import { useId, useState } from "react";
import { duration } from "../../api.js";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { ChartStatus, useDistribution } from "./distribution.jsx";

// The Long dwell baseline chart on Long dwell / Statistical (#676, FR-097):
// GET /cameras/{id}/baselines/dwell/distribution (#675) for one start hour,
// drawn as a histogram of the past stays the detector ranks a stay against,
// with a line at the cut-off and a sentence saying what is flagged. A
// histogram, not a fitted curve, since the detector assumes no distribution;
// no past events either, as they were flagged under their own settings. The
// preview and the 300 ms wait are distribution.jsx's. Everything shown comes
// from the answer; nothing is computed here.
const HOURS = Array.from({ length: 24 }, (_, hour) => hour);
const at = (hour) => `${String(hour).padStart(2, "0")}:00`;

// the current hour in the camera's time zone
const hourIn = (timeZone) =>
  Number(new Intl.DateTimeFormat("en-GB", { hour: "numeric", hourCycle: "h23", timeZone }).format(new Date()));

// "Stays of 50 s or longer that start between 09:00 and 12:00 are flagged."
// hours_pooled runs from the first pooled hour to the last, across midnight.
function cutoffText({ cutoff_s, cutoff_inclusive, hours_pooled, fallback_applied }) {
  const stays = cutoff_inclusive ? `Stays of ${duration(cutoff_s)} or longer` : `Stays longer than ${duration(cutoff_s)}`;
  if (fallback_applied) return `${stays} are flagged, compared with the whole day: too few stays around this hour.`;
  return `${stays} that start between ${at(hours_pooled[0])} and ${at((hours_pooled.at(-1) + 1) % 24)} are flagged.`;
}

// the bins are of equal width, from the shortest stay to the longest
const W = 320;
const H = 120;
function Histogram({ bins, cutoff, labelledBy }) {
  const from = bins[0].from_s;
  const to = bins.at(-1).to_s;
  const x = (seconds) => ((seconds - from) / (to - from || 1)) * W;
  const axisId = `${useId()}-count`;
  const scale = countScale(bins, H);
  const width = W / bins.length;
  const line = cutoff === null ? null : x(cutoff);
  return (
    <svg role="img" aria-labelledby={`${labelledBy} ${axisId}`} viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 50}`} className="admin-dwell-chart">
      <CountAxis scale={scale} height={H} unit="Tracks" id={axisId} />
      {bins.map((bin, index) => {
        const height = H - scale.y(bin.count);
        return <rect key={index} x={index * width} y={H - height} width={Math.max(width - 1, 1)} height={height} />;
      })}
      <line x1={0} x2={W} y1={H} y2={H} />
      <text x={0} y={H + 14}>{duration(from)}</text>
      <text x={W} y={H + 14} textAnchor="end">{duration(to)}</text>
      {line !== null && (
        <g className="admin-dwell-cutoff">
          <line x1={line} x2={line} y1={0} y2={H} />
          <text x={line > W / 2 ? line - 4 : line + 4} y={10} textAnchor={line > W / 2 ? "end" : "start"}>
            cut-off
          </text>
        </g>
      )}
    </svg>
  );
}

export default function DwellChart({ cameraId, timezone, saved, draft }) {
  const [hour, setHour] = useState(() => hourIn(timezone));
  const { chart, preview } = useDistribution(cameraId, "dwell", "dwell_percentile", saved, draft, `hour=${hour}`);
  const id = useId();

  let body = <ChartStatus chart={chart} />;
  if (chart !== "loading" && !chart.missing && !chart.failed) {
    body = (
      <>
        <p id={`${id}-cutoff`}>
          {chart.active ? cutoffText(chart) : `Not active: ${chart.n_min - chart.n} more tracks needed.`}
        </p>
        {chart.typical_s !== null && <p id={`${id}-typical`}>A typical stay is {duration(chart.typical_s)}.</p>}
        {chart.bins.length > 0 && (
          <Histogram
            bins={chart.bins}
            cutoff={chart.active ? chart.cutoff_s : null}
            labelledBy={chart.typical_s !== null ? `${id}-cutoff ${id}-typical` : `${id}-cutoff`}
          />
        )}
      </>
    );
  }

  return (
    <section aria-label="Long dwell baseline chart" className="admin-dwell">
      <div className="admin-dwell-head">
        <label>
          Hour
          <select value={hour} onChange={(event) => setHour(Number(event.target.value))}>
            {HOURS.map((h) => (
              <option key={h} value={h}>
                {at(h)}
              </option>
            ))}
          </select>
        </label>
        {preview && <span className="admin-dwell-preview">Preview, not saved</span>}
      </div>
      {body}
    </section>
  );
}
