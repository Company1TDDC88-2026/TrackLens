import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import Navbar from "./components/Navbar.jsx";
import useNavigation from "./hooks/useNavigation.js";
import Admin from "./pages/Admin.jsx";
import Events from "./pages/Events.jsx";
import Home from "./pages/Home.jsx";
import Testing from "./pages/Testing.jsx";
import Timeline from "./pages/Timeline.jsx";
import { ago, CLASS_INDEPENDENT_EVENT_TYPES, clock, eventLabel, get, groupText, HUMAN_EVENTS, isGroup, shown, transition } from "./api.js";

const POLL_MS = 500; // NFR-001: notification within 1 s
const PENDING_MS = 1000;
const TOAST_MS = 6000;
const HEALTH_MS = 3000;
const STALE_MS = 5000; // no successful poll for this long: say so

// what each check means for the operator
const EFFECT = {
  API: "The UI gets no new events",
  Database: "Events are not stored or shown",
  "Camera status": "A camera that stops delivering is not shown",
  Metadata: "No new events from this camera",
  Frames: "Man down does not run on this camera",
  Video: "New events from this camera get no video; recorded clips still play",
};

// capture's fixed reason codes for stopped metadata and frames (#324, #600)
const REASON = {
  closed: "the camera closed the connection",
  heartbeat: "the connection went silent",
  frame_timeout: "no frames for 5 s",
  refused: "the camera refused the connection",
  failed: "the connection could not be made",
  stopped: "capture was stopped",
  stale: "capture stopped reporting",
  no_status: "capture has not run",
};

// 11:58 (2 min ago)
const at = (ms) => `${clock(ms)} (${ago(Date.now() - ms)})`;

// FR-049: which part of a camera has stopped, why and since when
function stoppedParts({ metadata, frames, video }) {
  const parts = [];
  if (!metadata.ok) {
    const why = REASON[metadata.reason] ?? metadata.reason;
    parts.push(
      `Metadata stopped${metadata.since ? ` at ${at(Date.parse(metadata.since))}` : ""}: ${why}` +
        `${metadata.http_status ? ` (HTTP ${metadata.http_status})` : ""}. ${EFFECT.Metadata}.`,
    );
  }
  if (frames && !frames.ok) {
    const why = REASON[frames.reason] ?? frames.reason;
    parts.push(
      `Frames stopped${frames.since ? ` at ${at(Date.parse(frames.since))}` : ""}: ${why}` +
        `${frames.http_status ? ` (HTTP ${frames.http_status})` : ""}. ${EFFECT.Frames}.`,
    );
  }
  if (!video.ok) {
    parts.push(
      `${video.age_s === null ? "No video received" : `Video stopped at ${at(Date.now() - video.age_s * 1000)}`}. ${EFFECT.Video}.`,
    );
  }
  return parts;
}

