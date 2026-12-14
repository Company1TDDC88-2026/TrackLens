// One integer count scale for the bars, ticks and horizontal annotations.
export function countScale(bins, height, minimum = 0) {
  const maximum = Math.max(1, minimum, ...bins.map((bin) => bin.count));
  const magnitude = 10 ** Math.floor(Math.log10(maximum / 4));
  const step = Math.max(1, [1, 2, 5, 10].find((value) => value * magnitude >= maximum / 4) * magnitude);
  const top = Math.ceil(maximum / step) * step;
  return {
    top,
    ticks: Array.from({ length: Math.round(top / step) + 1 }, (_, index) => index * step),
    y: (count) => height - (count / top) * height,
    left: Math.max(44, String(top).length * 7 + 12),
  };
}

export default function CountAxis({ scale, height, unit, id }) {
  return (
    <g className="admin-count-axis">
      <text id={id} x={-scale.left + 4} y={-14}>{unit}</text>
      <line x1={0} x2={0} y1={0} y2={height} />
      {scale.ticks.map((count) => (
        <g key={count}>
          <line x1={-4} x2={0} y1={scale.y(count)} y2={scale.y(count)} />
          <text x={-8} y={scale.y(count)} dy="0.35em" textAnchor="end">{count}</text>
        </g>
      ))}
    </g>
  );
}
