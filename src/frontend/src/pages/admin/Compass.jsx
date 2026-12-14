import { useId } from "react";

// The flagged directions over the camera still on Wrong way / Statistical
// (#1162, FR-097). The detector scores only the heading from a track's first
// to last position, never where it is, so each run of neighbouring flagged
// bins of the direction chart (preview or saved) is drawn as faint red arrows
// repeating evenly over the whole still, pointing at the run's middle heading
// (0° right, 90° up, as derivation/geometry.py heading): one band of
// directions reads as one way, not as arrows crossing. A small dial in the
// bottom-right corner shows all k bins from its centre, the flagged ones
// hatched red as in the chart, since the arrows can't show a run's width.
// Decoration only: hidden
// from assistive technology, which reads the chart's "Flagged: …" sentence,
// and it takes no clicks.
const CELL = 56; // px; an arrow fits inside its cell at any angle
const ARROW = "M -14 0 H 14 M 7 -7 L 14 0 L 7 7";
const point = (deg) => `${Math.cos((deg * Math.PI) / 180)} ${-Math.sin((deg * Math.PI) / 180)}`; // y flipped: 90° up

// a dial sector from the centre, covering from up to, not including, to (#675)
function sector(from, to) {
  if (to - from >= 360) return "M -1 0 A 1 1 0 1 0 1 0 A 1 1 0 1 0 -1 0 Z"; // k = 1
  return `M 0 0 L ${point(from)} A 1 1 0 ${to - from > 180 ? 1 : 0} 0 ${point(to)} Z`;
}

// the middle headings of the runs of neighbouring flagged bins, joined across
// 0° (k = 8, 270°–90° flagged: 0°); every bin flagged has no band to point
// along, so then each bin is its own run
function runs(marked, bins) {
  const width = 360 / bins;
  const middles = [];
  for (let start = 0; start < bins; start++) {
    if (!marked.has(start) || marked.has((start + bins - 1) % bins)) continue;
    let n = 1;
    while (marked.has((start + n) % bins)) n++;
    middles.push(((start + n / 2) * width) % 360);
  }
  return middles.length ? middles : [...marked].map((index) => (index + 0.5) * width);
}

export default function Compass({ flagged, k }) {
  const id = useId();
  const marked = new Set(flagged.map((bin) => bin.index));
  // the bins are the baseline's; the settings' k only when none is flagged
  const bins = flagged.length ? Math.round(360 / (flagged[0].to_deg - flagged[0].from_deg)) : k;
  const middles = flagged.length ? runs(marked, bins) : [];
  const m = middles.length;
  return (
    <div aria-hidden="true" className="admin-compass">
      <svg className="admin-compass-arrows">
        <defs>
          {/* an m × m tile: run i's arrow is in column (i + row) mod m of each
              row, so every run is as dense as the others and no two overlap */}
          {middles.map((deg, i) => (
            <pattern key={deg} id={`${id}-${i}`} width={m * CELL} height={m * CELL} patternUnits="userSpaceOnUse">
              {middles.map((_, row) => (
                <path
                  key={row}
                  d={ARROW}
                  transform={`translate(${(((i + row) % m) + 0.5) * CELL} ${(row + 0.5) * CELL}) rotate(${-deg})`}
                />
              ))}
            </pattern>
          ))}
        </defs>
        {middles.map((deg, i) => (
          <rect key={deg} width="100%" height="100%" style={{ fill: `url(#${id}-${i})` }} />
        ))}
      </svg>
      <div className="admin-compass-dial">
        {bins > 0 && (
          <svg viewBox="-1.1 -1.1 2.2 2.2">
            <defs>
              <pattern id={`${id}-hatch`} width="0.25" height="0.25" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <rect width="0.25" height="0.25" />
                <line x1="0" y1="0" x2="0" y2="0.25" />
              </pattern>
            </defs>
            {Array.from({ length: bins }, (_, index) => (
              <path
                key={index}
                d={sector((index * 360) / bins, ((index + 1) * 360) / bins)}
                style={marked.has(index) ? { fill: `url(#${id}-hatch)` } : undefined}
                className={marked.has(index) ? "flagged" : undefined}
              />
            ))}
          </svg>
        )}
        <p className={m ? "flagged" : undefined}>
          {m ? "Red arrows: moving this way anywhere in the image is flagged" : "No direction is flagged"}
        </p>
      </div>
    </div>
  );
}
