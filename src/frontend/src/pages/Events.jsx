import { useEffect, useState } from "react";
import { ClipPill, ClipPlayer } from "../Clip.jsx";
import { API, arrowKeys, CLASS_INDEPENDENT_EVENT_TYPES, del, detectorLabel, duration, eventLabel, eventName, fullTime, get, groupSize, groupText, HUMAN_EVENTS, isGroup, post, put, scatterSummary, shortTrack } from "../api.js";
import ConfirmDialog from "./admin/ConfirmDialog.jsx";

// only the top rows get a view-transition name: they are the ones that slide
// when a new event arrives, and naming hundreds costs frames
const ANIMATED_ROWS = 30;

const EMPTY_FILTERS = { camera: "", type: "", detector: "", from: "", to: "" };

// the image is made just after the clip is settled; wait this long for it (#329)
const IMAGE_WAIT_MS = 10000;
const IMAGE_POLL_MS = 1000;

export default function Events({ events, selectedId, onSelect, onHistory, onReviewed, onDeleted }) {
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [queryState, setQueryState] = useState({ loading: false, error: "", limited: false });
  const [checked, setChecked] = useState(() => new Set()); // ids of the selected events
  const [deletion, setDeletion] = useState(null); // null | asking | deleting | {done} | {failed}
  const active = Object.values(filters).some(Boolean);
  const start = filters.from ? new Date(filters.from).getTime() : null;
  const end = filters.to ? new Date(filters.to).getTime() : null;
  const invalid = (start !== null && !Number.isFinite(start)) ||
    (end !== null && !Number.isFinite(end)) ||
    (start !== null && end !== null && start >= end);
  const params = new URLSearchParams({ limit: "1000" });
  if (filters.camera) params.set("camera_id", filters.camera);
  if (filters.type) params.set("event_type", filters.type);
  // the detector choice applies to every event type (FR-067, #905)
  if (filters.detector) params.set("detector", filters.detector);
  if (!invalid && start !== null) params.set("start", new Date(start).toISOString());
  if (!invalid && end !== null) params.set("end", new Date(end).toISOString());
  const query = params.toString();
  const queries = CLASS_INDEPENDENT_EVENT_TYPES.includes(filters.type) ? [query]
    : filters.type ? [`${HUMAN_EVENTS}&${query}`]
    : [`${HUMAN_EVENTS}&${query}`, ...CLASS_INDEPENDENT_EVENT_TYPES.map((type) => `event_type=${type}&${query}`)];
  const matches = (event) => !invalid &&
    (!filters.camera || String(event.camera_id) === filters.camera) &&
    (!filters.type || event.event_type === filters.type) &&
    (!filters.detector || event.detector === filters.detector) &&
    (start === null || Date.parse(event.event_time) >= start) &&
    (end === null || Date.parse(event.event_time) < end);
  const visible = events.filter(matches);
  const listed = visible.map((event) => event.event_id);
  const selection = listed.filter((id) => checked.has(id));
  const allSelected = listed.length > 0 && selection.length === listed.length;
  // Camera 1 is the currently configured camera; retain cameras seen in history.
  const cameras = [...new Set([1, ...events.map((event) => event.camera_id)])].sort((a, b) => a - b);

  useEffect(() => {
    if (!active || invalid) {
      setQueryState({ loading: false, error: "", limited: false });
      return;
    }
    let stopped = false;
    setQueryState({ loading: true, error: "", limited: false });
    Promise.all(queries.map((q) => get(`/events?${q}`))).then((answers) => {
      if (stopped) return;
      onHistory(answers.flatMap((answer) => answer.events));
      setQueryState({ loading: false, error: "", limited: answers.some((answer) => answer.events.length >= 1000) });
    }).catch((error) => {
      if (!stopped) setQueryState({ loading: false, error: error.message, limited: false });
    });
    return () => { stopped = true; };
  }, [query, active, invalid, onHistory]);

  // only listed events can be selected: one that leaves the list (a filter,
  // a deletion elsewhere) leaves the selection, so nothing unseen is deleted
  const listedKey = listed.join("\n");
  useEffect(() => {
    setChecked((previous) => {
      const kept = new Set(listed.filter((id) => previous.has(id)));
      return kept.size === previous.size ? previous : kept;
    });
  }, [listedKey]);

  function toggle(id) {
    setChecked((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  // the rows leave only after the API's answer, and the count is the API's
  // (SC-013, #1160)
  async function deleteSelected() {
    const ids = selection;
    setDeletion("deleting");
    try {
      const { deleted } = await post("/events/delete", { event_ids: ids });
      ids.forEach((id) => onDeleted(id));
      setChecked(new Set());
      setDeletion({ done: deleted });
    } catch (error) {
      setDeletion({ failed: error.message });
    }
  }

  function change(name, value) {
    setFilters((previous) => ({ ...previous, [name]: value }));
  }

  // A notification or another page can open an event outside the current filters.
  useEffect(() => {
    if (selectedId && events.some((event) => event.event_id === selectedId && !matches(event))) {
      setFilters(EMPTY_FILTERS);
    }
  }, [selectedId]);
  // Only an explicit selection opens details, including handoffs from other pages.
  const selected = events.find((e) => e.event_id === selectedId);

  // always start at the top, not where the browser last was
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  // opened from elsewhere (timeline, toast): bring its row into view
  useEffect(() => {
    document
      .querySelector(`[data-id="${CSS.escape(selectedId ?? "")}"]`)
      ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedId]);

  return (
    <div className="events-page">
      <section className="event-filters" aria-label="Event filters">
        <div className="event-filter-heading">
          <h3 className="event-filter-title">Filters</h3>
          <button className="event-filter-toggle" type="button" aria-expanded={filtersOpen}
            aria-controls="event-filter-controls" onClick={() => setFiltersOpen(!filtersOpen)}>
            Filters{active ? ` (${Object.values(filters).filter(Boolean).length})` : ""}
            <span aria-hidden="true">{filtersOpen ? "⌃" : "⌄"}</span>
          </button>
          <button className="event-filter-clear" type="button" onClick={() => setFilters(EMPTY_FILTERS)} disabled={!active}>Clear filters</button>
        </div>
        <div id="event-filter-controls" className={`event-filter-controls${filtersOpen ? " is-open" : ""}`}>
          <label>Camera
            <select aria-label="Camera" value={filters.camera}
              onChange={(event) => change("camera", event.target.value)}>
              <option value="">All cameras</option>
              {cameras.map((id) => <option key={id} value={id}>Camera {id}</option>)}
            </select>
          </label>
          <label>Event type
            <select aria-label="Event type" value={filters.type}
              onChange={(event) => change("type", event.target.value)}>
              <option value="">All event types</option>
              {[...new Set(["wrong_direction", "forbidden_zone", "long_dwell", "man_down", "high_speed", "gathering", "camera_obstruction", "blocked_view", ...events.map((event) => event.event_type)])].map((type) =>
                <option key={type} value={type}>{eventLabel(type)}</option>)}
              {["vehicle_exit", "vehicle_entry"].filter((type) => !events.some((event) => event.event_type === type)).map((type) => <option key={type} value={type}>{eventLabel(type)}</option>)}
              {!events.some((event) => event.event_type === "bag_handover") && <option value="bag_handover">{eventLabel("bag_handover")}</option>}
              {!events.some((event) => event.event_type === "sudden_scatter") && <option value="sudden_scatter">{eventLabel("sudden_scatter")}</option>}
            </select>
          </label>
          <label>Detector
            <select aria-label="Detector" value={filters.detector}
              onChange={(event) => change("detector", event.target.value)}>
              <option value="">All</option>
              <option value="statistical">{detectorLabel("statistical")}</option>
              <option value="rule">{detectorLabel("rule")}</option>
            </select>
          </label>
          <label>From<input type="datetime-local" step="1" value={filters.from}
            onChange={(event) => change("from", event.target.value)} /></label>
          <label>To<input type="datetime-local" step="1" value={filters.to}
            onChange={(event) => change("to", event.target.value)} /></label>
        </div>
        {invalid && <p role="alert">Enter a valid interval with From earlier than To.</p>}
        {queryState.error && <p role="alert">Could not load matching history: {queryState.error}. Showing matching loaded events.</p>}
        {queryState.limited && <p className="muted">The history request reached 1,000 events. More matches may exist; narrow the filters.</p>}
      </section>
      <div className="event-results-summary" role="status">
        {queryState.loading ? "Loading events…" : <><strong>{visible.length}</strong> of {events.length} loaded events</>}
      </div>
      <div className="event-review event-select-bar">
        <label className="event-select-all">
          <input
            type="checkbox"
            checked={allSelected}
            ref={(box) => { if (box) box.indeterminate = selection.length > 0 && !allSelected; }}
            onChange={() => setChecked(allSelected ? new Set() : new Set(listed))}
          />
          Select all
        </label>
        <span>{selection.length} selected</span>
        <button type="button" className="button secondary" onClick={() => setDeletion("asking")}
          disabled={selection.length === 0 || deletion === "deleting"}>
          Delete selected
        </button>
        <p role="status" className={deletion?.failed ? "event-review-failed" : undefined}>
          {deletion === "deleting" && "Deleting…"}
          {deletion?.done !== undefined && `Deleted ${deletion.done} events`}
          {deletion?.failed && `Not deleted: ${deletion.failed}`}
        </p>
      </div>
      {deletion === "asking" && (
        <ConfirmDialog
          title="Delete selected events"
          message={`Delete ${selection.length} selected events? Their clips and images are deleted too. It cannot be undone.`}
          confirm="Delete"
          onConfirm={deleteSelected}
          onCancel={() => setDeletion(null)}
        />
      )}
      <div className="events-columns" aria-hidden="true">
        <span>Event &amp; location</span>
        <span>Track / group</span>
        <span>Time</span>
        <span>Status</span>
        <span>Info</span>
      </div>
      <ul
        className="event-list"
        onKeyDown={(event) => {
          if (event.target.matches("button[data-id]")) arrowKeys(event);
        }}
      >
        {visible.length === 0 && <li className="muted">{active ? "No events match these filters" : "No events yet"}</li>}
        {visible.map((e, i) => (
          <li
            key={e.event_id}
            className="event-item"
            style={
              i < ANIMATED_ROWS
                ? { viewTransitionName: `row-${e.event_id.replace(/\W/g, "_")}` }
                : {}
            }
          >
            {/* outside the row's button: selecting never opens the details */}
            <input
              type="checkbox"
              className="event-check"
              aria-label={`Select ${eventName(e)}`}
              checked={checked.has(e.event_id)}
              onChange={() => toggle(e.event_id)}
            />
            <button
              data-id={e.event_id}
              className={`row${e === selected ? " selected" : ""}${e.reviewed_at ? " reviewed" : ""}`}
              // the label replaces the row's text, so it carries the state too
              aria-label={`${eventName(e)}${detectorLabel(e.detector) ? `, ${detectorLabel(e.detector)}` : ""}, ${e.reviewed_at ? "reviewed" : "not reviewed"}`}
              aria-expanded={e === selected}
              aria-controls={e === selected ? "selected-event-detail" : undefined}
              onClick={() => onSelect(e === selected ? null : e.event_id)}
            >
              <span className="row-text">
                <span className="event-location">
                  <strong>{eventLabel(e.event_type)}</strong>
                  <span className="muted">
                    Camera {e.camera_id}
                    {e.zone_id && e.zone_id !== "whole_frame" && ` · ${e.zone_id}`}
                    {detectorLabel(e.detector) && ` · ${detectorLabel(e.detector)}`}
                  </span>
                </span>
                <span className="event-track mono" title={isGroup(e) ? e.attributes.track_ids.join(", ") : e.object_track_id}>
                  {isGroup(e) ? groupText(e) : e.object_track_id ? shortTrack(e.object_track_id) : "No track"}
                </span>
                <time className="time" dateTime={e.event_time} title={fullTime(e.event_time)}>
                  <span>{new Date(e.event_time).toLocaleTimeString([], { hour12: false })}</span>
                  <span>{new Date(e.event_time).toLocaleDateString([], {
                    day: "numeric", month: "short", year: "numeric",
                  })}</span>
                </time>
                <span className="event-status">
                  {e.clip.status === "ready"
                    ? <span className="event-available">Video available</span>
                    : <ClipPill clip={e.clip} />}
                  {/* as text with an icon, never by colour alone (FR-046, FR-047) */}
                  {e.reviewed_at
                    ? <span className="event-review-state reviewed">✓ Reviewed</span>
                    : <span className="event-review-state">Not reviewed</span>}
                </span>
                <span className="event-chevron" aria-hidden="true">{e === selected ? "⌄" : "›"}</span>
              </span>
            </button>
            {e === selected && (
              <section className="detail" id="selected-event-detail" aria-label="Selected event">
                <Detail key={e.event_id} event={e} onReviewed={onReviewed} onDeleted={onDeleted} onEvent={onHistory} />
              </section>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Detail({ event, onReviewed, onDeleted, onEvent }) {
  const track = event.object_track_id;
  const [review, setReview] = useState(null); // null | saving | {failed}
  const [deletion, setDeletion] = useState(null); // null | asking | deleting | {failed}

  // reviewed only from the API's answer; a mark cannot be undone (#264)
  async function markReviewed() {
    setReview("saving");
    try {
      onReviewed([await put(`/events/${event.event_id}/reviewed`)]);
      setReview(null);
    } catch (error) {
      setReview({ failed: error.status === 404 ? "this event no longer exists" : error.message });
    }
  }

  // gone only after the API's 204, together with its clip and image (SC-013)
  async function deleteEvent() {
    setDeletion("deleting");
    try {
      await del(`/events/${event.event_id}`);
      onDeleted(event.event_id);
    } catch (error) {
      setDeletion({ failed: error.status === 404 ? "this event no longer exists" : error.message });
    }
  }

  return (
    <div className="detail-body card raised">
      <div className="event-metadata">
        <p className="event-detail-label">Event details</p>
        <h2>{eventLabel(event.event_type)}</h2>
        <dl>
          <div>
            <dt>Event type</dt>
            <dd>{eventLabel(event.event_type)}</dd>
          </div>
          <div>
            <dt>Camera</dt>
            <dd>Camera {event.camera_id}</dd>
          </div>
          <div>
            <dt>Time</dt>
            <dd>{fullTime(event.event_time)}</dd>
          </div>
          {/* the source time above, the store's later processing time here (FR-214) */}
          {event.event_type === "high_speed" && event.loaded_at && (
            <div>
              <dt>Processed</dt>
              <dd>{fullTime(event.loaded_at)}</dd>
            </div>
          )}
          {isGroup(event) ? (event.event_type === "gathering" ? <Gathering event={event} /> : <SuddenScatter event={event} />) : <div>
            <dt>Track</dt>
            <dd className="mono small" title={track}>
              {track ? <>{track} <Copy text={track} /></> : "No track"}
            </dd>
          </div>}
          {event.zone_id && event.zone_id !== "whole_frame" && (
            <div>
              <dt>Zone</dt>
              <dd>{event.zone_id}</dd>
            </div>
          )}
          {/* statistical or manual is shown from detector (ADR 0016, section 5) */}
          {detectorLabel(event.detector) && (
            <div>
              <dt>Detector</dt>
              <dd>{detectorLabel(event.detector)}</dd>
            </div>
          )}
          {event.event_type === "long_dwell" && event.attributes?.duration_s != null && (
            <div>
              <dt>Duration</dt>
              <dd>{duration(event.attributes.duration_s)}</dd>
            </div>
          )}
          {event.event_type === "long_dwell" && event.anomaly?.reason && (
            <div className="detail-reason">
              <dt>Reason</dt>
              <dd>{event.anomaly.reason}</dd>
            </div>
          )}
          {event.event_type === "high_speed" && <HighSpeed event={event} />}
          {event.event_type === "camera_obstruction" && <CameraObstruction attributes={event.attributes} />}
          {event.event_type === "blocked_view" && <BlockedViewEvidence attributes={event.attributes} />}
        </dl>
        {event.reviewed_at ? (
          <p className="event-reviewed">✓ Reviewed {fullTime(event.reviewed_at)}</p>
        ) : (
          <div className="event-review">
            <button type="button" className="button" onClick={markReviewed} disabled={review === "saving"}>
              Mark as reviewed
            </button>
            <p role="status" className={review?.failed ? "event-review-failed" : undefined}>
              {review === "saving" && "Saving…"}
              {review?.failed && `Not saved: ${review.failed}`}
            </p>
          </div>
        )}
        <div className="event-review">
          <button type="button" className="button secondary" onClick={() => setDeletion("asking")} disabled={deletion === "deleting"}>
            Delete event
          </button>
          <p role="status" className={deletion?.failed ? "event-review-failed" : undefined}>
            {deletion === "deleting" && "Deleting…"}
            {deletion?.failed && `Not deleted: ${deletion.failed}`}
          </p>
        </div>
        {deletion === "asking" && (
          <ConfirmDialog
            title="Delete event"
            message="Delete this event? It cannot be undone."
            confirm="Delete"
            onConfirm={deleteEvent}
            onCancel={() => setDeletion(null)}
          />
        )}
      </div>
      <div className="event-player">
        <EventImage event={event} onEvent={onEvent} />
        <ClipPlayer event={event} />
      </div>
    </div>
  );
}

// FR-246/248: the representative id identifies the event, not one person.
function Gathering({ event }) {
  const { anomaly, attributes, bounding_box: box } = event;
  return (
    <>
      <div><dt>Group size</dt><dd>{anomaly.value}</dd></div>
      <div><dt>Percentile rank</dt><dd>{Number((anomaly.percentile_rank * 100).toFixed(6))}%</dd></div>
      <div><dt>Baseline</dt><dd className="mono small">{anomaly.baseline_id}</dd></div>
      <div className="detail-reason">
        <dt>Member track IDs</dt>
        <dd className="mono small">
          {attributes.track_ids.map((id) => <div key={id}>{id} <Copy text={id} /></div>)}
        </dd>
      </div>
      <div><dt>Location</dt><dd>Left {box.left}, top {box.top}, right {box.right}, bottom {box.bottom}</dd></div>
    </>
  );
}

// FR-328/330 (#1139): the group moving away from its origin point; the
// representative id identifies the event, not one person
function SuddenScatter({ event }) {
  const { anomaly, attributes } = event;
  const [x, y] = attributes.origin;
  return (
    <>
      <div><dt>Number of tracks</dt><dd>Group of {groupSize(event)}, moving away</dd></div>
      {/* #1231 (FR-330): what flagged it */}
      {anomaly.triggered_by && <div><dt>Triggered by</dt><dd>{scatterSummary(event)}</dd></div>}
      {anomaly.feature_name === "scatter_speed" && (
        <div><dt>Speed</dt><dd>{Number(anomaly.value.toFixed(2))} body heights/s</dd></div>
      )}
      <div><dt>Percentile rank</dt><dd>{Number((anomaly.percentile_rank * 100).toFixed(6))}%</dd></div>
      <div><dt>Baseline</dt><dd className="mono small">{anomaly.baseline_id}</dd></div>
      <div className="detail-reason">
        <dt>Member track IDs</dt>
        <dd className="mono small">
          {attributes.track_ids.map((id) => <div key={id}><span title={id}>{id}</span> <Copy text={id} /></div>)}
        </dd>
      </div>
      <div><dt>Origin</dt><dd>x {x}, y {y}</dd></div>
    </>
  );
}

// FR-214: the evidence of a High speed event (#901), a statistical one also
// with its baseline; the track is the frame track for a rule, the completed
// track for statistics (#920)
function HighSpeed({ event }) {
  const { attributes: a } = event;
  const speed = (value) => `${value} ${a.speed_unit}`;
  return (
    <>
      <div>
        <dt>Class</dt>
        <dd>{event.class_type}</dd>
      </div>
      <div className="detail-reason">
        <dt>Reason</dt>
        <dd>{event.anomaly?.reason ?? `Speed ${speed(a.speed)}, above the threshold of ${speed(a.threshold)}`}</dd>
      </div>
      <div>
        <dt>Speed</dt>
        <dd>{speed(a.speed)}</dd>
      </div>
      <div>
        <dt>Threshold</dt>
        <dd>{speed(a.threshold)}</dd>
      </div>
      <div>
        <dt>Confirmation time</dt>
        <dd>{a.confirmation_time} s</dd>
      </div>
      {event.detector === "statistical" && (
        <>
          <div>
            <dt>Baseline</dt>
            <dd className="mono small">{a.baseline_id}</dd>
          </div>
          <div>
            <dt>Percentile</dt>
            <dd>{a.percentile}th</dd>
          </div>
        </>
      )}
    </>
  );
}

function CameraObstruction({ attributes }) {
  const { confirmation_time, observed_counts, expected_lower_percentile_count, percentile, windows, window_s } = attributes;
  return (
    <>
      <div>
        <dt>Confirmation time</dt>
        <dd>{fullTime(confirmation_time)}</dd>
      </div>
      <div className="detail-reason">
        <dt>Reason</dt>
        <dd>Suspected camera obstruction due to sustained low activity.</dd>
      </div>
      <div>
        <dt>Observed activity</dt>
        <dd>{observed_counts.join(", ")} tracks per window</dd>
      </div>
      <div>
        <dt>Expected activity</dt>
        <dd>
          {expected_lower_percentile_count} tracks per window (lower percentile{percentile != null && ` ${percentile}`})
        </dd>
      </div>
      <div>
        <dt>Observation period</dt>
        <dd>{windows * window_s} s</dd>
      </div>
    </>
  );
}

function BlockedViewEvidence({ attributes }) {
  const { confirmation_time, confirmation_seconds, changed_regions, usable_regions, region_losses } = attributes;
  return (
    <>
      <div>
        <dt>Confirmation time</dt>
        <dd>{fullTime(confirmation_time)}</dd>
      </div>
      <div>
        <dt>Confirmation duration</dt>
        <dd>{confirmation_seconds} s</dd>
      </div>
      <div>
        <dt>Changed regions</dt>
        <dd>{changed_regions} of {usable_regions}</dd>
      </div>
      <div>
        <dt>Region losses</dt>
        <dd>{Object.entries(region_losses).map(([region, loss]) =>
          `Region ${region} ${Math.round(loss * 100)}%`).join(", ")}</dd>
      </div>
    </>
  );
}

// FR-041, FR-052: the stored image already has the person's box drawn on it
function EventImage({ event, onEvent }) {
  const [gaveUp, setGaveUp] = useState(false);
  const { status } = event.clip;
  const waiting = !event.image_path && (status === "ready" || status === "partial");

  // only the open event is re-fetched: an image that never comes (the clip
  // ends before the event) must not be waited for in every loaded event
  useEffect(() => {
    if (!waiting) return;
    const started = Date.now();
    const timer = setInterval(async () => {
      if (Date.now() - started >= IMAGE_WAIT_MS) {
        clearInterval(timer);
        setGaveUp(true);
        return;
      }
      try {
        onEvent([await get(`/events/${event.event_id}`)]);
      } catch {
        // tried again on the next tick, until the wait is over
      }
    }, IMAGE_POLL_MS);
    return () => clearInterval(timer);
  }, [waiting, event.event_id, onEvent]);

  if (event.image_path) {
    return <img className="event-image" src={`${API}/${event.image_path}`} alt="Event image" />;
  }
  if (status === "unavailable" || gaveUp) {
    return <div className="clip-box event-image-box">No image</div>;
  }
  return (
    <div className="clip-box pending event-image-box">
      <span className="spinner" /> Image pending
    </div>
  );
}

function Copy({ text }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      className="copy"
      onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}
    >
      {copied ? "Copied" : "Copy"}
    </button>
  );
}