export default function App() {
  // FR-011: everything seen stays listed for the whole session
  const [events, setEvents] = useState({});
  const [apiError, setApiError] = useState(undefined); // undefined = checking
  const [testingEnabled, setTestingEnabled] = useState(false);
  const { page: tab, pages, navigate } = useNavigation(testingEnabled);
  const [selectedId, setSelectedId] = useState(null);
  const [unseen, setUnseen] = useState(0);
  const [toasts, setToasts] = useState([]); // FR-114: one per arrived event, oldest first
  // database, cameraStatus: null = ok, else why not; cameras: GET /health/cameras
  const [health, setHealth] = useState({ cameras: [] });
  const [updated, setUpdated] = useState(null); // last successful poll
  const [, setTick] = useState(0);
  const [details, setDetails] = useState(false); // status panel open
  const since = useRef({}); // check name -> when it started failing
  const entriesRef = useRef(null);
  const panelRef = useRef(null);

  useEffect(() => {
    let current = true;
    get("/features/testing").then(
      ({ enabled }) => { if (current) setTestingEnabled(enabled === true); },
      () => {},
    );
    return () => { current = false; };
  }, []);

  // Esc or a click outside the entries and the panel closes it, as Info's (i)
  useEffect(() => {
    if (!details) return undefined;
    const key = (e) => e.key === "Escape" && setDetails(false);
    const press = (e) => {
      if (!entriesRef.current?.contains(e.target) && !panelRef.current?.contains(e.target)) setDetails(false);
    };
    document.addEventListener("keydown", key);
    document.addEventListener("click", press);
    return () => {
      document.removeEventListener("keydown", key);
      document.removeEventListener("click", press);
    };
  }, [details]);

  // re-render every second so "12 min ago" and "updated 3 s ago" stay true
  useEffect(() => {
    const timer = setInterval(() => setTick((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let timer;
    async function check() {
      const result = { database: null, cameraStatus: null, cameras: [] };
      try {
        await get("/health");
      } catch (e) {
        result.database = e.message;
      }
      try {
        result.cameras = await get("/health/cameras");
      } catch (e) {
        result.cameraStatus = e.message;
      }
      setHealth(result);
      timer = setTimeout(check, HEALTH_MS);
    }
    check();
    return () => clearTimeout(timer);
  }, []);

  const eventsRef = useRef(events);
  eventsRef.current = events;
  const tabRef = useRef(tab);
  tabRef.current = tab;
  // FR-213: an event_id the feed delivers again is not a new event (#904)
  const notified = useRef(new Set());

  const merge = useCallback((list) =>
    setEvents((prev) => {
      const next = { ...prev };
      for (const e of list) {
        const reviewedAt = next[e.event_id]?.reviewed_at;
        // A history or media response started before review may still be in flight.
        next[e.event_id] = reviewedAt && !e.reviewed_at ? { ...e, reviewed_at: reviewedAt } : e;
      }
      return next;
    }), []);

  useEffect(() => {
    if (tab === "events") setUnseen(0);
  }, [tab]);

  // cursor first, then history, then the feed from that cursor: nothing
  // stored in between is missed, and merge drops the overlap
  useEffect(() => {
    let cursor;
    let timer;
    let stopped = false;
    async function poll() {
      try {
        if (cursor === undefined) {
          const start = (await get("/events/feed/cursor")).cursor;
          merge((await get(`/events?${HUMAN_EVENTS}&limit=1000`)).events);
          for (const type of CLASS_INDEPENDENT_EVENT_TYPES) {
            merge((await get(`/events?event_type=${type}&limit=1000`)).events);
          }
          cursor = start;
        }
        // unfiltered, so the cursor passes events the UI does not show
        const feed = await get(`/events/feed?after=${cursor}`);
        cursor = feed.cursor;
        const list = feed.events.filter(shown);
        if (list.length) arrived(list);
        setApiError(null);
        setUpdated(Date.now());
      } catch (e) {
        setApiError(e.message);
      }
      if (!stopped) timer = setTimeout(poll, POLL_MS);
    }
    function arrived(list) {
      transition(() => merge(list));
      const fresh = list.filter((e) => !notified.current.has(e.event_id) && notified.current.add(e.event_id));
      if (!fresh.length) return;
      if (tabRef.current !== "events") setUnseen((n) => n + fresh.length);
      // a later event of the same track adds its own toast, never replaces one
      setToasts((t) => [...t, ...fresh]);
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  // the feed only reports new events, so pending clips are re-fetched
  useEffect(() => {
    const timer = setInterval(async () => {
      const ids = Object.values(eventsRef.current)
        .filter((e) => e.clip.status === "pending")
        .map((e) => e.event_id);
      if (!ids.length) return;
      try {
        merge(await Promise.all(ids.map((id) => get(`/events/${id}`))));
      } catch (e) {
        setApiError(e.message);
      }
    }, PENDING_MS);
    return () => clearInterval(timer);
  }, []);

  const dismiss = useCallback((id) => setToasts((t) => t.filter((e) => e.event_id !== id)), []);

  // a deleted event leaves the list, its toast and the detail panel (#949)
  const remove = useCallback((id) => {
    setEvents((prev) => {
      const next = { ...prev };
      delete next[id];
      return next;
    });
    dismiss(id);
    setSelectedId((selected) => (selected === id ? null : selected));
  }, [dismiss]);

  function open(id) {
    dismiss(id);
    setSelectedId(id);
    navigate("events");
  }

  function openFromTimeline(event) {
    if (!events[event.event_id]) merge([event]);
    open(event.event_id);
  }

  // API: the UI's last request worked; Database: the API can query Postgres;
  // Camera status: the API can report each camera's delivery (FR-049)
  const problems = apiError
    ? [["API", apiError]]
    : [
        ["Database", health.database],
        ["Camera status", health.cameraStatus],
      ].filter(([, why]) => why);
  // an unreachable API says nothing about the cameras
  const cameras = apiError ? [] : health.cameras.map((c) => ({ ...c, stopped: stoppedParts(c) }));
  // the header's entries (#837): problems first, then one per camera
  const entries = apiError
    ? [{ text: "Camera status unknown: API offline", down: true }]
    : [
        ...problems.map(([name]) => ({ text: `${name} offline`, down: true })),
        ...cameras.map((c) => ({
          text: `Camera ${c.camera_id} · ${c.stopped.length ? "not delivering" : "delivering"}`,
          down: c.stopped.length > 0,
        })),
      ];
  for (const [name] of problems) since.current[name] ??= Date.now();
  for (const name of Object.keys(since.current)) {
    if (!problems.some(([n]) => n === name)) delete since.current[name];
  }
  const stale = updated && Date.now() - updated > STALE_MS;

  const list = Object.values(events).sort((a, b) =>
    b.event_time.localeCompare(a.event_time),
  );

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <h1 className="brand">
            <span className="brand-mark" aria-hidden="true" />
            TrackLens
          </h1>
          <Navbar activePage={tab} pages={pages} unseen={unseen} />
          <span className={stale ? "fresh down" : "fresh"}>
            {stale ? `No update for ${ago(Date.now() - updated).replace(" ago", "")}` : "Status"}
          </span>
          <div ref={entriesRef} className="status-entries">
            {entries.map(({ text, down }) => (
              <button
                key={text}
                className={`status-entry ${down ? "down" : "ok"}`}
                aria-expanded={details}
                onClick={() => setDetails(!details)}
              >
                <span className="dot" />
                {text}
              </button>
            ))}
          </div>
          {details && (
            <div ref={panelRef} className="status-panel" role="dialog" aria-label="System status">
              {["API", "Database", ...(problems.some(([n]) => n === "Camera status") ? ["Camera status"] : [])].map((name) => {
                const why = problems.find(([n]) => n === name)?.[1];
                return (
                  <div key={name} className={why ? "down" : "ok"}>
                    <strong>
                      <span className="dot" /> {name} {why ? "offline" : "OK"}
                    </strong>
                    {why && (
                      <span className="muted">
                        For {ago(Date.now() - since.current[name]).replace(" ago", "")}: {why}.{" "}
                        {EFFECT[name]}.
                      </span>
                    )}
                  </div>
                );
              })}
              {cameras.map((c) => (
                <div key={c.camera_id} className={c.stopped.length ? "down" : "ok"}>
                  <strong>
                    <span className="dot" /> Camera {c.camera_id} {c.stopped.length ? "not delivering" : "OK"}
                  </strong>
                  {c.stopped.map((text) => (
                    <span key={text} className="muted">{text}</span>
                  ))}
                  {[["Metadata", c.metadata], ["Frames", c.frames], ["Video", c.video]]
                    .filter(([, part]) => part?.ok)
                    .map(([name]) => (
                      <span key={name} className="muted">{name} delivering.</span>
                    ))}
                  {(c.frames === null || c.frames?.ok === false) && <span className="muted">Vehicle exit and entry detection does not run on this camera.</span>}
                </div>
              ))}
            </div>
          )}
        </div>
      </header>

      <main className="page">
        {tab !== "admin" && (
          <div className="page-heading">
            <h2>{tab === "home" ? "Event overview" : pages[tab].label}</h2>
            {tab === "timeline" && <div className="page-meta">
              Available: <strong>{list.length} {list.length === 1 ? "event" : "events"}</strong>
            </div>}
          </div>
        )}
        {tab === "home" && <Home events={list} onOpen={open} />}
        {tab === "events" && (
          <Events events={list} selectedId={selectedId} onSelect={setSelectedId} onHistory={merge} onReviewed={merge} onDeleted={remove} />
        )}
        {tab === "timeline" && <Timeline live={list} onOpen={openFromTimeline} />}
        {tab === "testing" && <Testing />}
        {tab === "admin" && <Admin loadSavedRule />}
      </main>

      <div className="toast-region" role="status" aria-live="polite">
        {toasts.map((event) => (
          <Toast key={event.event_id} event={event} onOpen={open} onDone={dismiss} />
        ))}
      </div>
    </div>
  );
}

// each toast has its own lifetime, so a later arrival does not shorten it
function Toast({ event, onOpen, onDone }) {
  useEffect(() => {
    const timer = setTimeout(() => onDone(event.event_id), TOAST_MS);
    return () => clearTimeout(timer);
  }, [event.event_id, onDone]);

  const titles = { tailgating: "Potential tailgating", proximity: "Statistical proximity" };
  // FR-137: statistical proximity names both tracks and how close they came
  const pair = event.event_type === "proximity";
  const tracks = [event.object_track_id, event.related_track_id].filter(Boolean);
  const distance = event.attributes?.min_distance;
  // FR-136 (#857): tailgating shows the follower's track and the seconds since the leader's passage;
  // an event stored before #857 has no time_difference_s and shows no interval
  const interval = event.event_type === "tailgating" ? event.attributes?.time_difference_s : null;
  // FR-137: percentile_rank is a ratio, shown as a percentage with one decimal
  const rank = event.event_type === "proximity" ? event.anomaly?.percentile_rank : null;

  return (
    <button className="toast" onClick={() => onOpen(event.event_id)}>
      <span className="toast-bar" />
      <span className="toast-title">New event</span>
      <strong>{titles[event.event_type] ?? eventLabel(event.event_type)}</strong>
      <span>Camera {event.camera_id}</span>
      <time className="time" dateTime={event.event_time}>{clock(event.event_time)}</time>
      {isGroup(event) ? (
        <span className="muted" title={event.attributes.track_ids.join(", ")}>{groupText(event)}</span>
      ) : pair && tracks.length ? (
        <span className="muted mono">
          {tracks.length > 1 ? "Tracks" : "Track"}:{" "}
          {tracks.map((id, i) => (
            <Fragment key={id}>
              {i > 0 && ", "}
              <span title={id}>{id.slice(0, 8)}</span>
            </Fragment>
          ))}
        </span>
      ) : event.object_track_id && (
        <span className="muted mono" title={event.object_track_id}>
          track {event.object_track_id.slice(0, 8)}
        </span>
      )}
      {pair && distance != null && <span>Min distance: {distance.toFixed(2)}</span>}
      {interval != null && <span>Interval: {interval.toFixed(1)} s</span>}
      {rank != null && <span>Percentile rank: {(rank * 100).toFixed(1)}%</span>}
    </button>
  );
}
