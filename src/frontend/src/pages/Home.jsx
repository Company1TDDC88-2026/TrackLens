import { Fragment, useState } from "react";
import { ClipPill, ClipPlayer, Thumb } from "../Clip.jsx";
import { arrowKeys, detectorLabel, eventLabel, eventName, fullTime, groupSize, isGroup, shortTrack, when } from "../api.js";

const RECENT = 5;

// the event's track, or both tracks of a pair, short with the full ids in the title (#682)
const tracks = (e) => {
  if (isGroup(e)) return <span title={e.attributes.track_ids.join(", ")}>Group of {groupSize(e)}</span>;
  const ids = [e.object_track_id, e.related_track_id].filter(Boolean);
  if (!ids.length) return "No track";
  return (
    <span title={ids.join(", ")}>
      {ids.length > 1 ? "Tracks " : "Track "}
      {ids.map((id, i) => (
        <Fragment key={id}>{i > 0 && ", "}<span className="home-track-id">{shortTrack(id)}</span></Fragment>
      ))}
    </span>
  );
};

// the review label of the Events list (#679)
const reviewState = (e) =>
  e.reviewed_at
    ? <span className="event-review-state reviewed">✓ Reviewed</span>
    : <span className="event-review-state">Not reviewed</span>;

// Recent activity and the selected event's evidence (#683): the newest event
// until the operator selects a row, then that event, also after it leaves the
// five rows. The selection is page state only.
export default function Home({ events, onOpen }) {
  const [chosenId, setChosenId] = useState(null);
  // ponytail: counts the events loaded in this session (history is capped at
  // 1000), add a count endpoint if a day or the unreviewed ever have more
  const onDay = (offset) => {
    const d = new Date();
    d.setDate(d.getDate() - offset);
    return events.filter((e) => new Date(e.event_time).toDateString() === d.toDateString())
      .length;
  };
  const latest = events[0];
  if (!latest) return <p className="muted">No events yet</p>;
  const shown = events.find((e) => e.event_id === chosenId) ?? latest;

  const today = onDay(0);
  return (
    <div className="home">
      <p className="summary">
        {today ? `Today ${today} · Yesterday ${onDay(1)}` : `No events today · last ${when(latest.event_time)}`}
        {` · Not reviewed ${events.filter((e) => !e.reviewed_at).length}`}
      </p>
      <div className="home-grid">
        <ul className="event-list" aria-label="Recent events" onKeyDown={arrowKeys}>
          {events.slice(0, RECENT).map((e) => (
            <li key={e.event_id}>
              <button
                className={`row${e === shown ? " selected" : ""}`}
                aria-label={`${eventName(e)}, ${e.reviewed_at ? "reviewed" : "not reviewed"}`}
                aria-pressed={e === shown}
                onClick={() => setChosenId(e.event_id)}
              >
                <Thumb event={e} />
                <span className="row-text">
                  <span className="home-event-name">
                    <strong>{eventLabel(e.event_type)}</strong>
                    <span className="home-event-meta">
                      Camera {e.camera_id}
                      {detectorLabel(e.detector) && ` · ${detectorLabel(e.detector)}`} · {tracks(e)}
                    </span>
                  </span>
                  <span className="time" title={fullTime(e.event_time)}>
                    {when(e.event_time)}
                  </span>
                  <span className="event-status">
                    <ClipPill clip={e.clip} />
                    {reviewState(e)}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        <section className="card home-evidence" aria-label="Event evidence">
          <p className="home-label">Event evidence</p>
          <div className="home-evidence-details">
            <div className="home-evidence-title">
              <h2>{eventLabel(shown.event_type)}</h2>
              {reviewState(shown)}
            </div>
            <span className="home-event-meta">
              Camera {shown.camera_id} · {tracks(shown)}
            </span>
            <span className="muted" title={fullTime(shown.event_time)}>
              {fullTime(shown.event_time)}
            </span>
          </div>
          <ClipPlayer key={shown.event_id} event={shown} />
          <button className="button" onClick={() => onOpen(shown.event_id)}>
            Open in Events
          </button>
        </section>
      </div>
    </div>
  );
}
