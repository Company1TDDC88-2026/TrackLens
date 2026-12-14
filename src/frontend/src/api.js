import { flushSync } from "react-dom";

export const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

async function request(path, options, read = (response) => response.json()) {
  const response = await fetch(API + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    // a validation error's detail is a list, not a message
    const error = new Error(typeof body.detail === "string" ? body.detail : `${response.status} on ${path}`);
    error.status = response.status; // lets a caller tell "nothing saved" (404) from a failure
    error.body = body; // lets a caller show a 422's messages at their fields
    throw error;
  }
  return read(response);
}

export const get = (path) => request(path);

// a 422's message per field, from CT1's {"errors": [{field, message}]} (the
// route) or FastAPI's {"detail": [{loc, msg}]} (the tests' mock) until the
// error format is agreed at the interface freeze
export function messagesOf(body) {
  const entries = Array.isArray(body?.errors)
    ? body.errors.map((e) => [e.field, e.message])
    : Array.isArray(body?.detail)
      ? body.detail.map((e) => [e.loc.at(-1), e.msg])
      : [];
  return Object.fromEntries(entries);
}

export const put = (path, body) =>
  request(path, {
    method: "PUT",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });

export const post = (path, body) =>
  request(path, {
    method: "POST",
    ...(body === undefined ? {} : {
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    }),
  });

// a DELETE, which answers 204 with no body
export const del = (path) => request(path, { method: "DELETE" }, () => undefined);

// a POST that answers with an image, such as taking a camera still
export const postImage = (path) => request(path, { method: "POST" }, (response) => response.blob());

// animate a state change with the browser's View Transitions, where supported
// and wanted; otherwise just apply it. kind lets the CSS style one sort of
// change (html[data-transition="tab"]) without touching the others.
let activeTransition;

export function transition(update, kind = "update") {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduced || document.hidden) {
    update();
    return;
  }
  const root = document.documentElement;
  root.dataset.transition = kind;
  const view = document.startViewTransition(() => flushSync(update));
  activeTransition = view;
  // Starting another transition cancels this animation, but still runs its update.
  view.ready.catch((error) => {
    if (error.name !== "AbortError") throw error;
  });
  const cleanup = () => {
    if (activeTransition !== view) return;
    activeTransition = undefined;
    delete root.dataset.transition;
  };
  // Callback failures remain observable through updateCallbackDone; cleanup
  // handles both outcomes without creating another rejected promise.
  view.finished.then(cleanup, cleanup);
}

// wrong_direction -> Wrong way
export function eventLabel(type) {
  if (type === "wrong_direction") return "Wrong way";
  if (type === "camera_obstruction") return "Suspected camera obstruction";
  if (type === "blocked_view") return "Blocked camera view";
  const text = type.replaceAll("_", " ");
  return text[0].toUpperCase() + text.slice(1);
}

export const HUMAN_EVENTS = "class_type=Human";
export const CLASS_INDEPENDENT_EVENT_TYPES = ["high_speed", "camera_obstruction", "blocked_view"];

// High speed can have any class, and both obstruction checks belong to the camera.
export const shown = (e) => e.class_type === "Human" || CLASS_INDEPENDENT_EVENT_TYPES.includes(e.event_type);

// a group event: its object_track_id only represents the group, never one
// person (FR-246, FR-328); the members are attributes.track_ids, the size
// anomaly.value (#1139)
export const isGroup = (e) => e.event_type === "gathering" || e.event_type === "sudden_scatter";

// #1231 (FR-313): a Sudden scatter's anomaly.value can be its speed, so its
// size is the number of members
export const groupSize = (e) =>
  e.event_type === "sudden_scatter" ? e.attributes.track_ids.length : e.anomaly.value;

// #1231 (FR-330): what flagged a Sudden scatter, from anomaly.triggered_by;
// an event from before #1231, without it, shows its group size as before
export function scatterSummary(e) {
  const group = `Group of ${groupSize(e)}`;
  const speed = `${Number(e.anomaly.value.toFixed(2))} body heights/s`;
  switch (e.anomaly.triggered_by) {
    case "speed": return `Fast run-off: ${speed}`;
    case "size": return `Unusual group size: ${group}`;
    case "speed_and_size": return `Fast run-off (${speed}) and unusual group size (${group})`;
    default: return group;
  }
}

// a group event's short text for notifications and lists
export const groupText = (e) => (e.event_type === "sudden_scatter" ? scatterSummary(e) : `Group of ${groupSize(e)}`);

// a detector's name (#670), null for an unknown one such as rows stored before #158
export const detectorLabel = (detector) => ({ rule: "Rule-based", statistical: "Statistical" })[detector] ?? null;

// a track id in Events' short form, "0c1d2e3f…d4e5f6"; ids of 20 characters or less stay whole
export const shortTrack = (id) => (id.length > 20 ? `${id.slice(0, 8)}…${id.slice(-6)}` : id);

// 15:49
export function clock(iso) {
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
}

export function ago(ms) {
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 60) return `${s} s ago`;
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  return `${Math.floor(s / 3600)} h ago`;
}

// a measured stay in whole seconds: "6 min 53 s", or "38 s" under a minute
export function duration(seconds) {
  const s = Math.round(seconds);
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
}

// the short format, everywhere: "15:49 · 12 min ago" today, "Fri 15:49" before
export function when(iso) {
  const d = new Date(iso);
  if (d.toDateString() !== new Date().toDateString()) {
    return `${d.toLocaleDateString([], { weekday: "short" })} ${clock(iso)}`;
  }
  return `${clock(iso)} · ${ago(Date.now() - d)}`;
}

// the long format, for hover and the detail view: "Fri, 25 Sep 2026, 15:49:35"
export function fullTime(iso) {
  return new Date(iso).toLocaleString([], {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

// what a screen reader says for an event row
export function eventName(e) {
  return `${eventLabel(e.event_type)}, ${when(e.event_time)}, Camera ${e.camera_id}`;
}

// up and down arrows move focus between the buttons of a list; Enter opens
export function arrowKeys(event) {
  const move = { ArrowDown: 1, ArrowUp: -1 }[event.key];
  if (!move) return;
  event.preventDefault();
  const rows = [...event.currentTarget.querySelectorAll(":scope > li > button")];
  rows[rows.indexOf(document.activeElement) + move]?.focus();
}
