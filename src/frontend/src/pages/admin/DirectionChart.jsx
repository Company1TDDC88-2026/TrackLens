import { useEffect, useId } from "react";
import CountAxis, { countScale } from "./CountAxis.jsx";
import { ChartStatus, useDistribution } from "./distribution.jsx";

// The Wrong way baseline chart on Wrong way / Statistical (#677, FR-097):
// GET /cameras/{id}/baselines/direction/distribution (#675) drawn as a
// histogram, one bar per heading bin as high as the bin's count, with a
// dashed line at alpha * n, and a sentence listing the flagged bins. Angles as
// derivation/geometry.py heading: 0° points right in the image, 90° up; the
// axis shows the image direction (→ ↑ …) at each multiple of 45°, and the
// compass over the camera still (Compass.jsx) shows the same. Flagged bars
// are hatched in the alert colour and named in the sentence, so colour is
// never the only signal. The preview and the 300 ms wait are
// distribution.jsx's. Everything shown comes from the answer.
const DIRECTIONS = ["right", "up-right", "up", "up-left", "left", "down-left", "down", "down-right"];
const ARROWS = ["→", "↗", "↑", "↖", "←", "↙", "↓", "↘"];
const degrees = (deg) => `${+deg.toFixed(1)}°`;
const percent = (share) => `${+(share * 100).toFixed(2)}%`;

// "0°–45°, right to up-right"; image directions only on multiples of 45°
function nameOf({ from_deg, to_deg }) {
  const range = `${degrees(from_deg)}–${degrees(to_deg)}`;
  if (from_deg % 45 || to_deg % 45) return range;
  return `${range}, ${DIRECTIONS[(from_deg / 45) % 8]} to ${DIRECTIONS[(to_deg / 45) % 8]}`;
}

const tracks = (bin, n) => `${bin.count} of ${n} tracks`;

// "Flagged: 90°–135°, up to up-left (10 of 100 tracks); … Directions seen in
// fewer than 20% of tracks are flagged."
function flaggedText({ bins, n, alpha }) {
  const flagged = bins.filter((bin) => bin.flagged).map((bin) => `${nameOf(bin)} (${tracks(bin, n)})`);
  return `Flagged: ${flagged.join("; ") || "none"}. Directions seen in fewer than ${percent(alpha)} of tracks are flagged.`;
}

const W = 320;
const H = 120;

// edges labelled in degrees (only multiples of 45° when the bins are narrow),
// with the image direction under each multiple of 45°
function Histogram({ bins, n, alpha, labelledBy }) {
  const hatch = `${useId()}-hatch`;
  const axisId = `${useId()}-count`;
  const scale = countScale(bins, H, (alpha ?? 0) * n);
  const width = W / bins.length;
  const { y } = scale;
  const edges = [...bins.map((bin) => bin.from_deg), bins.at(-1).to_deg];
  return (
    <svg role="img" aria-labelledby={`${labelledBy} ${axisId}`} viewBox={`${-scale.left} -28 ${W + scale.left + 8} ${H + 66}`} className="admin-dwell-chart admin-direction-chart">
      <defs>
        <pattern id={hatch} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" />
          <line x1="0" y1="0" x2="0" y2="6" />
        </pattern>
      </defs>
      <CountAxis scale={scale} height={H} unit="Tracks" id={axisId} />
      {bins.map((bin, index) => (
        <rect
          key={bin.index}
          x={index * width}
          y={y(bin.count)}
          width={Math.max(width - 1, 1)}
          height={H - y(bin.count)}
          // inline, as the stylesheet fills the bars muted
          style={bin.flagged ? { fill: `url(#${hatch})` } : undefined}
          className={bin.flagged ? "flagged" : undefined}
        >
          <title>{`${nameOf(bin)} (${tracks(bin, n)})`}</title>
        </rect>
      ))}
      <line x1={0} x2={W} y1={H} y2={H} />
      {edges.map((deg, index) => {
        if (deg % 45 && bins.length > 12) return null;
        const anchor = index === 0 ? "start" : index === bins.length ? "end" : "middle";
        return (
          <g key={index}>
            <text x={index * width} y={H + 13} textAnchor={anchor}>
              {degrees(deg)}
            </text>
            {deg % 45 === 0 && (
              <text x={index * width} y={H + 29} textAnchor={anchor} className="admin-direction-arrow">
                {ARROWS[(deg / 45) % 8]}
              </text>
            )}
          </g>
        );
      })}
      {alpha !== null && (
        <g className="admin-dwell-cutoff">
          <line x1={0} x2={W} y1={y(alpha * n)} y2={y(alpha * n)} />
          <text x={W} y={y(alpha * n) - 4} textAnchor="end">
            {percent(alpha)}
          </text>
        </g>
      )}
    </svg>
  );
}

// onFlagged gets the flagged bins of the shown answer, preview or saved, for
// the compass over the camera still; none while loading, failed or inactive,
// and none once the chart is gone
export default function DirectionChart({ cameraId, saved, draft, onFlagged }) {
  const { chart, preview } = useDistribution(cameraId, "direction", "alpha", saved, draft);
  const id = useId();
  const answered = chart !== "loading" && !chart.missing && !chart.failed;

  useEffect(() => onFlagged?.(answered && chart.active ? chart.bins.filter((bin) => bin.flagged) : []), [chart]);
  useEffect(() => () => onFlagged?.([]), []);

  let body = <ChartStatus chart={chart} />;
  if (answered) {
    body = (
      <>
        <p id={`${id}-flagged`}>
          {chart.active ? flaggedText(chart) : `Not active: ${chart.n_min - chart.n} more tracks needed.`}
        </p>
        {chart.bins.length > 0 && (
          <Histogram
            bins={chart.bins}
            n={chart.n}
            alpha={chart.active ? chart.alpha : null}
            labelledBy={`${id}-flagged`}
          />
        )}
      </>
    );
  }

  return (
    <section aria-label="Wrong way baseline chart" className="admin-dwell">
      {preview && (
        <div className="admin-dwell-head">
          <span className="admin-dwell-preview">Preview, not saved</span>
        </div>
      )}
      {body}
    </section>
  );
}
