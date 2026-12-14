import { useState } from "react";
import { API } from "./api.js";

// only the exceptions get a label; a ready video needs none
const CLIP = {
  pending: "Video pending", // FR-008
  partial: "Video incomplete", // FR-010
  unavailable: "No video",
};

export function ClipPill({ clip }) {
  if (clip.status === "ready") return null;
  return <span className={`pill ${clip.status}`}>{CLIP[clip.status] ?? clip.status}</span>;
}

// seconds into the clip where the event happens (about 5)
const eventAt = (event) =>
  (Date.parse(event.event_time) - Date.parse(event.clip.start_time)) / 1000;

// a still from the clip at the moment of the event, or a placeholder
// ponytail: one <video> per thumbnail, fine for a few events a day; have the
// clip service write a JPEG if lists ever get long
export function Thumb({ event }) {
  // the row's label already says why there is no video
  if (!event.clip.path) return <span className="thumb none" />;
  return (
    <video
      className="thumb"
      src={`${API}/${event.clip.path}#t=${eventAt(event)}`}
      preload="metadata"
      muted
      tabIndex={-1}
      aria-hidden="true"
    />
  );
}

export function ClipPlayer({ event }) {
  const { status, path } = event.clip;
  if (status === "pending") {
    return (
      <div className="clip-box pending">
        <span className="spinner" /> Video pending, preparing the clip
      </div>
    );
  }
  if (status === "unavailable") {
    return <div className="clip-box">No video for this event</div>;
  }
  if ((status !== "ready" && status !== "partial") || !path) {
    return <div className="clip-box">Unknown clip status: {status}</div>;
  }
  return (
    <div className="clip">
      {status === "partial" && (
        <p className="clip-warning">Incomplete: less than 5 s of video before the event</p>
      )}
      <Video event={event} />
    </div>
  );
}

function Video({ event }) {
  const [loaded, setLoaded] = useState(false);
  // starts paused at 0: the 5 s before the event show the approach
  return (
    <video
      key={event.clip.path}
      className={loaded ? "loaded" : ""}
      src={`${API}/${event.clip.path}`}
      controls
      muted
      preload="auto"
      onLoadedData={() => setLoaded(true)}
    />
  );
}
