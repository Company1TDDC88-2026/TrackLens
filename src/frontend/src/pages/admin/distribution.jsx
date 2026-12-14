import { useEffect, useState } from "react";
import { get, messagesOf } from "../../api.js";

// A statistical detector's baseline chart data, from GET
// /cameras/{id}/baselines/{feature}/distribution (#675), shared by the Long
// dwell (#676) and Wrong way (#677) charts. While the typed threshold differs
// from the saved one, the chart asks with it and is a preview. Each request
// waits 300 ms after the last change, so typing asks at most once per 300 ms.
const WAIT_MS = 300;

const failedOf = (error) =>
  error.body?.error === "baseline_not_found"
    ? { missing: true }
    : { failed: Object.values(messagesOf(error.body)).join(" ") || error.message };

// chart: loading | the answer | {missing} | {failed}; pending is true while
// the chart shown answers another query than the one being asked (#887)
export function useDistribution(cameraId, feature, threshold, saved, draft, params = "") {
  const [chart, setChart] = useState("loading");
  const [answered, setAnswered] = useState(null);
  // an empty or unreadable draft asks nothing and keeps the last chart
  const typed = draft === "" ? NaN : Number(draft);
  const preview = Number.isFinite(typed) && typed !== saved;
  const query = Number.isFinite(typed) ? [params, preview && `${threshold}=${typed}`].filter(Boolean).join("&") : null;

  // another camera's chart is not shown while this one's loads
  useEffect(() => setChart("loading"), [cameraId]);

  useEffect(() => {
    if (query === null) return undefined;
    let current = true;
    const timer = setTimeout(
      () =>
        get(`/cameras/${cameraId}/baselines/${feature}/distribution${query && `?${query}`}`).then(
          (answer) => current && (setChart(answer), setAnswered(query)),
          (error) => current && (setChart(failedOf(error)), setAnswered(query)),
        ),
      WAIT_MS,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [cameraId, feature, query]);

  return { chart, preview, pending: query !== null && query !== answered };
}

// loading, a missing baseline and errors are text, never an empty chart
export function ChartStatus({ chart }) {
  if (chart === "loading") return <p className="muted">Loading chart…</p>;
  if (chart.missing) return <p className="muted">No baseline to chart yet.</p>;
  if (chart.failed) return <p className="admin-failed">Chart not loaded: {chart.failed}</p>;
  return null;
}
