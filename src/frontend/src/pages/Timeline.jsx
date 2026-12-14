import { useEffect, useState } from "react";
import { ClipPill, ClipPlayer } from "../Clip.jsx";
import { arrowKeys, clock, eventLabel, eventName, fullTime, get, groupSize, HUMAN_EVENTS, isGroup, when } from "../api.js";

import "./Timeline.css";

const HISTORY_QUERIES = [HUMAN_EVENTS, "event_type=camera_obstruction", "event_type=blocked_view"];
const MIN = 60 * 1000;
const RANGES = { "1h": 60 * MIN, "6h": 6 * 60 * MIN, "24h": 24 * 60 * MIN, "7d": 7 * 24 * 60 * MIN };
const LABELS = { "1h": "1 h", "6h": "6 h", "24h": "24 h", "7d": "7 days" };
// tick spacing: the smallest step that gives at most 8 ticks
const STEPS = [1, 5, 10, 30, 60, 240, 1440].map((m) => m * MIN);
const MERGE = 1.5; // percent of the axis: dots closer than this share one badge
const DEEPEST = MIN; // a badge never zooms narrower than this

const rangeFromHash = () => {
  const range = new URLSearchParams(location.hash.split("?")[1]).get("range");
  return range in RANGES ? range : null; // null: pick one from the data
};

// ponytail: steps from local midnight in fixed milliseconds, so ticks are an
// hour off on the two daylight-saving days a year
function ticks(from, to) {
  const step = STEPS.find((s) => (to - from) / s <= 8) ?? STEPS.at(-1);
  const t = new Date(from);
  t.setHours(0, 0, 0, 0);
  const out = [];
  for (let ms = t.getTime(); ms <= to; ms += step) if (ms >= from) out.push(new Date(ms));
  return { out, step };
}

function tickLabel(d, step) {
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  if (step >= 1440 * MIN) return `${d.toLocaleDateString([], { weekday: "short" })} ${time}`;
  if (d.getHours() === 0 && d.getMinutes() === 0) {
    return d.toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
  }
  return time;
}

async function getHistory(params) {
  const answers = await Promise.all(HISTORY_QUERIES.map((query) => get(`/events?${query}&${params}`)));
  return answers.flatMap((answer) => answer.events);
}

// events along one time axis, with the same events listed below it
export default function Timeline({ live, onOpen }) {
  const [range, setRange] = useState(rangeFromHash);
  const [zoom, setZoom] = useState(null); // { from, to } after a badge click
  const [now, setNow] = useState(Date.now());
  const [stored, setStored] = useState([]);
  const [error, setError] = useState(null);
  const [lit, setLit] = useState([]); // event ids highlighted on axis and list
  const [openId, setOpenId] = useState(null); // the row showing its video

  // no range chosen: the smallest one that holds the newest event
  useEffect(() => {
    if (range) return;
    let stopped = false;
    getHistory("limit=1")
      .then((events) => {
        if (stopped) return;
        const newest = Math.max(...events.map((event) => Date.parse(event.event_time)));
        const age = Date.now() - newest;
        pickRange(Object.keys(RANGES).find((r) => age <= RANGES[r]) ?? "7d");
      })
      .catch((e) => { if (!stopped) setError(e.message); });
    return () => { stopped = true; };
  }, [range]);

  // a dot opens its row, which may be further down the page
  useEffect(() => {
    document
      .querySelector(`[data-row="${CSS.escape(openId ?? "")}"]`)
      ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [openId]);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  // history from the API; live events are merged in below
  // ponytail: at most 1000 events per range, page if a range ever has more
  useEffect(() => {
    if (!range) return;
    const start = new Date(Date.now() - RANGES[range]).toISOString();
    let stopped = false;
    getHistory(`start=${start}&limit=1000`)
      .then((events) => {
        if (stopped) return;
        setStored(events);
        setError(null);
      })
      .catch((e) => { if (!stopped) setError(e.message); });
    return () => { stopped = true; };
  }, [range]);

  function pickRange(r) {
    history.replaceState(null, "", `#/timeline?range=${r}`); // Back returns here
    setRange(r);
    setZoom(null);
  }

  if (!range) return <p className="muted">{error ?? "Loading"}</p>;

  const from = zoom?.from ?? now - RANGES[range];
  const to = zoom?.to ?? now + RANGES[range] * 0.03; // room after "Now" for dots
  const at = (ms) => ((ms - from) / (to - from)) * 100;
  const time = (e) => Date.parse(e.event_time);

  const byId = new Map(stored.map((e) => [e.event_id, e]));
  for (const e of live) byId.set(e.event_id, e); // live has the newest clip status
  const shown = [...byId.values()]
    .filter((e) => time(e) >= from && time(e) <= to)
    .sort((a, b) => time(a) - time(b));

  const groups = [];
  for (const e of shown) {
    const group = groups.at(-1);
    if (group && at(time(e)) - at(time(group[0])) < MERGE) group.push(e);
    else groups.push([e]);
  }

  function zoomTo(group) {
    const first = time(group[0]);
    const last = time(group.at(-1));
    const width = Math.max((last - first) * 3, DEEPEST);
    const middle = (first + last) / 2;
    setZoom({ from: middle - width / 2, to: middle + width / 2 });
    setLit(group.map((e) => e.event_id));
  }

  const { out, step } = ticks(from, to);
  const isLit = (e) => lit.includes(e.event_id) || e.event_id === openId;
  const nearNow = (ms) => now <= to && Math.abs(at(ms) - at(now)) < 6; // % of the axis
  const dayTime = (ms) =>
    `${new Date(ms).toLocaleDateString([], { weekday: "short" })} ${clock(new Date(ms).toISOString())}`;

  return (
    <div className="timeline">
      <div className="timeline-head">
        <p className="timeline-caption">Explore events by time. Select an event to review its video or open its details.</p>
        <div className="chips" role="group" aria-label="Event time interval">
          {Object.keys(RANGES).map((r) => (
            <button
              key={r}
              aria-pressed={r === range && !zoom}
              className={r === range && !zoom ? "chip active" : "chip"}
              onClick={() => pickRange(r)}
            >
              {LABELS[r]}
            </button>
          ))}
          {zoom && (
            <>
              <span className="chip active">
                {dayTime(from)} to {dayTime(to)}
              </span>
              <button className="chip" onClick={() => setZoom(null)}>
                Back to now
              </button>
            </>
          )}
          <span className="muted">
            {shown.length} {shown.length === 1 ? "event" : "events"}
          </span>
        </div>
      </div>
      {error && <p className="note">Could not load history: {error}</p>}

      <section className="timeline-surface" aria-label="Events in selected interval">
        <p className="timeline-span">{zoom ? "Zoomed interval" : `Last ${LABELS[range]}`} · {dayTime(from)} to {zoom ? dayTime(to) : "now"}</p>
        <div className="axis" role="group" aria-label="Event time axis">
          {out.filter((d) => zoom || d <= now).map((d) => (
            <span
              key={d.getTime()}
              // a solid line where the day changes, unless every tick is a day
              className={d.getHours() + d.getMinutes() === 0 && step < 1440 * MIN ? "tick day" : "tick"}
              style={{ left: `${at(d.getTime())}%` }}
            >
              {!nearNow(d.getTime()) && <span className="tick-label">{tickLabel(d, step)}</span>}
            </span>
          ))}
          {now <= to && (
            <span className="tick now" style={{ left: `${at(now)}%` }}>
              <span className="tick-label">Now</span>
            </span>
          )}
          {groups.map((group) => {
            const x = at(time(group[0]));
            const one = group.length === 1;
            const label = one
              ? `${eventLabel(group[0].event_type)} · ${when(group[0].event_time)}`
              : `${group.length} events · ${clock(group[0].event_time)} to ${clock(group.at(-1).event_time)}`;
            return (
              <button
                key={group[0].event_id}
                // one colour for now; a colour per event_type goes here later
                className={`marker${one ? "" : " group"}${group.some(isLit) ? " lit" : ""}`}
                style={{ left: `${x}%` }}
                data-label={label}
                data-edge={x > 85 ? "right" : x < 15 ? "left" : undefined}
                aria-label={label}
                onFocus={() => setLit(group.map((e) => e.event_id))}
                onBlur={() => setLit([])}
                onMouseEnter={() => setLit(group.map((e) => e.event_id))}
                onMouseLeave={() => setLit([])}
                onClick={() => (one ? setOpenId(group[0].event_id) : zoomTo(group))}
              >
                {one ? null : group.length}
              </button>
            );
          })}
        </div>

        <h3 className="timeline-list-heading">Events in selected range <span>Newest first</span></h3>
        {shown.length === 0 && !error ? (
          <p className="muted">
            No events {zoom ? "in this span" : `in the last ${LABELS[range]}`}
          </p>
        ) : (
          <ul className="event-list narrow" onKeyDown={arrowKeys}>
            {[...shown].reverse().map((e) => (
              <li key={e.event_id} data-row={e.event_id}>
                <button
                  className={isLit(e) ? "row lit" : "row"}
                  aria-label={eventName(e)}
                  aria-expanded={e.event_id === openId}
                  onMouseEnter={() => setLit([e.event_id])}
                  onMouseLeave={() => setLit([])}
                  onFocus={() => setLit([e.event_id])}
                  onClick={() => setOpenId(e.event_id === openId ? null : e.event_id)}
                >
                  <span className="row-text">
                    <strong>{eventLabel(e.event_type)}</strong>
                    <span className="timeline-camera" title={isGroup(e) ? e.attributes.track_ids.join(", ") : e.object_track_id}>
                      Camera {e.camera_id} · {isGroup(e) ? `Group of ${groupSize(e)}` : e.object_track_id ? `Track ${e.object_track_id.slice(0, 12)}…` : "No track"}
                    </span>
                    {e.clip.status === "ready" ? <span className="pill">Video available</span> : <ClipPill clip={e.clip} />}
                  </span>
                  <span className="timeline-row-end">
                    <time className="time" dateTime={e.event_time} title={fullTime(e.event_time)}>{when(e.event_time)}</time>
                    <span aria-hidden="true">{e.event_id === openId ? "−" : ">"}</span>
                  </span>
                </button>
                {e.event_id === openId && (
                  <div className="row-open">
                    <p className="timeline-evidence-time">{fullTime(e.event_time)}</p>
                    <ClipPlayer event={e} />
                    <button className="button" onClick={() => onOpen(e)}>
                      Open in Events
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
